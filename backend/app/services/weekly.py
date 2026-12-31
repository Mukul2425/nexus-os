"""Read two saved snapshots to summarize the past seven days in UTC."""
from datetime import timedelta

from sqlalchemy import func, literal_column

from app.models import Review
from app.services.continuity import compare, compatible, ordered, summary
from app.services.health import summarize, utcnow


def count(db, query):
    return db.scalar(query.order_by(None).with_only_columns(func.count(Review.id)))


def point(review):
    data = summary(review)
    return {key: data[key] for key in ("created_at", "roadmap_version", "revision")}


def weekly(db, now=None):
    end = now or utcnow()
    start = end - timedelta(days=7)
    window = Review.created_at.between(start, end)
    recent = ordered(db).where(window)
    current = db.scalar(recent.limit(1))
    result = dict(start=start, end=end, count=count(db, recent))
    if not current:
        return result
    query = compatible(db, current)
    active = query.where(window)
    matched = count(db, active)
    baseline = db.scalar(query.where(Review.created_at < start).limit(1))
    if not baseline and matched > 1:
        baseline = db.scalar(active.order_by(None).order_by(
            Review.created_at, literal_column("reviews.rowid")).limit(1))
    report = current.report
    source = report["snapshot"]
    delta = compare(baseline.report, report) if baseline else {"changes": [], "totals": {}}
    health, ready = summarize(db, current, delta, end)
    # Never serialize entire findings or previous reviewer notes for download.
    changes = [{key: row[key] for key in ("kind", "milestone", "before", "after")}
               for row in delta["changes"] if row["kind"] != "unchanged"]
    actions = [{key: row[key] for key in ("line", "next_step")} for row in ready[:3]]
    return dict(**result, matched=matched, current=point(current),
                baseline=point(baseline) if baseline else None,
                roadmap=report["roadmap"]["name"], source=source["name"], branch=source.get("branch"),
                health=health, changes=changes, totals=delta["totals"], actions=actions)
