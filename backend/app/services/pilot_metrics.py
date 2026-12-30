"""Aggregate a single owner's project. Never export free text or identifiers."""
from collections import Counter
from datetime import timedelta
from statistics import median

from sqlalchemy import select

from app.models import Review


def overview(db):
    reviews = db.execute(select(Review.created_at, Review.pilot, Review.report["sample"].as_boolean())
                         .where(Review.project_id == db.info["project_id"])
                         .order_by(Review.created_at)).yield_per(50)
    ratings, evidence, decisions, memories = (Counter() for _ in range(4))
    percent = []
    first = None
    count = samples = acted = 0
    returned = False
    for date, observation, sample in reviews:
        if sample:
            samples += 1
            continue
        count += 1
        first = first or date
        if not observation:
            continue
        ratings[observation["rating"]] += 1
        evidence.update(observation.get("evidence", {}).values())
        for key, value in observation.get("context", {}).items():
            target = decisions if key.startswith("decision-") else memories
            target[value] += 1
        if observation.get("acted"):
            acted += 1
            if first.date() < date.date() and date <= first + timedelta(days=14):
                returned = True
        if observation.get("usual_minutes") and observation.get("nexus_minutes"):
            percent.append(100 * (1 - observation["nexus_minutes"] / observation["usual_minutes"]))
    return dict(schema=1, reviews=count, excluded_samples=samples, evaluations=ratings.total(),
                ratings=ratings, evidence=evidence, decisions=decisions, memories=memories,
                actions_reported=acted, later_review_with_action_14d=returned, pairs=len(percent),
                median_saved_pct=round(median(percent), 1) if percent else None)
