"""AuditLog and Notification repository."""

from typing import Optional
import uuid
from sqlalchemy.orm import Session

from app.models.audit import AuditLog, Notification


def write_audit_log(
    db: Session,
    action: str,
    entity_type: str,
    user_id: Optional[uuid.UUID] = None,
    entity_id: Optional[str] = None,
    details: Optional[dict] = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details or {},
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def list_audit_logs(db: Session, limit: int = 100) -> list[AuditLog]:
    return db.query(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit).all()


def create_notification(
    db: Session,
    user_id: uuid.UUID,
    title: str,
    message: str,
    event_type: str,
) -> Notification:
    notif = Notification(
        user_id=user_id,
        title=title[:150],
        message=message,
        event_type=event_type,
        is_read=False,
    )
    db.add(notif)
    db.commit()
    db.refresh(notif)
    return notif


def list_user_notifications(db: Session, user_id: uuid.UUID, limit: int = 30) -> list[Notification]:
    return (
        db.query(Notification)
        .filter(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc())
        .limit(limit)
        .all()
    )
