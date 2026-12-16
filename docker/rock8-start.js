// Builds Docmost's connection URLs from the variables Rock8Cloud links in,
// then boots the stock server (dist/main) in this same process.
//
// Postgres: Rock8Cloud requires TLS with a self-signed cert. Docmost talks
// through postgres.js, where sslmode=require means "TLS on, CA not checked".
// Redis/Valkey: linked as REDIS_HOST/REDIS_PORT/REDIS_PASSWORD (see README).
// APP_URL: the service's own PUBLIC_URL, linked from itself.
const env = process.env;
const enc = encodeURIComponent;

function need(name) {
  if (!env[name]) {
    console.error(`${name} not set - link it in Rock8Cloud (see README.md)`);
    process.exit(1);
  }
  return env[name];
}

if (!env.DATABASE_URL) {
  env.DATABASE_URL =
    `postgresql://${enc(need('DB_USER'))}:${enc(need('DB_PASSWORD'))}` +
    `@${need('DB_HOST')}:${env.DB_PORT || 5432}/${need('DB_NAME')}?sslmode=require`;
}

if (!env.REDIS_URL && env.REDIS_HOST) {
  const auth = env.REDIS_PASSWORD
    ? `${enc(env.REDIS_USER || 'default')}:${enc(env.REDIS_PASSWORD)}@`
    : '';
  env.REDIS_URL = `redis://${auth}${env.REDIS_HOST}:${env.REDIS_PORT || 6379}`;
}

// APP_SECRET not set explicitly -> derived from the linked DB password
// (HMAC-SHA256, per-purpose label): stable across redeploys, never in git.
if (!env.APP_SECRET) {
  env.APP_SECRET = require('crypto')
    .createHmac('sha256', need('DB_PASSWORD'))
    .update('docmost-app-secret')
    .digest('hex');
}

if (!env.APP_URL && env.PUBLIC_URL) env.APP_URL = env.PUBLIC_URL.replace(/\/$/, '');

// S3: Docmost uses AWS SDK v3, which wants a full https:// endpoint URL.
// Older Rock8Cloud clusters linked S3_ENDPOINT as "<bucket>.https/<host>";
// normalize anything scheme-less to https://<host>.
if (env.AWS_S3_ENDPOINT) {
  let ep = env.AWS_S3_ENDPOINT.trim();
  console.log('[rock8-start] s3.endpoint(raw)=%s', ep);
  const odd = ep.match(/^(?:.*?\.)?(https?)\/(.+)$/); // "<bucket>.https/<host>"
  if (odd && !/^https?:\/\//.test(ep)) ep = `${odd[1]}://${odd[2]}`;
  if (!/^https?:\/\//.test(ep)) ep = `https://${ep}`;
  env.AWS_S3_ENDPOINT = ep.replace(/\/$/, '');
}
// Non-secret startup summary (no keys/passwords).
console.log('[rock8-start] storage=%s s3.endpoint=%s s3.bucket=%s s3.region=%s s3.forcePathStyle=%s redis.auth=%s',
  env.STORAGE_DRIVER, env.AWS_S3_ENDPOINT, env.AWS_S3_BUCKET, env.AWS_S3_REGION,
  env.AWS_S3_FORCE_PATH_STYLE, env.REDIS_PASSWORD ? 'password' : 'none');

require('./dist/main');
