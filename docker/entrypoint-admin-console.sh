#!/bin/bash
set -e

# Same reasoning as docker/entrypoint-backend.sh - admin-console also
# only accepts a single composed PENPOT_DATABASE_URI.
export PENPOT_DATABASE_URI="postgresql://${PG_HOST}:${PG_PORT}/${PG_NAME}"

exec "$@"
