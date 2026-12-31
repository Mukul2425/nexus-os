"""Private MCP transport. No listening socket, shell, generic fetch or write tools."""
import base64
import json
import re
from pathlib import PurePosixPath

import anyio
from mcp.server.fastmcp import FastMCP
from mcp.shared.memory import create_connected_server_and_client_session
from pydantic import BaseModel, Field

from app.core.exceptions import NexusException
from app.services import github

SHA = r"^[0-9a-f]{40}$"
TEXT = {".py", ".js", ".jsx", ".ts", ".tsx", ".go", ".rs", ".rb", ".java",
        ".kt", ".swift", ".c", ".cpp", ".h", ".cs", ".sql", ".md", ".txt",
        ".vue", ".svelte", ".css", ".html"}
MAX_BYTES = 36000


class Pin(BaseModel):
    repository: str = Field(max_length=140)
    branch: str = Field(min_length=1, max_length=255)
    sha: str = Field(pattern=SHA)


class Selection(Pin):
    paths: list[str] = Field(min_length=1, max_length=6)


def eligible(row):
    path = row["path"]
    return (row["type"] == "blob" and row["mode"] in {"100644", "100755"}
            and 0 < row["size"] <= MAX_BYTES and len(path) <= 300
            and PurePosixPath(path).suffix.lower() in TEXT
            and not any(p.startswith(".") for p in path.split("/"))
            and not re.search(r"[\x00-\x1f\\]|(?:secret|credential|password|private[_-]?key)", path, re.I)
            and re.fullmatch(SHA, row["sha"]))


def branches(link):
    data = github.read(link.repository, link.token, "/branches", per_page=100)
    return [{"name": b["name"], "sha": b["commit"]["sha"]} for b in data
            if re.fullmatch(SHA, b["commit"]["sha"])]


def tree(link, pin, paths=None):
    if (pin.repository != link.repository
            or {"name": pin.branch, "sha": pin.sha} not in branches(link)):
        raise NexusException("STALE_PIN", "Repository or branch changed. Refresh the file list.", 409)
    result = github.read(link.repository, link.token, "/git/trees/" + pin.sha, recursive="1")
    if result["truncated"]:
        raise NexusException("INCOMPLETE_TREE", "GitHub returned an incomplete tree.", 413)
    return selected_rows(result["tree"], paths)


def selected_rows(rows, paths=None):
    wanted = set(paths) if paths is not None else None
    return {row["path"]: row for row in rows
            if (wanted is None or row["path"] in wanted) and eligible(row)}


def files(link, selection, include_ids=False):
    rows = tree(link, selection, selection.paths)
    paths = selection.paths
    if len(set(paths)) != len(paths) or any(p not in rows for p in paths):
        raise NexusException("INVALID_FILES", "Select distinct files from this revision.", 422)
    if sum(rows[p]["size"] for p in paths) > MAX_BYTES:
        raise NexusException("FILE_LIMIT", "Select at most 36,000 bytes.", 413)
    sources = {path: read_blob(link, rows[path]) for path in paths}
    if include_ids:
        return {"sources": sources, "blob_ids": {p: rows[p]["sha"] for p in paths}}
    return sources


def read_blob(link, row):
    sha = row["sha"]
    blob = github.read(link.repository, link.token, "/git/blobs/" + sha)
    if blob["sha"] != sha or blob["encoding"] != "base64":
        raise github.unavailable()
    try:
        raw = base64.b64decode(blob["content"].replace("\n", ""), validate=True)
        if len(raw) != row["size"] or b"\0" in raw:
            raise ValueError
        return raw.decode("utf-8")
    except ValueError:
        raise NexusException("INVALID_BLOB", "Choose plain UTF-8 source files.", 422) from None


class IndexSelection(Pin):
    paths: list[str] = Field(min_length=1, max_length=16)


class Comparison(Pin):
    base: str = Field(pattern=SHA)


def compare_commits(link, comparison):
    if (comparison.repository != link.repository or
            {"name": comparison.branch, "sha": comparison.sha} not in branches(link)):
        raise NexusException("STALE_PIN", "Branch moved. Check for changes again.", 409)
    result = github.read(link.repository, link.token,
                         f"/compare/{comparison.base}...{comparison.sha}", per_page=10, page=1)
    status = result["status"]
    if status not in ("ahead", "behind", "diverged", "identical"):
        raise ValueError
    commits = []
    for item in result["commits"][:10]:
        if not re.fullmatch(SHA, item["sha"]):
            raise ValueError
        title = item["commit"]["message"].partition("\n")[0]
        commits.append(dict(sha=item["sha"], title=" ".join(title.split())[:160]))
    return dict(status=status, ahead=int(result["ahead_by"]), behind=int(result["behind_by"]),
                commits=commits)


def server(link):
    mcp = FastMCP("Nexus GitHub")

    def execute(fn, *args):
        try:
            if github.identify(link.repository, link.token)["id"] != link.repository_id:
                raise github.unavailable()
            return {"data": fn(link, *args)}
        except NexusException as exc:
            return {"error": [exc.code, exc.message, exc.status_code]}
        except (TypeError, KeyError, ValueError, AttributeError):
            return {"error": ["GITHUB_RESPONSE", "Invalid response from GitHub.", 502]}

    @mcp.tool()
    def list_branches():
        return execute(branches)

    @mcp.tool()
    def list_files(pin: Pin, paths: list[str] | None = None):
        return execute(lambda repo, ref: [
            {"path": path, "size": row["size"], "blob_id": row["sha"]} for path, row in tree(repo, ref, paths).items()
        ], pin)

    @mcp.tool()
    def read_files(selection: Selection, include_ids: bool = False):
        return execute(files, selection, include_ids)

    @mcp.tool()
    def index_files(selection: IndexSelection):
        from app.services.code_index import refresh
        return execute(refresh, selection)

    @mcp.tool()
    def compare_history(comparison: Comparison):
        return execute(compare_commits, comparison)

    return mcp


async def _call(link, name, arguments):
    with anyio.fail_after(40):
        async with create_connected_server_and_client_session(server(link)) as session:
            result = await session.call_tool(name, arguments)
    if result.isError:
        raise NexusException("MCP_FAILURE", "Unable to read from GitHub.", 502)
    data = json.loads(result.content[0].text)
    if "error" in data:
        raise NexusException(*data["error"])
    return data["data"]


def call(identity, project, name, **arguments):
    key = (identity.digest, project.id)
    link = github.lookup(*key)
    if not link:
        raise github.unavailable()
    try:
        data = anyio.run(_call, link, name, arguments)
    except NexusException as exc:
        if exc.code == "GITHUB_ACCESS":
            github.forget(*key, expected=link)
        raise
    except (TimeoutError, ExceptionGroup, ValueError):
        raise NexusException("MCP_FAILURE", "GitHub tools unavailable. Retry later.", 502) from None
    if github.lookup(*key) is not link:
        raise github.unavailable()
    return data
