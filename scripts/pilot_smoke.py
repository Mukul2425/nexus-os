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
    data = json.dumps(payload).encode() if payload else None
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
assert [p["name"] for p in call("projects")] == ["Restore check"]
path = "projects/" + call("projects")[0]["id"] + "/decisions"
if sys.argv[1] == "create":
    call(path, {"statement": "Keep the pilot local", "rationale": "Control costs"})
assert [d["statement"] for d in call(path)] == ["Keep the pilot local"]
print("Passed", sys.argv[1])
