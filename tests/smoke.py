#!/usr/bin/env python3
"""listmonk smoke test: admin login, create a list, add a subscriber, create
a campaign targeting it, then read everything back.

Usage: tests/smoke.py BASE_URL USERNAME PASSWORD
(Sending is not tested: it needs a real SMTP server configured in Settings.)
"""
import re
import sys
import uuid

import requests

base, user, pw = sys.argv[1].rstrip("/"), sys.argv[2], sys.argv[3]
s = requests.Session()

assert s.get(f"{base}/health", timeout=30).json()["data"] is True

page = s.get(f"{base}/admin/login", timeout=30).text
nonce = re.search(r'name="nonce" value="([^"]+)"', page).group(1)
r = s.post(f"{base}/admin/login", timeout=30, allow_redirects=False,
           data={"nonce": nonce, "next": "/admin", "username": user, "password": pw})
assert r.status_code in (302, 303), f"login failed: HTTP {r.status_code}"

tag = uuid.uuid4().hex[:8]
r = s.post(f"{base}/api/lists", json={"name": f"smoke-{tag}", "type": "public", "optin": "single"}, timeout=30)
r.raise_for_status()
list_id = r.json()["data"]["id"]

r = s.post(f"{base}/api/subscribers", timeout=30, json={
    "email": f"student-{tag}@example.edu", "name": "Smoke Student", "status": "enabled",
    "lists": [list_id], "preconfirm_subscriptions": True})
r.raise_for_status()

r = s.post(f"{base}/api/campaigns", timeout=30, json={
    "name": f"smoke-{tag}", "subject": "Welcome to the semester", "lists": [list_id],
    "type": "regular", "content_type": "richtext", "body": "<p>Hello {{ .Subscriber.Name }}</p>"})
r.raise_for_status()
camp = r.json()["data"]["id"]

# list subscriber_count is a periodically refreshed view; query directly.
r = s.get(f"{base}/api/subscribers", params={"list_id": list_id}, timeout=30)
r.raise_for_status()
assert r.json()["data"]["total"] == 1, r.json()

print(f"OK list={list_id} campaign={camp}")
