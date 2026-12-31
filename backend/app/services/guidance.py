"""Choose bounded, inspectable passages for a roadmap review, with original line numbers."""
import json
import re
from hashlib import sha256
from pathlib import PurePosixPath

from app.core.exceptions import NexusException
from app.services import code_index, code_search
from app.services.planning import trace
from app.services.rag.service import get_version, require_document
from app.services.review import RoadmapScope

MAX_FILES = 12
MAX_BYTES = 18_000
MAX_LINES = 180


class Guide(code_index.Indexed, RoadmapScope):
    pass


def roadmap(db, data):
    doc = require_document(db, data.roadmap_id)
    if doc.version != data.roadmap_version:
        raise NexusException("SOURCE_CHANGED", "Roadmap changed. Select the latest version.", 409)
    source = get_version(db, doc, doc.version).content
    lines = {n: t for n, t in enumerate(source.splitlines(), 1) if t.strip()}
    if len(set(data.lines)) != len(data.lines) or not all(n in lines for n in data.lines):
        raise NexusException("INVALID_SCOPE", "Choose distinct nonempty roadmap lines.", 422)
    return {n: lines[n] for n in data.lines}


def kind(path):
    p = PurePosixPath(path.lower())
    if p.suffix in {".md", ".txt"}:
        return "documentation"
    if (set(p.parts) & {"test", "tests", "__tests__", "spec", "specs"}
            or p.name.startswith("test_") or re.search(r"[._-](spec|test)$", p.stem)
            or re.search(r"[a-z]Tests?$", PurePosixPath(path).stem)):
        return "test"
    return "source"


def select(snap, goals):
    catalog = snap.catalog()
    ranked = {}
    for n, text in goals.items():
        hits = catalog.search(text)
        # Prefer direct matches in implementation code, then corroborating tests.
        ranked[n] = sorted(hits, key=lambda h: (
            not h["source_match"], kind(h["path"]) != "source", -h["score"], h["path"]))
    chosen, reasons = {}, {}
    used = count = 0

    def add(path, center, label):
        nonlocal used, count
        if path not in chosen and len(chosen) == MAX_FILES:
            return False
        for offset in (0, -1, 1, -2, 2, -3, 3, 4, 5, 6):
            i = center + offset
            rows = catalog.lines[path]
            if not 0 <= i < len(rows):
                continue
            line, value, _ = rows[i]
            if line in chosen.get(path, {}):
                continue
            size = len(value.encode()) + 1
            if used + size > MAX_BYTES or count == MAX_LINES:
                if not offset:
                    return False
                continue
            chosen.setdefault(path, {})[line] = value
            used += size
            count += 1
        if path in chosen:
            reasons.setdefault(path, set()).add(label)
            return True
        return False

    # Reserve a central line per goal before spending space on context windows.
    anchors = []
    for n,hits in ranked.items():
        if hits:
            hit = hits[0]
            path = hit["path"]
            i = next(i for i,r in enumerate(catalog.lines[path]) if r[0] == hit["line"])
            anchors.append((path, i, f"L{n}"))
            line, value, _ = catalog.lines[path][i]
            if line not in chosen.get(path, {}):
                chosen.setdefault(path, {})[line] = value
                used += len(value.encode()) + 1
                count += 1
    for item in anchors:
        add(*item)
    for n,hits in ranked.items():
        if len(hits) < 2:
            continue
        other = next((h for h in hits[1:] if kind(h["path"]) == "test"), hits[1])
        path = other["path"]
        i = next(i for i,r in enumerate(catalog.lines[path]) if r[0] == other["line"])
        add(path, i, f"L{n}")
    for path,_,_ in anchors:
        for edge in trace(snap.edges, path):
            target = edge["path"]
            if edge["hops"] == 1 and target not in chosen and catalog.lines[target]:
                add(target, 0, "Imported by " + path)
                break

    excerpts = [dict(path=p, kind=kind(p), reasons=sorted(reasons[p]),
                     lines=[dict(number=n, text=t) for n,t in sorted(rows.items())])
                for p,rows in chosen.items()]
    matches = []
    for n,hits in ranked.items():
        paths = [h["path"] for h in hits if h["line"] in chosen.get(h["path"], {})]
        matches.append(dict(line=n, paths=paths, direct=any(
            h["source_match"] and h["path"] in paths for h in hits)))
    return dict(excerpts=excerpts, matches=matches, bytes=used, line_count=count,
                indexed=len(snap.files), eligible=snap.eligible, unresolved=snap.unresolved,
                skipped_lines=catalog.skipped)


def propose(db, identity, project, data):
    goals = roadmap(db, data)
    snap = code_index.current(identity, project, data)
    plan = select(snap, goals)
    inputs = [snap.id, data.roadmap_id, data.roadmap_version, goals, plan, data.memory_ids, data.decision_ids]
    plan["approval"] = sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()
    return snap, plan


def check_support(rows):
    """Reject unsupported status labels. Token overlap is necessary, never sufficient proof."""
    withheld = []
    for row in rows:
        if row["status"] == "unknown":
            row["evidence"] = []
            continue
        goal = set(code_search.terms(re.sub(r"\[[^\]]*\]", "", row["milestone"])))
        supported = False
        for evidence in row["evidence"]:
            text = evidence["text"].strip()
            if not goal.intersection(code_search.terms(text)):
                continue
            negative = re.search(
                r"\b(?:not (?:yet )?(?:implemented|available|supported)|unimplemented|missing|deferred)\b",
                text, re.I)
            if row["status"] == "missing":
                # Runtime errors like "missing invoice id" do not establish a feature gap.
                supported = bool(negative) and (
                    kind(evidence["path"]) == "documentation" or text.startswith(("#", "//", "/*", "*", "--"))
                )
            else:
                supported = (kind(evidence["path"]) == "source" and not negative
                             and not text.startswith(("#", "//", "/*", "*", "--", "import ", "from "))
                             and not re.search(r"\b(?:TODO|NotImplementedError|FIXME)\b|:\s*(?:pass|\.\.\.)$|\{\s*\};?$", text))
            if supported:
                break
        if not supported:
            withheld.append(row["line"])
            row.update(status="unknown", evidence=[],
                       reason="The cited lines did not pass the guided evidence check.",
                       next_step="Inspect the implementation and select stronger evidence.",
                       acceptance="Confirm the behavior with relevant source and a test.")
    return withheld
