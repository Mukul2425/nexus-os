"""Explainable flags over an owner's saved review and active decisions."""
from datetime import datetime, timezone

from app.services.decision_checks import assess
from app.services.planning import graph, schedule


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def summarize(db, current, delta, now=None):
    report = current.report
    decisions = assess(db, report)
    regressions = {change["line"] for change in delta["changes"] if change["kind"] == "possible regression"}
    nodes = graph(report)
    tasks = schedule(report["findings"], nodes, regressions)
    ready = [t for t in tasks if t["stage"] == 1]
    blocked = sum(t["stage"] is None for t in tasks)
    evidence = sum(r["status"] == "unknown" or not r["evidence"] for r in report["findings"])
    age = max(0, ((now or utcnow()) - current.created_at).days)
    total = report.get("analysis", {}).get("total")
    outside = total - len(report["findings"]) if total is not None else None
    issues = sum(bool(n["issues"]) for n in nodes.values())
    flags = {
        "Possible regressions": len(regressions),
        "Dependency issues": issues,
        "Blocked tasks": blocked,
        "Evidence gaps": evidence,
        "Potential decision conflicts": len(decisions["conflicts"]),
        "Retired decisions in review": len(decisions["retired"]),
        "Lines outside review": outside,
        "Missing implementations": sum(r["status"] == "missing" for r in report["findings"]),
    }
    signals = [f"{key} · {value}" for key, value in flags.items() if value]
    if age >= 7:
        signals.append("Review is at least seven days old")
    if outside is None:
        signals.append("Original roadmap size unavailable")
    if report.get("guidance"):
        signals.append("Guided review · excerpts only")
    if report.get("reassessment"):
        signals.append("Focused reassessment")
    if len(regressions) or blocked or issues or decisions["conflicts"]:
        status = "Needs attention"
    elif signals:
        status = "Check coverage"
    elif ready:
        status = "Work in progress"
    else:
        status = "No flags in reviewed scope"
    health = dict(status=status, age_days=age, ready=len(ready), blocked=blocked, evidence=evidence,
                  waiting=len(tasks) - len(ready) - blocked, outside=outside, signals=signals,
                  active=decisions["active"], sample=bool(report.get("sample")))
    return health, ready
