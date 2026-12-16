# Penpot (open-source design & prototyping, Figma alternative) on Rock8Cloud

[Penpot](https://github.com/penpot/penpot) 2.18 - official images, pinned,
one Rock8Cloud service per component in a single project, plus managed
Postgres, a Redis-compatible store and an S3 bucket.

Demo pitch: design students get a browser-based Figma alternative with
real-time collaboration, no licence and no account at a third party.

## Services

| Dockerfile | Image | Port | Notes |
|---|---|---|---|
| `Dockerfile.frontend` | `penpotapp/frontend:2.18` | 8080 | unmodified; the public entry point |
| `Dockerfile.backend` | `penpotapp/backend:2.18` | 6060 | wrapper `docker/entrypoint-backend.sh` composes `PENPOT_DATABASE_URI` / `PENPOT_REDIS_URI` from the linked Postgres / Redis vars |
| `Dockerfile.exporter` | `penpotapp/exporter:2.18` | 6061 | unmodified (PDF/PNG export); uses the Redis `URL` linkable key |
| `Dockerfile.mcp` | `penpotapp/mcp:2.18` | 3000 (unverified) | optional - MCP server for AI tools, not needed for core Penpot |
| `Dockerfile.admin-console` | `penpotapp/admin-console:2.18` | 3000 | **not working** - image has no shell, so the JDBC URI can't be composed by a wrapper; deliberately not enabled (`enable-admin-console` is not in `PENPOT_FLAGS`) |

## Gotchas (each one cost real debugging time)

- **JDBC, not libpq**: the backend wants
  `postgresql://host:port/db?sslmode=require` with credentials passed
  separately (`PENPOT_DATABASE_USERNAME` / `PASSWORD`). Don't link the
  Postgres service's `URL` key - it's `postgres://` with embedded
  credentials, which JDBC rejects.
- **S3 path-style is forced**: Penpot's S3 client always switches to
  path-style when a custom endpoint is set, and the platform's bare storage
  host doesn't route path-style requests (503). Set
  `PENPOT_OBJECTS_STORAGE_S3_ENDPOINT` to the **bucket-subdomain** host
  (`https://<bucket>.storage.<platform-domain>`) instead of the linked bare
  `S3_ENDPOINT`; it tolerates the redundant bucket path segment.
- See the comments at the top of each Dockerfile / entrypoint for the
  per-component details and where in Penpot's source each fact was
  confirmed.

Read `.claude/skills/rock8-deploy/SKILL.md` before deploying.
