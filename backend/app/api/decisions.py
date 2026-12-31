from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.api.auth import Database
from app.core.exceptions import NexusException
from app.models.workspace import ProjectDecision

router = APIRouter(prefix="/decisions", tags=["Engineering decisions"])


class Record(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    statement: str = Field(min_length=1, max_length=500)
    rationale: str = Field(default="", max_length=1000)


class State(BaseModel):
    archived: bool


class DecisionView(Record):
    id: str
    created_at: datetime
    archived: bool


def owned(db, decision_id):
    row = db.get(ProjectDecision, decision_id)
    if not row or row.project_id != db.info["project_id"]:
        raise NexusException("NO_DECISION", "Project decision unavailable.", 404)
    return row


@router.get("/checks")
def check_decisions(db: Database, review_id: str | None = None):
    from app.api.reviews import owned_review
    from app.services.decision_checks import assess
    return assess(db, owned_review(db, review_id).report if review_id else None)


@router.get("", response_model=list[DecisionView])
def history(db: Database):
    return db.scalars(select(ProjectDecision).where(
        ProjectDecision.project_id == db.info["project_id"]
    ).order_by(ProjectDecision.archived, ProjectDecision.created_at.desc(), ProjectDecision.id)).all()


@router.post("", response_model=DecisionView, status_code=201)
def record(data: Record, db: Database):
    row = ProjectDecision(project_id=db.info["project_id"], **data.model_dump())
    db.add(row)
    db.commit()
    return row


@router.patch("/{decision_id}", response_model=DecisionView)
def archive(decision_id: str, data: State, db: Database):
    row = owned(db, decision_id)
    row.archived = data.archived
    db.commit()
    return row


@router.delete("/{decision_id}", status_code=204)
def remove(decision_id: str, db: Database):
    db.delete(owned(db, decision_id))
    db.commit()
