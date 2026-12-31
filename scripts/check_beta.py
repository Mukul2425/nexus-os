"""Rehearse the production beta in fresh storage. --publish uses the free tunnel."""
import argparse
from http.client import HTTPConnection, HTTPSConnection
import json
from pathlib import Path
import secrets
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

from serve_beta import hosted, services, WEB


class Browser:
    def __init__(self, origin, publish):
        self.origin = origin
        self.host = urlsplit(origin).netloc
        self.publish = publish
        self.cookie = ""

    def call(self, path, data=None, *, method=None, expected=200, foreign=False):
        conn = (HTTPSConnection(self.host, timeout=40) if self.publish else
                HTTPConnection("127.0.0.1", WEB, timeout=20))
        headers = {"Host": self.host, "Origin": "https://unrelated.example" if foreign else self.origin,
                   "X-Nexus-Client": "workspace", "Content-Type": "application/json",
                   "Cookie": self.cookie}
        try:
            conn.request(method or ("GET" if data is None else "POST"), "/api/" + path,
                         json.dumps(data).encode() if data is not None else None, headers)
            response = conn.getresponse()
            body = response.read()
            assert response.status == expected, (path, response.status, expected)
            if path == "auth/login" and expected == 204:
                cookie = response.getheader("Set-Cookie", "")
                assert cookie.startswith("__Host-nexus_session=")
                assert all(flag in cookie.lower() for flag in ("httponly", "secure", "samesite=strict", "path=/"))
                self.cookie = cookie.split(";", 1)[0]
                assert not body
            if body and expected < 300:
                return json.loads(body)
        finally:
            conn.close()


def probe_github(browser, project):
    url = "projects/" + project + "/repository"
    repo = "Mukul2425/nexus-os"
    browser.call(url, {"repository": repo}, method="PUT")
    branches = browser.call(url + "/branches")
    pin = dict(repository=repo, branch="develop", sha=next(b["sha"] for b in branches if b["name"] == "develop"))
    path = "backend/app/api/auth.py"
    assert any(r["path"] == path for r in browser.call(url + "/tree", pin))
    index = browser.call(url + "/index", dict(pin, paths=[path]))
    match = browser.call(url + "/preview", dict(pin, index_id=index["index_id"], goals=["Register account"]))
    assert path in match["matches"][0]["paths"] and match["matches"][0]["direct"]
    assert browser.call("auth/usage")["used"] == 5
    print("PASS public GitHub preview and metering", flush=True)


def check(folder, publish, github):
    original, recovery = folder / "initial", folder / "restored"
    with hosted.exclusive(original):
        hosted.initialize(original)
    invitation = (original / "invite.txt").read_text().strip()
    users = [dict(username=secrets.token_hex(6), password=secrets.token_urlsafe(24)) for _ in range(2)]
    with services(original, publish, "https://beta.example.org") as (origin, _):
        a, b = Browser(origin, publish), Browser(origin, publish)
        assert a.call("auth/mode") == {"preview": True}
        a.call("auth/register", users[0], expected=403)
        a.call("auth/login", users[0], foreign=True, expected=403)
        for user, browser in zip(users, (a, b)):
            browser.call("auth/register", dict(user, invite=invitation), expected=201)
            browser.call("auth/login", user, expected=204)
        project = a.call("projects/demo", {})["id"]
        url = "projects/" + project
        a.call(url + "/decisions", {"statement": "Use a local store"}, expected=201)
        b.call(url, expected=404)
        b.call(url + "/decisions", expected=404)
        assert b.call("projects") == []
        assert a.call("auth/usage")["limit"] == 10
        print("PASS invitations, secure sessions and two-account isolation", flush=True)
        if github:
            probe_github(a, project)

    with services(original, publish, origin) as (again, _):
        assert again == origin
        assert a.call(url + "/decisions")[0]["statement"] == "Use a local store"
        assert a.call("auth/usage")["used"] == (5 if github else 0)
        print("PASS restart, upgrade check and persisted quota", flush=True)

    with hosted.exclusive(original):
        backup = hosted.checkpoint(original)
    with hosted.exclusive(recovery):
        hosted.restore(recovery, backup)
    with services(recovery, publish, origin) as (again, _):
        assert again == origin
        a.call("auth/me", expected=401)
        b.call("auth/me", expected=401)
        a.call("auth/register", dict(users[0], invite=invitation), expected=403)
        a.cookie = ""
        a.call("auth/login", users[0], expected=204)
        assert len(a.call(url + "/reviews")) == 2
        assert a.call(url + "/decisions")[0]["statement"] == "Use a local store"
        print("PASS restored history, revoked sessions, rotated invitation and re-login", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--publish", action="store_true")
    parser.add_argument("--github", action="store_true", help="Read one public source file over GitHub.")
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        check(Path(temp), args.publish, args.github)
