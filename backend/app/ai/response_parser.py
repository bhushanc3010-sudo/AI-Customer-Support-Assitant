"""Strict Pydantic validation and safe fallback for Gemini JSON responses."""

import json
import re
from app.schemas.chat import AIResponseSchema, SourceReference


def parse_ai_response(
    raw_text: str,
    retrieved_chunks: list[dict],
) -> AIResponseSchema:
    """Parse and validate raw model JSON output using Pydantic."""
    cleaned = raw_text.strip()
    # Strip optional markdown code fences if the model wrapped JSON in ```json ... ```
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", cleaned, re.DOTALL)
    if fence_match:
        cleaned = fence_match.group(1)

    sources = [
        SourceReference(
            document_id=str(ch["document_id"]),
            document_name=ch["document_name"],
            chunk_index=int(ch["chunk_index"]),
            similarity=round(float(ch["similarity"]), 4),
        )
        for ch in retrieved_chunks
    ]

    try:
        data = json.loads(cleaned)
        data["knowledge_sources"] = [s.model_dump() for s in sources]
        return AIResponseSchema.model_validate(data)
    except Exception:
        return AIResponseSchema(
            answer=(
                "I encountered an issue formatting the AI response. "
                "Would you like me to connect you with a human support agent?"
            ),
            issue_category="General Support",
            priority="MEDIUM",
            sentiment="NEUTRAL",
            confidence_score=0.2,
            recommended_next_step="Confirm if you would like to create a support ticket for human review.",
            escalation_recommended=True,
            can_resolve_automatically=False,
            knowledge_sources=sources,
        )
