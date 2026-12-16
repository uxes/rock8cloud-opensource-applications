#!/bin/bash
set -e

# Same reasoning as docker/entrypoint-backend.sh - exporter only needs
# the composed Redis URI (no direct database access per the official
# docker-compose.yaml).
if [ -n "${REDIS_PASSWORD:-}" ]; then
    export PENPOT_REDIS_URI="redis://:${REDIS_PASSWORD}@${REDIS_HOST}:${REDIS_PORT}/0"
else
    export PENPOT_REDIS_URI="redis://${REDIS_HOST}:${REDIS_PORT}/0"
fi

exec "$@"
