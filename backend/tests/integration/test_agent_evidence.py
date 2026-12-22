from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

from app.schemas.chat import ChatMessage
from app.services.agent.capabilities import MEMORY_TOOL_NAME, RAG_TOOL_NAME
from app.services.agent.service import AgentService
from app.services.llm.gemini import GeminiProvider


def request_tool(name, **args):
    part = SimpleNamespace(function_call=SimpleNamespace(name=name, args=args))
    return SimpleNamespace(candidates=[
        SimpleNamespace(content=SimpleNamespace(parts=[part]))
    ])


@pytest.mark.parametrize("memory_first", [True, False])
def test_evidence_survives_provider_conversion(memory_first):
    provider = GeminiProvider()
    memory = Mock()
    memory.retrieve.return_value = [{"content": "Use SQLite for the pilot."}]
    service = AgentService(provider, memory_retriever=memory)
    calls = [
        request_tool(MEMORY_TOOL_NAME, query="pilot decision"),
        request_tool(RAG_TOOL_NAME, query="roadmap"),
    ]
    if not memory_first:
        calls.reverse()

    with patch("app.services.agent.service.prepare_rag_question", side_effect=[
        {"prompt": "Roadmap requires backups.", "sources": [{"document": "plan.md"}]},
        {"prompt": "Test a restore.", "sources": [{"document": "tests.md"}]},
    ]), patch.object(provider.client.models, "generate_content", side_effect=[
        calls[0],
        request_tool("calculator", operation="multiply", a=12, b=9),
        calls[1],
        request_tool(RAG_TOOL_NAME, query="recovery"),
        SimpleNamespace(text="Back up SQLite and test a restore.", candidates=[]),
    ]) as generate:
        result = service.run("test", "Plan our pilot.")
    assert result.status.value == "completed"
    payload = generate.call_args.kwargs
    parts = [p for item in payload["contents"] for p in item["parts"]]
    texts = [p["text"] for p in parts if "text" in p]
    assert texts[0] == "Plan our pilot."
    assert "SQLite" in texts[1 if memory_first else 2]
    assert "backups" in texts[2 if memory_first else 1]
    assert "restore" in texts[3]
    assert [p["function_response"]["response"]["result"] for p in parts
            if "function_response" in p] == [{"operation": "multiply", "a": 12, "b": 9, "result": 108}]
    instruction = payload["config"].system_instruction
    assert "reference data" in instruction
    assert "SQLite" not in instruction and "backups" not in instruction


def test_multiple_trusted_instructions_are_preserved():
    instruction, _ = GeminiProvider()._build_contents([
        ChatMessage(role="system", content="First"),
        ChatMessage(role="system", content="Second"),
    ])
    assert instruction.split() == ["First", "Second"]
