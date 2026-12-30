"""Reserve one account-wide external operation before doing work."""
import time

from sqlalchemy import case
from sqlalchemy.dialects.sqlite import insert

from app.core.config import settings
from app.core.exceptions import NexusException
from app.models.workspace import UsageWindow


def reserve(db, user_id, method, resource):
    uses_provider = method in {"POST", "PUT", "PATCH"} and resource.startswith(
        ("chat", "agent/", "documents", "memories", "repository")
    )
    discussion = method == "POST" and resource.startswith("reviews/") and resource.endswith("/discussion")
    if not uses_provider and not discussion and (method, resource) not in {
        ("POST", "reviews"), ("GET", "repository/branches")
    }:
        return
    if settings.DEMO_ONLY:
        raise NexusException("DEMO_ONLY", "External operations are disabled in this local demo.", 403)
    hour = int(time.time()) // 3600
    window = UsageWindow
    limit = settings.HOURLY_OPERATIONS
    stmt = insert(window).values(user_id=user_id, hour=hour, used=1).on_conflict_do_update(
        index_elements=[window.user_id],
        set_={"hour": hour, "used": case((window.hour == hour, window.used + 1), else_=1)},
        where=(window.hour != hour) | (window.used < limit),
    )
    result = db.execute(stmt)
    if result.rowcount != 1:
        db.rollback()
        raise NexusException("BUDGET_EXHAUSTED", "Hourly operation limit reached. Retry next hour.", 429)
    db.commit()


def usage(db, user_id):
    row = db.get(UsageWindow, user_id)
    hour = int(time.time()) // 3600
    return {"used": row.used if row and row.hour == hour else 0,
            "limit": settings.HOURLY_OPERATIONS, "resets_at": (hour + 1) * 3600}
