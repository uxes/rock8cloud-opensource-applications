#!/bin/sh
# Idempotent DB bootstrap, then the server. `--config ''` = env vars only.
# --install --idempotent is a no-op once the schema exists. We deliberately do
# NOT set LISTMONK_ADMIN_USER / LISTMONK_ADMIN_PASSWORD (no secrets in env), so
# the first install creates no user and listmonk shows a one-time "create
# admin user" form at /admin/login to the FIRST visitor. Claim it immediately
# after the first deploy (see README.md "First-run admin"). Once a user exists
# in the DB the form is gone for good.
# --upgrade applies migrations after an image bump.
set -e
cd /listmonk
./listmonk --config '' --install --idempotent --yes
./listmonk --config '' --upgrade --yes
exec ./listmonk --config ''
