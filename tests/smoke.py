#!/usr/bin/env python3
"""Docmost smoke test: first-run workspace setup (or login), create a page,
read it back.

Usage: tests/smoke.py BASE_URL EMAIL PASSWORD
On a fresh instance this performs the one-time setup with EMAIL/PASSWORD as
the owner; afterwards it logs in with the same credentials.
"""
import sys
import uuid

import requests

base, email, pw = sys.argv[1].rstrip("/"), sys.argv[2], sys.argv[3]
s = requests.Session()

assert requests.get(f"{base}/api/health", timeout=30).json()["status"] == "ok"

r = s.post(f"{base}/api/auth/setup", timeout=30, json={
    "workspaceName": "Demo University", "name": "Demo Admin", "email": email, "password": pw})
if not r.ok:
    r = s.post(f"{base}/api/auth/login", json={"email": email, "password": pw}, timeout=30)
    r.raise_for_status()

r = s.post(f"{base}/api/spaces", json={}, timeout=30)
r.raise_for_status()
space = r.json()["data"]["items"][0]["id"]

title = f"smoke-{uuid.uuid4().hex[:8]}"
r = s.post(f"{base}/api/pages/create", json={"spaceId": space, "title": title}, timeout=30)
r.raise_for_status()
page = r.json()["data"]["id"]

r = s.post(f"{base}/api/pages/info", json={"pageId": page}, timeout=30)
r.raise_for_status()
assert r.json()["data"]["title"] == title, r.json()
print(f"OK space={space} page={page} title={title}")
