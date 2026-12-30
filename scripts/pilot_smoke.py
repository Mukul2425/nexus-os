"""Exercise an isolated CI pilot through the web entry point with no provider requests."""
from http.cookiejar import CookieJar
import json
import os
import sys
from urllib.error import HTTPError
from urllib.request import build_opener, HTTPCookieProcessor, Request

origin = "http://127.0.0.1:" + os.getenv("NEXUS_PORT", "3000")
browser = build_opener(HTTPCookieProcessor(CookieJar()))
credentials = {"username": "ci-check", "password": "Isolated CI fixture only"}


def call(path, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = Request(origin + "/api/" + path, data=data, headers={
        "X-Nexus-Client": "workspace", "Content-Type": "application/json", "Origin": origin})
    with browser.open(req, timeout=10) as res:
        assert res.headers.get("X-Request-ID")
        if res.status != 204:
            return json.load(res)


if sys.argv[1] == "create":
    try:
        call("auth/register", credentials)
    except HTTPError as exc:
        assert exc.code == 403
    else:
        raise AssertionError("Invitation required")
    call("auth/register", dict(credentials, invite=os.environ["BETA_INVITE_CODE"]))
call("auth/login", credentials)
assert call("auth/me")["username"] == credentials["username"]
if sys.argv[1] == "create":
    call("projects", {"name": "Restore check"})
    call("projects/demo", {})
projects = call("projects")
assert len(projects) == 2
demo = "projects/" + next(p["id"] for p in projects if p["demo"])
progress = call(demo + "/reviews/progress")
assert len(progress["trend"]) == 2 and progress["totals"]["completed"] == 1
assert call("auth/usage")["used"] == 0
if os.getenv("DEMO_ONLY") == "true":
    try:
        call(demo + "/repository/branches")
    except HTTPError as exc:
        assert exc.code == 403 and json.load(exc)["error"]["code"] == "DEMO_ONLY"
    else:
        raise AssertionError("Demo must block external operations")
path = "projects/" + next(p["id"] for p in projects if p["name"] == "Restore check") + "/decisions"
if sys.argv[1] == "create":
    call(path, {"statement": "Keep the pilot local", "rationale": "Control costs"})
assert [d["statement"] for d in call(path)] == ["Keep the pilot local"]
print("Passed", sys.argv[1])
