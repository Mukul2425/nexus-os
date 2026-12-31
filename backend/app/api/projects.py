from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Request
from app.services.budget import reserve
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select, func
from threading import Lock
from app.core.config import settings

from app.api.auth import Database, Identity
from app.core.exceptions import NexusException
from app.models.workspace import ProjectDecision
from app.models import Conversation, Document, Memory, Project, Review

_creation = Lock()
router = APIRouter(prefix="/projects", tags=["Projects"])


class ProjectName(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    name: str = Field(min_length=1, max_length=120)


class ProjectView(BaseModel):
    demo: bool
    id: str
    name: str
    created_at: datetime


def require_project(request: Request, project_id: str, identity: Identity, db: Database) -> Project:
    project = db.scalar(select(Project).where(
        Project.id == project_id, Project.owner_id == identity.user_id
    ))
    if project is None:
        raise NexusException("PROJECT_NOT_FOUND", "Project not found.", 404)
    resource = request.url.path.partition(f"/projects/{project_id}/")[2]
    # Review creation charges only after checking for an already saved request.
    if request.method != "POST" or resource not in {"reviews", "repository/reviews", "repository/reassess", "repository/guided-review"}:
        reserve(db, identity.user_id, request.method, resource)
    # FastAPI shares this request's session across dependencies and handlers.
    db.info["project_id"] = project.id
    return project


OwnedProject = Annotated[Project, Depends(require_project)]


@router.post("", response_model=ProjectView, status_code=201)
def create_project(data: ProjectName, db: Database, identity: Identity):
    with _creation:
        if settings.HOSTED_PREVIEW:
            count = db.scalar(select(func.count(Project.id)).where(
                Project.owner_id == identity.user_id, Project.id != Project.demo_id(identity.user_id)))
            if count >= 5:
                raise NexusException("PROJECT_LIMIT", "The beta allows five projects plus the demo.", 409)
        project = Project(name=data.name, owner_id=identity.user_id)
        db.add(project)
        db.commit()
        return project


@router.get("", response_model=list[ProjectView])
def list_projects(db: Database, identity: Identity):
    return db.scalars(select(Project).where(Project.owner_id == identity.user_id)
                      .order_by(Project.created_at.desc(), Project.id)).all()


@router.post("/demo", response_model=ProjectView)
def demo_project(db: Database, identity: Identity):
    from app.services.demo import open_demo
    return open_demo(db, identity.user_id)


@router.get("/{project_id}", response_model=ProjectView)
def get_project(project: OwnedProject):
    return project


@router.patch("/{project_id}", response_model=ProjectView)
def rename_project(data: ProjectName, project: OwnedProject, db: Database):
    project.name = data.name
    db.commit()
    return project


@router.post("/{project_id}/clear-reviews", status_code=204)
def clear_reviews(data: ProjectName, project: OwnedProject, db: Database):
    from app.models.workspace import ReviewTurn
    if data.name != project.name:
        raise NexusException("CONFIRM_NAME", "Type the current project name to confirm.", 409)
    owned = Review.project_id == project.id
    db.execute(delete(ReviewTurn).where(ReviewTurn.review_id.in_(select(Review.id).where(owned))))
    db.execute(delete(Review).where(owned))
    db.commit()


@router.delete("/{project_id}", status_code=204)
def remove_empty_project(project: OwnedProject, db: Database):
    for model in (Conversation, Document, Memory, Review, ProjectDecision):
        if db.scalar(select(model.id).where(model.project_id == project.id).limit(1)):
            raise NexusException("PROJECT_NOT_EMPTY", "Remove project contents before deletion.", 409)
    from app.services.github import forget_project
    forget_project(project.id)
    db.delete(project)
    db.commit()
