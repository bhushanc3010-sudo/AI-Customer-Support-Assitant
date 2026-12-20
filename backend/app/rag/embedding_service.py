"""Embedding generation via Google Gemini API with deterministic local fallback."""

import hashlib
import math
import re
from google import genai
from google.genai import types

from app.config import get_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)
settings = get_settings()


def _local_hash_embedding(text: str, dim: int) -> list[float]:
    """Deterministic unit-normalized feature-hashing vector for offline/fallback use."""
    vec = [0.0] * dim
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    if not tokens:
        return vec

    for token in tokens:
        digest = hashlib.sha256(token.encode("utf-8")).digest()
        idx = int.from_bytes(digest[:4], "big") % dim
        sign = 1.0 if (digest[4] % 2 == 0) else -1.0
        vec[idx] += sign

    norm = math.sqrt(sum(v * v for v in vec))
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


class EmbeddingService:
    """Generates vector embeddings using Gemini embedding model with safe fallback."""

    def __init__(self, api_key: str | None = None, model: str | None = None, dim: int | None = None):
        self.api_key = (api_key if api_key is not None else settings.gemini_api_key).strip()
        self.model = model or settings.embedding_model
        self.dim = dim or settings.embedding_dimension
        self._client = genai.Client(api_key=self.api_key) if self.api_key else None

    def embed_text(self, text: str) -> list[float]:
        """Generate a normalized embedding vector for a single text string."""
        if self._client:
            try:
                result = self._client.models.embed_content(
                    model=self.model,
                    contents=text,
                    config=types.EmbedContentConfig(output_dimensionality=self.dim),
                )
                values = list(result.embeddings[0].values)
                if len(values) == self.dim:
                    return values
            except Exception as exc:
                logger.warning("Gemini embedding failed, using local fallback: %s", exc)

        return _local_hash_embedding(text, self.dim)
