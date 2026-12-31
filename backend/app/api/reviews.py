from datetime import datetime
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field
from sqlalchemy import delete, select

from app.models.workspace import ReviewTurn
from app.services.discussion import Question, TurnView, ask, turns

from app.api.auth import Database, Identity
from app.services.submission import submit
from app.services.pilot import Observation, baseline
from app.core.exceptions import NexusException
from app.models import Review
from app.services.continuity import comparison, ordered, dashboard
from app.services.llm.factory import create_llm_provider
from app.services.review import ReviewRequest, build_report

router = APIRouter(prefix="/reviews", tags=["Reviews"])


class Summary(BaseModel):
    id: str
    title: str
    created_at: datetime


class HistoryItem(Summary):
    evaluated: bool


class Result(Summary):
    report: dict


class Feedback(BaseModel):
    line: int
    decision: Literal["accepted", "dismissed", "pending"]
    note: str = Field(max_length=1000)


def owned_review(db, review_id):
    review = db.scalar(select(Review).where(
        Review.project_id == db.info["project_id"], Review.id == review_id
    ))
    if review is None:
        raise NexusException("REVIEW_NOT_FOUND", "Review not found.", 404)
    return review


@router.post("", response_model=Result, status_code=201)
def run(data: ReviewRequest, db: Database, identity: Identity):
    return submit(db, identity, data, lambda: build_report(db, data, create_llm_provider()))


@router.get("", response_model=list[HistoryItem])
def history(db: Database):
    query = ordered(db).with_only_columns(
        Review.id, Review.title, Review.created_at, Review.pilot.is_not(None).label("evaluated")
    )
    return db.execute(query).mappings().all()


@router.get("/pilot-summary")
def pilot_summary(db: Database):
    from app.services.pilot_metrics import overview
    return overview(db)


@router.get("/weekly")
def weekly_report(db: Database):
    from app.services.weekly import weekly
    return weekly(db)


@router.get("/progress")
def progress(db: Database):
    return dashboard(db)


@router.get("/{review_id}/plan")
def implementation_plan(review_id: str, db: Database):
    from app.services.planning import plan
    from app.services.continuity import compare, related
    review = owned_review(db, review_id)
    previous = next(related(db, review), None)
    changes = compare(previous.report, review.report)["changes"] if previous else []
    return plan(review, {c["line"] for c in changes if c["kind"] == "possible regression"})


@router.get("/{review_id}/comparison")
def compare_reviews(review_id: str, db: Database, baseline: str | None = None):
    return comparison(db, owned_review(db, review_id), baseline)


@router.get("/{review_id}", response_model=Result)
def read(review_id: str, db: Database):
    return owned_review(db, review_id)


@router.patch("/{review_id}", response_model=Result)
def correct(review_id: str, data: Feedback, db: Database):
    review = owned_review(db, review_id)
    rows = review.report["findings"]
    if not any(row["line"] == data.line for row in rows):
        raise NexusException("INVALID_LINE", "Finding not found.", 404)
    review.report = {**review.report, "findings": [
        {**row, **data.model_dump()} if row["line"] == data.line else row for row in rows
    ]}
    db.commit()
    return review


@router.delete("/{review_id}", status_code=204)
def remove(review_id: str, db: Database):
    review = owned_review(db, review_id)
    db.execute(delete(ReviewTurn).where(ReviewTurn.review_id == review_id))
    db.delete(review)
    db.commit()


@router.get("/{review_id}/pilot/baseline")
def prior_without_context(review_id: str, db: Database):
    return baseline(db, owned_review(db, review_id))


@router.get("/{review_id}/pilot", response_model=Observation | None)
def observation(review_id: str, db: Database):
    return owned_review(db, review_id).pilot


@router.put("/{review_id}/pilot", response_model=Observation)
def observe(review_id: str, data: Observation, db: Database):
    review = owned_review(db, review_id)
    review.pilot = data.checked(review.report)
    db.commit()
    return review.pilot


@router.delete("/{review_id}/pilot", status_code=204)
def forget_observation(review_id: str, db: Database):
    owned_review(db, review_id).pilot = None
    db.commit()


@router.get("/{review_id}/discussion", response_model=list[TurnView])
def discussion(review_id: str, db: Database):
    return turns(db, owned_review(db, review_id).id, 50)


@router.post("/{review_id}/discussion", response_model=TurnView, status_code=201)
def follow_up(review_id: str, data: Question, db: Database):
    review = owned_review(db, review_id)
    return ask(db, review, data.question, create_llm_provider())
