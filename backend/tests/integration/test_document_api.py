from unittest.mock import patch

import pytest

from app.core.config import settings
from app.services.rag.vector_store import collection


def upload(client, data, name="plan.md"):
    return client.post("/documents", files={"document": (name, data)})


@pytest.mark.parametrize("name,data", [
    ("plan.md", b""),
    ("plan.txt", b"  \n"),
    ("plan.pdf", b"unsupported"),
    ("plan.md", b"\xff"),
])
def test_bad_document(client, name, data):
    with patch("app.services.rag.service.embed_documents") as embed:
        response = upload(client, data, name)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "INVALID_DOCUMENT"
    embed.assert_not_called()


@pytest.mark.parametrize("limit,value,data", [
    ("MAX_DOCUMENT_BYTES", 16, b"x" * 17),
    ("MAX_DOCUMENT_CHUNKS", 1, b"x" * 1500),
])
def test_limits_before_embedding(client, monkeypatch, limit, value, data):
    monkeypatch.setattr(settings, limit, value)
    with patch("app.services.rag.service.embed_documents") as embed:
        response = upload(client, data)
    assert response.status_code == 413
    embed.assert_not_called()


def test_retry_and_conflict_preserve_original(client):
    data = b"original" * 200
    first = upload(client, data)
    assert first.status_code == 200
    assert first.json()["chunks"] > 1
    before = collection.get()
    with patch("app.services.rag.service.embed_documents") as embed:
        assert upload(client, data).json() == first.json()
        conflict = upload(client, b"changed")
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "DOCUMENT_CONFLICT"
    embed.assert_not_called()
    assert collection.get()["documents"] == before["documents"]


@pytest.mark.parametrize("call", ["embed_documents", "add_chunks"])
def test_failed_indexing_can_be_retried(client, call):
    with patch(f"app.services.rag.service.{call}", side_effect=RuntimeError("internal")):
        response = upload(client, b"pilot")
    assert response.status_code == 503
    assert "internal" not in response.text
    assert collection.count() == 0
    assert upload(client, b"pilot").status_code == 200
    assert collection.count() == 1


def test_version_lifecycle(client, db):
    from app.services.rag.retriever import retrieve

    first = upload(client, b"initial").json()
    url = "/documents/" + first["document_id"]
    assert client.get("/documents").json()[0]["id"] == first["document_id"]
    files = {"document": ("plan.md", b"revision")}
    with patch("app.services.rag.service.add_chunks", side_effect=RuntimeError):
        assert client.put(url + "?expected_version=1", files=files).status_code == 503
    assert retrieve("plan", db)[0]["content"] == "initial"
    assert client.put(url + "?expected_version=1", files=files).json()["version"] == 2
    assert client.get(url).json()["content"] == "revision"
    assert client.get(url + "?version=1").json()["content"] == "initial"
    assert [r["version"] for r in client.get(url + "/versions").json()] == [2, 1]
    assert client.put(url + "?expected_version=1", files={"document": ("plan.md", b"stale")}).status_code == 409
    assert [r["content"] for r in retrieve("plan", db)] == ["revision"]
    assert client.delete(url).status_code == 204
    assert client.get(url).status_code == 404
    assert not retrieve("plan", db)
    assert collection.count() == 0
