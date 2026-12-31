"""Deterministic planning from a saved review. Never import repository code."""
from collections import defaultdict
import posixpath
import re

from app.services.continuity import key


PYTHON = re.compile(r"^\s*(?:from\s+([.\w]+)\s+import\s+(\w+)|import\s+([.\w]+))")
SCRIPT = re.compile(r"""^\s*(?:(?:import|export)\b[^;]*?\sfrom\s*|import\s*|(?:const|let|var)\s+[^=;]+= *require\(\s*)['"](\.{1,2}/[^'"]+)['"]""")
IDENTIFIER = re.compile(r"[a-zA-Z][a-zA-Z0-9_-]{1,63}")
DEPENDENCIES = re.compile(r"\[depends\s*:\s*([^\]]*)\]", re.I)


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
            hits = [p for p in paths if p.endswith((".js", ".jsx", ".ts", ".tsx"))
                    and _module(p) in {target, target + "/index"}]
            if len(hits) == 1:
                return hits[0]


def imports(files):
    edges = {}
    for path, content in files.items():
        for n, text in enumerate(content.split("\n"), 1):
            if len(text) > 1000:
                continue
            target = _target(path, text, files)
            if target and target != path:
                edges.setdefault((path, target), dict(source=path, line=n, target=target))
    return list(edges.values())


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


def plan(review):
    report = review.report
    nodes = dependencies(report["findings"])
    return dict(nodes=list(nodes.values()), imports=report.get("analysis", {}).get("imports", []))
