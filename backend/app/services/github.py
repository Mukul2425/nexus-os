"""One short-lived GitHub capability per signed-in session and project."""
import json
import re
import time
from dataclasses import dataclass, field
from threading import Lock

import httpx
from pydantic import SecretStr

from app.core.exceptions import NexusException


@dataclass
class WorkspaceIndex:
    lock: Lock = field(default_factory=Lock)
    snapshot: object | None = field(default=None, repr=False)


@dataclass(frozen=True)
class Connection:
    repository: str
    repository_id: int
    default_branch: str
    expires: float
    token: SecretStr | None = field(repr=False)

    index: WorkspaceIndex = field(default_factory=WorkspaceIndex, repr=False, compare=False)

    def summary(self):
        return {"repository": self.repository, "default_branch": self.default_branch,
                "authenticated": bool(self.token), "expires": int(self.expires)}


_links: dict[tuple[str, str], Connection] = {}
_lock = Lock()


def forget(session: str, project: str | None = None, *, expected: Connection | None = None):
    with _lock:
        for key in list(_links):
            if key[0] == session and (project is None or key[1] == project):
                if expected is None or _links[key] is expected:
                    del _links[key]


def forget_project(project: str):
    with _lock:
        for key in list(_links):
            if key[1] == project:
                del _links[key]


def lookup(session: str, project: str):
    with _lock:
        for key, item in list(_links.items()):
            if item.expires <= time.time():
                del _links[key]
        return _links.get((session, project))


def unavailable():
    return NexusException("GITHUB_ACCESS", "GitHub access unavailable. Check the repository and reconnect.", 403)


def read(repo: str, token: SecretStr | None, suffix="", **params):
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = "Bearer " + token.get_secret_value()
    try:
        with httpx.stream("GET", "https://api.github.com/repos/" + repo + suffix,
                          headers=headers, params=params, timeout=8, follow_redirects=False) as response:
            if response.status_code == 429 or response.headers.get("x-ratelimit-remaining") == "0" and response.status_code == 403:
                raise NexusException("GITHUB_LIMIT", "GitHub rate limit reached. Retry later.", 429)
            if response.status_code in (301, 302, 401, 403, 404):
                raise unavailable()
            response.raise_for_status()
            raw = bytearray()
            for block in response.iter_bytes(65536):
                if len(raw) + len(block) > 3_000_000:
                    raise NexusException("GITHUB_SIZE", "Repository response is too large for this pilot.", 413)
                raw.extend(block)
            return json.loads(raw)
    except (httpx.HTTPError, ValueError):
        raise NexusException("GITHUB_UPSTREAM", "GitHub request failed. Retry later.", 502) from None


def identify(repo, token):
    meta = read(repo, token)
    if (not isinstance(meta, dict) or not isinstance(meta.get("id"), int)
            or str(meta.get("full_name")).lower() != repo.lower()
            or not isinstance(meta.get("default_branch"), str)):
        raise unavailable()
    return meta


def connect(identity, project: str, repo: str, token: SecretStr | None):
    if not re.fullmatch(r"[A-Za-z0-9-]{1,39}/[A-Za-z0-9_.-]{1,100}", repo) or repo.split("/")[1] in (".", ".."):
        raise NexusException("INVALID_REPO", "Enter owner/repository.", 422)
    if token and not re.fullmatch(r"github_pat_[A-Za-z0-9_]{10,240}", token.get_secret_value()):
        raise NexusException("INVALID_TOKEN", "Use a fine-grained GitHub token or leave it blank.", 422)
    info = identify(repo, token)
    link = Connection(info["full_name"], info["id"], info["default_branch"],
                      min(identity.expires_at, time.time() + 3600), token)
    key = (identity.digest, project)
    lookup(*key)
    with _lock:
        if len(_links) >= 256 and key not in _links:
            raise NexusException("GITHUB_BUSY", "Connection capacity reached. Retry later.", 429)
        _links[key] = link
    return link.summary()
