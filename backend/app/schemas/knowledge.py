"""Knowledge base document and analytics schemas."""

from datetime import datetime
from typing import Optional
import uuid
from pydantic import BaseModel


class KnowledgeDocumentOut(BaseModel):
    document_id: uuid.UUID
    document_name: str
    file_type: str
    document_status: str
    uploaded_by: Optional[uuid.UUID]
    created_at: datetime
    processed_at: Optional[datetime]

    model_config = {"from_attributes": True}


class AnalyticsSummaryOut(BaseModel):
    total_customers: int
    total_conversations: int
    total_messages: int
    total_tickets: int
    open_tickets: int
    resolved_tickets: int
    escalated_tickets: int
    ai_resolved_conversations: int
    human_resolved_conversations: int
    average_ticket_resolution_hours: float
    customer_satisfaction_score: float
    issues_by_category: dict[str, int]
    tickets_by_priority: dict[str, int]
    tickets_by_status: dict[str, int]
    feedback_distribution: dict[str, int]
    daily_conversations: list[dict]
    agent_performance: list[dict]
