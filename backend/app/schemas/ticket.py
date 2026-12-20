"""Ticket management and escalation schemas."""

from datetime import datetime
from typing import Literal, Optional
import uuid
from pydantic import BaseModel, Field

TicketStatus = Literal["OPEN", "ASSIGNED", "IN_PROGRESS", "PENDING", "RESOLVED", "CLOSED"]
TicketPriority = Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]


class TicketCreateRequest(BaseModel):
    conversation_id: Optional[uuid.UUID] = None
    issue_title: str = Field(..., min_length=3, max_length=255)
    issue_description: str = Field(..., min_length=5, max_length=4000)
    category: str = Field(default="General Support", max_length=50)
    priority: TicketPriority = "MEDIUM"
    confirmed_by_customer: bool = True


class TicketAssignRequest(BaseModel):
    agent_id: uuid.UUID


class TicketStatusUpdateRequest(BaseModel):
    status: TicketStatus
    resolution_notes: Optional[str] = Field(default=None, max_length=3000)
    category: Optional[str] = Field(default=None, max_length=50)
    priority: Optional[TicketPriority] = None


class TicketReplyRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=3000)
    is_internal_note: bool = False


class TicketOut(BaseModel):
    ticket_id: uuid.UUID
    ticket_number: str
    customer_id: uuid.UUID
    conversation_id: Optional[uuid.UUID]
    assigned_agent_id: Optional[uuid.UUID]
    issue_title: str
    issue_description: str
    category: str
    priority: str
    status: str
    resolution_notes: Optional[str]
    created_at: datetime
    updated_at: datetime
    resolved_at: Optional[datetime]
    closed_at: Optional[datetime]

    model_config = {"from_attributes": True}


class EscalationCreateRequest(BaseModel):
    conversation_id: uuid.UUID
    ticket_id: Optional[uuid.UUID] = None
    reason: str = Field(..., min_length=3, max_length=1000)


class EscalationOut(BaseModel):
    escalation_id: uuid.UUID
    conversation_id: uuid.UUID
    ticket_id: Optional[uuid.UUID]
    reason: str
    escalation_status: str
    created_at: datetime
    resolved_at: Optional[datetime]

    model_config = {"from_attributes": True}
