"""Deterministic planning from a saved review. Never import repository code."""
from collections import defaultdict
import posixpath
import re

from app.services.continuity import key


PYTHON = re.compile(r"^\s*(?:from\s+([.\w]+)\s+import\s+(\w+)|import\s+([.\w]+))")
SCRIPT = re.compile(r"""^\s*(?:(?:import|export)\b[^;]*?\sfrom\s*|import\s*|(?:const|let|var)\s+[^=;]+= *require\(\s*)['"](\.{1,2}/[^'"]+)['"]""")
IDENTIFIER = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]{1,63}")
DEPENDENCIES = re.compile(r"\[depends\s*:([^\[\]]*)\]", re.I)


def _module(path):
    return posixpath.splitext(path)[0].removesuffix("/__init__")


def _target(source, text, paths):
    parent = posixpath.dirname(source)
    if source.endswith(".py"):
        match = PYTHON.match(text)
        if not match:
            return
        module, name, direct = match.groups()
        spec = module or direct
        depth = len(spec) - len(spec.lstrip("."))
        stem = spec.lstrip(".").replace(".", "/")
        if depth:
            stem = posixpath.normpath(posixpath.join(parent, "../" * (depth - 1), stem))
        for candidate in ([posixpath.join(stem, name), stem] if name else [stem]):
            hits = [p for p in paths if p.endswith(".py") and (
                _module(p) == candidate or (not depth and _module(p).endswith("/" + candidate)))]
            if hits:
                return hits[0] if len(hits) == 1 else None
    elif source.endswith((".js", ".jsx", ".ts", ".tsx")):
        match = SCRIPT.match(text)
        if match:
            target = posixpath.normpath(posixpath.join(parent, match[1]))
            if target in paths:
                return target
            stems = {target, target + "/index"}
            if target.endswith(".js") and source.endswith((".ts", ".tsx")):
                stems.add(target[:-3])
            hits = [p for p in paths if p.endswith((".js", ".jsx", ".ts", ".tsx"))
                    and _module(p) in stems]
            if len(hits) == 1:
                return hits[0]


def import_map(files):
    edges = {}
    unresolved = 0
    for path, content in files.items():
        for n, text in enumerate(content.split("\n"), 1):
            if len(text) > 1000:
                continue
            target = _target(path, text, files)
            if target and target != path:
                edges.setdefault((path, target), dict(source=path, line=n, target=target))
            elif not target and (
                (path.endswith(".py") and re.match(r"^\s*from\s+\.", text))
                or (path.endswith((".js", ".jsx", ".ts", ".tsx")) and SCRIPT.match(text))
            ):
                unresolved += 1
    return list(edges.values()), unresolved


def imports(files):
    return import_map(files)[0]


def trace(edges, start, *, reverse=False):
    """Breadth-first import distances within the selected files."""
    adjacent = defaultdict(set)
    source, target = ("target", "source") if reverse else ("source", "target")
    for edge in edges:
        adjacent[edge[source]].add(edge[target])
    seen = {start: 0}
    queue = [start]
    for path in queue:
        for other in sorted(adjacent[path]):
            if other not in seen:
                seen[other] = seen[path] + 1
                queue.append(other)
    return [dict(path=p, hops=seen[p]) for p in queue[1:]]


def dependencies(findings):
    index = defaultdict(list)
    nodes = {}
    for finding in findings:
        text, line = finding["milestone"], finding["line"]
        identity = key(text)
        tag = identity[3:] if identity.startswith("id:") else None
        if tag:
            index[tag].append(line)
        groups = DEPENDENCIES.findall(text)
        values = [item.strip().casefold() for group in groups for item in group.split(",")]
        errors = []
        if (len(groups) != len(re.findall(r"\[depends\b", text, re.I))
                or len(values) > 8 or any(not IDENTIFIER.fullmatch(v) for v in values)):
            errors.append("Invalid dependency syntax")
            values = []
        nodes[line] = dict(line=line, tag=tag, requires=list(dict.fromkeys(values)), needs=[], issues=errors)
    for node in nodes.values():
        if node["tag"] and len(index[node["tag"]]) > 1:
            node["issues"].append("Duplicate milestone ID")
        for tag in node["requires"]:
            if len(index[tag]) == 1:
                node["needs"].append(index[tag][0])
            elif not index[tag]:
                node["issues"].append(f"Prerequisite [{tag}] is outside this review")
            else:
                node["issues"].append(f"Ambiguous prerequisite [{tag}]")
    for line, node in nodes.items():
        pending = node["needs"].copy()
        seen = set()
        while pending:
            other = pending.pop()
            if other == line:
                node["issues"].append("Dependency cycle")
                break
            if other not in seen:
                pending.extend(nodes[other]["needs"])
                seen.add(other)
    return nodes


