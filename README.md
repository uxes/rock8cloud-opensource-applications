# listmonk v6.2.0 on Rock8Cloud — `listmonk` branch

Self-hosted newsletter and mailing-list manager (single Go binary + Postgres).

**Demo pitch:** a student organization or a small marketing team gets its own
newsletter tool with a public sign-up page, list management and campaigns. No
Mailchimp account, and the data stays in your own Postgres.

Before changing anything here, read `.claude/skills/rock8-deploy/SKILL.md`
(the deployment playbook).

## Deployment (staging cluster, "new org")

| Thing | Value |
|---|---|
| URL | https://<your-app-url> |
| Health check | `/health` (returns `{"data":true}`) |
| Public sign-up page | `/subscription/form` |
| Admin UI | `/admin` (log in at `/admin/login`) |

The image is the official `listmonk/listmonk:v6.2.0` (pinned; never `:latest`).
It runs as a non-root user (uid 10001) on port 8080. The wrapper
`docker/entrypoint.sh` runs `--install --idempotent` (a no-op once the schema
exists), then `--upgrade` (migrations after an image bump), then starts the server.
Config comes only from env vars (`--config ''`).

## Environment variables

| Variable | Source | Value |
|---|---|---|
| `LISTMONK_db__host` | linked from Postgres `HOST` | cluster-internal service host |
| `LISTMONK_db__port` | linked from Postgres `PORT` (Dockerfile default `5432`) | |
| `LISTMONK_db__database` | linked from Postgres `NAME` | |
| `LISTMONK_db__user` | linked from Postgres `USER` | |
| `LISTMONK_db__password` | linked from Postgres `PASSWORD` | |
| `LISTMONK_app__address` | Dockerfile `ENV` | `0.0.0.0:8080` |
| `LISTMONK_db__ssl_mode` | Dockerfile `ENV` | `require` |
| `LISTMONK_db__max_open` / `max_idle` | Dockerfile `ENV` | `10` / `5` |

`LISTMONK_ADMIN_USER` / `LISTMONK_ADMIN_PASSWORD` are deliberately **not set**,
so no secrets live in env vars. See "First-run admin" below.

**TLS note:** Rock8Cloud's managed Postgres accepts TLS connections only and uses a
self-signed certificate. `ssl_mode=require` (lib/pq) encrypts the connection
but does not verify the CA, which is what works here. `verify-full` would fail.

## First-run admin (do this right after the very first deploy)

With no admin env vars, the first install creates no user. Until one exists,
`/admin/login` shows a one-time **"create admin user"** form (fields: email,
username, password, password2) **to whoever visits first**. Claim it
immediately after the first deploy. Once a user exists in Postgres, the form
is gone for good, including after redeploys.

For this instance the admin has been claimed: username `admin`. The
credentials are in `credentials.env` (gitignored, mode 600,
outside git). For a fresh deploy, the gitignored scratch dir has a helper:
`tests/claim_admin.py BASE_URL CREDFILE`. It reads
`LISTMONK_ADMIN_USER` / `_EMAIL` / `_PASSWORD` from CREDFILE, fetches
`/admin/login`, and, if the setup form is present, POSTs it (with the page's
nonce) to create the Super Admin. It then confirms the form is gone. It never
prints the password. You can also just fill in the form in a browser.

Persistence check: after a `reuseImage` redeploy (deployment
`<deployment-id>`), the new pod logged "skipping install
as database appears to be already setup". `/admin/login` showed the normal
login form, not the setup form, so the admin row survived in Postgres.

Log in at `/admin/login` with those credentials. Manage further users under
Settings → Users.

## Measured resources

First deployment `<deployment-id>`, 1 h window, mostly idle:

| | avg | p95 | max |
|---|---|---|---|
| Memory | 21.9 MiB | 28.2 MiB | 28.3 MiB (4.4 % of 640 MiB) |
| CPU | 1.1 m | 3.1 m | 4.1 m |

No OOM kills. 640 MiB is far more than needed at idle. Big campaign sends
will use more, but this has not been measured.

## Smoke test

```sh
python3 tests/smoke.py https://<your-app-url> admin "$LISTMONK_ADMIN_PASSWORD"
```

It checks `/health`, logs in, creates a list, a subscriber and a campaign,
then reads them back. It does not test sending.

## Known limitations

- **SMTP not configured, so sending is untested.** The default config points
  at the placeholder `smtp.yoursite.com`. Rock8Cloud has no SMTP service yet.
  A test mailbox exists on Stalwart. Configure it in **Settings → SMTP**:
  host `mail.example.edu`, port `465`, TLS = **"TLS"** (implicit SSL),
  auth protocol `login`, username `you@example.edu`, password entered by
  the operator in the UI. The password is stored in the DB settings, not in
  env or git. Also set the "From" address under Settings → General to match.
- **Media uploads are on local disk, so they are lost on every redeploy.**
  Images uploaded under Campaigns → Media go to the container filesystem
  (`media upload provider: filesystem`), which is ephemeral on Rock8Cloud.
  listmonk's S3 provider (Settings → Media, stored in DB) uses
  `rhnvrm/simples3` v0.9.1. Its request URL is always path-style
  (`<url>/<bucket>/<key>`) and it has no virtual-hosted option. Rock8Cloud's
  object-storage gateway (at least on the older cluster) accepts only
  virtual-hosted style, so a normal configuration will not work. A possible
  workaround, **untested**:
  - Set the S3 URL to the bucket's own API host `https://<bucket>.<endpoint>`.
    Requests then hit `<bucket>.<endpoint>/<bucket>/<key>`, and objects get a
    `<bucket>/` key prefix. The signature should still match.
  - Set public URL to `https://<bucket>.public.<endpoint>/<bucket>` and
    bucket type `private`, so no presigned URLs or public-read ACL are used.
  - Enable the bucket's Public Access toggle.

  Check this cluster's actual linked S3 values before trying it. Until then,
  host campaign images externally or keep them out of the media library.
- Sending also needs a bounce/unsubscribe-friendly domain setup (SPF/DKIM).
  Not addressed here.
