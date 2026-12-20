"""Conversation and Message repository."""

from typing import Optional
import uuid
from sqlalchemy.orm import Session

from app.models.conversation import Conversation, Message


def create_conversation(
    db: Session, customer_id: uuid.UUID, title: str = "New Support Conversation"
) -> Conversation:
    conv = Conversation(customer_id=customer_id, conversation_title=title[:255], status="OPEN")
    db.add(conv)
    db.commit()
    db.refresh(conv)
    return conv


def get_conversation(db: Session, conversation_id: uuid.UUID) -> Optional[Conversation]:
    return db.query(Conversation).filter(Conversation.conversation_id == conversation_id).first()


def list_customer_conversations(db: Session, customer_id: uuid.UUID) -> list[Conversation]:
    return (
        db.query(Conversation)
        .filter(Conversation.customer_id == customer_id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )


def list_all_conversations(db: Session, limit: int = 100) -> list[Conversation]:
    return db.query(Conversation).order_by(Conversation.updated_at.desc()).limit(limit).all()


def add_message(
    db: Session,
    conversation_id: uuid.UUID,
    sender_type: str,
    message_content: str,
    sender_id: Optional[uuid.UUID] = None,
    message_type: str = "TEXT",
) -> Message:
    msg = Message(
        conversation_id=conversation_id,
        sender_id=sender_id,
        sender_type=sender_type,
        message_content=message_content,
        message_type=message_type,
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    return msg


def get_recent_messages(
    db: Session, conversation_id: uuid.UUID, limit: int = 10
) -> list[Message]:
    rows = (
        db.query(Message)
        .filter(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(limit)
        .all()
    )
    rows.reverse()
    return rows


def get_all_messages(db: Session, conversation_id: uuid.UUID) -> list[Message]:
    return (
        db.query(Message)
        .filter(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.asc())
        .all()
    )
