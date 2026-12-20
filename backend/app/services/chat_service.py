"""Chatbot service orchestrating conversation memory, RAG retrieval, and Gemini AI."""

import uuid
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.ai.gemini_client import GeminiClient, GeminiServiceError
from app.ai.prompt_templates import build_rag_prompt
from app.ai.response_parser import parse_ai_response
from app.config import get_settings
from app.models.user import User
from app.rag.retrieval_pipeline import retrieve_context
from app.repositories import conversation_repo
from app.schemas.chat import AIResponseSchema, ChatTurnResponse

settings = get_settings()

EXPLICIT_HUMAN_TRIGGERS = (
    "human agent",
    "speak to a human",
    "talk to a person",
    "real person",
    "representative",
    "escalate",
)


def process_chat_turn(
    db: Session,
    customer: User,
    message_text: str,
    conversation_id: uuid.UUID | None = None,
    gemini_client: GeminiClient | None = None,
) -> ChatTurnResponse:
    """Handle one multi-turn customer chat message with RAG and structured AI output."""
    if conversation_id:
        conv = conversation_repo.get_conversation(db, conversation_id)
        if not conv or conv.customer_id != customer.user_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found.",
            )
    else:
        title = message_text.strip()[:60] or "New Support Conversation"
        conv = conversation_repo.create_conversation(db, customer.user_id, title=title)

    # Fetch bounded conversation history before appending the new turn
    recent_msgs = conversation_repo.get_recent_messages(
        db, conv.conversation_id, limit=settings.max_context_messages
    )
    history_dicts = [
        {"sender_type": m.sender_type, "message_content": m.message_content}
        for m in recent_msgs
    ]

    user_msg = conversation_repo.add_message(
        db=db,
        conversation_id=conv.conversation_id,
        sender_id=customer.user_id,
        sender_type="CUSTOMER",
        message_content=message_text,
    )

    retrieved_chunks = retrieve_context(db, message_text, top_k=4)
    prompt = build_rag_prompt(message_text, history_dicts, retrieved_chunks)

    client = gemini_client or GeminiClient()
    try:
        raw_json = client.generate_structured_json(prompt)
        structured = parse_ai_response(raw_json, retrieved_chunks)
    except GeminiServiceError as exc:
        structured = AIResponseSchema(
            answer=(
                f"{exc} Meanwhile, you can confirm below if you'd like to create a support ticket "
                "for a human support agent."
            ),
            issue_category="General Support",
            priority="MEDIUM",
            sentiment="NEUTRAL",
            confidence_score=0.0,
            recommended_next_step="Confirm ticket creation to connect with a human support agent.",
            escalation_recommended=True,
            can_resolve_automatically=False,
            knowledge_sources=[],
        )

    lowered = message_text.lower()
    explicit_human_request = any(phrase in lowered for phrase in EXPLICIT_HUMAN_TRIGGERS)
    if explicit_human_request:
        structured.escalation_recommended = True
        structured.can_resolve_automatically = False

    suggest_ticket = (
        structured.escalation_recommended
        or not structured.can_resolve_automatically
        or structured.priority in ("HIGH", "CRITICAL")
        or not retrieved_chunks
    )

    ai_msg = conversation_repo.add_message(
        db=db,
        conversation_id=conv.conversation_id,
        sender_id=None,
        sender_type="AI",
        message_content=structured.answer,
        message_type="AI_STRUCTURED",
    )

    return ChatTurnResponse(
        conversation=conv,
        user_message=user_msg,
        ai_message=ai_msg,
        structured_ai=structured,
        suggest_ticket_creation=suggest_ticket,
        requires_customer_confirmation=suggest_ticket,
    )
