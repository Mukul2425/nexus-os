"""Compare saved reports without contacting GitHub or a model."""
from collections import Counter
import re

from sqlalchemy import literal_column, select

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
    files_changed = set(a.get("paths", [])) != set(b.get("paths", []))
    same_revision = (a.get("sha") or a.get("version")) == (b.get("sha") or b.get("version"))
    for row in changes:
        row["kind"] = transition(row, files_changed, same_revision)
    return {"changes": changes, "files_changed": files_changed, "same_revision": same_revision,
            "totals": Counter(row["kind"] for row in changes)}


def prioritize(findings, changes):
    regressions = {c["line"] for c in changes if c["kind"] == "possible regression"}
    candidates = []
    for row in findings:
        if row["decision"] == "dismissed" or row["status"] == "implemented":
            continue
        if row["decision"] == "accepted":
            rank, reason = 0, "Accepted action"
        elif row["line"] in regressions:
            rank, reason = 1, "Check regression"
        else:
            rank, reason = {"missing": (2, "Missing"), "partial": (3, "In progress"),
                            "unknown": (4, "Verify evidence")}[row["status"]]
        candidates.append((rank, {**{k: row[k] for k in (
            "line", "milestone", "next_step", "acceptance", "note"
        )}, "priority": reason}))
    # Stable sort preserves the review's recommended order for ties.
    return [item for _, item in sorted(candidates, key=lambda c: c[0])[:3]]


def comparison(db, current, baseline=None):
    earlier = []
    reached = False
    for review in db.scalars(ordered(db)).yield_per(20):
        if review.id == current.id:
            reached = True
        elif reached and scope(review.report) == scope(current.report):
            earlier.append(review)
    if baseline:
        previous = next((r for r in earlier if r.id == baseline), None)
        if not previous:
            raise NexusException("BASELINE_NOT_FOUND", "Choose an earlier compatible review.", 404)
    else:
        previous = next(iter(earlier), None)
    result = compare(previous.report, current.report) if previous else {
        "changes": [], "files_changed": False, "same_revision": False, "totals": {}
    }
    result["actions"] = prioritize(current.report["findings"], result["changes"])
    return {**result, "current": summary(current), "baseline": summary(previous) if previous else None,
            "choices": [summary(r) for r in earlier]}
