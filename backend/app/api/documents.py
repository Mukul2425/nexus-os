from fastapi import APIRouter, File, UploadFile

from app.core.config import settings
from app.schemas.document import DocumentUploadResponse
from app.services.rag.service import ingest_document

router = APIRouter()


@router.post("/documents", response_model=DocumentUploadResponse)
def upload_document(document: UploadFile = File(...)):
    # FastAPI runs synchronous handlers in a worker thread. Embedding and
    # Chroma calls are blocking, and the multipart file may be spooled to disk.
    return ingest_document(
        filename=document.filename or "",
        content=document.file.read(settings.MAX_DOCUMENT_BYTES + 1),
    )
