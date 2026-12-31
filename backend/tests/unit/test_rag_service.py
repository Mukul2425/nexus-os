from unittest.mock import patch

import pytest

from app.core.exceptions import NexusException
from app.models import Document
from app.services.rag.service import ingest_document
from app.services.rag.vector_store import collection


def test_ingest_document(db):
    with patch("app.services.rag.service.embed_documents", return_value=[[0.1, 0.2, 0.3]]) as embed:
        document, count = ingest_document(db, "nexus.txt", b"Nexus uses Gemini.")
    assert (document.name, document.version, count) == ("nexus.txt", 1, 1)
    assert collection.count() == 1
    embed.assert_called_once_with(["Nexus uses Gemini."])


def test_concurrent_upload_during_embedding(db):
    def concurrent_write(chunks):
        with patch("app.services.rag.service.embed_documents", return_value=[[0.1, 0.2, 0.3]]):
            ingest_document(db, "nexus.txt", b"first writer")
        return [[0.1, 0.2, 0.3]]

    with (
        patch("app.services.rag.service.embed_documents", side_effect=concurrent_write),
        pytest.raises(NexusException) as error,
    ):
        ingest_document(db, "nexus.txt", b"second writer")
    assert error.value.status_code == 409
    assert collection.count() == 1


def test_silent_index_failure_is_detected(db):
    with (
        patch("app.services.rag.service.add_chunks"),
        pytest.raises(NexusException) as error,
    ):
        ingest_document(db, "nexus.txt", b"no write")
    assert error.value.status_code == 503
    assert not db.query(Document).count()
