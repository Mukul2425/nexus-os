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
                            previous_line=previous and previous["line"], ambiguous=ambiguous))
    for row in old:
        identity = key(row["milestone"])
        if identity not in counts[1]:
            changes.append(dict(milestone=row["milestone"], line=None, before=row["status"],
                                after=None, previous_line=row["line"], ambiguous=counts[0][identity] > 1))
    return {"changes": changes,
            "files_changed": set(before["snapshot"].get("paths", [])) != set(after["snapshot"].get("paths", []))}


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
    result = compare(previous.report, current.report) if previous else {"changes": [], "files_changed": False}
    return {**result, "current": summary(current), "baseline": summary(previous) if previous else None,
            "choices": [summary(r) for r in earlier]}
