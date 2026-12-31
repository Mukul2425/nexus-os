"""Deterministic signals for review by the project owner, never automatic resolution."""
from collections import defaultdict
import re

from sqlalchemy import select

from app.models.workspace import ProjectDecision

TOPIC = re.compile(r"^\[([a-z0-9][a-z0-9_.-]{0,63})\]\s+(.+)$")
DIRECTIONS = {
    "use": "yes", "enable": "yes", "require": "yes", "allow": "yes",
    "avoid": "no", "disable": "no", "forbid": "no", "ban": "no",
    "do not use": "no", "never use": "no", "do not allow": "no",
}


def parse(statement):
    text = " ".join(statement.casefold().split()).rstrip(".")
    match = TOPIC.fullmatch(text)
    if match:
        return "topic", match[1], match[2]
    for verb, direction in DIRECTIONS.items():
        if text.startswith(verb + " "):
            return "opposite", text[len(verb) + 1:], direction
    return None


def assess(db, report=None):
    rows = db.execute(select(ProjectDecision.id, ProjectDecision.statement).where(
        ProjectDecision.project_id == db.info["project_id"], ProjectDecision.archived.is_(False)
    ).order_by(ProjectDecision.id))
    groups = defaultdict(lambda: defaultdict(list))
    active = set()
    for identifier, statement in rows:
        active.add(identifier)
        parsed = parse(statement)
        if parsed:
            kind, topic, value = parsed
            groups[(kind, topic)][value].append(identifier)
    conflicts = [
        {"kind": kind, "topic": topic,
         "ids": [identifier for ids in values.values() for identifier in ids]}
        for (kind, topic), values in groups.items() if len(values) > 1
    ]
    prior = {d["id"] for d in (report or {}).get("engineering_decisions", [])}
    return {"active": len(active), "conflicts": conflicts, "retired": sorted(prior - active)}
