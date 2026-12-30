from types import SimpleNamespace

import pytest

from app.services.rag import embeddings


def test_deduplication_and_order(monkeypatch):
    calls = []

    def embed(*, contents, model):
        calls.append(contents)
        return SimpleNamespace(embeddings=[SimpleNamespace(values=[float(t)]) for t in contents])

    monkeypatch.setattr(embeddings.client.models, "embed_content", embed)
    texts = list(map(str, range(128))) + ["93", "0"]
    assert embeddings.embed_documents([]) == []
    assert embeddings.embed_documents(texts) == [[float(t)] for t in texts]
    assert len(calls) == 8
    assert embeddings.embed_text("93") == [93.0]
    assert len(calls) == 9


@pytest.mark.parametrize("rows", [[], [[1]], [[1], []], [[1], [2, 3]], [[1], [float("nan")]]])
def test_reject_bad_vectors(monkeypatch, rows):
    monkeypatch.setattr(embeddings.client.models, "embed_content", lambda **kw: SimpleNamespace(
        embeddings=[SimpleNamespace(values=row) for row in rows]))
    with pytest.raises(ValueError):
        embeddings.embed_documents(["a", "b"])
