from pydantic import BaseModel


class DocumentUploadResponse(BaseModel):

    document: str
    chunks: int
    document_id: str
    version: int
