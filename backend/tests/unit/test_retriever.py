from unittest.mock import patch

from app.services.rag.retriever import retrieve
from app.services.rag.service import ingest_document


def test_retrieve_returns_chunks(db):
    doc, _ = ingest_document(db, "nexus.txt", b"Nexus uses Gemini." * 60)
    results = retrieve("What is Nexus?", db=db, top_k=2)
    assert len(results) == 2
    assert {r["chunk_id"] for r in results} == {0, 1}
    assert all(r["document_id"] == doc.id and r["document"] == "nexus.txt" for r in results)
    assert all(r["distance"] == 0 for r in results)
    assert all("Nexus uses Gemini." in r["content"] for r in results)


def test_retrieve_returns_empty_when_no_documents(db):
    with patch("app.services.rag.retriever.embed_text") as embed:
        assert retrieve("Something unknown", db=db) == []
    embed.assert_not_called()
