"""SupportTicket, TicketAssignment, and Escalation repository."""

from datetime import datetime, timezone
from typing import Optional
import uuid
from sqlalchemy.orm import Session

from app.models.feedback import Escalation
from app.models.ticket import SupportTicket, TicketAssignment


def generate_ticket_number(db: Session) -> str:
    """Generate a unique human-readable ticket number like TKT-20261209-0001."""
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    prefix = f"TKT-{today}-"
    existing_count = (
        db.query(SupportTicket)
        .filter(SupportTicket.ticket_number.like(f"{prefix}%"))
        .count()
    )
    seq = existing_count + 1
    while True:
        candidate = f"{prefix}{seq:04d}"
        exists = db.query(SupportTicket).filter(SupportTicket.ticket_number == candidate).first()
        if not exists:
            return candidate
        seq += 1


def find_unresolved_ticket_for_conversation(
    db: Session, conversation_id: uuid.UUID
) -> Optional[SupportTicket]:
    return (
        db.query(SupportTicket)
        .filter(
            SupportTicket.conversation_id == conversation_id,
            SupportTicket.status.in_(["OPEN", "ASSIGNED", "IN_PROGRESS", "PENDING"]),
        )
        .first()
    )


def create_ticket(
    db: Session,
    customer_id: uuid.UUID,
    issue_title: str,
    issue_description: str,
    category: str,
    priority: str,
    conversation_id: Optional[uuid.UUID] = None,
) -> SupportTicket:
    ticket = SupportTicket(
        ticket_number=generate_ticket_number(db),
        customer_id=customer_id,
        conversation_id=conversation_id,
        issue_title=issue_title,
        issue_description=issue_description,
        category=category,
        priority=priority,
        status="OPEN",
    )
    db.add(ticket)
    db.commit()
    db.refresh(ticket)
    return ticket


def get_ticket(db: Session, ticket_id: uuid.UUID) -> Optional[SupportTicket]:
    return db.query(SupportTicket).filter(SupportTicket.ticket_id == ticket_id).first()


def list_tickets(
    db: Session,
    customer_id: Optional[uuid.UUID] = None,
    assigned_agent_id: Optional[uuid.UUID] = None,
    status: Optional[str] = None,
    priority: Optional[str] = None,
    category: Optional[str] = None,
    search: Optional[str] = None,
) -> list[SupportTicket]:
    query = db.query(SupportTicket)
    if customer_id:
        query = query.filter(SupportTicket.customer_id == customer_id)
    if assigned_agent_id:
        query = query.filter(SupportTicket.assigned_agent_id == assigned_agent_id)
    if status:
        query = query.filter(SupportTicket.status == status)
    if priority:
        query = query.filter(SupportTicket.priority == priority)
    if category:
        query = query.filter(SupportTicket.category == category)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(
            SupportTicket.ticket_number.ilike(pattern)
            | SupportTicket.issue_title.ilike(pattern)
            | SupportTicket.issue_description.ilike(pattern)
        )
    return query.order_by(SupportTicket.created_at.desc()).all()


def assign_ticket_to_agent(
    db: Session,
    ticket: SupportTicket,
    agent_id: uuid.UUID,
    assigned_by: Optional[uuid.UUID],
) -> SupportTicket:
    now = datetime.now(timezone.utc)
    # Close previous active assignment if reassigning
    active_assignments = (
        db.query(TicketAssignment)
        .filter(
            TicketAssignment.ticket_id == ticket.ticket_id,
            TicketAssignment.unassigned_at.is_(None),
        )
        .all()
    )
    for record in active_assignments:
        record.unassigned_at = now

    db.add(
        TicketAssignment(
            ticket_id=ticket.ticket_id,
            assigned_agent_id=agent_id,
            assigned_by=assigned_by,
        )
    )
    ticket.assigned_agent_id = agent_id
    if ticket.status == "OPEN":
        ticket.status = "ASSIGNED"
    ticket.updated_at = now
    db.commit()
    db.refresh(ticket)
    return ticket


def create_escalation(
    db: Session,
    conversation_id: uuid.UUID,
    reason: str,
    ticket_id: Optional[uuid.UUID] = None,
) -> Escalation:
    esc = Escalation(
        conversation_id=conversation_id,
        ticket_id=ticket_id,
        reason=reason,
        escalation_status="OPEN",
    )
    db.add(esc)
    db.commit()
    db.refresh(esc)
    return esc
