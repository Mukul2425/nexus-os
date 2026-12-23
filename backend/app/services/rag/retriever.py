from time import perf_counter

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.logging.context import get_request_id
from app.logging.logger import logger
from app.models import Document, DocumentVersion
from app.services.rag.chunker import chunk_text
from app.services.rag.embeddings import embed_text
from app.services.rag.vector_store import search


def retrieve(question: str, db: Session, top_k: int = 5) -> list[dict]:
    start = perf_counter()
    project_id = db.info["project_id"]
    active = (select(DocumentVersion.id)
              .join(Document, DocumentVersion.document_id == Document.id)
              .where(Document.project_id == project_id, Document.version == DocumentVersion.version))
    version_ids = list(db.scalars(active))
    if not version_ids:
        return []

    results = search(embed_text(question), top_k, project_id, version_ids)
    metadata = results["metadatas"][0]
    hits = [m["version_id"] for m in metadata
            if m and m.get("version_id") and m.get("project_id") == project_id]
    # Recheck ownership and version after search. Never use index text in a prompt.
    rows = db.execute(select(DocumentVersion, Document.name)
                      .join(Document, DocumentVersion.document_id == Document.id)
                      .where(DocumentVersion.id.in_(hits), Document.project_id == project_id,
                             Document.version == DocumentVersion.version))
    sources = {v.id: (v, name, chunk_text(v.content)) for v, name in rows}
    retrieved = []
    for item, distance in zip(metadata, results["distances"][0]):
        if not item or item.get("project_id") != project_id or item.get("version_id") not in sources:
            continue
        version, name, chunks = sources[item["version_id"]]
        index = item.get("chunk_id")
        if not isinstance(index, int) or not 0 <= index < len(chunks):
            continue
        retrieved.append({
            "content": chunks[index], "document": name, "document_id": version.document_id,
            "version": version.version, "chunk_id": index, "distance": distance,
        })
    logger.info("rag_retrieval_complete request_id=%s hits=%d latency=%.3fs",
                get_request_id(), len(retrieved), perf_counter() - start)
    return retrieved
