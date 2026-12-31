"""Compare saved reports without contacting GitHub or a model."""
from collections import Counter
import re

from sqlalchemy import func, literal_column, select

from app.core.exceptions import NexusException
from app.models import Review


def ordered(db):
    # SQLite timestamps can coincide within a second. Preserve insertion order.
    return select(Review).where(Review.project_id == db.info["project_id"]).order_by(
        Review.created_at.desc(), literal_column("reviews.rowid").desc()
    )


def key(text):
    text = re.sub(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)?(?:\[[ xX]\]\s+)?", "", text)
    tag = re.match(r"\[([a-zA-Z][a-zA-Z0-9_-]{1,63})\](?:\s|$)", text)
    if tag:
        return "id:" + tag[1].casefold()
    return "text:" + " ".join(text.split()).casefold()


def scope(report):
    source = report["snapshot"]
    return (report["roadmap"]["id"], source.get("id"),
            source.get("repository", "").casefold(), source.get("branch"))


def summary(review):
    source = review.report["snapshot"]
    return dict(id=review.id, title=review.title, created_at=review.created_at,
                revision=source.get("sha") or f"v{source['version']}",
                roadmap_version=review.report["roadmap"]["version"])


def transition(row, files_changed, same_revision):
    before, after = row["before"], row["after"]
    if row["ambiguous"]:
        return "ambiguous"
    if not after:
        return "not reviewed"
    if not before:
        return "newly reviewed"
    if before == after:
        return "unchanged"
    if "unknown" in (before, after):
        return "evidence lost" if after == "unknown" else "evidence added"
    if files_changed:
        return "scope changed"
    if same_revision:
        return "reassessed"
    if after == "implemented":
        return "completed"
    if before == "implemented" or after == "missing":
        return "possible regression"
    return "improved"


def compare(before, after):
    if scope(before) != scope(after):
        raise NexusException("SCOPE_CHANGED", "Select the same roadmap and source branch or document.", 409)
    old, new = before["findings"], after["findings"]
    counts = [Counter(key(f["milestone"]) for f in rows) for rows in (old, new)]
    prior = {key(f["milestone"]): f for f in old}
    changes = []
    for row in new:
        identity = key(row["milestone"])
        ambiguous = any(counter[identity] > 1 for counter in counts)
        previous = None if ambiguous else prior.get(identity)
        changes.append(dict(milestone=row["milestone"], line=row["line"],
                            before=previous and previous["status"], after=row["status"],
                            previous_line=previous and previous["line"], ambiguous=ambiguous,
                            previous_note=previous and previous["note"],
                            previous_decision=previous and previous["decision"]))
    for row in old:
        identity = key(row["milestone"])
        if identity not in counts[1]:
            changes.append(dict(milestone=row["milestone"], line=None, before=row["status"],
                                after=None, previous_line=row["line"], ambiguous=counts[0][identity] > 1))
    a, b = before["snapshot"], after["snapshot"]
    files_changed = (set(a.get("paths", [])) != set(b.get("paths", []))
                     or a.get("ranges") != b.get("ranges"))
    same_revision = (a.get("sha") or a.get("version")) == (b.get("sha") or b.get("version"))
    for row in changes:
        row["kind"] = transition(row, files_changed, same_revision)
    return {"changes": changes, "files_changed": files_changed, "same_revision": same_revision,
            "totals": Counter(row["kind"] for row in changes)}


def prioritize(report, changes):
    from app.services.planning import graph, schedule
    regressions = {c["line"] for c in changes if c["kind"] == "possible regression"}
    tasks = schedule(report["findings"], graph(report), regressions)
    return actions([t for t in tasks if t["stage"] == 1])


def actions(ready):
    return [{k: task[k] for k in ("line", "milestone", "next_step", "acceptance", "note", "priority")}
            for task in ready[:3]]


def compatible(db, current):
    roadmap, document, repo, branch = scope(current.report)
    query = ordered(db).where(Review.report["roadmap"]["id"].as_string() == roadmap)
    if document:
        query = query.where(Review.report["snapshot"]["id"].as_string() == document)
    else:
        query = query.where(func.lower(Review.report["snapshot"]["repository"].as_string()) == repo,
                            Review.report["snapshot"]["branch"].as_string() == branch)
    return query


def related(db, current):
    query = compatible(db, current)
    reached = False
    for review in db.scalars(query).yield_per(10):
        if review.id == current.id:
            reached = True
        elif reached and scope(review.report) == scope(current.report):
            yield review


def comparison(db, current, baseline=None):
    earlier = []
    previous = None
    for review in related(db, current):
        earlier.append(summary(review))
        if (not baseline and not previous) or review.id == baseline:
            previous = review
    if baseline and not previous:
        raise NexusException("BASELINE_NOT_FOUND", "Choose an earlier compatible review.", 404)
    result = compare(previous.report, current.report) if previous else {
        "changes": [], "files_changed": False, "same_revision": False, "totals": {}
    }
    result["actions"] = prioritize(current.report, result["changes"])
    return {**result, "current": summary(current), "baseline": summary(previous) if previous else None,
            "choices": earlier}


def dashboard(db):
    from itertools import islice
    from app.services.health import summarize

    current = db.scalar(ordered(db).limit(1))
    if not current:
        return None
    earlier = list(islice(related(db, current), 5))
    report = current.report
    delta = compare(earlier[0].report, report) if earlier else {"changes": [], "totals": {}}
    trend = []
    for item in [current, *earlier]:
        rows = item.report["findings"]
        trend.append({**summary(item), "counts": Counter(row["status"] for row in rows),
                      "total": len(rows)})
    health, ready = summarize(db, current, delta)
    return {"trend": trend, "roadmap": report["roadmap"]["name"], "source": report["snapshot"]["name"],
            "branch": report["snapshot"].get("branch"), "decisions": health["active"], "health": health,
            "actions": actions(ready), "totals": delta["totals"]}
