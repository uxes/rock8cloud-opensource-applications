#!/usr/bin/env python3
"""Rallly end-to-end with real email: request a login code, read it from the
test mailbox over IMAP, sign in, then run the full poll flow of smoke.py.

Usage: tests/login_otp.py BASE_URL CREDFILE
CREDFILE has SMTP_PASSWORD=... for the test mailbox (MAILBOX below), which
also receives the code (or TEST_RCPT, if set). Prints no secrets.
"""
import email
import email.utils
import imaplib
import os
import re
import sys
import time

import requests

MAILBOX = os.environ.get("TEST_MAILBOX", "you@example.edu")
IMAP_HOST = os.environ.get("TEST_IMAP_HOST", "mail.example.edu")

base, credfile = sys.argv[1].rstrip("/"), sys.argv[2]
pw = dict(l.strip().split("=", 1) for l in open(credfile) if "=" in l)["SMTP_PASSWORD"]
# Recipient defaults to the mailbox itself; set TEST_RCPT to a +sub-address
# if the mail server delivers those into the same mailbox.
addr = os.environ.get("TEST_RCPT", MAILBOX)

s = requests.Session()
s.headers["Origin"] = base
since = time.time()
r = s.post(f"{base}/api/better-auth/email-otp/send-verification-otp",
           json={"email": addr, "type": "sign-in"}, timeout=30)
r.raise_for_status()
print(f"code requested for {addr}")


def find_code():
    m = imaplib.IMAP4_SSL(IMAP_HOST, 993)
    m.login(MAILBOX, pw)
    code = None
    # Look in spam too: a fresh sender often lands there first.
    for box in ("INBOX", "Junk Mail", "Junk", "Spam"):
        if m.select(f'"{box}"')[0] == "OK":
            code = code or find_in_box(m)
    m.logout()
    return code


def find_in_box(m):
    _, ids = m.search(None, "TO", f'"{addr}"')
    code = None
    for i in reversed(ids[0].split()):
        _, data = m.fetch(i, "(RFC822)")
        msg = email.message_from_bytes(data[0][1])
        if email.utils.parsedate_to_datetime(msg["Date"]).timestamp() < since - 120:
            continue
        body = ""
        for part in msg.walk():
            if part.get_content_type() in ("text/plain", "text/html"):
                body += part.get_payload(decode=True).decode(errors="replace")
        hit = re.search(r"\b(\d{6})\b", (msg["Subject"] or "") + " " + body)
        if hit:
            code = hit.group(1)
            break
    return code


code = None
for _ in range(20):
    code = find_code()
    if code:
        break
    time.sleep(3)
assert code, "login code email not received within ~60 s"
print("code email received over IMAP")

r = s.post(f"{base}/api/better-auth/sign-in/email-otp", json={"email": addr, "otp": code}, timeout=30)
r.raise_for_status()
sess = s.get(f"{base}/api/better-auth/get-session", timeout=30).json() or {}
assert sess.get("user", {}).get("email") == addr, "not signed in"
print("signed in")

os.environ["RALLLY_SESSION_COOKIE"] = "; ".join(f"{c.name}={c.value}" for c in s.cookies)
sys.argv = [sys.argv[0], base]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import smoke  # noqa: E402

smoke.main()
