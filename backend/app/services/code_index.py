"""An in-memory source index owned by a single live GitHub connection."""
from dataclasses import dataclass, field
from uuid import uuid4

from app.core.exceptions import NexusException
from app.services import github, repository_mcp as mcp
from app.services.planning import import_map
from app.services.code_search import Catalog

INDEX_BYTES = 192_000


@dataclass(frozen=True)
class Snapshot:
    pin: mcp.Pin
    eligible: int
    blobs: dict[str, str]
    files: dict[str, str] = field(repr=False)
    edges: list[dict]
    unresolved: int
    cached: Catalog | None = field(repr=False)
    id: str = field(default_factory=lambda: str(uuid4()))

    def catalog(self):
        return self.cached or Catalog(self.files)


def refresh(link, selection):
    store = link.index
    if not store.lock.acquire(blocking=False):
        raise NexusException("INDEX_BUSY", "Another index update is running.", 409)
    try:
        rows = mcp.tree(link, selection)
        paths = selection.paths
        if len(set(paths)) != len(paths) or any(p not in rows for p in paths):
            raise NexusException("INVALID_FILES", "Select distinct files from this revision.", 422)
        total = sum(rows[p]["size"] for p in paths)
        if total > INDEX_BYTES:
            raise NexusException("INDEX_LIMIT", "Index at most 192,000 bytes.", 413)
        old = store.snapshot
        cached = {sha: old.files[p] for p, sha in old.blobs.items()} if old else {}
        blobs = {p: rows[p]["sha"] for p in paths}
        fetched = 0
        sources = {}
        for path, sha in blobs.items():
            if sha not in cached:
                cached[sha] = mcp.read_blob(link, rows[path])
                fetched += 1
            if len(cached[sha].encode()) != rows[path]["size"]:
                raise github.unavailable()
            sources[path] = cached[sha]
        # Publish only after every blob is valid. Removed paths disappear together.
        pin = mcp.Pin(**selection.model_dump(exclude={"paths"}))
        # Avoid retaining line/token objects for pathological inputs with many short lines.
        catalog = None
        if sum(text.count("\n") + 1 for text in sources.values()) <= 6000:
            catalog = Catalog(sources, old.cached if old else None)
        snap = Snapshot(pin, len(rows), blobs, sources, *import_map(sources), catalog)
        store.snapshot = snap
        return dict(index_id=snap.id, indexed=len(paths), eligible=len(rows), bytes=total,
                    fetched=fetched, reused=len(paths) - fetched, paths=paths,
                    imports=snap.edges, unresolved=snap.unresolved)
    finally:
        store.lock.release()


class Indexed(mcp.Pin):
    index_id: str


def current(identity, project, data):
    link = github.lookup(identity.digest, project.id)
    if not link:
        raise github.unavailable()
    snap = link.index.snapshot
    if not snap or snap.id != data.index_id or (
        snap.pin.model_dump() != data.model_dump(include=set(mcp.Pin.model_fields))
    ):
        raise NexusException("INDEX_CHANGED", "Build the index for this revision again.", 409)
    branches = mcp.call(identity, project, "list_branches")
    if {"name": data.branch, "sha": data.sha} not in branches:
        raise NexusException("STALE_PIN", "Branch moved. Refresh branches and rebuild the index.", 409)
    if github.lookup(identity.digest, project.id) is not link or link.index.snapshot is not snap:
        raise NexusException("INDEX_CHANGED", "Connection or index changed. Refresh the selection.", 409)
    return snap
