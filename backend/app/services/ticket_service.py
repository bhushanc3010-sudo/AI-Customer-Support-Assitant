"""Ticket lifecycle, assignment, escalation, and notification workflows."""

from datetime import datetime, timezone
import uuid
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.feedback import Escalation
from app.models.ticket import SupportTicket
from app.models.user import User
from app.repositories import audit_repo, conversation_repo, ticket_repo, user_repo
from app.schemas.ticket import (
    EscalationCreateRequest,
    TicketCreateRequest,
    TicketStatusUpdateRequest,
)

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "OPEN": {"ASSIGNED", "IN_PROGRESS", "PENDING", "RESOLVED", "CLOSED"},
    "ASSIGNED": {"IN_PROGRESS", "PENDING", "RESOLVED", "CLOSED", "OPEN"},
    "IN_PROGRESS": {"PENDING", "RESOLVED", "CLOSED", "ASSIGNED"},
    "PENDING": {"IN_PROGRESS", "RESOLVED", "CLOSED"},
    "RESOLVED": {"CLOSED", "OPEN"},
    "CLOSED": {"OPEN"},  # Reopening through authorized action
}


def create_customer_ticket(
    db: Session,
    customer: User,
    payload: TicketCreateRequest,
) -> SupportTicket:
    """Create a support ticket only after customer confirmation and without duplicates."""
    if not payload.confirmed_by_customer:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Customer confirmation is required before creating a support ticket.",
        )

    if payload.conversation_id:
        conv = conversation_repo.get_conversation(db, payload.conversation_id)
        if not conv or conv.customer_id != customer.user_id:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Conversation not found.",
            )
        existing = ticket_repo.find_unresolved_ticket_for_conversation(db, payload.conversation_id)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"An unresolved ticket ({existing.ticket_number}) already exists for this conversation.",
            )

    ticket = ticket_repo.create_ticket(
        db=db,
        customer_id=customer.user_id,
        conversation_id=payload.conversation_id,
        issue_title=payload.issue_title,
        issue_description=payload.issue_description,
        category=payload.category,
        priority=payload.priority,
    )

    audit_repo.write_audit_log(
        db=db,
        user_id=customer.user_id,
        action="TICKET_CREATED",
        entity_type="SUPPORT_TICKET",
        entity_id=str(ticket.ticket_id),
        details={"ticket_number": ticket.ticket_number, "priority": ticket.priority},
    )

    # Notify all active admins of new ticket
    for admin in user_repo.list_users_by_role(db, role="ADMIN"):
        audit_repo.create_notification(
            db=db,
            user_id=admin.user_id,
            title=f"New Ticket {ticket.ticket_number}",
            message=f"{ticket.issue_title} ({ticket.priority})",
            event_type="TICKET_CREATED",
        )

    return ticket


def assign_ticket(
    db: Session,
    ticket_id: uuid.UUID,
    agent_id: uuid.UUID,
    actor: User,
) -> SupportTicket:
    ticket = ticket_repo.get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")

    agent = user_repo.get_user_by_id(db, agent_id)
    if not agent or agent.role not in ("AGENT", "ADMIN") or not agent.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Target user must be an active AGENT or ADMIN.",
        )

    previous_agent = ticket.assigned_agent_id
    updated = ticket_repo.assign_ticket_to_agent(db, ticket, agent_id, actor.user_id)

    event = "TICKET_REASSIGNED" if previous_agent else "TICKET_ASSIGNED"
    audit_repo.write_audit_log(
        db=db,
        user_id=actor.user_id,
        action=event,
        entity_type="SUPPORT_TICKET",
        entity_id=str(ticket.ticket_id),
        details={"assigned_agent_id": str(agent_id)},
    )
    audit_repo.create_notification(
        db=db,
        user_id=agent_id,
        title=f"Assigned: {ticket.ticket_number}",
        message=f"You have been assigned ticket {ticket.ticket_number}: {ticket.issue_title}",
        event_type=event,
    )
    return updated


def update_ticket_status(
    db: Session,
    ticket_id: uuid.UUID,
    payload: TicketStatusUpdateRequest,
    actor: User,
) -> SupportTicket:
    ticket = ticket_repo.get_ticket(db, ticket_id)
    if not ticket:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found.")

    if actor.role == "CUSTOMER":
        # Customers may only reopen their own closed/resolved ticket
        if ticket.customer_id != actor.user_id or payload.status != "OPEN":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Customers can only reopen their own resolved/closed tickets.",
            )
    elif actor.role == "AGENT" and ticket.assigned_agent_id not in (actor.user_id, None):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Agents can only update tickets assigned to them.",
        )

    if payload.status != ticket.status and payload.status not in ALLOWED_TRANSITIONS.get(
        ticket.status, set()
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status transition from {ticket.status} to {payload.status}.",
        )

    now = datetime.now(timezone.utc)
    ticket.status = payload.status
    if payload.resolution_notes is not None:
        ticket.resolution_notes = payload.resolution_notes
    if payload.category is not None and actor.role in ("AGENT", "ADMIN"):
        ticket.category = payload.category
    if payload.priority is not None and actor.role in ("AGENT", "ADMIN"):
        ticket.priority = payload.priority
    if payload.status == "RESOLVED":
        ticket.resolved_at = now
    if payload.status == "CLOSED":
        ticket.closed_at = now
    if payload.status == "OPEN":
        ticket.resolved_at = None
        ticket.closed_at = None
    ticket.updated_at = now

    db.commit()
    db.refresh(ticket)

    audit_repo.write_audit_log(
        db=db,
        user_id=actor.user_id,
        action="TICKET_STATUS_UPDATED",
        entity_type="SUPPORT_TICKET",
        entity_id=str(ticket.ticket_id),
        details={"status": ticket.status},
    )
    audit_repo.create_notification(
        db=db,
        user_id=ticket.customer_id,
        title=f"Ticket {ticket.ticket_number} Updated",
        message=f"Status changed to {ticket.status}.",
        event_type="TICKET_STATUS_CHANGED",
    )
    return ticket


def escalate_conversation(
    db: Session,
    actor: User,
    payload: EscalationCreateRequest,
) -> Escalation:
    conv = conversation_repo.get_conversation(db, payload.conversation_id)
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    if actor.role == "CUSTOMER" and conv.customer_id != actor.user_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied.")

    conv.status = "ESCALATED"
    esc = ticket_repo.create_escalation(
        db=db,
        conversation_id=payload.conversation_id,
        ticket_id=payload.ticket_id,
        reason=payload.reason,
    )
    conversation_repo.add_message(
        db=db,
        conversation_id=conv.conversation_id,
        sender_id=actor.user_id,
        sender_type="SYSTEM",
        message_content=f"Conversation escalated to human support: {payload.reason}",
        message_type="ESCALATION",
    )

    for admin in user_repo.list_users_by_role(db, role="ADMIN"):
        audit_repo.create_notification(
            db=db,
            user_id=admin.user_id,
            title="Human Escalation Requested",
            message=f"Conversation {conv.conversation_id}: {payload.reason}",
            event_type="HUMAN_ESCALATION",
        )
    return esc
