#!/bin/sh
# Rock8Cloud Postgres requires TLS with a self-signed cert:
# - the app talks through node-postgres (@prisma/adapter-pg), where
#   `sslmode=require` means verify-full and fails; `no-verify` = TLS on,
#   CA not checked.
# - `prisma migrate deploy` (schema engine) doesn't know `no-verify`;
#   prisma.config.ts prefers DIRECT_DATABASE_URL, so it gets the
#   Prisma-native form there.
set -e

: "${DB_HOST:?DB_HOST not set (link it from the Postgres service)}"

# Secrets not set explicitly are derived from the linked DB password
# (HMAC-SHA256 with a per-purpose label): stable across redeploys, never in
# git, no manual env vars needed. Rotating the DB password rotates them too.
derive() { node -e 'process.stdout.write(require("crypto").createHmac("sha256",process.argv[2]).update(process.argv[1]).digest("hex"))' "$1" "$DB_PASSWORD"; }
export SECRET_PASSWORD="${SECRET_PASSWORD:-$(derive rallly-secret-password)}"

enc() { node -e 'process.stdout.write(encodeURIComponent(process.argv[1]))' "$1"; }
base="postgresql://$(enc "$DB_USER"):$(enc "$DB_PASSWORD")@${DB_HOST}:${DB_PORT:-5432}/${DB_NAME}"

export DATABASE_URL="${base}?sslmode=no-verify"
export DIRECT_DATABASE_URL="${base}?sslmode=require&sslaccept=accept_invalid_certs"

if [ -z "$NEXT_PUBLIC_BASE_URL" ] && [ -n "$PUBLIC_URL" ]; then
  export NEXT_PUBLIC_BASE_URL="${PUBLIC_URL%/}"
fi

exec ./docker-start.sh
