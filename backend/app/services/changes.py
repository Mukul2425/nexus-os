"""Compute a revision delta over previously selected paths, without reading blobs."""
from app.core.exceptions import NexusException
from app.services import github, repository_mcp
from app.services.planning import graph


def source_for(review, identity, project):
    source = review.report["snapshot"]
    if not source.get("sha") or not source.get("paths"):
        raise NexusException("NO_REVISION", "Choose a saved GitHub review.", 422)
    link = github.lookup(identity.digest, project.id)
    if not link or link.repository != source["repository"]:
        raise NexusException("RECONNECT", "Connect the reviewed repository and try again.", 403)
    return source


def impact(report, changed):
    if not changed:
        return []
    touched = set(changed)
    imports = report.get("analysis", {}).get("imports", [])
    while True:
        parents = {e["source"] for e in imports if e["target"] in touched} - touched
        if not parents:
            break
        touched.update(parents)
    nodes = graph(report)
    reasons = {}
    for row in report["findings"]:
        paths = {e["path"] for e in row["evidence"] if e.get("path")}
        if paths & touched:
            reasons[row["line"]] = "Changed citation" if paths & changed else "Imported file changed"
        elif not paths or row["status"] == "unknown":
            reasons[row["line"]] = "Evidence needs verification"
    while True:
        downstream = {n for n, node in nodes.items() if n not in reasons and
                      any(parent in reasons for parent in node["needs"])}
        if not downstream:
            break
        reasons.update(dict.fromkeys(downstream, "Prerequisite affected"))
    # Keep referenced prerequisites in the new review so the plan remains schedulable.
    while True:
        prerequisites = {p for n in reasons for p in nodes[n]["needs"]} - reasons.keys()
        if not prerequisites:
            break
        reasons.update(dict.fromkeys(prerequisites, "Required prerequisite"))
    if not reasons:
        return [dict(line=r["line"], reason="Changed file without a direct citation")
                for r in report["findings"]]
    return [dict(line=n, reason=reasons[n]) for n in sorted(reasons)]


def inspect(review, identity, project):
    source = source_for(review, identity, project)
    branches = repository_mcp.call(identity, project, "list_branches")
    head = next((b["sha"] for b in branches if b["name"] == source["branch"]), None)
    if not head:
        raise NexusException("NO_BRANCH", "Branch unavailable in the first 100 results.", 409)
    pin = dict(repository=source["repository"], branch=source["branch"], sha=head)
    unchanged = head == source["sha"]
    rows = [] if unchanged else repository_mcp.call(
        identity, project, "list_files", pin=pin, paths=source["paths"])
    current = {r["path"]: r for r in rows}
    files = []
    for path in source["paths"]:
        previous = source.get("blob_ids", {}).get(path)
        if unchanged:
            status = "unchanged"
        elif path not in current:
            status = "unavailable"
        elif not previous:
            status = "unverified"
        else:
            status = "unchanged" if current[path]["blob_id"] == previous else "changed"
        files.append(dict(path=path, status=status))
    changed = {r["path"] for r in files if r["status"] != "unchanged"}
    affected = impact(review.report, changed)
    size = sum(current[p]["size"] for p in source["paths"] if p in current)
    return dict(pin=pin, base=source["sha"], files=files, affected=affected,
                fits=not unchanged and not source.get("ranges") and all(p in current for p in source["paths"])
                and size <= repository_mcp.MAX_BYTES)
