# Rallly (meeting scheduling polls, Doodle alternative) on Rock8Cloud.
# Official image, pinned. Only addition: an entrypoint wrapper that builds
# DATABASE_URL / DIRECT_DATABASE_URL from the DB_* vars linked from the
# managed Postgres service (TLS without CA verification) and
# NEXT_PUBLIC_BASE_URL from the linked PUBLIC_URL. See README.md.
FROM lukevella/rallly:4.18.0

ENV PORT=8080 \
    SUPPORT_EMAIL=support@example.edu
COPY --chmod=0755 docker/entrypoint.sh /usr/local/bin/rock8-entrypoint.sh

EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/rock8-entrypoint.sh"]
