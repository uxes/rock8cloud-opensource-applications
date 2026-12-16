#!/bin/sh
# Derives HedgeDoc's connection/URL settings from what Rock8Cloud links in:
#   DB_HOST/DB_PORT/DB_NAME/DB_USER/DB_PASSWORD  -> CMD_DB_URL
#   PUBLIC_URL (https://<name>.<domain>)         -> CMD_DOMAIN
# then runs the image's own entrypoint. TLS options live in config.json.
set -e

: "${DB_HOST:?DB_HOST not set (link it from the Postgres service)}"

# Secrets not set explicitly are derived from the linked DB password
# (HMAC-SHA256 with a per-purpose label): stable across redeploys, never in
# git, no manual env vars needed. Rotating the DB password rotates them too.
derive() { node -e 'process.stdout.write(require("crypto").createHmac("sha256",process.argv[2]).update(process.argv[1]).digest("hex"))' "$1" "$DB_PASSWORD"; }
export CMD_SESSION_SECRET="${CMD_SESSION_SECRET:-$(derive hedgedoc-session-secret)}"

enc() { node -e 'process.stdout.write(encodeURIComponent(process.argv[1]))' "$1"; }
export CMD_DB_URL="postgres://$(enc "$DB_USER"):$(enc "$DB_PASSWORD")@${DB_HOST}:${DB_PORT:-5432}/${DB_NAME}"

if [ -z "$CMD_DOMAIN" ] && [ -n "$PUBLIC_URL" ]; then
  CMD_DOMAIN="${PUBLIC_URL#*://}"
  export CMD_DOMAIN="${CMD_DOMAIN%%/*}"
fi

# S3: aws-sdk v2 wants a plain endpoint (host or https://host). Older
# Rock8Cloud clusters linked S3_ENDPOINT as "<bucket>.https/<host>"; normalize
# that and any bucket prefix away. HedgeDoc reads only 4 s3 keys from env, so
# path-style addressing (S3_FORCE_PATH_STYLE) goes through a runtime copy of
# config.json (CMD_CONFIG_FILE) - lodash.merge keeps it under the env values.
S3_ENDPOINT_LINKED="${CMD_S3_ENDPOINT:-}"
if [ -n "$CMD_S3_ENDPOINT" ]; then
  ep="${CMD_S3_ENDPOINT#*://}"
  case "$ep" in *.https/*) ep="${ep#*.https/}" ;; esac
  [ -n "$CMD_S3_BUCKET" ] && { ep="${ep#"$CMD_S3_BUCKET".}"; ep="${ep#"$CMD_S3_BUCKET"/}"; }
  export CMD_S3_ENDPOINT="https://${ep%%/*}"
fi
node -e '
  const c = require("/hedgedoc/config.json");
  c.production.s3 = { s3ForcePathStyle: /^(1|true|yes)$/i.test(process.env.S3_FORCE_PATH_STYLE || "") };
  require("fs").writeFileSync("/tmp/hedgedoc-config.json", JSON.stringify(c));
'
export CMD_CONFIG_FILE=/tmp/hedgedoc-config.json
# non-secret values only
echo "rock8: s3 endpoint=${CMD_S3_ENDPOINT:-unset} (linked: ${S3_ENDPOINT_LINKED:-unset}) public=${CMD_S3_PUBLIC_URL:-unset} bucket=${CMD_S3_BUCKET:-unset} region=${CMD_S3_REGION:-unset} forcePathStyle=${S3_FORCE_PATH_STYLE:-unset} domain=${CMD_DOMAIN:-unset}"

exec /usr/local/bin/docker-entrypoint.sh "$@"
