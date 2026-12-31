from datetime import datetime

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import delete, select

from app.api.auth import Database
from app.models import AgentRun, Conversation, Message
from app.repositories.conversation_repository import ConversationRepository
from app.repositories.message_repository import MessageRepository
from app.schemas.conversation import ConversationResponse

router = APIRouter(prefix="/conversations", tags=["Conversations"])


class Summary(BaseModel):
    id: str
    created_at: datetime
    updated_at: datetime
    title: str


class MessageView(BaseModel):
    id: str
    role: str
    content: str
    sources: list[dict] | None
    created_at: datetime


@router.post("", response_model=ConversationResponse)
def create_conversation(db: Database):
    return ConversationResponse(conversation_id=ConversationRepository(db).create().id)


@router.get("", response_model=list[Summary])
def conversations(db: Database, limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0)):
    first = (select(Message.content).where(Message.conversation_id == Conversation.id,
                                          Message.role == "user")
             .order_by(Message.created_at).limit(1).scalar_subquery())
    rows = db.execute(select(Conversation, first)
                      .where(Conversation.project_id == db.info["project_id"])
                      .order_by(Conversation.updated_at.desc(), Conversation.id)
                      .offset(offset).limit(limit))
    return [Summary(id=row.id, created_at=row.created_at, updated_at=row.updated_at,
                    title=(title or "New conversation")[:80]) for row, title in rows]


@router.get("/{conversation_id}/messages", response_model=list[MessageView])
def history(conversation_id: str, db: Database):
    return MessageRepository(db).get_messages(conversation_id)


@router.delete("/{conversation_id}", status_code=204)
def remove(conversation_id: str, db: Database):
    conversation = ConversationRepository(db).require(conversation_id)
    for model in (Message, AgentRun):
        db.execute(delete(model).where(model.conversation_id == conversation.id))
    db.delete(conversation)
    db.commit()
