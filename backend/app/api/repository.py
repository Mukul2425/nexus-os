from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.api.auth import Identity
from app.api.projects import OwnedProject
from app.services import github, repository_mcp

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