def coverage(roadmap, selected, files):
    # Keep only bounded structural metadata for unselected lines.
    skipped = []
    ids = {key(roadmap[n]): n for n in selected if key(roadmap[n]).startswith("id:")}
    duplicates = set()
    for line, text in roadmap.items():
        if line not in selected:
            if len(skipped) < 20:
                skipped.append(line)
            if ids and (reference := key(text)) in ids:
                duplicates.add(ids[reference])
    return dict(total=len(roadmap), skipped=skipped, duplicates=sorted(duplicates),
                imports=imports(files or {}))


def graph(report):
    nodes = dependencies(report["findings"])
    for line in report.get("analysis", {}).get("duplicates", []):
        nodes[line]["issues"].append("Duplicate milestone ID outside this review")
    return nodes


def plan(review, regressions=()):
    report = review.report
    nodes = graph(report)
    analysis = report.get("analysis", {})
    gaps = []
    for row in report["findings"]:
        node = nodes[row["line"]]
        for issue in node["issues"]:
            gaps.append(dict(line=row["line"], kind="Dependency", detail=issue))
        if row["status"] == "unknown" or not row.get("evidence"):
            gaps.append(dict(line=row["line"], kind="Evidence", detail="Verify with additional sources"))
        elif row["status"] in ("missing", "partial"):
            gaps.append(dict(line=row["line"], kind="Implementation", detail=row["reason"]))
    tasks = schedule(report["findings"], nodes, regressions)
    return dict(tasks=tasks, id=review.id, title=review.title, sample=report.get("sample", False),
                roadmap=report["roadmap"]["name"], version=report["roadmap"]["version"],
                source=report["snapshot"]["name"], revision=report["snapshot"].get("sha")
                or f"v{report['snapshot']['version']}",
                total=analysis.get("total"), skipped=analysis.get("skipped", []), gaps=gaps,
                nodes=list(nodes.values()), imports=analysis.get("imports", []))

def schedule(findings, nodes, regressions):
    """Resolve each prerequisite before sorting within a stage. At most eight lines."""
    from functools import cache

    rows = {row["line"]: row for row in findings}

    @cache
    def stage(line):
        row, node = rows[line], nodes[line]
        if node["issues"]:
            return None
        if row["status"] == "implemented":
            return 0 if all(stage(n) == 0 for n in node["needs"]) else None
        if row["decision"] == "dismissed":
            return None
        parents = [stage(n) for n in node["needs"]]
        if None in parents:
            return None
        return 1 + max(parents, default=0)

    tasks = []
    for line, row in rows.items():
        node = nodes[line]
        if row["decision"] == "dismissed" or row["status"] == "implemented":
            continue
        number = stage(line)
        blockers = list(node["issues"])
        blockers.extend(f"L{parent} cannot be scheduled" for parent in node["needs"]
                        if stage(parent) is None)
        if row["decision"] == "accepted":
            priority = "Accepted action"
        elif line in regressions:
            priority = "Check regression"
        else:
            priority = {"missing": "Missing", "partial": "In progress", "unknown": "Verify evidence"}[row["status"]]
        refs = [{k: v for k, v in evidence.items() if k in ("line", "source_line", "path", "url")}
                for evidence in row.get("evidence", [])]
        task = {k: row[k] for k in ("line", "milestone", "status", "next_step", "acceptance", "note")}
        tasks.append(dict(**task, priority=priority, stage=number, needs=node["needs"],
                          blockers=blockers, references=refs))
    order = ["Accepted action", "Check regression", "Missing", "In progress", "Verify evidence"]
    return sorted(tasks, key=lambda t: (t["stage"] or 99, order.index(t["priority"]), t["line"]))
