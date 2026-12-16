# Rallly 4.18.0 on Rock8Cloud

[Rallly](https://github.com/lukevella/rallly) - self-hosted meeting
scheduling polls, an open-source Doodle alternative. The host proposes a few
dates, everyone marks yes / if need be / no, the best slot is obvious.

**Demo pitch:** students finding a time for their group project meeting -
one link in the class chat, no accounts needed to vote.

This branch only carries what Rock8Cloud needs: the official image pinned to
`lukevella/rallly:4.18.0`, a small entrypoint wrapper, and a smoke test. If
you're an agent, read `.claude/skills/rock8-deploy/SKILL.md` first.

| | |
|---|---|
| URL | https://<your-app-url> |
| Health path | `/` works (200, no redirect for anonymous visitors); **`/api/status` is better** - JSON incl. `"database":"connected"`, ~90 ms |
| Resources | 400m CPU / 640 MiB |
| Persistence | Postgres only (no files on disk) |

## Status

- **Deploy: PASS.** Image builds (~2.5 min, mostly pushing the base image),
  all 180 Prisma migrations apply on first start against the TLS-only managed
  Postgres, app is Live.
- **Core feature: PASS (with SMTP).** Login by emailed one-time code ->
  create a poll with 3 dates -> a guest votes -> results visible on the
  public invite page. Verified end-to-end by `tests/login_otp.py`, which
  reads the code from the test mailbox over IMAP. Creating a poll needs a
  logged-in account (see [Why guests can't create polls](#why-guests-cant-create-polls)),
  and a new account must finish the onboarding in the browser once (it
  creates the user's "space"; `polls.make` otherwise fails with "You must
  be a member of a space").
- **Persistence: PASS.** A poll + guest vote created before a `reuseImage`
  redeploy are still there after it; guest sessions and the derived
  `SECRET_PASSWORD` survive too.
- **Runtime base URL: PASS.** `NEXT_PUBLIC_BASE_URL` is read at runtime by
  the self-hosted image: `/login` renders absolute URLs with the Rock8Cloud
  hostname, and better-auth accepts requests with that `Origin`.

## Env vars

| Var | Source | Notes |
|---|---|---|
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | linked from the Postgres service (`HOST`->`DB_HOST` ...) | |
| `PUBLIC_URL` | linked from the app service itself | entrypoint copies it to `NEXT_PUBLIC_BASE_URL` (trailing `/` stripped) unless that is set explicitly |
| `DATABASE_URL` | derived in entrypoint | `postgresql://...?sslmode=no-verify` (used by the app via node-postgres) |
| `DIRECT_DATABASE_URL` | derived in entrypoint | `postgresql://...?sslmode=require&sslaccept=accept_invalid_certs` (used by `prisma migrate deploy`) |
| `SECRET_PASSWORD` | derived in entrypoint | HMAC-SHA256(key=`DB_PASSWORD`, msg=`rallly-secret-password`), hex = 64 chars (Rallly needs >= 32). An explicitly set value wins |
| `PORT=8080` | Dockerfile `ENV` | |
| `SUPPORT_EMAIL=support@example.edu` | Dockerfile `ENV` | required by Rallly; change for a real instance |
| `SMTP_HOST=mail.example.edu`, `SMTP_PORT=465`, `SMTP_SECURE=true`, `SMTP_USER`, `NOREPLY_EMAIL`, `NOREPLY_EMAIL_NAME`, `SUPPORT_EMAIL` | manual env vars | test mailbox `you@example.edu` on Stalwart; overrides the Dockerfile `SUPPORT_EMAIL` |
| `SMTP_PWD` | manual env var, entered by the operator in the dashboard | never in git or chat |
| `S3_*` | **not set** | optional in Rallly (env schema: all `optional()`); only used for uploads such as avatars / branding images. Without it those uploads are unavailable, polls are unaffected |

### TLS gotcha (Rock8Cloud Postgres = TLS-only, self-signed cert)

Two different Postgres clients read two different URLs and understand
different flags:

- the running app uses **node-postgres** (`@prisma/adapter-pg`). There
  `sslmode=require` means *verify-full* and fails on the self-signed cert;
  `sslmode=no-verify` = TLS on, CA not checked.
- `prisma migrate deploy` (run by `docker-start.sh`) uses Prisma's **schema
  engine**, which doesn't know `no-verify`. `prisma.config.ts` prefers
  `DIRECT_DATABASE_URL`, so that one gets the Prisma-native
  `sslmode=require&sslaccept=accept_invalid_certs`.

Same password, two URLs - don't "simplify" them into one.

### Secret derivation

No manual secret env vars are needed: `SECRET_PASSWORD` is derived from the
linked DB password, so it is stable across redeploys (sessions survive) and
never lives in git. Rotating the DB password rotates it too, which logs
everyone out - expected.

## Why guests can't create polls

The tRPC procedure `polls.make` allows guests only if
`!IS_SELF_HOSTED && QUICK_CREATE_ENABLED === "true"`. The self-hosted image
hardcodes `NEXT_PUBLIC_SELF_HOSTED=true` at build time, so setting
`QUICK_CREATE_ENABLED` does nothing - a guest gets `401 Login is required`.

Logging in on this instance:

- email + password: sign-up is disabled (`disableSignUp: true`), password
  login also requires a verified email;
- email one-time code (`/api/better-auth/email-otp/...`): the default and
  the way to register - **needs SMTP**. Without it the request returns
  `{"success":true}` but the mail fails in the logs with
  `ESOCKET ... Failed to send email: Please verify your email address`;
- Google / Microsoft / generic OIDC: possible, needs client credentials.

What *does* work without SMTP: anonymous guest sessions
(`POST /api/better-auth/sign-in/anonymous`) and the guest vote path
(`addParticipantAction` server action) - probed against a non-existent poll
it returns `{"ok":false,"reason":"notFound"}`, i.e. auth and action wiring
are fine; only a poll to vote in is missing.

**Resolved:** SMTP is now configured (see the env vars table); login codes
arrive in the inbox (not spam) of the test mailbox. Optionally set
`ALLOWED_EMAILS` to restrict who can register.

## Measured memory

`get_deployment_metrics` (1 min samples, idle + light smoke traffic):

| Sample | MiB | Note |
|---|---|---|
| first deploy, after 180 migrations | 240 | single pod |
| redeploy (`reuseImage`), steady | ~300 | single pod |
| during rollout | 548 / 654 | **old + new pod summed** - not a real per-pod value |

So one pod idles at **~240-300 MiB of 640 MiB (40-47 %)**, CPU ~50m idle,
~90m peak at start. No OOM kills. The metrics tool reports avg/p95/max over
a window that includes the rollout overlap (p95 = max = 654 MiB = 102 % of
limit), which looks alarming but is two pods added together. 640 MiB is
comfortable; 512 MiB would probably do.

## Known limitations

- Poll creation needs login -> SMTP (or OAuth/OIDC), see above.
- Anonymous guest sign-ins are rate-limited per client IP: back-to-back
  test runs from one machine hit `429 Too many requests` within minutes.
  Real voters each have their own IP (X-Forwarded-For) - not verified under
  load whether the limiter sees the client IP or the ingress IP.
- No S3: avatar/branding image uploads unavailable.
- Rate limits: votes are limited to 60/min **per client IP**. Rallly has a
  `TRUSTED_PROXIES` setting for reading the real IP from forwarding headers;
  it's not set here, so behind the Rock8Cloud ingress all voters may share
  one bucket. Not verified/tuned yet (see the "real client IPs" section of
  the rock8-deploy skill).
- During the first deploy the container restarted once ~60 s after start
  (no error in the app log, no OOM; the second start was clean and it has
  been stable since). Probably the platform's liveness probe during the
  long first-start migration run - worth watching on fresh installs.
- The smoke test pins the server action id of `addParticipantAction`; it
  changes with every Rallly version (re-extract it from
  `apps/web/.next/server/app/[locale]/invite/[urlId]/page/server-reference-manifest.json`).

## Smoke test

```sh
pip install requests   # if missing
python3 tests/smoke.py https://<your-app-url>
# exit 0 = full PASS, 2 = basic checks PASS but poll flow skipped (needs login), 1 = FAIL

# full flow (host = logged-in browser session, copy its Cookie header):
RALLLY_SESSION_COOKIE='...' python3 tests/smoke.py https://<your-app-url>

# full flow with real email: request a login code, read it from the test
# mailbox over IMAP, sign in, run the poll flow. CREDFILE holds
# SMTP_PASSWORD=... (mode 600, outside git); the account must have finished
# onboarding once in a browser.
TEST_RCPT=you+rallly@example.edu python3 tests/login_otp.py https://<your-app-url> CREDFILE

# persistence check of an existing poll after a redeploy:
python3 tests/smoke.py https://<your-app-url> --poll <pollId>
```

Basic checks: `/api/status` with DB connected, anonymous guest session round
trip, runtime base URL. Full flow: host creates a poll with 3 all-day
options, a guest votes yes / if need be / no, a third guest reads the poll
back via tRPC `polls.get` and finds the voter's name on `/invite/<id>`.
