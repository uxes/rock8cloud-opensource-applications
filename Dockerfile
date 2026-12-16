# Docmost (collaborative wiki / docs, Notion-like) on Rock8Cloud.
# Official image, pinned. The image is distroless-style (no shell), so the
# DB/Redis URLs are assembled by a tiny Node wrapper instead of a sh script:
# it reads the DB_* / REDIS_* vars linked from the managed services, builds
# DATABASE_URL / REDIS_URL / APP_URL, then starts the server in-process.
FROM docmost/docmost:0.98.1

ENV PORT=8080 \
    STORAGE_DRIVER=s3

COPY docker/rock8-start.js /app/apps/server/rock8-start.js

EXPOSE 8080
CMD ["node", "rock8-start.js"]
