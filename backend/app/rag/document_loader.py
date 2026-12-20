"""Document validation and text extraction for PDF, TXT, and Markdown files."""

from pathlib import Path
import re
import pymupdf

from app.config import get_settings

ALLOWED_EXTENSIONS = {".pdf", ".txt", ".md"}
settings = get_settings()


class DocumentValidationError(ValueError):
    """Raised when an uploaded document fails type, size, or extraction checks."""


def validate_file_upload(filename: str, size_bytes: int) -> str:
    """Validate file extension and size; return normalized extension."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise DocumentValidationError(
            f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_EXTENSIONS))}."
        )
    max_bytes = settings.max_upload_size_mb * 1024 * 1024
    if size_bytes <= 0 or size_bytes > max_bytes:
        raise DocumentValidationError(
            f"File size must be between 1 byte and {settings.max_upload_size_mb} MB."
        )
    return ext


def clean_text(raw_text: str) -> str:
    """Normalize whitespace and strip null bytes from extracted text."""
    text = raw_text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_text_from_bytes(filename: str, content: bytes) -> str:
    """Extract and clean text from PDF, TXT, or Markdown bytes."""
    ext = validate_file_upload(filename, len(content))

    if ext == ".pdf":
        try:
            doc = pymupdf.open(stream=content, filetype="pdf")
            pages = [page.get_text("text") for page in doc]
            doc.close()
            extracted = "\n".join(pages)
        except Exception as exc:
            raise DocumentValidationError(f"Failed to parse PDF '{filename}': {exc}") from exc
    else:
        try:
            extracted = content.decode("utf-8")
        except UnicodeDecodeError:
            extracted = content.decode("latin-1", errors="ignore")

    cleaned = clean_text(extracted)
    if not cleaned:
        raise DocumentValidationError(f"No readable text found in '{filename}'.")
    return cleaned
