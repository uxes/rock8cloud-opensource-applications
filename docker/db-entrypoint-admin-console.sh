#!/bin/bash
set -e

# Same reasoning as docker/db-entrypoint-backend.sh - prepend the jdbc:
# scheme Java's DriverManager requires onto the already-linked
# PENPOT_DATABASE_URI (Rock8Cloud's libpq-style value).
export PENPOT_DATABASE_URI="jdbc:${PENPOT_DATABASE_URI}"

exec "$@"
