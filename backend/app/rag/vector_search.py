"""Vector similarity search over knowledge_chunks (pgvector + portable fallback)."""

import math
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.knowledge import KnowledgeChunk, KnowledgeDocument

settings = get_settings()


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def search_similar_chunks(
    db: Session,
    query_embedding: list[float],
    top_k: int = 4,
    similarity_threshold: float | None = None,
) -> list[dict]:
    """Retrieve top-k active knowledge chunks above the similarity threshold."""
    threshold = (
        similarity_threshold
        if similarity_threshold is not None
        else settings.similarity_threshold
    )

    if db.bind and db.bind.dialect.name == "postgresql":
        vector_literal = "[" + ",".join(f"{v:.8f}" for v in query_embedding) + "]"
        sql = text(
            """
            SELECT
                kc.chunk_id,
                kc.document_id,
                kd.document_name,
                kc.chunk_index,
                kc.chunk_content,
                1 - (kc.embedding <=> CAST(:qvec AS vector)) AS similarity
            FROM knowledge_chunks kc
            JOIN knowledge_documents kd ON kd.document_id = kc.document_id
            WHERE kd.document_status = 'PROCESSED'
              AND (1 - (kc.embedding <=> CAST(:qvec AS vector))) >= :threshold
            ORDER BY kc.embedding <=> CAST(:qvec AS vector)
            LIMIT :top_k
            """
        )
        rows = db.execute(
            sql,
            {"qvec": vector_literal, "threshold": threshold, "top_k": top_k},
        ).mappings()
        return [dict(r) for r in rows]

    # Portable fallback for non-PostgreSQL test databases
    rows = (
        db.query(KnowledgeChunk, KnowledgeDocument.document_name)
        .join(KnowledgeDocument, KnowledgeDocument.document_id == KnowledgeChunk.document_id)
        .filter(KnowledgeDocument.document_status == "PROCESSED")
        .all()
    )
    scored: list[dict] = []
    for chunk, doc_name in rows:
        sim = _cosine_similarity(query_embedding, chunk.embedding)
        if sim >= threshold:
            scored.append(
                {
                    "chunk_id": chunk.chunk_id,
                    "document_id": chunk.document_id,
                    "document_name": doc_name,
                    "chunk_index": chunk.chunk_index,
                    "chunk_content": chunk.chunk_content,
                    "similarity": sim,
                }
            )
    scored.sort(key=lambda item: item["similarity"], reverse=True)
    return scored[:top_k]
