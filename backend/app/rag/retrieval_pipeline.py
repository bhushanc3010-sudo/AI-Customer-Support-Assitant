"""End-to-end RAG ingestion, duplicate prevention, reprocessing, and retrieval."""

from datetime import datetime, timezone
from pathlib import Path
import uuid
from sqlalchemy.orm import Session

from app.models.knowledge import KnowledgeChunk, KnowledgeDocument
from app.rag.document_loader import DocumentValidationError, extract_text_from_bytes
from app.rag.embedding_service import EmbeddingService
from app.rag.text_chunker import chunk_text
from app.rag.vector_search import search_similar_chunks

UPLOAD_DIR = Path(__file__).resolve().parents[3] / "knowledge_base" / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def ingest_document(
    db: Session,
    filename: str,
    content: bytes,
    uploaded_by: uuid.UUID,
    embedding_service: EmbeddingService | None = None,
) -> KnowledgeDocument:
    """Validate, extract, chunk, embed, and store a knowledge document."""
    existing = (
        db.query(KnowledgeDocument)
        .filter(
            KnowledgeDocument.document_name == filename,
            KnowledgeDocument.document_status != "INACTIVE",
        )
        .first()
    )
    if existing:
        raise DocumentValidationError(
            f"Document '{filename}' already exists. Deactivate or reprocess it instead."
        )

    cleaned_text = extract_text_from_bytes(filename, content)
    ext = Path(filename).suffix.lower().lstrip(".")

    safe_name = f"{uuid.uuid4()}_{Path(filename).name}"
    dest_path = UPLOAD_DIR / safe_name
    dest_path.write_bytes(content)

    doc = KnowledgeDocument(
        document_name=Path(filename).name,
        file_type=ext,
        file_path=str(dest_path),
        document_status="PENDING",
        uploaded_by=uploaded_by,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    return _process_document_text(db, doc, cleaned_text, embedding_service)


def _process_document_text(
    db: Session,
    doc: KnowledgeDocument,
    cleaned_text: str,
    embedding_service: EmbeddingService | None = None,
) -> KnowledgeDocument:
    embedder = embedding_service or EmbeddingService()
    chunks = chunk_text(cleaned_text)

    # Clear previous chunks if reprocessing
    db.query(KnowledgeChunk).filter(KnowledgeChunk.document_id == doc.document_id).delete()

    for idx, piece in enumerate(chunks):
        vector = embedder.embed_text(piece)
        db.add(
            KnowledgeChunk(
                document_id=doc.document_id,
                chunk_content=piece,
                chunk_index=idx,
                embedding=vector,
                chunk_metadata={"document_name": doc.document_name, "chunk_index": idx},
            )
        )

    doc.document_status = "PROCESSED"
    doc.processed_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(doc)
    return doc


def reprocess_document(
    db: Session,
    document_id: uuid.UUID,
    embedding_service: EmbeddingService | None = None,
) -> KnowledgeDocument:
    """Re-extract and re-embed an existing knowledge document."""
    doc = db.query(KnowledgeDocument).filter(KnowledgeDocument.document_id == document_id).first()
    if not doc:
        raise DocumentValidationError("Knowledge document not found.")

    path = Path(doc.file_path)
    if not path.exists():
        raise DocumentValidationError("Original uploaded file is missing on disk.")

    cleaned_text = extract_text_from_bytes(doc.document_name, path.read_bytes())
    return _process_document_text(db, doc, cleaned_text, embedding_service)


def deactivate_document(db: Session, document_id: uuid.UUID) -> KnowledgeDocument:
    """Mark a knowledge document INACTIVE so its chunks are excluded from RAG retrieval."""
    doc = db.query(KnowledgeDocument).filter(KnowledgeDocument.document_id == document_id).first()
    if not doc:
        raise DocumentValidationError("Knowledge document not found.")
    doc.document_status = "INACTIVE"
    db.commit()
    db.refresh(doc)
    return doc


def retrieve_context(
    db: Session,
    query: str,
    top_k: int = 4,
    embedding_service: EmbeddingService | None = None,
) -> list[dict]:
    """Embed customer query and retrieve top-k matching knowledge chunks."""
    embedder = embedding_service or EmbeddingService()
    query_vec = embedder.embed_text(query)
    return search_similar_chunks(db, query_vec, top_k=top_k)
