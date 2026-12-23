from pathlib import Path

import pytest

from app.schemas.agent import AgentResult
from evaluation.agent.evaluator import AgentEvaluator
from evaluation.agent.runner import AgentEvaluationRunner


CASES = [
    case for case in AgentEvaluationRunner.load_tasks(Path("evaluation/agent/tasks.json"))
    if case.expected.requires_rag or case.expected.requires_memory
]


@pytest.mark.parametrize("task", CASES, ids=lambda case: case.id)
def test_evidence_and_answer_are_both_required(task):
    expected = task.expected
    actions = expected.action_types or ("memory", "rag", "answer")
    result = AgentResult(
        execution_id="test",
        conversation_id=task.conversation_id,
        status="completed",
        response=" ".join(expected.required_keywords),
        steps=[dict(step_number=i, action={"type": action})
               for i, action in enumerate(actions, start=1)],
        step_count=len(actions),
        retrieved_documents=[{"document": expected.required_document}],
        retrieved_memories=[{"memory_id": expected.required_memory_id}],
    )
    evaluator = AgentEvaluator()
    assert evaluator.evaluate_task(task, result).passed

    failures = [{"response": "The moon is made of cheese."}]
    if expected.requires_rag:
        failures.append({"retrieved_documents": [{"document": "unrelated.md"}]})
    if expected.requires_memory:
        failures.append({"retrieved_memories": [{"memory_id": "unrelated"}]})
    for changes in failures:
        score = evaluator.evaluate_task(task, result.model_copy(update=changes))
        assert not score.passed
        assert score.groundedness == 0


def test_seeded_sources_are_retrievable():
    from app.database.session import SessionLocal
    from app.services.memory.retriever import MemoryRetriever
    from app.services.rag.context import build_rag_context
    from evaluation.agent.app_runner import seed_workspace

    seed_workspace()
    with SessionLocal() as db:
        db.info["project_id"] = "eval-project"
        text, sources = build_rag_context("Nexus", db=db)
        decisions = MemoryRetriever(db).retrieve("pilot")
    assert [row["memory_id"] for row in decisions] == ["pilot-stack"]
    assert "Gemini" in text and "ChromaDB" in text
    assert {"providers.md", "rag.md"} <= {source["document"] for source in sources}
