from threading import Lock

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import NexusException
from app.logging.logger import logger
from app.models import Document, DocumentVersion
from app.models.workspace import new_id
from app.services.rag.chunker import chunk_text
from app.services.rag.embeddings import embed_documents
from app.services.rag.loader import load_document
from app.services.rag.vector_store import add_chunks, indexed_count, remove_versions

_write_lock = Lock()


def require_document(db, document_id):
    doc = db.scalar(select(Document).where(
        Document.project_id == db.info["project_id"], Document.id == document_id
    ).execution_options(populate_existing=True))
    if not doc:
        raise NexusException("DOCUMENT_NOT_FOUND", "Document not found.", 404)
    return doc


def get_version(db, doc, number):
    version = db.scalar(select(DocumentVersion).where(
        DocumentVersion.document_id == doc.id, DocumentVersion.version == number
    ))
    if not version:
        raise NexusException("VERSION_NOT_FOUND", "Document version not found.", 404)
    return version


def _parse(filename, content):
    if not filename.strip() or len(filename) > 255 or any(c in filename for c in ("/", "\\", "\x00")):
        raise NexusException("INVALID_DOCUMENT", "Supply a plain filename.", 422)
    if len(content) > settings.MAX_DOCUMENT_BYTES:
        raise NexusException("DOCUMENT_TOO_LARGE", "File exceeds the upload limit.", 413)
    try:
        text = load_document(filename, content)
    except ValueError as exc:
        raise NexusException("INVALID_DOCUMENT", "Upload a UTF-8 .txt or .md file.", 422) from exc
    chunks = chunk_text(text)
    if not chunks:
        raise NexusException("INVALID_DOCUMENT", "Document contains no readable text.", 422)
    if len(chunks) > settings.MAX_DOCUMENT_CHUNKS:
        raise NexusException("DOCUMENT_TOO_LARGE", "Split the document into smaller files.", 413)
    return text, chunks


def _check(db, name, text, document_id, expected_version):
    if document_id is None:
        doc = db.scalar(select(Document).where(
            Document.project_id == db.info["project_id"], Document.name == name
        ).execution_options(populate_existing=True))
        if doc is None:
            return None, False
    else:
        doc = require_document(db, document_id)
        if doc.name != name:
            raise NexusException("NAME_MISMATCH", "Use the existing filename.", 422)
    current = get_version(db, doc, doc.version)
    if current.content == text:
        return doc, True
    if document_id is None or doc.version != expected_version:
        raise NexusException("DOCUMENT_CONFLICT", "Use PUT with the current version.", 409)
    return doc, False


def _cleanup(project_id, ids):
    try:
        remove_versions(project_id, ids)
    except Exception:
        # SQL active-version filtering already excludes unreferenced vectors.
        logger.exception("document_vector_cleanup_failed")


def ingest_document(db: Session, filename: str, content: bytes, *,
                    document_id: str | None = None, expected_version: int | None = None):
    project_id = db.info["project_id"]
    text, chunks = _parse(filename, content)
    doc, same = _check(db, filename, text, document_id, expected_version)
    if same:
        return doc, len(chunks)

    version_id = new_id()
    try:
        embeddings = embed_documents(chunks)
        with _write_lock:
            doc, same = _check(db, filename, text, document_id, expected_version)
            if same:
                return doc, len(chunks)
            if doc is None:
                doc = Document(id=new_id(), name=filename, project_id=project_id, version=1)
                db.add(doc)
            else:
                doc.version += 1
            add_chunks(project_id, version_id, embeddings)
            if indexed_count(version_id) != len(chunks):
                raise RuntimeError("Incomplete index")
            db.flush()
            db.add(DocumentVersion(id=version_id, document_id=doc.id, version=doc.version,
                                   content=text, chunks=len(chunks)))
            db.commit()
            return doc, len(chunks)
    except NexusException:
        db.rollback()
        raise
    except Exception as exc:
        db.rollback()
        _cleanup(project_id, [version_id])
        logger.exception("document_indexing_failed")
        raise NexusException("DOCUMENT_INDEXING_FAILED", "Indexing failed. Retry the upload.", 503) from exc


def delete_document(db, document_id):
    with _write_lock:
        doc = require_document(db, document_id)
        versions = DocumentVersion.document_id == doc.id
        ids = list(db.scalars(select(DocumentVersion.id).where(versions)))
        db.execute(delete(DocumentVersion).where(versions))
        db.delete(doc)
        db.commit()
        _cleanup(db.info["project_id"], ids)
