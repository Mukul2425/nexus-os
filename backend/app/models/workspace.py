from datetime import datetime
from uuid import uuid4

from sqlalchemy import Index, JSON, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


def new_id():
    return str(uuid4())


class Created:
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class User(Created, Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    username: Mapped[str] = mapped_column(String(64), unique=True)
    password_hash: Mapped[str] = mapped_column(String(256))


class LoginSession(Base):
    __tablename__ = "login_sessions"

    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    expires_at: Mapped[int]


class Project(Created, Base):
    @staticmethod
    def demo_id(owner):
        from uuid import NAMESPACE_URL, uuid5
        return str(uuid5(NAMESPACE_URL, "nexus-os/demo/" + owner))

    @property
    def demo(self):
        return self.id == self.demo_id(self.owner_id)

    __tablename__ = "projects"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(120))


class Document(Created, Base):
    __tablename__ = "documents"
    __table_args__ = (UniqueConstraint("project_id", "name"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    name: Mapped[str] = mapped_column(String(255))
    version: Mapped[int]


class DocumentVersion(Created, Base):
    __tablename__ = "document_versions"
    __table_args__ = (UniqueConstraint("document_id", "version"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    document_id: Mapped[str] = mapped_column(ForeignKey("documents.id"), index=True)
    version: Mapped[int]
    content: Mapped[str] = mapped_column(Text)
    chunks: Mapped[int]


class Review(Created, Base):
    __tablename__ = "reviews"
    __table_args__ = (Index("uq_review_request", "project_id", "request_key", unique=True),)

    pilot: Mapped[dict | None] = mapped_column(JSON(none_as_null=True))
    request_key: Mapped[str | None] = mapped_column(String(36))
    request_hash: Mapped[str | None] = mapped_column(String(64))

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    title: Mapped[str] = mapped_column(String(255))
    report: Mapped[dict] = mapped_column(JSON)


class AgentRun(Created, Base):
    __tablename__ = "agent_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    conversation_id: Mapped[str] = mapped_column(ForeignKey("conversations.id"), index=True)
    task: Mapped[str] = mapped_column(Text)
    status: Mapped[str]
    response: Mapped[str | None] = mapped_column(Text)
    step_count: Mapped[int]
    tool_call_count: Mapped[int]


class UsageWindow(Base):
    __tablename__ = "usage_windows"

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    hour: Mapped[int]
    used: Mapped[int]


class ProjectDecision(Created, Base):
    __tablename__ = "project_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), index=True)
    statement: Mapped[str] = mapped_column(Text)
    rationale: Mapped[str] = mapped_column(Text)
    archived: Mapped[bool] = mapped_column(default=False)


class ReviewTurn(Created, Base):
    __tablename__ = "review_turns"

    id: Mapped[int] = mapped_column(primary_key=True)
    review_id: Mapped[str] = mapped_column(ForeignKey("reviews.id", ondelete="CASCADE"), index=True)
    question: Mapped[str] = mapped_column(Text)
    answer: Mapped[str] = mapped_column(Text)
    lines: Mapped[list[int]] = mapped_column(JSON)
