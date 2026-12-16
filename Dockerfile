# HedgeDoc 1.x (collaborative real-time markdown notes) on Rock8Cloud.
# Official image, pinned. Additions:
#  - config.json: Postgres TLS without CA verification (Rock8Cloud's
#    self-signed cert); HedgeDoc has no env var for dialectOptions.
#  - entrypoint wrapper: builds CMD_DB_URL from the linked DB_* vars and
#    CMD_DOMAIN from the linked PUBLIC_URL.
#  - one-line patch of the S3 uploader so image links use the bucket's
#    public URL (upstream always returns path-style https://endpoint/bucket/key,
#    which the Garage public gateway doesn't serve).
FROM quay.io/hedgedoc/hedgedoc:1.12.3

ENV CMD_PORT=8080 \
    CMD_PROTOCOL_USESSL=true \
    CMD_URL_ADDPORT=false \
    CMD_ALLOW_ANONYMOUS=true \
    CMD_ALLOW_EMAIL_REGISTER=true \
    CMD_IMAGE_UPLOAD_TYPE=s3 \
    CMD_ENABLE_UPLOADS=registered \
    CMD_S3_FOLDER=uploads

COPY docker/config.json /hedgedoc/config.json
COPY --chmod=0755 docker/entrypoint.sh /usr/local/bin/rock8-entrypoint.sh

RUN sed -i 's#callback(null, `https://${s3Endpoint}/${config.s3bucket}/${params.Key}`)#callback(null, process.env.CMD_S3_PUBLIC_URL ? `${process.env.CMD_S3_PUBLIC_URL.replace(/\\/$/, "")}/${params.Key}` : `https://${s3Endpoint}/${config.s3bucket}/${params.Key}`)#' lib/web/imageRouter/s3.js \
 && grep -q CMD_S3_PUBLIC_URL lib/web/imageRouter/s3.js

USER hedgedoc
EXPOSE 8080
ENTRYPOINT ["/usr/local/bin/rock8-entrypoint.sh"]
CMD ["node", "app.js"]
