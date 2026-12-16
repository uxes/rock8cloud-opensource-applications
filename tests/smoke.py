#!/usr/bin/env python3
"""HedgeDoc smoke test: create a note via the API, read it back.

Usage: tests/smoke.py BASE_URL
Needs CMD_ALLOW_ANONYMOUS=true (the default in this branch).
Run it twice around a redeploy with the printed note URL as argv[2] to prove
the note survived (it lives in Postgres, not on the container disk).
"""
import sys
import uuid

import requests

base = sys.argv[1].rstrip("/")
existing = sys.argv[2] if len(sys.argv) > 2 else None

assert requests.get(f"{base}/_health", timeout=30).json().get("ready") is True

if existing:
    r = requests.get(f"{existing.rstrip('/')}/download", timeout=30)
    r.raise_for_status()
    assert "smoke-" in r.text, r.text[:200]
    print(f"OK note still there: {existing}")
    sys.exit(0)

marker = f"smoke-{uuid.uuid4().hex[:8]}"
body = f"# Lecture notes\n\n{marker}\n\n- [ ] read chapter 3\n"
r = requests.post(f"{base}/new", data=body.encode(), timeout=30, allow_redirects=False,
                  headers={"Content-Type": "text/markdown"})
assert r.status_code in (301, 302), f"create failed: HTTP {r.status_code}"
note = r.headers["Location"]
if note.startswith("/"):
    note = base + note

r = requests.get(f"{note}/download", timeout=30)
r.raise_for_status()
assert marker in r.text, r.text[:200]
print(f"OK note={note}")
