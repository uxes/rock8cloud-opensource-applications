#!/usr/bin/env python3
"""HedgeDoc S3 upload test: register/login an email user, upload a PNG via
/uploadimage, then fetch the returned URL anonymously.

Usage:
  tests/s3_upload.py BASE_URL                 # register + login + upload
  tests/s3_upload.py BASE_URL IMAGE_URL       # only re-fetch an earlier upload
Credentials: HEDGEDOC_EMAIL / HEDGEDOC_PASSWORD env vars (registered if new);
without them a throwaway random user is registered and not stored anywhere.
"""
import os
import re
import secrets
import struct
import sys
import zlib

import requests


def tiny_png():
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", 2, 2, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + os.urandom(6) for _ in range(2))  # random -> unique object
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")


def fetch_public(url):
    r = requests.get(url, timeout=30)
    assert r.status_code == 200, f"public fetch {url}: HTTP {r.status_code}"
    assert r.content.startswith(b"\x89PNG"), f"not a PNG: {r.content[:40]!r}"
    print(f"OK image public: {url} ({len(r.content)} B, {r.headers.get('content-type')})")


base = sys.argv[1].rstrip("/")
if len(sys.argv) > 2:
    fetch_public(sys.argv[2])
    sys.exit(0)

# anonymous uploads must be refused (CMD_ENABLE_UPLOADS=registered; bucket is public)
# (HedgeDoc answers anonymous 'forbidden' with a redirect to /, not a 403)
r = requests.post(f"{base}/uploadimage", files={"image": ("anon.png", tiny_png(), "image/png")},
                  timeout=60, allow_redirects=False)
assert r.status_code in (302, 403), f"anonymous upload not refused: HTTP {r.status_code} {r.text[:200]}"
print(f"OK anonymous upload refused (HTTP {r.status_code})")

email = os.environ.get("HEDGEDOC_EMAIL") or f"smoke-{secrets.token_hex(4)}@example.com"
password = os.environ.get("HEDGEDOC_PASSWORD") or secrets.token_urlsafe(24)
s = requests.Session()
s.post(f"{base}/register", data={"email": email, "password": password}, timeout=30)
r = s.post(f"{base}/login", data={"email": email, "password": password}, timeout=30, allow_redirects=False)
assert r.status_code in (301, 302), f"login: HTTP {r.status_code}"
me = s.get(f"{base}/me", timeout=30).json()
assert me.get("status") == "ok", f"not logged in: {me}"

r = s.post(f"{base}/uploadimage", files={"image": ("smoke.png", tiny_png(), "image/png")}, timeout=60)
assert r.status_code == 200, f"upload: HTTP {r.status_code} {r.text[:200]}"
url = r.json()["link"]
assert re.match(r"https?://", url), url
print(f"OK uploaded link={url}")
fetch_public(url)
