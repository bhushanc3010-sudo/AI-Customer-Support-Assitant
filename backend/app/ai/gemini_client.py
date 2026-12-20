"""Google Gemini API client with rate-limit handling and structured JSON output."""

from google import genai
from google.genai import types

from app.ai.prompt_templates import SYSTEM_INSTRUCTION
from app.config import get_settings
from app.utils.logger import get_logger

logger = get_logger(__name__)
settings = get_settings()


class GeminiServiceError(Exception):
    """Raised when Gemini API fails or hits rate limits."""


class GeminiClient:
    """Wrapper around the official google-genai SDK."""

    def __init__(self, api_key: str | None = None, model: str | None = None):
        self.api_key = (api_key if api_key is not None else settings.gemini_api_key).strip()
        self.model = model or settings.gemini_model
        self._client = genai.Client(api_key=self.api_key) if self.api_key else None

    def generate_structured_json(self, prompt: str) -> str:
        """Call Gemini and return raw JSON text, handling rate limits and API errors."""
        if not self._client:
            raise GeminiServiceError("GEMINI_API_KEY is not configured.")

        try:
            response = self._client.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_INSTRUCTION,
                    temperature=0.2,
                    response_mime_type="application/json",
                ),
            )
            if not response.text:
                raise GeminiServiceError("Gemini returned an empty response.")
            return response.text
        except GeminiServiceError:
            raise
        except Exception as exc:
            msg = str(exc)
            logger.error("Gemini API call failed: %s", msg)
            if "429" in msg or "RESOURCE_EXHAUSTED" in msg or "quota" in msg.lower():
                raise GeminiServiceError(
                    "Gemini API rate limit reached. Please wait a moment and try again."
                ) from exc
            raise GeminiServiceError(f"Gemini API error: {msg}") from exc
