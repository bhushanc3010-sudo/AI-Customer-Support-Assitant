"""RAG pipeline tests: TXT/PDF extraction, chunking, embedding, retrieval, and deactivation."""

import pymupdf
import pytest

from app.rag.document_loader import DocumentValidationError, extract_text_from_bytes
from app.rag.embedding_service import EmbeddingService
from app.rag.retrieval_pipeline import (
    deactivate_document,
    ingest_document,
    retrieve_context,
)
from app.rag.text_chunker import chunk_text


def test_txt_extraction_and_chunking():
    text = extract_text_from_bytes("policy.txt", b"Refunds are allowed within 14 days. " * 40)
    chunks = chunk_text(text, chunk_size=200, chunk_overlap=40)
    assert len(chunks) > 1
    assert all(len(c) <= 200 for c in chunks)


def test_pdf_extraction_via_pymupdf():
    pdf = pymupdf.open()
    page = pdf.new_page()
    page.insert_text((72, 72), "Reset your password using the Forgot Password link.")
    pdf_bytes = pdf.tobytes()
    pdf.close()

    extracted = extract_text_from_bytes("guide.pdf", pdf_bytes)
    assert "Forgot Password" in extracted


def test_invalid_file_type_rejected():
    with pytest.raises(DocumentValidationError):
        extract_text_from_bytes("malware.exe", b"MZ...")


def test_ingest_retrieve_and_deactivate(db_session, seeded_users):
    embedder = EmbeddingService(api_key="", dim=64)
    admin = seeded_users["admin"]

    doc = ingest_document(
        db=db_session,
        filename="billing.txt",
        content=b"Customers may request a full refund within 14 days of purchase.",
        uploaded_by=admin.user_id,
        embedding_service=embedder,
    )
    assert doc.document_status == "PROCESSED"

    # Duplicate upload should be blocked
    with pytest.raises(DocumentValidationError):
        ingest_document(
            db=db_session,
            filename="billing.txt",
            content=b"Duplicate content",
            uploaded_by=admin.user_id,
            embedding_service=embedder,
        )

    hits = retrieve_context(
        db_session,
        "How do I get a refund within 14 days?",
        top_k=3,
        embedding_service=embedder,
    )
    assert len(hits) >= 1
    assert hits[0]["document_name"] == "billing.txt"

    # Deactivating excludes chunks from retrieval
    deactivate_document(db_session, doc.document_id)
    hits_after = retrieve_context(
        db_session,
        "How do I get a refund within 14 days?",
        top_k=3,
        embedding_service=embedder,
    )
    assert hits_after == []
