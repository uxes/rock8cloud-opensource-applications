#!/usr/bin/env python3
"""Umami smoke test: login, create a website, record a pageview, read it back.

Usage: tests/smoke.py BASE_URL [USERNAME] [PASSWORD]
Defaults to the image's first-run admin (admin / umami).
"""
import sys
import time
import uuid

import requests

base = sys.argv[1].rstrip("/")
user = sys.argv[2] if len(sys.argv) > 2 else "admin"
pw = sys.argv[3] if len(sys.argv) > 3 else "umami"

assert requests.get(f"{base}/api/heartbeat", timeout=30).ok, "heartbeat failed"

r = requests.post(f"{base}/api/auth/login", json={"username": user, "password": pw}, timeout=30)
r.raise_for_status()
h = {"Authorization": f"Bearer {r.json()['token']}"}

name = f"smoke-{uuid.uuid4().hex[:8]}"
r = requests.post(f"{base}/api/websites", json={"name": name, "domain": "example.edu"}, headers=h, timeout=30)
r.raise_for_status()
site = r.json()["id"]

ua = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36"
r = requests.post(f"{base}/api/send", headers={"User-Agent": ua}, timeout=30, json={
    "type": "event",
    "payload": {"website": site, "hostname": "example.edu", "url": "/landing", "title": "Landing",
                "language": "cs-CZ", "screen": "1920x1080", "referrer": ""},
})
r.raise_for_status()

now = int(time.time() * 1000)
pv = 0
for _ in range(10):
    r = requests.get(f"{base}/api/websites/{site}/stats", headers=h, timeout=30,
                     params={"startAt": now - 3600_000, "endAt": now + 60_000})
    r.raise_for_status()
    pv = r.json()["pageviews"]
    pv = pv["value"] if isinstance(pv, dict) else pv
    if pv >= 1:
        break
    time.sleep(2)
assert pv >= 1, f"pageview not recorded: {r.json()}"

print(f"OK website={site} pageviews={pv}")
