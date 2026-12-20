"""Support tickets and human escalation router with strict RBAC."""

from typing import Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.repositories import conversation_repo, ticket_repo
from app.schemas.chat import MessageOut
from app.schemas.ticket import (
    EscalationCreateRequest,
    EscalationOut,
    TicketAssignRequest,
    TicketCreateRequest,
    TicketOut,
    TicketReplyRequest,
    TicketStatusUpdateRequest,
)
from app.security import get_current_user, require_roles
from app.services import ticket_service

router = APIRouter(prefix="/tickets", tags=["Support Tickets & Escalations"])


@router.post("", response_model=TicketOut, status_code=status.HTTP_201_CREATED)
def create_ticket(
    payload: TicketCreateRequest,
    current_user: User = Depends(require_roles("CUSTOMER")),
    db: Session = Depends(get_db),
) -> TicketOut:
    """Create a support ticket after explicit customer confirmation."""
    ticket = ticket_service.create_customer_ticket(db, current_user, payload)
    return TicketOut.model_validate(ticket)


@router.get("", response_model=list[TicketOut])
def list_tickets(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    priority: Optional[str] = Query(default=None),
    category: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[TicketOut]:
    """List tickets scoped by role: CUSTOMER sees own, AGENT sees assigned, ADMIN sees all."""
    customer_id = current_user.user_id if current_user.role == "CUSTOMER" else None
    agent_id = current_user.user_id if current_user.role == "AGENT" else None
    tickets = ticket_repo.list_tickets(
        db=db,
        customer_id=customer_id,
        assigned_agent_id=agent_id,
        status=status_filter,
        priority=priority,
        category=category,
        search=search,
    )
    return [TicketOut.model_validate(t) for t in tickets]


@router.get("/{ticket_id}", response_model=TicketOut)
def get_ticket(
    ticket_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TicketOut:
    ticket = ticket_repo.get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")
    if current_user.role == "CUSTOMER" and ticket.customer_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    if current_user.role == "AGENT" and ticket.assigned_agent_id not in (current_user.user_id, None):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")
    return TicketOut.model_validate(ticket)


@router.post("/{ticket_id}/assign", response_model=TicketOut)
def assign_ticket(
    ticket_id: uuid.UUID,
    payload: TicketAssignRequest,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> TicketOut:
    """Assign or reassign a ticket to a support agent (ADMIN only)."""
    ticket = ticket_service.assign_ticket(db, ticket_id, payload.agent_id, current_user)
    return TicketOut.model_validate(ticket)


@router.patch("/{ticket_id}/status", response_model=TicketOut)
def update_status(
    ticket_id: uuid.UUID,
    payload: TicketStatusUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> TicketOut:
    """Update ticket status, resolution notes, or override classification."""
    ticket = ticket_service.update_ticket_status(db, ticket_id, payload, current_user)
    return TicketOut.model_validate(ticket)


@router.post("/{ticket_id}/reply", response_model=MessageOut)
def reply_to_ticket(
    ticket_id: uuid.UUID,
    payload: TicketReplyRequest,
    current_user: User = Depends(require_roles("AGENT", "ADMIN")),
    db: Session = Depends(get_db),
) -> MessageOut:
    """Add an agent response or internal note to the ticket's linked conversation."""
    ticket = ticket_repo.get_ticket(db, ticket_id)
    if not ticket or not ticket.conversation_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ticket or linked conversation not found.",
        )
    if current_user.role == "AGENT" and ticket.assigned_agent_id != current_user.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Ticket not assigned to you.")

    msg = conversation_repo.add_message(
        db=db,
        conversation_id=ticket.conversation_id,
        sender_id=current_user.user_id,
        sender_type="AGENT",
        message_content=payload.message,
        message_type="INTERNAL_NOTE" if payload.is_internal_note else "TEXT",
    )
    return MessageOut.model_validate(msg)


@router.post("/escalations", response_model=EscalationOut, status_code=status.HTTP_201_CREATED)
def escalate_to_human(
    payload: EscalationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> EscalationOut:
    """Escalate a conversation to human support."""
    esc = ticket_service.escalate_conversation(db, current_user, payload)
    return EscalationOut.model_validate(esc)
