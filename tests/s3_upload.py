#!/usr/bin/env python3
"""Docmost S3 round trip: log in, create a page, upload an attachment to it
(POST /api/files/upload), download it back through the app
(GET /api/files/<id>/<name>) and compare bytes. With STORAGE_DRIVER=s3 the
bytes travel app -> bucket -> app, so a match proves the S3 wiring.

Usage: tests/s3_upload.py BASE_URL EMAIL PASSWORD [PAGE_ID ATTACHMENT_ID]
With PAGE_ID and ATTACHMENT_ID it only re-checks that an earlier upload is
still listed on the page and downloadable (persistence after a redeploy).
"""
import hashlib
import os
import sys
import uuid

import requests

base, email, pw = sys.argv[1].rstrip("/"), sys.argv[2], sys.argv[3]
s = requests.Session()
r = s.post(f"{base}/api/auth/login", json={"email": email, "password": pw}, timeout=30)
r.raise_for_status()


def fetch(att_id, name):
    r = s.get(f"{base}/api/files/{att_id}/{name}", timeout=60)
    r.raise_for_status()
    return r.content


if len(sys.argv) > 5:
    page, att = sys.argv[4], sys.argv[5]
    r = s.post(f"{base}/api/pages/attachments", json={"pageId": page}, timeout=30)
    r.raise_for_status()
    items = {a["id"]: a for a in r.json()["data"]["items"]}
    assert att in items, f"attachment {att} not listed on page {page}"
    data = fetch(att, items[att]["fileName"])
    print(f"OK persisted page={page} attachment={att} "
          f"bytes={len(data)} sha256={hashlib.sha256(data).hexdigest()[:16]}")
    sys.exit(0)

r = s.post(f"{base}/api/spaces", json={}, timeout=30)
r.raise_for_status()
space = r.json()["data"]["items"][0]["id"]
r = s.post(f"{base}/api/pages/create",
           json={"spaceId": space, "title": f"s3-{uuid.uuid4().hex[:8]}"}, timeout=30)
r.raise_for_status()
page = r.json()["data"]["id"]

payload = os.urandom(200_000)
name = f"blob-{uuid.uuid4().hex[:8]}.bin"
# pageId must precede the file part: fastify-multipart only exposes fields
# that arrive before the file stream.
r = s.post(f"{base}/api/files/upload", timeout=60,
           files=[("pageId", (None, page)),
                  ("file", (name, payload, "application/octet-stream"))])
r.raise_for_status()
body = r.json()
att = body.get("data", body)
att_id, att_name = att["id"], att["fileName"]

data = fetch(att_id, att_name)
assert data == payload, f"mismatch: sent {len(payload)} got {len(data)} bytes"
print(f"OK s3 roundtrip page={page} attachment={att_id} bytes={len(data)} "
      f"sha256={hashlib.sha256(data).hexdigest()[:16]}")
