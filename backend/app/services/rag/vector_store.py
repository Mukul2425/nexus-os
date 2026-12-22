import hashlib

import chromadb

from app.core.config import settings


client = chromadb.PersistentClient(
    path=settings.CHROMA_PATH
)

collection = client.get_or_create_collection(
    name="nexus_documents"
)


def _document_id(document_name: str) -> str:
    return hashlib.sha256(
        document_name.encode("utf-8")
    ).hexdigest()[:16]


def indexed_chunks(document_name: str) -> dict[str, str]:
    stored = collection.get(
        where={"document_id": _document_id(document_name)},
        include=["documents"],
    )
    return dict(zip(stored["ids"], stored["documents"], strict=True))


def chunk_ids(document_name: str, count: int) -> list[str]:
    document_id = _document_id(document_name)
    return [f"{document_id}-{index}" for index in range(count)]


def add_chunks(
    chunks: list[str],
    embeddings: list[list[float]],
    document_name: str,
):
    document_id = _document_id(document_name)

    ids = chunk_ids(document_name, len(chunks))

    collection.add(
        ids=ids,
        documents=chunks,
        embeddings=embeddings,
        metadatas=[
            {
                "document": document_name,
                "document_id": document_id,
                "chunk_id": index,
            }
            for index in range(len(chunks))
        ],
    )


def search(
    embedding: list[float],
    top_k: int = 5,
):
    return collection.query(
        query_embeddings=[embedding],
        n_results=top_k,
    )