from fastapi import APIRouter
from typing import Annotated
from pydantic import StringConstraints, BaseModel, ConfigDict, Field, SecretStr

from app.api.auth import Database, Identity
from app.core.exceptions import NexusException
from app.core.config import settings
from app.api.projects import OwnedProject
from app.api.reviews import Result, owned_review
from app.services import changes, code_index, planning, guidance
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
    if settings.HOSTED_PREVIEW and data.token is not None:
        raise NexusException("PUBLIC_ONLY", "The beta only reads public repositories without tokens.", 403)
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


def generate_review(data, db, identity, project, prior=None):
    selection = data.selection
    result = repository_mcp.call(identity, project, "read_files",
                                 selection=selection.model_dump(), include_ids=True)
    revision = selection.model_dump(exclude={"paths"})
    revision["blob_ids"] = result["blob_ids"]
    if prior is not None:
        source = prior.report["snapshot"]
        changed = {path for path, blob in result["blob_ids"].items()
                   if source.get("blob_ids", {}).get(path) != blob}
        expected = changes.impact(prior.report, changed)
        lines = [a["line"] for a in expected]
        if not changed or data.lines != lines:
            raise NexusException("INVALID_IMPACT", "Changes no longer match. Check the branch again.", 409)
    return build_report(db, data, create_llm_provider(),
                        revision=revision, files=result["sources"], prior=prior)


@router.post("/reviews", response_model=Result, status_code=201)
def review(data: RepositoryReview, identity: Identity, project: OwnedProject, db: Database):
    return submit(db, identity, data, lambda: generate_review(data, db, identity, project))


class Reassessment(RepositoryReview):
    baseline_id: str = Field(min_length=1, max_length=36)


@router.post("/reassess", response_model=Result, status_code=201)
def reassess(data: Reassessment, identity: Identity, project: OwnedProject, db: Database):
    def generate():
        previous = owned_review(db, data.baseline_id)
        source = changes.source_for(previous, identity, project)
        selection = data.selection
        plan = previous.report["roadmap"]
        if (source.get("ranges") or selection.repository != source["repository"] or selection.branch != source["branch"]
                or selection.paths != source["paths"] or selection.sha == source["sha"]
                or data.roadmap_id != plan["id"] or data.roadmap_version != plan["version"]
                or data.memory_ids or data.decision_ids):
            raise NexusException("SCOPE_CHANGED", "Use the saved scope or start a new review.", 409)
        return generate_review(data, db, identity, project, previous)

    return submit(db, identity, data, generate)


@router.post("/index")
def index_files(data: repository_mcp.IndexSelection, identity: Identity, project: OwnedProject):
    return repository_mcp.call(identity, project, "index_files", selection=data.model_dump())


class Search(code_index.Indexed):
    query: str = Field(min_length=1, max_length=320)


@router.post("/search")
def search_index(data: Search, identity: Identity, project: OwnedProject):
    snap = code_index.current(identity, project, data)
    catalog = snap.catalog()
    hits = catalog.search(data.query)
    for hit in hits:
        hit["imports"] = planning.trace(snap.edges, hit["path"])
        hit["dependents"] = planning.trace(snap.edges, hit["path"], reverse=True)
    return dict(hits=hits, skipped_lines=catalog.skipped)


class Preview(code_index.Indexed):
    goals: list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=320)]] = Field(
        min_length=1, max_length=8)


@router.post("/preview")
def preview(data: Preview, identity: Identity, project: OwnedProject):
    """Explore short goals without uploading a document or creating an AI report."""
    snap = code_index.current(identity, project, data)
    return guidance.select(snap, dict(enumerate(data.goals, 1)))


@router.post("/guide")
def guide(data: guidance.Guide, db: Database, identity: Identity, project: OwnedProject):
    return guidance.propose(db, identity, project, data)[1]


class ApprovedGuide(guidance.Guide):
    approval: str = Field(pattern=r"^[0-9a-f]{64}$")


@router.post("/guided-review", response_model=Result, status_code=201)
def guided_review(data: ApprovedGuide, db: Database, identity: Identity, project: OwnedProject):
    def generate():
        snap, plan = guidance.propose(db, identity, project, data)
        if plan["approval"] != data.approval or not plan["excerpts"]:
            raise NexusException("PREVIEW_CHANGED", "Preview the proposed evidence again.", 409)
        files, ranges = {}, {}
        for item in plan["excerpts"]:
            path = item["path"]
            # Preserve the physical line coordinates without sharing intervening source.
            selected = {row["number"]: row["text"] for row in item["lines"]}
            ranges[path] = list(selected)
            files[path] = "\n".join(selected.get(n, "") for n in range(1, max(selected)+1))
        revision = dict(**snap.pin.model_dump(), ranges=ranges,
                        blob_ids={p:snap.blobs[p] for p in files})
        return build_report(db, data, create_llm_provider(), revision=revision, files=files, guided=plan)
    return submit(db, identity, data, generate)
