#!/usr/bin/env python3
"""Claim listmonk's first-run admin setup. Usage: setup_admin.py BASE_URL CREDFILE
Reads LISTMONK_ADMIN_* from CREDFILE; never prints the password."""
import re
import sys

import requests

base, cred = sys.argv[1].rstrip("/"), sys.argv[2]
env = dict(l.strip().split("=", 1) for l in open(cred) if "=" in l)
pw, user = env["LISTMONK_ADMIN_PASSWORD"], env["LISTMONK_ADMIN_USER"]
s = requests.Session()
page = s.get(f"{base}/admin/login", timeout=30).text
is_setup = 'name="password2"' in page
print("setup screen present:", is_setup)
if not is_setup:
    sys.exit(0)
nonce = re.search(r'name="nonce" value="([^"]*)"', page).group(1)
r = s.post(f"{base}/admin/login", timeout=30, allow_redirects=False, data={
    "nonce": nonce, "next": "/admin", "email": env["LISTMONK_ADMIN_EMAIL"],
    "username": user, "password": pw, "password2": pw})
print("POST status:", r.status_code, "location:", r.headers.get("Location"))
page2 = requests.get(f"{base}/admin/login", timeout=30).text
print("setup screen after:", 'name="password2"' in page2)
