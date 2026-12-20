"""Customer chatbot, conversation history, resolution confirmation, and feedback router."""

import uuid
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.feedback import Feedback
from app.models.user import User
from app.repositories import conversation_repo
from app.schemas.chat import (
    ChatMessageRequest,
    ChatTurnResponse,
    ConversationOut,
    FeedbackCreateRequest,
    FeedbackOut,
    MessageOut,
)
from app.security import get_current_user, require_roles
from app.services.chat_service import process_chat_turn

router = APIRouter(prefix="/chat", tags=["Chatbot & Conversations"])


@router.post("/message", response_model=ChatTurnResponse)
def send_chat_message(
    payload: ChatMessageRequest,
    current_user: User = Depends(require_roles("CUSTOMER")),
    db: Session = Depends(get_db),
) -> ChatTurnResponse:
    """Send a customer message and receive a RAG-grounded structured Gemini response."""
    return process_chat_turn(
        db=db,
        customer=current_user,
        message_text=payload.message,
        conversation_id=payload.conversation_id,
    )


@router.get("/conversations", response_model=list[ConversationOut])
def list_my_conversations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[ConversationOut]:
    """List conversations owned by the current customer (or all for AGENT/ADMIN)."""
    if current_user.role == "CUSTOMER":
        convs = conversation_repo.list_customer_conversations(db, current_user.user_id)
    else:
        convs = conversation_repo.list_all_conversations(db)
    return [ConversationOut.model_validate(c) for c in convs]


@router.get("/conversations/{conversation_id}/messages", response_model=list[MessageOut])
def get_conversation_messages(
    conversation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MessageOut]:
    """Retrieve message history for a conversation with strict ownership checks."""
    conv = conversation_repo.get_conversation(db, conversation_id)
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    if current_user.role == "CUSTOMER" and conv.customer_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    msgs = conversation_repo.get_all_messages(db, conversation_id)
    return [MessageOut.model_validate(m) for m in msgs]


@router.post("/conversations/{conversation_id}/confirm-resolved", response_model=ConversationOut)
def confirm_conversation_resolved(
    conversation_id: uuid.UUID,
    current_user: User = Depends(require_roles("CUSTOMER")),
    db: Session = Depends(get_db),
) -> ConversationOut:
    """Explicit customer confirmation that the AI resolved their issue."""
    conv = conversation_repo.get_conversation(db, conversation_id)
    if not conv or conv.customer_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    conv.status = "RESOLVED"
    db.commit()
    db.refresh(conv)
    return ConversationOut.model_validate(conv)


@router.post("/feedback", response_model=FeedbackOut, status_code=status.HTTP_201_CREATED)
def submit_feedback(
    payload: FeedbackCreateRequest,
    current_user: User = Depends(require_roles("CUSTOMER")),
    db: Session = Depends(get_db),
) -> FeedbackOut:
    """Submit a 1-5 satisfaction rating and optional comment for a conversation."""
    conv = conversation_repo.get_conversation(db, payload.conversation_id)
    if not conv or conv.customer_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    fb = Feedback(
        conversation_id=payload.conversation_id,
        customer_id=current_user.user_id,
        rating=payload.rating,
        comments=payload.comments,
    )
    db.add(fb)
    db.commit()
    db.refresh(fb)
    return FeedbackOut.model_validate(fb)
