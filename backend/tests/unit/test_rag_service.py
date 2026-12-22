from unittest.mock import patch

import pytest

from app.core.exceptions import NexusException
from app.services.rag.service import ingest_document
from app.services.rag.vector_store import chunk_ids


def test_ingest_document():
    text = "Nexus uses Gemini."
    stored = {chunk_ids("nexus.txt", 1)[0]: text}
    with (
        patch("app.services.rag.service.indexed_chunks", side_effect=[{}, {}, stored]),
        patch("app.services.rag.service.embed_documents", return_value=[[0.1, 0.2, 0.3]]),
        patch("app.services.rag.service.add_chunks") as add,
    ):
        result = ingest_document("nexus.txt", text.encode())
    assert result == {"document": "nexus.txt", "chunks": 1}
    add.assert_called_once_with(
        chunks=[text], embeddings=[[0.1, 0.2, 0.3]], document_name="nexus.txt"
    )


def test_concurrent_upload_during_embedding():
    other = {chunk_ids("nexus.txt", 1)[0]: "first writer"}
    with (
        patch("app.services.rag.service.indexed_chunks", side_effect=[{}, other]),
        patch("app.services.rag.service.add_chunks") as add,
        pytest.raises(NexusException) as error,
    ):
        ingest_document("nexus.txt", b"second writer")
    assert error.value.status_code == 409
    add.assert_not_called()


def test_silent_index_failure_is_detected():
    with (
        patch("app.services.rag.service.add_chunks"),
        pytest.raises(NexusException) as error,
    ):
        ingest_document("nexus.txt", b"no write")
    assert error.value.status_code == 503
