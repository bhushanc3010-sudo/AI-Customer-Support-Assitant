"""Knowledge base management router (ADMIN only)."""

import uuid
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.knowledge import KnowledgeDocument
from app.models.user import User
from app.rag.document_loader import DocumentValidationError
from app.rag.retrieval_pipeline import deactivate_document, ingest_document, reprocess_document
from app.repositories import audit_repo
from app.schemas.knowledge import KnowledgeDocumentOut
from app.security import require_roles

router = APIRouter(prefix="/knowledge", tags=["Knowledge Base (RAG)"])


@router.post("/upload", response_model=KnowledgeDocumentOut, status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> KnowledgeDocumentOut:
    """Upload, extract, chunk, and embed a PDF, TXT, or Markdown document."""
    content = await file.read()
    try:
        doc = ingest_document(
            db=db,
            filename=file.filename or "document.txt",
            content=content,
            uploaded_by=current_user.user_id,
        )
    except DocumentValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    audit_repo.write_audit_log(
        db=db,
        user_id=current_user.user_id,
        action="KNOWLEDGE_UPLOADED",
        entity_type="KNOWLEDGE_DOCUMENT",
        entity_id=str(doc.document_id),
        details={"document_name": doc.document_name},
    )
    return KnowledgeDocumentOut.model_validate(doc)


@router.get("/documents", response_model=list[KnowledgeDocumentOut])
def list_documents(
    _: User = Depends(require_roles("ADMIN", "AGENT")),
    db: Session = Depends(get_db),
) -> list[KnowledgeDocumentOut]:
    docs = db.query(KnowledgeDocument).order_by(KnowledgeDocument.created_at.desc()).all()
    return [KnowledgeDocumentOut.model_validate(d) for d in docs]


@router.post("/documents/{document_id}/reprocess", response_model=KnowledgeDocumentOut)
def reprocess(
    document_id: uuid.UUID,
    _: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> KnowledgeDocumentOut:
    try:
        doc = reprocess_document(db, document_id)
        return KnowledgeDocumentOut.model_validate(doc)
    except DocumentValidationError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post("/documents/{document_id}/deactivate", response_model=KnowledgeDocumentOut)
def deactivate(
    document_id: uuid.UUID,
    _: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> KnowledgeDocumentOut:
    try:
        doc = deactivate_document(db, document_id)
        return KnowledgeDocumentOut.model_validate(doc)
    except DocumentValidationError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
