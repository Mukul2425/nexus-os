from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import NexusException
from app.models import AgentRun, Conversation

from app.dependencies import get_db
from app.repositories.conversation_repository import ConversationRepository
from app.schemas.agent import AgentResult
from app.schemas.agent_api import (
    AgentRunRequest,
    AgentRunResponse,
)
from app.services.agent.service import AgentService
from app.services.llm.factory import create_llm_provider


router = APIRouter()


def get_agent_service(
    db: Session = Depends(get_db),
) -> AgentService:
    """
    Construct the agent service for the current request.

    Keeping construction in a dependency makes the endpoint
    easy to test and keeps infrastructure concerns outside
    the route handler.
    """

    return AgentService(
        db=db,
        llm_provider=create_llm_provider(),
    )


@router.post(
    "/agent/run",
    response_model=AgentRunResponse,
)
def run_agent(
    request: AgentRunRequest,
    db: Session = Depends(get_db),
) -> AgentRunResponse:
    ConversationRepository(db).require(request.conversation_id)
    agent_service = get_agent_service(db)
    result: AgentResult = agent_service.run(
        conversation_id=request.conversation_id,
        task=request.message,
    )

    db.add(AgentRun(
        id=result.execution_id, conversation_id=request.conversation_id,
        task=request.message, status=result.status.value, response=result.response,
        step_count=result.step_count, tool_call_count=result.tool_call_count,
    ))
    db.commit()
    return AgentRunResponse(
        execution_id=result.execution_id,
        conversation_id=request.conversation_id,
        status=result.status,
        response=result.response,
        steps=[
            {"step_number": step.step_number, "action": step.action.type.value,
             "success": step.success} for step in result.steps
        ],
        plan=result.plan,
        plan_progress=[
            progress
            if isinstance(progress, dict)
            else {
                "step": index + 1,
                "status": progress,
            }
            for index, progress in enumerate(result.plan_progress)
        ],
        step_count=result.step_count,
        tool_call_count=result.tool_call_count,
        error=result.error,
    )


class SavedRun(BaseModel):
    id: str
    conversation_id: str
    task: str
    status: str
    response: str | None
    step_count: int
    tool_call_count: int
    created_at: datetime


@router.get("/agent/runs/{run_id}", response_model=SavedRun)
def get_run(run_id: str, db: Session = Depends(get_db)):
    run = db.scalar(select(AgentRun).join(Conversation).where(
        Conversation.project_id == db.info["project_id"], AgentRun.id == run_id
    ))
    if not run:
        raise NexusException("RUN_NOT_FOUND", "Run not found.", 404)
    return run


@router.get("/conversations/{conversation_id}/runs", response_model=list[SavedRun])
def list_runs(conversation_id: str, db: Session = Depends(get_db)):
    ConversationRepository(db).require(conversation_id)
    return db.scalars(select(AgentRun).where(AgentRun.conversation_id == conversation_id)
                      .order_by(AgentRun.created_at.desc(), AgentRun.id)).all()
