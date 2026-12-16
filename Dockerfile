# Umami (privacy-friendly web analytics) on Rock8Cloud.
# Official image, pinned. Only addition: an entrypoint wrapper that builds
# DATABASE_URL from the DB_* vars linked from the managed Postgres service,
# with the TLS mode the self-signed Rock8Cloud cert needs. See README.md.
FROM ghcr.io/umami-software/umami:3.5.1

ENV PORT=8080
COPY --chmod=0755 docker/entrypoint.sh /usr/local/bin/rock8-entrypoint.sh

EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/rock8-entrypoint.sh"]
