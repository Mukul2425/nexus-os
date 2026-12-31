import chromadb

from app.core.config import settings

client = chromadb.PersistentClient(path=settings.CHROMA_PATH)
collection = client.get_or_create_collection(name="nexus_documents")


def add_chunks(project_id: str, version_id: str, embeddings: list[list[float]]):
    # Only SQL supplies text. Vectors reference immutable document versions.
    ids = [f"{version_id}-{i}" for i in range(len(embeddings))]
    collection.add(
        ids=ids,
        embeddings=embeddings,
        metadatas=[
            {"project_id": project_id, "version_id": version_id, "chunk_id": i}
            for i in range(len(embeddings))
        ],
    )


def indexed_count(version_id: str):
    return len(collection.get(where={"version_id": version_id}, include=[])["ids"])


def remove_versions(project_id: str, versions: list[str]):
    if versions:
        collection.delete(where=_scope(project_id, versions))


def _scope(project_id, versions):
    return {"$and": [{"project_id": project_id}, {"version_id": {"$in": versions}}]}


def search(embedding: list[float], top_k: int, project_id: str, versions: list[str]):
    return collection.query(
        query_embeddings=[embedding],
        n_results=top_k,
        where=_scope(project_id, versions),
    )
