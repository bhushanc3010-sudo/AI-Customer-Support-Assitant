"""Chatbot, conversation, and AI structured response schemas."""

from datetime import datetime
from typing import Literal, Optional
import uuid
from pydantic import BaseModel, Field

IssueCategory = Literal[
    "Hardware",
    "Software",
    "Network",
    "Account/Login",
    "Billing",
    "Product Information",
    "General Support",
    "Other",
]

IssuePriority = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]
CustomerSentiment = Literal["POSITIVE", "NEUTRAL", "FRUSTRATED", "URGENT"]


class SourceReference(BaseModel):
    document_id: str
    document_name: str
    chunk_index: int
    similarity: float


class AIResponseSchema(BaseModel):
    """Strict Pydantic contract for Gemini structured JSON output."""

    answer: str = Field(..., min_length=1)
    issue_category: IssueCategory = "General Support"
    priority: IssuePriority = "MEDIUM"
    sentiment: CustomerSentiment = "NEUTRAL"
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    recommended_next_step: str = Field(..., min_length=1)
    escalation_recommended: bool = False
    can_resolve_automatically: bool = True
    knowledge_sources: list[SourceReference] = Field(default_factory=list)


class ChatMessageRequest(BaseModel):
    conversation_id: Optional[uuid.UUID] = None
    message: str = Field(..., min_length=1, max_length=3000)


class MessageOut(BaseModel):
    message_id: uuid.UUID
    conversation_id: uuid.UUID
    sender_id: Optional[uuid.UUID]
    sender_type: str
    message_content: str
    message_type: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationOut(BaseModel):
    conversation_id: uuid.UUID
    customer_id: uuid.UUID
    conversation_title: str
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ChatTurnResponse(BaseModel):
    conversation: ConversationOut
    user_message: MessageOut
    ai_message: MessageOut
    structured_ai: AIResponseSchema
    suggest_ticket_creation: bool = False
    requires_customer_confirmation: bool = False


class FeedbackCreateRequest(BaseModel):
    conversation_id: uuid.UUID
    rating: int = Field(..., ge=1, le=5)
    comments: Optional[str] = Field(default=None, max_length=1000)


class FeedbackOut(BaseModel):
    feedback_id: uuid.UUID
    conversation_id: uuid.UUID
    customer_id: uuid.UUID
    rating: int
    comments: Optional[str]
    created_at: datetime

    model_config = {"from_attributes": True}
