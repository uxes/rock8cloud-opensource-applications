#!/usr/bin/env python3
"""Rallly smoke test.

Usage:
  python3 tests/smoke.py https://<app-host>                 # basic checks
  RALLLY_SESSION_COOKIE='<Cookie header of a logged-in browser>' \
    python3 tests/smoke.py https://<app-host>               # + full poll flow
  python3 tests/smoke.py https://<app-host> --poll <pollId> # read-back only

Always (no login, no SMTP):
  - /api/status reports database "connected"
  - anonymous guest sign-in (POST /api/better-auth/sign-in/anonymous) and
    get-session round trip
  - /login renders absolute URLs with BASE_URL (runtime NEXT_PUBLIC_BASE_URL)

Poll flow (needs a LOGGED-IN host session - the self-hosted image hardcodes
NEXT_PUBLIC_SELF_HOSTED=true, which disables guest poll creation; logging in
needs an emailed OTP, i.e. SMTP, or OAuth/OIDC):
  1. host: tRPC polls.make (3 all-day date options)  -> poll id
  2. guest: own anonymous session, then the addParticipantAction server
     action (POST /invite/<id>, header Next-Action) with yes/ifNeedBe/no
  3. read back as a third guest: tRPC polls.get + the public /invite/<id>
     page must show the voter's name

Without RALLLY_SESSION_COOKIE the poll flow is reported as SKIPPED
(exit code 2 = "needs SMTP/login"), basic checks still have to pass.

NOTE: the server action id below is baked into the 4.18.0 image build; it
changes with every Rallly version. Re-extract it from
apps/web/.next/server/app/[locale]/invite/[urlId]/page/server-reference-manifest.json
"""
import datetime
import json
import os
import sys
import uuid

import requests

ADD_PARTICIPANT_ACTION = "7f06c7101c8924e1a0e2a0be816a93f5c5b2d62b6a"


def die(msg):
    print(f"FAIL: {msg}")
    sys.exit(1)


def guest(base):
    s = requests.Session()
    s.headers.update({"Origin": base, "User-Agent": "rallly-smoke/1.0"})
    r = s.post(f"{base}/api/better-auth/sign-in/anonymous", json={}, timeout=30)
    if r.status_code != 200:
        die(f"anonymous sign-in HTTP {r.status_code}: {r.text[:300]}")
    user = r.json().get("user") or {}
    if not user.get("id"):
        die(f"anonymous sign-in returned no user: {r.text[:300]}")
    return s, user["id"]


def trpc_mutation(s, base, proc, data):
    r = s.post(f"{base}/api/trpc/{proc}?batch=1",
               json={"0": {"json": data}}, timeout=30)
    if r.status_code != 200:
        die(f"{proc} HTTP {r.status_code}: {r.text[:500]}")
    return r.json()[0]["result"]["data"]["json"]


def trpc_query(s, base, proc, data):
    r = s.get(f"{base}/api/trpc/{proc}",
              params={"batch": "1", "input": json.dumps({"0": {"json": data}})},
              timeout=30)
    if r.status_code != 200:
        die(f"{proc} HTTP {r.status_code}: {r.text[:500]}")
    return r.json()[0]["result"]["data"]["json"]


def read_back(base, poll_id, voter=None):
    s, _ = guest(base)
    poll = trpc_query(s, base, "polls.get", {"urlId": poll_id})
    print(f"poll.get OK: title={poll['title']!r} options={len(poll['options'])} status={poll['status']}")
    r = s.get(f"{base}/invite/{poll_id}", timeout=30)
    if r.status_code != 200:
        die(f"/invite/{poll_id} HTTP {r.status_code}")
    if poll["title"] not in r.text:
        die("public invite page does not contain the poll title")
    print(f"public page OK: {base}/invite/{poll_id}")
    if voter and voter not in r.text:
        die(f"voter {voter!r} not found on the public page")
    if voter:
        print(f"voter {voter!r} visible on public page")
    return poll


