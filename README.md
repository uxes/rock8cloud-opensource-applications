# Docmost on Rock8Cloud — branch `docmost`

[Docmost](https://docmost.com) 0.98.1: an open-source collaborative wiki /
docs editor (Notion-like: real-time co-editing, spaces, page tree, comments,
attachments, diagrams).

**Demo pitch:** a self-hosted course wiki or club handbook. A teacher keeps
syllabus, assignments and lecture notes in one shared space. A student
organization keeps its onboarding guide, meeting notes and event checklists
in another. All of it is co-edited live and stays on infrastructure the
school controls.

Read `.claude/skills/rock8-deploy/SKILL.md` before changing the deployment.

## Why Docmost and not Outline

Outline has no built-in email/password login. It requires an external SSO
provider (Google, Slack, OIDC, ...). Docmost has local accounts out of the
box, so it works standalone on Rock8Cloud.

## Layout

| Path | Purpose |
|---|---|
| `Dockerfile` | `FROM docmost/docmost:0.98.1` (pinned), sets `PORT=8080`, `STORAGE_DRIVER=s3`, copies the wrapper |
| `docker/rock8-start.js` | Startup wrapper (see below), then `require('./dist/main')` |
| `tests/smoke.py` | First-run setup (or login), create a page, read it back |
| `tests/s3_upload.py` | Upload an attachment, download it through the app, compare bytes; persistence re-check mode |

## Services (staging org)

| Service | Kind | Resources |
|---|---|---|
| `docmost` | app, port 8080, health `/api/health` | 400m CPU / 640 MiB |
| `docmost-postgres` | managed Postgres | 100m / 256 MiB |
| `docmost-valkey` | managed Valkey | 100m / 128 MiB |
| `docmost-s3` | private S3 bucket | — |

URL: https://<your-app-url>

## Environment variables

| Variable | Source | Notes |
|---|---|---|
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | linked from `docmost-postgres` (`HOST`, `PORT`, ...) | wrapper builds `DATABASE_URL` |
| `REDIS_HOST`, `REDIS_PORT`, `REDIS_PASSWORD` | linked from `docmost-valkey` | wrapper builds `REDIS_URL` |
| `AWS_S3_ACCESS_KEY_ID`, `AWS_S3_SECRET_ACCESS_KEY` | linked from `docmost-s3` (`S3_ACCESS_KEY`, `S3_SECRET_KEY`) | |
| `AWS_S3_REGION`, `AWS_S3_BUCKET`, `AWS_S3_ENDPOINT`, `AWS_S3_FORCE_PATH_STYLE` | linked from `docmost-s3` (`S3_REGION`, `S3_BUCKET`, `S3_ENDPOINT`, `S3_FORCE_PATH_STYLE`) | |
| `PUBLIC_URL` | linked from the service itself | wrapper copies it to `APP_URL` |
| `DATABASE_URL` | derived (wrapper) | `postgresql://...?sslmode=require` |
| `REDIS_URL` | derived (wrapper) | `redis://default:<pw>@host:port` |
| `APP_SECRET` | derived (wrapper) | HMAC-SHA256 of `DB_PASSWORD`, stable across redeploys, never in git |
| `APP_URL` | derived (wrapper) | from `PUBLIC_URL` |
| `PORT=8080`, `STORAGE_DRIVER=s3` | Dockerfile `ENV` | |
| `MAIL_DRIVER=smtp`, `SMTP_HOST=mail.example.edu`, `SMTP_PORT=465`, `SMTP_SECURE=true`, `SMTP_USERNAME`, `MAIL_FROM_ADDRESS=you@example.edu`, `MAIL_FROM_NAME=Docmost Demo` | manual env vars | test mailbox |
| `SMTP_PASSWORD` | manual, entered by the operator in the dashboard | never in git or chat |

Any derived variable that is set explicitly wins, because the wrapper only
fills in what's missing.

## Notes

**Distroless image / wrapper.** The official image has no shell (node only),
so there is no `entrypoint.sh`. `docker/rock8-start.js` runs as
`node rock8-start.js`. It assembles the URLs above, prints a one-line
non-secret summary (storage driver, S3 endpoint/bucket/region/path-style,
whether Redis has a password), and boots the stock server in the same
process. Debug by inspecting the image with
`podman run --rm --entrypoint node docker.io/docmost/docmost:0.98.1 -e '...'`.

**Postgres TLS.** Rock8Cloud Postgres requires TLS with a self-signed cert.
Docmost uses postgres.js, where `sslmode=require` means TLS on with no CA
check, which works as-is.

**Redis/Valkey.** Managed Valkey has a password but no TLS. The wrapper uses
the ACL user `default` (`REDIS_USER` overrides). Plain `redis://` works and
`/api/health` reports `redis: up`.

**S3.** Docmost uses AWS SDK v3, which needs a full URL endpoint. On this
cluster the link arrives as `https://storage.<platform-domain>` with
`S3_FORCE_PATH_STYLE=false` (virtual-hosted style) and region `us-east-1`, so
no normalization was needed. The wrapper still normalizes scheme-less values
and the older `<bucket>.https/<host>` form for other clusters. The bucket is
private, which is fine: files are always streamed through the app
(`GET /api/files/<id>/<name>` with permission checks), never served from a
public bucket URL.

**First-run setup security.** On a fresh database, the first visitor to
`/setup` becomes workspace owner. Claim it right after the first deploy
(`tests/smoke.py` does this). Afterwards `POST /api/auth/setup` returns 403.
On this instance the workspace "Demo University" is claimed. Its
credentials are kept outside git in
`credentials.env` (keep it outside git).

**Persistence.** Data lives in Postgres and S3 only. After a
`reuseImage: true` redeploy, `POST /api/workspace/public` still returns the
workspace and setup stays locked (verified).

## Measured resources

From `get_deployment_metrics` (1h), idle-to-light use: memory avg ~219 MiB,
p95 ~223 MiB, max ~246 MiB (about 38% of 640 MiB). CPU avg ~11m, p95 ~25m. No
OOM kills. Caveat: the platform metrics tool currently returns the same
numbers for different deployments of a service (it mixes pods across
rollouts), so treat these as service-level figures.

## Known limitations

- **SMTP not verified end-to-end yet.** It's configured against a test
  mailbox, but Docmost creates the mail transport lazily, so a clean startup
  doesn't prove delivery. Send a workspace invite or password reset to
  confirm. Without working SMTP, invites and password resets silently don't
  arrive.
- **S3 round trip** is to be confirmed with `tests/s3_upload.py` (needs
  the admin credentials).
- Single replica. Docmost's real-time collaboration also runs in-process.

## Tests

Requires `python3` + `requests`. Source the credentials from the local env
file so the password doesn't end up in your shell history:

```sh
set -a; . credentials.env; set +a   # DOCMOST_EMAIL, DOCMOST_PASSWORD
B=https://<your-app-url>

# fresh instance: claims the workspace; later: logs in. Creates + reads a page.
python3 tests/smoke.py "$B" "$DOCMOST_EMAIL" "$DOCMOST_PASSWORD"

# S3 round trip (prints page and attachment ids)
python3 tests/s3_upload.py "$B" "$DOCMOST_EMAIL" "$DOCMOST_PASSWORD"

# after a redeploy: same attachment still listed and downloadable
python3 tests/s3_upload.py "$B" "$DOCMOST_EMAIL" "$DOCMOST_PASSWORD" <PAGE_ID> <ATTACHMENT_ID>
```
