#!/bin/sh
# Builds Umami's DATABASE_URL from the linked DB_* vars, then hands over to
# the image's own start script (DB check + `prisma migrate deploy` + server).
#
# Rock8Cloud Postgres requires TLS with a self-signed cert:
# - the app talks through node-postgres (@prisma/adapter-pg), where
#   `sslmode=require` means verify-full and fails; `no-verify` = TLS on,
#   CA not checked.
# - `prisma migrate deploy` (schema engine) reads the same DATABASE_URL via
#   prisma.config.ts, and it does not know `no-verify`, so it gets the
#   Prisma-native form via DIRECT_DATABASE_URL (check-db.js prefers it).
set -e

: "${DB_HOST:?DB_HOST not set (link it from the Postgres service)}"

# Secrets not set explicitly are derived from the linked DB password
# (HMAC-SHA256 with a per-purpose label): stable across redeploys, never in
# git, no manual env vars needed. Rotating the DB password rotates them too.
derive() { node -e 'process.stdout.write(require("crypto").createHmac("sha256",process.argv[2]).update(process.argv[1]).digest("hex"))' "$1" "$DB_PASSWORD"; }
export APP_SECRET="${APP_SECRET:-$(derive umami-app-secret)}"

enc() { node -e 'process.stdout.write(encodeURIComponent(process.argv[1]))' "$1"; }
base="postgresql://$(enc "$DB_USER"):$(enc "$DB_PASSWORD")@${DB_HOST}:${DB_PORT:-5432}/${DB_NAME}"

export DATABASE_URL="${base}?sslmode=no-verify"
export DIRECT_DATABASE_URL="${base}?sslmode=require&sslaccept=accept_invalid_certs"

exec sh scripts/start-docker.sh
