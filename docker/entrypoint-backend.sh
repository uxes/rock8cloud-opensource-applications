#!/bin/bash
set -e

# Penpot's backend only accepts a single composed PENPOT_DATABASE_URI /
# PENPOT_REDIS_URI (confirmed from source: backend/src/app/config.clj
# has no separate host/port/name fields) - compose them here from the
# separately-linked Rock8Cloud Postgres/Dragonfly vars, same pattern
# used by every other multi-part-connection app in this repo.
export PENPOT_DATABASE_URI="postgresql://${PG_HOST}:${PG_PORT}/${PG_NAME}"

if [ -n "${REDIS_PASSWORD:-}" ]; then
    export PENPOT_REDIS_URI="redis://:${REDIS_PASSWORD}@${REDIS_HOST}:${REDIS_PORT}/0"
else
    export PENPOT_REDIS_URI="redis://${REDIS_HOST}:${REDIS_PORT}/0"
fi

exec "$@"
