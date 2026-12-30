"""Serialize matching retries inside the single API worker."""
from contextlib import nullcontext
from hashlib import sha256
from threading import Lock

from sqlalchemy import select

from app.core.exceptions import NexusException
from app.models import Review
from app.services.budget import reserve

_locks = [Lock() for _ in range(128)]


def fingerprint(data):
    return sha256(data.model_dump_json(exclude={"request_key"}).encode()).hexdigest()


def submit(db, identity, data, generate):
    project_id = db.info["project_id"]
    key = data.request_key
    guard = _locks[hash((project_id, key)) % len(_locks)] if key else nullcontext()
    with guard:
        if key:
            found = db.scalar(select(Review).where(
                Review.project_id == project_id, Review.request_key == str(key)))
            if found:
                if found.request_hash != fingerprint(data):
                    raise NexusException("RETRY_CONFLICT", "Review inputs changed. Start a new request.", 409)
                return found
        reserve(db, identity.user_id, "POST", "reviews")
        return generate()
