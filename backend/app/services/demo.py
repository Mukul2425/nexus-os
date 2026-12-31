"""Two illustrative snapshots for the onboarding walkthrough."""
from uuid import uuid4

from sqlalchemy.exc import IntegrityError

from app.models import Project, Review


def sample(roadmap, snapshot, version):
    latest = version == 2
    rows = [
        ("Save a trip offline", "implemented", "The device stores a local copy.",
         "trips.put(trip.id, trip)", "Reopen a trip offline.", "The saved route appears."),
        ("Export a trip as GPX", "implemented" if latest else "missing",
         "The exporter writes the trip as GPX." if latest else "Export is disabled.",
         "write_gpx(trip.points)" if latest else "raise NotImplementedError()",
         "Export a saved route.", "The exported GPX contains every waypoint."),
        ("[SYNC] Sync edits after reconnecting [depends: WARN]", "partial" if latest else "missing",
         "Edits are queued, but no worker drains the queue." if latest else "Edits stay local.",
         "pending.append(edit)" if latest else "local_only = True",
         "Flush pending edits when connectivity returns.",
         "After two reconnects each offline edit reaches the server exactly once."),
        ("[WARN] Warn about conflicting edits", "missing", "The newest edit overwrites previous changes.",
         "trips[id] = incoming", "Check the saved revision before overwriting.",
         "Two edits to one revision prompt a conflict warning."),
    ]
    return {
        "sample": True,
        "analysis": {"total": len(rows), "skipped": [], "imports": []},
        "roadmap": dict(id=roadmap, name="Offline trips.md", version=1),
        "snapshot": dict(id=snapshot, name="trips.py", version=version),
        "decisions": [],
        "findings": [
            dict(line=i, milestone=goal, status=status, reason=why,
                 evidence=[dict(line=i, text=code)], next_step=step, acceptance=test,
                 decision="pending", note="")
            for i, (goal, status, why, code, step, test) in enumerate(rows, 1)
        ],
    }


def open_demo(db, owner):
    pid = Project.demo_id(owner)
    existing = db.get(Project, pid)
    if existing:
        return existing
    project = Project(id=pid, name="Trail Notes · Demo", owner_id=owner)
    roadmap, snapshot = str(uuid4()), str(uuid4())
    try:
        db.add(project)
        db.flush()
        for version in (1, 2):
            db.add(Review(project_id=pid, title=f"Sample · Offline trips v{version}",
                          report=sample(roadmap, snapshot, version)))
            db.flush()
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.get(Project, pid)
        if not existing:
            raise
        return existing
    return project
