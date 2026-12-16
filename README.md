# Umami 3.5.1 on Rock8Cloud

[Umami](https://umami.is) is a lightweight, cookie-free, GDPR-friendly web
analytics app (a Google Analytics alternative).

**Demo pitch (university marketing students):** put one `<script>` tag on a
landing page and watch real visitors, referrers, devices and campaign UTM
tags show up live - no cookie banner needed.

## Architecture

- `FROM ghcr.io/umami-software/umami:3.5.1` - official image, pinned, nothing
  rebuilt. Runs as the image's non-root user.
- `docker/entrypoint.sh` - small wrapper: builds `DATABASE_URL` /
  `DIRECT_DATABASE_URL` from the linked `DB_*` vars, derives `APP_SECRET`,
  then `exec`s the image's own `scripts/start-docker.sh` (DB check +
  `prisma migrate deploy` + Next.js server).
- Managed Rock8Cloud Postgres is the only state. No S3 needed.
- Port 8080, health check `/api/heartbeat`.

## Environment variables

| Var | Source | Notes |
|---|---|---|
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | linked from the Postgres service (renamed from `HOST`/`PORT`/...) | required |
| `DATABASE_URL` | derived in entrypoint | `?sslmode=no-verify` (runtime, node-postgres) |
| `DIRECT_DATABASE_URL` | derived in entrypoint | `?sslmode=require&sslaccept=accept_invalid_certs` (Prisma migrations) |
| `APP_SECRET` | derived in entrypoint | HMAC-SHA256(`DB_PASSWORD`, `umami-app-secret`); set it manually to override |
| `PORT=8080` | Dockerfile `ENV` | |

No manual env vars are needed.

## TLS gotcha (the one thing that bites)

Rock8Cloud Postgres requires TLS with a self-signed certificate, and Umami
talks to it through **two different clients** that disagree on the URL syntax:

- **Runtime** uses node-postgres (`@prisma/adapter-pg`). There
  `sslmode=require` means verify-full and fails on the self-signed cert;
  `sslmode=no-verify` = TLS on, CA not checked.
- **`prisma migrate deploy`** (Prisma schema engine) does not understand
  `no-verify`; it needs `sslmode=require&sslaccept=accept_invalid_certs`.
  Umami's `check-db.js` / `prisma.config.ts` prefer `DIRECT_DATABASE_URL`
  for migrations, so the entrypoint hands the Prisma-native form there.

Same URL for both = either the app or the migration step breaks.

## Secret derivation

`APP_SECRET` (signs login tokens) is derived from the linked DB password:
stable across redeploys, never in git, no manual var. Rotating the DB
password rotates it too (= everyone gets logged out). An explicitly set
`APP_SECRET` wins.

## Logging in

The image creates `admin` / `umami` on first start. **Change it immediately
after the first deploy** (UI: Settings -> Profile -> Change password, or
API `POST /api/me/password` with `{currentPassword, newPassword}`).
The rotated credentials for this instance belong in
`credentials.env` (gitignored, outside the repo history).

## Embedding the tracker

Settings -> Websites -> Add website, then copy the tracking code:

```html
<script defer src="https://<app-url>/script.js"
        data-website-id="<website-uuid>"></script>
```

`/script.js` is served by the app (~9.5 KB). Visits from campaign links
(`?utm_source=...`) are broken down automatically.

## Measured resources

Service sized 400m CPU / 640 MiB. Right after first start + smoke test
(1h window, few samples): **~106 MiB memory** (avg = p95 = max), ~44m CPU,
0 OOM kills. 640 MiB is generous; it could likely shrink to 384 MiB.

## Known limitations

- Default `admin`/`umami` account exists until someone changes it - on a
  public URL that is a real exposure, do it first.
- Single replica; data lives only in the managed Postgres (persistence across
  redeploy verified).
- Ad blockers commonly block `script.js` from analytics hosts; rename via
  Umami's `TRACKER_SCRIPT_NAME` if that matters for a demo.

## Tests

```sh
python3 tests/smoke.py https://<app-url> [USERNAME] [PASSWORD]
```

Checks heartbeat, logs in (defaults to `admin`/`umami`), creates a website,
sends a pageview via `/api/send` and reads it back from the stats API.
Prints `OK website=<id> pageviews=1`. Needs `requests`.
