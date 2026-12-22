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