def main():
    if len(sys.argv) < 2:
        die("usage: smoke.py BASE_URL [--poll ID]")
    base = sys.argv[1].rstrip("/")
    if "--poll" in sys.argv:
        read_back(base, sys.argv[sys.argv.index("--poll") + 1])
        print("PASS (read-back)")
        return

    r = requests.get(f"{base}/api/status", timeout=30)
    if r.status_code != 200 or r.json().get("database") != "connected":
        die(f"/api/status HTTP {r.status_code}: {r.text[:200]}")
    print(f"/api/status OK (version {r.json().get('version')}, database connected)")

    g, g_id = guest(base)
    sess = g.get(f"{base}/api/better-auth/get-session", timeout=30).json() or {}
    if (sess.get("user") or {}).get("id") != g_id:
        die("anonymous session does not round-trip through get-session")
    print("anonymous guest sign-in + session OK")

    login = requests.get(f"{base}/login", timeout=30).text
    if f"{base}/" not in login:
        die(f"/login does not render absolute URLs with {base}")
    print("runtime base URL OK (absolute URLs on /login use BASE_URL)")

    cookie = os.environ.get("RALLLY_SESSION_COOKIE")
    if not cookie:
        print("SKIPPED poll flow: poll creation needs a logged-in user "
              "(email OTP -> SMTP); set RALLLY_SESSION_COOKIE to run it")
        print("PASS (basic) / NEEDS-SMTP (poll flow)")
        sys.exit(2)

    # 1: logged-in host creates a poll with three all-day options
    a = requests.Session()
    a.headers.update({"Origin": base, "Cookie": cookie, "User-Agent": "rallly-smoke/1.0"})
    today = datetime.date.today()
    days = [(today + datetime.timedelta(days=d)).isoformat() for d in (7, 8, 9)]
    title = f"Group project meeting {uuid.uuid4().hex[:6]}"
    res = trpc_mutation(a, base, "polls.make", {
        "title": title,
        "timeZone": None,
        "displayTimeZone": None,
        "location": "Library, room 2",
        "description": "Rock8Cloud smoke test",
        "options": [{"startDate": d} for d in days],
    })
    # 4.18 returns {"ok": true, "data": {"id": ...}}; older shapes kept as fallback
    poll_id = ((res.get("data") or {}).get("id") or (res.get("poll") or {}).get("id")
               or res.get("id"))
    if not poll_id:
        die(f"polls.make returned no id: {json.dumps(res)[:500]}")
    print(f"poll created: {poll_id}")

    poll = trpc_query(a, base, "polls.get", {"urlId": poll_id})
    options = [o["id"] for o in poll["options"]]
    if len(options) != 3:
        die(f"expected 3 options, got {len(options)}")

    # 2: guest B votes through the addParticipantAction server action
    b, b_id = guest(base)
    voter = f"Student {uuid.uuid4().hex[:4]}"
    payload = {
        "pollId": poll_id,
        "name": voter,
        "timeZone": "Europe/Prague",
        "votes": [
            {"optionId": options[0], "type": "yes"},
            {"optionId": options[1], "type": "ifNeedBe"},
            {"optionId": options[2], "type": "no"},
        ],
    }
    r = b.post(f"{base}/invite/{poll_id}", data=json.dumps([payload]),
               headers={"Next-Action": ADD_PARTICIPANT_ACTION,
                        "Accept": "text/x-component",
                        "Content-Type": "text/plain;charset=UTF-8"},
               timeout=30)
    if r.status_code != 200 or '"ok":true' not in r.text:
        die(f"addParticipantAction HTTP {r.status_code}: {r.text[:500]}")
    print(f"guest {b_id[:8]}.. voted as {voter!r} (yes / ifNeedBe / no)")

    # 3: read back as a third, unrelated guest
    read_back(base, poll_id, voter)

    print(f"PASS poll={poll_id}")


if __name__ == "__main__":
    main()
