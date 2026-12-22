from threading import Lock

from app.core.config import settings
from app.core.exceptions import NexusException
from app.logging.logger import logger
from app.services.rag.chunker import chunk_text
from app.services.rag.embeddings import embed_documents
from app.services.rag.loader import load_document
from app.services.rag.vector_store import add_chunks, chunk_ids, indexed_chunks

# Serialize the check and write for the current single-process Chroma store.
# Expensive embedding calls stay outside the lock.
_write_lock = Lock()


def _already_indexed(filename: str, expected: dict[str, str]) -> bool:
    stored = indexed_chunks(filename)
    if stored and stored != expected:
        raise NexusException(
            "DOCUMENT_CONFLICT",
            "A different document already uses this filename. Choose a new name.",
            409,
        )
    return bool(stored)


def ingest_document(filename: str, content: bytes) -> dict:
    if len(content) > settings.MAX_DOCUMENT_BYTES:
        raise NexusException(
            "DOCUMENT_TOO_LARGE",
            f"Upload at most {settings.MAX_DOCUMENT_BYTES} bytes.",
            413,
        )
    try:
        text = load_document(filename, content)
    except ValueError as exc:
        raise NexusException(
            "INVALID_DOCUMENT", "Upload a UTF-8 .txt or .md file.", 422
        ) from exc

    chunks = chunk_text(text)
    if not chunks:
        raise NexusException("INVALID_DOCUMENT", "Document contains no readable text.", 422)
    if len(chunks) > settings.MAX_DOCUMENT_CHUNKS:
        raise NexusException(
            "DOCUMENT_TOO_LARGE",
            f"Split the file into documents of at most {settings.MAX_DOCUMENT_CHUNKS} chunks.",
            413,
        )

    result = {"document": filename, "chunks": len(chunks)}
    expected = dict(zip(chunk_ids(filename, len(chunks)), chunks, strict=True))
    try:
        if _already_indexed(filename, expected):
            return result
        embeddings = embed_documents(chunks)
        with _write_lock:
            # Another request may have finished while this one embedded.
            if not _already_indexed(filename, expected):
                add_chunks(chunks=chunks, embeddings=embeddings, document_name=filename)
                if not _already_indexed(filename, expected):
                    raise RuntimeError("Document missing after insertion")
    except NexusException:
        raise
    except Exception as exc:
        logger.exception("document_indexing_failed")
        raise NexusException(
            "DOCUMENT_INDEXING_FAILED", "Document indexing failed. Retry the upload.", 503
        ) from exc
    return result
