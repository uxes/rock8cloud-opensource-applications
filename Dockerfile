# listmonk (newsletters / mailing lists) on Rock8Cloud.
# Official image, pinned. Config comes entirely from env vars (LISTMONK_*);
# DB credentials are linked from the managed Postgres service straight into
# LISTMONK_db__* keys (see README.md). The wrapper entrypoint only runs the
# idempotent schema install/upgrade before starting the server.
FROM listmonk/listmonk:v6.2.0

# Run as non-root instead of the image's root + su-exec dance.
RUN adduser -D -H -u 10001 app

ENV LISTMONK_app__address=0.0.0.0:8080 \
    LISTMONK_db__port=5432 \
    LISTMONK_db__ssl_mode=require \
    LISTMONK_db__max_open=10 \
    LISTMONK_db__max_idle=5

COPY --chmod=0755 docker/entrypoint.sh /usr/local/bin/rock8-entrypoint.sh

USER 10001
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/rock8-entrypoint.sh"]
