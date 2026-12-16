# HedgeDoc 1.12.3 on Rock8Cloud — `hedgedoc` branch

[HedgeDoc](https://hedgedoc.org) is a collaborative, real-time Markdown
editor: several people type into the same note at once, with live preview,
slide mode, and image paste.

**Demo pitch (students/teachers):** the teacher opens one note per lecture,
shares the link, and the whole class takes live lecture notes together —
formulas, code blocks, checklists and pasted screenshots included.

Live instance: https://<your-app-url> —
health check `/_health` (returns `{"ready":true}`).

**If you're an agent redeploying or extending this**, read
`.claude/skills/rock8-deploy/SKILL.md` first (on master / app branches).

## What's in the branch

| File | Purpose |
|---|---|
| `Dockerfile` | Official `quay.io/hedgedoc/hedgedoc:1.12.3` (pinned), defaults via `ENV`, one-line S3 URL patch, runs as the image's non-root `hedgedoc` user |
| `docker/config.json` | Postgres TLS options (no env var exists for them) |
| `docker/entrypoint.sh` | Builds `CMD_DB_URL`/`CMD_DOMAIN`, derives the session secret, normalizes S3 settings, then execs the upstream entrypoint |
| `tests/smoke.py` | Anonymous note create + read, and the "note survived a redeploy" check |
| `tests/s3_upload.py` | Anonymous upload refused, register + login, image upload to S3, anonymous fetch of the public URL |

## Rock8Cloud resources

One project with: the app service (container port 8080, 400m CPU /
640 MiB, health check `/_health`), a managed Postgres, and a **public**
S3 bucket (Garage).

## Environment variables

| Variable | Kind | Source / value |
|---|---|---|
| `DB_HOST` `DB_PORT` `DB_NAME` `DB_USER` `DB_PASSWORD` | linked | Postgres service `HOST`/`PORT`/`NAME`/`USER`/`PASSWORD` |
| `CMD_S3_ACCESS_KEY_ID` / `CMD_S3_SECRET_ACCESS_KEY` | linked | bucket `S3_ACCESS_KEY` / `S3_SECRET_KEY` |
| `CMD_S3_REGION` `CMD_S3_BUCKET` | linked | bucket `S3_REGION` / `S3_BUCKET` |
| `CMD_S3_ENDPOINT` | linked | bucket `S3_ENDPOINT` (normalized in entrypoint) |
| `CMD_S3_PUBLIC_URL` | linked | bucket `S3_PUBLIC_URL` (used for returned image links) |
| `S3_FORCE_PATH_STYLE` | linked | bucket `S3_FORCE_PATH_STYLE` → aws-sdk `s3ForcePathStyle` |
| `PUBLIC_URL` | linked | the app service itself → `CMD_DOMAIN` |
| `CMD_DB_URL` | derived | `postgres://user:pass@host:port/name` (URL-encoded) |
| `CMD_DOMAIN` | derived | host part of `PUBLIC_URL` |
| `CMD_SESSION_SECRET` | derived | HMAC-SHA256(key=`DB_PASSWORD`, msg=`hedgedoc-session-secret`) unless set explicitly |
| `CMD_CONFIG_FILE` | derived | `/tmp/hedgedoc-config.json` (config.json + S3 path-style flag) |
| `CMD_PORT=8080` `CMD_PROTOCOL_USESSL=true` `CMD_URL_ADDPORT=false` | Dockerfile `ENV` | TLS is terminated at the ingress |
| `CMD_ALLOW_ANONYMOUS=true` | Dockerfile `ENV` | anonymous users may create/edit notes |
| `CMD_ALLOW_EMAIL_REGISTER=true` | Dockerfile `ENV` | open email sign-up |
| `CMD_IMAGE_UPLOAD_TYPE=s3` `CMD_S3_FOLDER=uploads` | Dockerfile `ENV` | images go to the bucket under `uploads/` |
| `CMD_ENABLE_UPLOADS=registered` | Dockerfile `ENV` | only logged-in users may upload (see below) |

No manual env vars are needed — everything is linked or derived.

## Postgres TLS

Rock8Cloud's Postgres is TLS-only with a self-signed certificate. HedgeDoc
has no env var for Sequelize `dialectOptions`, so `docker/config.json`
carries `"ssl": {"require": true, "rejectUnauthorized": false}` under
`production` (the image runs with `NODE_ENV=production`). Env vars still win
over config.json for everything else (lodash `merge` order in
`lib/config/index.js`).

## S3 notes

- HedgeDoc's S3 uploader is aws-sdk v2 and reads only 4 keys from env
  (`accessKeyId`, `secretAccessKey`, `region`, `endpoint`). To honour
  `S3_FORCE_PATH_STYLE`, the entrypoint writes a runtime copy of
  `config.json` with `s3.s3ForcePathStyle` and points `CMD_CONFIG_FILE` at
  it; env values merge on top without clobbering it.
- The entrypoint normalizes `CMD_S3_ENDPOINT` to `https://<host>` (strips
  the old `<bucket>.https/<host>` artifact and any bucket prefix seen on
  older clusters). On this cluster the link already arrives clean
  (`https://storage.<platform-domain>`, path-style `false`, region `us-east-1`)
  and virtual-hosted addressing works.
- **Public URL patch:** upstream returns
  `https://<endpoint>/<bucket>/<key>`, which the Garage public gateway does
  not serve. The Dockerfile `sed`s `lib/web/imageRouter/s3.js` to return
  `${CMD_S3_PUBLIC_URL}/<key>` instead (build fails if the sed misses).
- The bucket must be set to **public** access, otherwise uploads succeed
  but the links 404.
- **Uploads are registered-only** (`CMD_ENABLE_UPLOADS=registered`). With
  anonymous editing on, HedgeDoc's default would be `all`, turning the public
  bucket into a free anonymous image host. Anonymous upload attempts get a
  302 to `/` (HedgeDoc's "forbidden" for guests), not a 403.
- The entrypoint logs the non-secret S3 settings at startup (`rock8: s3
  endpoint=... public=... bucket=... forcePathStyle=...`).

## Measured memory

Light test load (a handful of notes, uploads, logins), first ~15 min after
deploy, limit 640 MiB (2026-12-15, few samples):

- memory avg **145 MiB**, p95/max **147 MiB** (~23 % of limit), 0 OOM kills
- CPU ~11 millicores idle (limit 400m)

640 MiB leaves plenty of room; 256-320 MiB would likely do for a small
class, but re-measure under a real multi-user editing session first.

## Known limitations

- **Anonymous editing is on** (`CMD_ALLOW_ANONYMOUS=true`, default
  permission `editable`): anyone with the URL can create notes. To lock it
  down set `CMD_ALLOW_ANONYMOUS=false` (and optionally
  `CMD_ALLOW_EMAIL_REGISTER=false` after creating accounts, or
  `CMD_DEFAULT_PERMISSION=limited`) as runtime env vars and redeploy with
  `reuseImage: true`.
- **Open email registration**, no email verification.
- Uploaded images are public by URL (random UUID names); deleting a note
  does not delete its images.
- Single replica: HedgeDoc 1.x keeps realtime state in process memory, so
  don't scale it horizontally.
- Rotating the Postgres password also rotates the session secret (everyone
  is logged out) — intentional.

## Smoke tests

```sh
tests/smoke.py https://<app-url>                  # create + read a note, prints its URL
tests/smoke.py https://<app-url> <note-url>       # after a redeploy: note still there?
tests/s3_upload.py https://<app-url>              # anon refused, login, upload, public fetch
tests/s3_upload.py https://<app-url> <image-url>  # after a redeploy: image still served?
```

`tests/s3_upload.py` uses `HEDGEDOC_EMAIL`/`HEDGEDOC_PASSWORD` if set,
otherwise registers a throwaway random user that isn't stored anywhere.
Both need `python3` + `requests`.
