from __future__ import annotations

from pathlib import Path

from app.core.config import settings
from app.database.base import Base
from app.database.session import engine
from app.models import Memory, Project, User
from app.services.memory.vector_store import add_memory
from app.services.rag.service import ingest_document
from evaluation.agent.models import AgentEvaluationTask
from app.services.agent.service import AgentService
from app.services.llm.factory import create_llm_provider
from app.database.session import SessionLocal
from app.services.memory.retriever import MemoryRetriever



def seed_workspace():
    """Seed only the disposable evaluation stores created by the live CLI."""
    if settings.DATABASE_URL != "sqlite://" or settings.ENVIRONMENT not in {"evaluation", "test"}:
        raise RuntimeError("Run evaluation in a disposable workspace.")
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as session:
        session.info["project_id"] = "eval-project"
        session.add(User(id="eval-owner", username="eval", password_hash="disabled"))
        session.flush()
        session.add(Project(id="eval-project", name="Evaluation", owner_id="eval-owner"))
        session.commit()
        for path in sorted(Path(__file__).parents[1].joinpath("documents").glob("*.md")):
            ingest_document(session, path.name, path.read_bytes())

        memory = Memory(
            id="pilot-stack", project_id="eval-project",
            content="My preferred backend stack for the pilot is FastAPI with SQLite.",
            memory_type="semantic",
            importance=5,
        )
        session.add(memory)
        session.commit()
        add_memory(memory.id, memory.content, memory.memory_type, memory.importance,
                   project_id=memory.project_id)


def execute_agent_task(
    task: AgentEvaluationTask,
):
    """
    Execute one evaluation task using the real Nexus AgentService.
    """

    db = SessionLocal()
    db.info["project_id"] = "eval-project"

    try:
        service = AgentService(
            db=db,
            llm_provider=create_llm_provider(),
            memory_retriever=MemoryRetriever(db),
        )

        return service.run(
            conversation_id=task.conversation_id,
            task=task.message,
        )

    finally:
        db.close()