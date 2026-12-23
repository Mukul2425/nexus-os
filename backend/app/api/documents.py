from datetime import datetime

from fastapi import APIRouter, Query, UploadFile
from pydantic import BaseModel
from sqlalchemy import select

from app.api.auth import Database
from app.core.config import settings
from app.models import Document, DocumentVersion
from app.schemas.document import DocumentUploadResponse
from app.services.rag.service import delete_document, get_version, ingest_document, require_document

router = APIRouter(prefix="/documents", tags=["Documents"])


class Summary(BaseModel):
    id: str
    name: str
    version: int
    created_at: datetime


class Revision(BaseModel):
    id: str
    version: int
    chunks: int
    created_at: datetime


class Source(Revision):
    content: str


def _upload(db, file, **options):
    doc, count = ingest_document(db, file.filename or "",
                                 file.file.read(settings.MAX_DOCUMENT_BYTES + 1), **options)
    return DocumentUploadResponse(document=doc.name, document_id=doc.id,
                                  version=doc.version, chunks=count)


@router.post("", response_model=DocumentUploadResponse)
def upload_document(document: UploadFile, db: Database):
    return _upload(db, document)


@router.put("/{document_id}", response_model=DocumentUploadResponse)
def replace_document(document_id: str, document: UploadFile, db: Database,
                     expected_version: int = Query(ge=1)):
    return _upload(db, document, document_id=document_id, expected_version=expected_version)


@router.get("", response_model=list[Summary])
def list_documents(db: Database):
    return db.scalars(select(Document).where(Document.project_id == db.info["project_id"])
                      .order_by(Document.name)).all()


@router.get("/{document_id}/versions", response_model=list[Revision])
def revisions(document_id: str, db: Database):
    doc = require_document(db, document_id)
    return db.scalars(select(DocumentVersion).where(DocumentVersion.document_id == doc.id)
                      .order_by(DocumentVersion.version.desc())).all()


@router.get("/{document_id}", response_model=Source)
def read_document(document_id: str, db: Database, version: int | None = Query(None, ge=1)):
    doc = require_document(db, document_id)
    return get_version(db, doc, version or doc.version)


@router.delete("/{document_id}", status_code=204)
def remove_document(document_id: str, db: Database):
    delete_document(db, document_id)


@router.get("/{document_id}/versions/{version}/chunks/{chunk_id}")
def read_chunk(document_id: str, version: int, chunk_id: int, db: Database):
    from app.core.exceptions import NexusException
    from app.services.rag.chunker import chunk_text

    row = get_version(db, require_document(db, document_id), version)
    chunks = chunk_text(row.content)
    if not 0 <= chunk_id < len(chunks):
        raise NexusException("CHUNK_NOT_FOUND", "Passage unavailable.", 404)
    return {"content": chunks[chunk_id]}
