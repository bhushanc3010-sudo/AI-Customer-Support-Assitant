"""Ticket lifecycle, duplicate prevention, escalation, and analytics tests."""

import pytest
from fastapi import HTTPException

from app.models.feedback import Feedback
from app.repositories import conversation_repo
from app.schemas.ticket import (
    EscalationCreateRequest,
    TicketCreateRequest,
    TicketStatusUpdateRequest,
)
from app.services.analytics_service import compute_analytics_summary
from app.services.ticket_service import (
    assign_ticket,
    create_customer_ticket,
    escalate_conversation,
    update_ticket_status,
)


def test_ticket_lifecycle_duplicate_prevention_and_analytics(db_session, seeded_users):
    customer = seeded_users["customer"]
    agent = seeded_users["agent"]
    admin = seeded_users["admin"]

    conv = conversation_repo.create_conversation(db_session, customer.user_id, "VPN Issue")

    # Confirmation required
    with pytest.raises(HTTPException):
        create_customer_ticket(
            db_session,
            customer,
            TicketCreateRequest(
                conversation_id=conv.conversation_id,
                issue_title="VPN fails",
                issue_description="Cannot connect to corporate VPN",
                category="Network",
                priority="HIGH",
                confirmed_by_customer=False,
            ),
        )

    ticket = create_customer_ticket(
        db_session,
        customer,
        TicketCreateRequest(
            conversation_id=conv.conversation_id,
            issue_title="VPN fails",
            issue_description="Cannot connect to corporate VPN",
            category="Network",
            priority="HIGH",
            confirmed_by_customer=True,
        ),
    )
    assert ticket.ticket_number.startswith("TKT-")
    assert ticket.status == "OPEN"

    # Duplicate unresolved ticket for same conversation blocked
    with pytest.raises(HTTPException) as dup_exc:
        create_customer_ticket(
            db_session,
            customer,
            TicketCreateRequest(
                conversation_id=conv.conversation_id,
                issue_title="VPN fails again",
                issue_description="Still broken",
                confirmed_by_customer=True,
            ),
        )
    assert dup_exc.value.status_code == 409

    # Admin assigns to agent
    assigned = assign_ticket(db_session, ticket.ticket_id, agent.user_id, admin)
    assert assigned.status == "ASSIGNED"
    assert assigned.assigned_agent_id == agent.user_id

    # Escalation
    esc = escalate_conversation(
        db_session,
        customer,
        EscalationCreateRequest(
            conversation_id=conv.conversation_id,
            ticket_id=ticket.ticket_id,
            reason="Urgent outage",
        ),
    )
    assert esc.escalation_status == "OPEN"

    # Agent resolves ticket
    resolved = update_ticket_status(
        db_session,
        ticket.ticket_id,
        TicketStatusUpdateRequest(status="RESOLVED", resolution_notes="Reset VPN profile"),
        agent,
    )
    assert resolved.status == "RESOLVED"
    assert resolved.resolved_at is not None

    # Customer submits feedback
    db_session.add(Feedback(conversation_id=conv.conversation_id, customer_id=customer.user_id, rating=5))
    db_session.commit()

    summary = compute_analytics_summary(db_session)
    assert summary.total_customers == 1
    assert summary.total_tickets == 1
    assert summary.resolved_tickets == 1
    assert summary.escalated_tickets == 1
    assert summary.customer_satisfaction_score == 5.0
