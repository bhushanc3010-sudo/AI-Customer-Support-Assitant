"""Configurable overlapping text chunker for RAG ingestion."""

from app.config import get_settings

settings = get_settings()


def chunk_text(
    text: str,
    chunk_size: int | None = None,
    chunk_overlap: int | None = None,
) -> list[str]:
    """Split cleaned text into overlapping chunks preserving word boundaries where possible."""
    size = chunk_size or settings.chunk_size
    overlap = chunk_overlap if chunk_overlap is not None else settings.chunk_overlap

    if size <= 0:
        raise ValueError("chunk_size must be positive.")
    if overlap < 0 or overlap >= size:
        raise ValueError("chunk_overlap must be >= 0 and < chunk_size.")

    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= size:
        return [cleaned]

    chunks: list[str] = []
    start = 0
    step = size - overlap

    while start < len(cleaned):
        end = min(start + size, len(cleaned))
        if end < len(cleaned):
            # Try to break at a whitespace boundary near the end of the window
            boundary = cleaned.rfind(" ", start + step // 2, end)
            if boundary > start:
                end = boundary

        piece = cleaned[start:end].strip()
        if piece:
            chunks.append(piece)

        if end >= len(cleaned):
            break
        start = max(end - overlap, start + 1)

    return chunks
