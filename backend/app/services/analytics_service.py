"""Real-time PostgreSQL analytics calculations for KPIs and Plotly visualizations."""

from collections import Counter
from sqlalchemy.orm import Session

from app.models.conversation import Conversation, Message
from app.models.feedback import Escalation, Feedback
from app.models.ticket import SupportTicket
from app.models.user import User
from app.schemas.knowledge import AnalyticsSummaryOut


def compute_analytics_summary(db: Session) -> AnalyticsSummaryOut:
    """Calculate all dashboard KPIs and chart breakdowns directly from the database."""
    total_customers = db.query(User).filter(User.role == "CUSTOMER").count()
    conversations = db.query(Conversation).all()
    total_conversations = len(conversations)
    total_messages = db.query(Message).count()

    tickets = db.query(SupportTicket).all()
    total_tickets = len(tickets)
    open_tickets = sum(1 for t in tickets if t.status in ("OPEN", "ASSIGNED", "IN_PROGRESS", "PENDING"))
    resolved_tickets = sum(1 for t in tickets if t.status in ("RESOLVED", "CLOSED"))
    escalated_tickets = db.query(Escalation).count()

    # AI-resolved rule: conversation marked RESOLVED without any linked escalation or ticket
    escalated_conv_ids = {e.conversation_id for e in db.query(Escalation).all()}
    ticket_conv_ids = {t.conversation_id for t in tickets if t.conversation_id is not None}
    human_conv_ids = escalated_conv_ids | ticket_conv_ids

    ai_resolved_conversations = sum(
        1
        for c in conversations
        if c.status == "RESOLVED" and c.conversation_id not in human_conv_ids
    )
    human_resolved_conversations = sum(
        1
        for c in conversations
        if c.status == "RESOLVED" and c.conversation_id in human_conv_ids
    )

    resolution_hours = [
        (t.resolved_at - t.created_at).total_seconds() / 3600.0
        for t in tickets
        if t.resolved_at is not None and t.created_at is not None
    ]
    avg_res_hours = round(sum(resolution_hours) / len(resolution_hours), 2) if resolution_hours else 0.0

    feedbacks = db.query(Feedback).all()
    csat = round(sum(f.rating for f in feedbacks) / len(feedbacks), 2) if feedbacks else 0.0

    issues_by_category = dict(Counter(t.category for t in tickets))
    tickets_by_priority = dict(Counter(t.priority for t in tickets))
    tickets_by_status = dict(Counter(t.status for t in tickets))
    feedback_distribution = dict(Counter(str(f.rating) for f in feedbacks))

    daily_counts = Counter(c.created_at.strftime("%Y-%m-%d") for c in conversations if c.created_at)
    daily_conversations = [
        {"date": day, "count": count} for day, count in sorted(daily_counts.items())
    ]

    agents = db.query(User).filter(User.role == "AGENT").all()
    agent_performance = []
    for agent in agents:
        assigned = [t for t in tickets if t.assigned_agent_id == agent.user_id]
        resolved = sum(1 for t in assigned if t.status in ("RESOLVED", "CLOSED"))
        agent_performance.append(
            {
                "agent_name": agent.full_name,
                "assigned_tickets": len(assigned),
                "resolved_tickets": resolved,
            }
        )

    return AnalyticsSummaryOut(
        total_customers=total_customers,
        total_conversations=total_conversations,
        total_messages=total_messages,
        total_tickets=total_tickets,
        open_tickets=open_tickets,
        resolved_tickets=resolved_tickets,
        escalated_tickets=escalated_tickets,
        ai_resolved_conversations=ai_resolved_conversations,
        human_resolved_conversations=human_resolved_conversations,
        average_ticket_resolution_hours=avg_res_hours,
        customer_satisfaction_score=csat,
        issues_by_category=issues_by_category,
        tickets_by_priority=tickets_by_priority,
        tickets_by_status=tickets_by_status,
        feedback_distribution=feedback_distribution,
        daily_conversations=daily_conversations,
        agent_performance=agent_performance,
    )
