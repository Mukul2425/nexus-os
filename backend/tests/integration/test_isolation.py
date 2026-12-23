from unittest.mock import MagicMock, patch

import pytest

from app.models import Conversation, Memory
from app.schemas.llm import LLMResponse
from app.services.memory.retriever import MemoryRetriever
from app.services.rag.retriever import retrieve

BASE = "/api/v1/projects"


def account(client, name):
    credentials = {"username": name, "password": "a unique test passphrase"}
    assert client.post("/api/v1/auth/register", json=credentials).status_code == 201
    result = client.post("/api/v1/auth/login", json=credentials)
    return {"Authorization": "Bearer " + result.json()["access_token"]}


def workspace(client, headers, name):
    client.headers.update(headers)
    project = client.post(BASE, json={"name": name}).json()["id"]
    url = f"{BASE}/{project}"
    conversation = client.post(url + "/conversations").json()["conversation_id"]
    doc = client.post(url + "/documents", files={"document": ("same.md", name.encode())})
    memory = client.post(url + "/memories", json={"content": name + " decision"})
    assert doc.status_code == 200 and memory.status_code == 201
    assert client.post(url + "/memories", json={"content": "Shared wording"}).status_code == 201
    return url, conversation, doc.json()["document_id"], memory.json()["id"]


@pytest.mark.parametrize("same_owner", [True, False])
def test_private_resources_and_prompt(public_client, same_owner):
    client = public_client
    alice = account(client, "alice")
    first, cid, doc, memory = workspace(client, alice, "PRIVATE_ALPHA")
    second_owner = alice if same_owner else account(client, "bob")
    second, second_cid, _, _ = workspace(client, second_owner, "VISIBLE_BETA")
    if not same_owner:
        assert client.get(first + "/memories").status_code == 404
        assert client.get(first + "/documents").status_code == 404
        assert client.get(first + "/conversations").status_code == 404
    assert client.get(second + "/memories").json()["total"] == 2
    assert client.get(second + "/memories/" + memory).status_code == 404
    assert client.patch(second + "/memories/" + memory, json={"content": "edit"}).status_code == 404
    assert client.delete(second + "/memories/" + memory).status_code == 404
    assert client.get(second + "/documents/" + doc).status_code == 404
    assert client.get(second + f"/documents/{doc}/versions").status_code == 404
    assert client.put(second + f"/documents/{doc}?expected_version=1",
                      files={"document": ("same.md", b"edit")}).status_code == 404
    assert client.delete(second + "/documents/" + doc).status_code == 404
    assert client.get(second + f"/conversations/{cid}/messages").status_code == 404
    assert client.delete(second + "/conversations/" + cid).status_code == 404

    provider = MagicMock()
    provider.generate_with_tools.return_value = LLMResponse(text="answer")
    provider.generate.return_value = '{"memories":[]}'
    with patch("app.api.chat.create_llm_provider", return_value=provider):
        result = client.post(second + "/chat", json={"conversation_id": second_cid, "message": "plan"})
    assert result.status_code == 200
    assert len(result.json()["sources"]) == 1
    prompt = str(provider.generate_with_tools.call_args.kwargs["messages"])
    assert "VISIBLE_BETA decision" in prompt and "same.md" in prompt
    assert "PRIVATE_ALPHA" not in prompt
    client.headers.update(alice)
    assert client.get(first + "/documents/" + doc).json()["content"] == "PRIVATE_ALPHA"
    assert client.get(first + "/memories/" + memory).json()["content"] == "PRIVATE_ALPHA decision"


def test_stale_index_and_unassigned_rows(client, db):
    db.add(Conversation(id="legacy"))
    db.add(Memory(id="old", content="legacy", memory_type="semantic", importance=3))
    db.commit()
    assert client.get("/conversations").json() == []
    assert client.get("/memories").json()["total"] == 0
    meta = {"memory_id": "old", "project_id": "test-project"}
    with patch("app.services.memory.retriever.search_memories", return_value={
        "metadatas": [[meta]], "distances": [[0.01]],
    }):
        assert not MemoryRetriever(db).retrieve("legacy")

    client.post("/documents", files={"document": ("same.md", b"current")})
    with patch("app.services.rag.retriever.search", return_value={
        "metadatas": [[{"version_id": "orphan", "project_id": "test-project", "chunk_id": 0}]],
        "documents": [["private"]], "distances": [[0.01]],
    }):
        assert not retrieve("plan", db)


def test_stream_and_saved_agent_run(public_client):
    from app.schemas.llm import ToolCall
    from app.services.agent.capabilities import MEMORY_TOOL_NAME, RAG_TOOL_NAME

    client = public_client
    alice = account(client, "alice")
    first, cid, _, _ = workspace(client, alice, "ALICE_ONLY")
    bob = account(client, "bobby")
    second, second_cid, _, _ = workspace(client, bob, "BOB_ONLY")
    task = {"conversation_id": second_cid, "message": "Show my decision"}
    provider = MagicMock()
    provider.generate.return_value = '{"memories":[]}'
    prompts = []

    async def stream(messages):
        prompts.append(str(messages))
        yield "Hello"

    provider.stream = stream
    with patch("app.api.chat.create_llm_provider", return_value=provider):
        result = client.post(second + "/chat/stream", json=task)
    assert result.text == "Hello"
    assert "BOB_ONLY decision" in prompts[0] and "ALICE_ONLY" not in prompts[0]

    provider.generate_with_tools.side_effect = [
        LLMResponse(tool_calls=[ToolCall(name=name, arguments={"query": "pilot"})])
        for name in (MEMORY_TOOL_NAME, RAG_TOOL_NAME)
    ] + [LLMResponse(text="done")]
    with patch("app.api.agent.create_llm_provider", return_value=provider):
        result = client.post(second + "/agent/run", json=task)
    assert result.status_code == 200
    assert result.json()["status"] == "completed"
    assert "observation" not in result.text
    prompt = str(provider.generate_with_tools.call_args.args[0])
    assert "BOB_ONLY decision" in prompt and "same.md" in prompt
    assert "ALICE_ONLY" not in prompt
    run = "/agent/runs/" + result.json()["execution_id"]
    assert client.get(second + run).json()["response"] == "done"
    assert len(client.get(second + f"/conversations/{second_cid}/runs").json()) == 1
    client.headers.update(alice)
    assert client.get(first + run).status_code == 404
    assert client.get(second + run).status_code == 404
    assert client.get(first + f"/conversations/{second_cid}/runs").status_code == 404
    client.headers.update(bob)
    assert client.delete(second + "/conversations/" + second_cid).status_code == 204
    assert client.get(second + run).status_code == 404


def test_all_workspace_operations_require_identity(public_client):
    from app.main import app
    import re

    for path, methods in app.openapi()["paths"].items():
        if not path.startswith(BASE):
            continue
        for method in methods:
            response = public_client.request(method, re.sub(r"\{[^}]+\}", "placeholder", path))
            assert response.status_code == 401, (method, path, response.text)
            assert response.headers["WWW-Authenticate"] == "Bearer"
    for legacy in ("/conversation", "/documents", "/chat", "/agent/run", "/memories"):
        assert public_client.post(legacy).status_code == 404
