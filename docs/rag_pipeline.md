# RAG Pipeline & Prompt Engineering

## Ingestion Pipeline
1. **Validation**: Accepts `.pdf`, `.txt`, `.md` up to `MAX_UPLOAD_SIZE_MB` (default 10 MB). Prevents duplicate active document names.
2. **Extraction**: Uses PyMuPDF (`fitz`) for PDFs and UTF-8 decoding for TXT/Markdown.
3. **Chunking**: Overlapping sliding window (`CHUNK_SIZE=800`, `CHUNK_OVERLAP=120`) preserving word boundaries.
4. **Embedding**: Uses `gemini-embedding-001` (`EMBEDDING_DIMENSION=768`) with a deterministic local fallback if offline/rate-limited.
5. **Storage**: Stores chunks and vectors in `knowledge_chunks` (`pgvector`).

## Retrieval & Prompt Injection Defense
- Queries are embedded and matched using cosine similarity (`<=>`) filtered by `SIMILARITY_THRESHOLD`.
- Only `PROCESSED` documents are searched (`INACTIVE` documents are excluded).
- Retrieved chunks and customer messages are wrapped in `<UNTRUSTED_KNOWLEDGE_CONTEXT>` and `<CUSTOMER_MESSAGE>` delimiters; Gemini outputs are strictly validated with `AIResponseSchema` (Pydantic).
