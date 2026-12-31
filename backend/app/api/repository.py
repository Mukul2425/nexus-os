from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.api.auth import Database, Identity
from app.api.projects import OwnedProject
from app.api.reviews import Result, owned_review
from app.services import changes
from app.services import github, repository_mcp
from app.services.llm.factory import create_llm_provider
from app.services.submission import submit
from app.services.review import RoadmapScope, build_report

router = APIRouter(prefix="/repository", tags=["GitHub"])


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    repository: str = Field(max_length=140)
    token: SecretStr | None = None


@router.put("")
def connect(data: Credentials, identity: Identity, project: OwnedProject):
    return github.connect(identity, project.id, data.repository, data.token)


@router.get("")
def current(identity: Identity, project: OwnedProject):
    link = github.lookup(identity.digest, project.id)
    return link.summary() if link else None


@router.delete("", status_code=204)
def disconnect(identity: Identity, project: OwnedProject):
    github.forget(identity.digest, project.id)


@router.get("/branches")
def list_branches(identity: Identity, project: OwnedProject):
    return repository_mcp.call(identity, project, "list_branches")


@router.post("/tree")
def list_files(data: repository_mcp.Pin, identity: Identity, project: OwnedProject):
    return repository_mcp.call(identity, project, "list_files", pin=data.model_dump())


class Check(BaseModel):
    model_config = ConfigDict(extra="forbid")
    review_id: str = Field(min_length=1, max_length=36)


@router.post("/changes")
def check_changes(data: Check, db: Database, identity: Identity, project: OwnedProject):
    return changes.inspect(owned_review(db, data.review_id), identity, project)


class CheckedRevision(Check):
    sha: str = Field(pattern=repository_mcp.SHA)


@router.post("/commits")
def commits(data: CheckedRevision, db: Database, identity: Identity, project: OwnedProject):
    source = changes.source_for(owned_review(db, data.review_id), identity, project)
    pin = dict(repository=source["repository"], branch=source["branch"], base=source["sha"], sha=data.sha)
    return repository_mcp.call(identity, project, "compare_history", comparison=pin)


class RepositoryReview(RoadmapScope):
    selection: repository_mcp.Selection


@router.post("/reviews", response_model=Result, status_code=201)
def review(data: RepositoryReview, identity: Identity, project: OwnedProject, db: Database):
    def generate():
        selection = data.selection
        result = repository_mcp.call(identity, project, "read_files",
                                     selection=selection.model_dump(), include_ids=True)
        revision = selection.model_dump(exclude={"paths"})
        revision["blob_ids"] = result["blob_ids"]
        return build_report(db, data, create_llm_provider(),
                            revision=revision, files=result["sources"])

    return submit(db, identity, data, generate)
