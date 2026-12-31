import chromadb

from app.core.config import settings
from app.services.rag.embeddings import embed_text

client = chromadb.PersistentClient(path=settings.CHROMA_PATH)
collection = client.get_or_create_collection(name="nexus_memories")


def add_memory(memory_id: str, content: str, memory_type: str, importance: int, *, project_id: str):
    collection.upsert(
        ids=[f"{project_id}:{memory_id}"],
        embeddings=[embed_text(content)],
        metadatas=[{
            "project_id": project_id,
            "memory_id": memory_id,
            "memory_type": memory_type,
            "importance": importance,
        }],
    )


update_memory = add_memory


def delete_memory(memory_id: str, *, project_id: str):
    collection.delete(ids=[f"{project_id}:{memory_id}"])


def search_memories(query: str, *, project_id: str, top_k: int = 5):
    return collection.query(
        query_embeddings=[embed_text(query)],
        n_results=top_k,
        where={"project_id": project_id},
        include=["metadatas", "distances"],
    )
