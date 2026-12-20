"""Admin, analytics, audit logs, and notifications router."""

from typing import Optional
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.repositories import audit_repo, user_repo
from app.schemas.auth import AdminCreateUserRequest, UserOut
from app.schemas.knowledge import AnalyticsSummaryOut
from app.security import get_current_user, hash_password, require_roles
from app.services.analytics_service import compute_analytics_summary

router = APIRouter(tags=["Admin, Analytics & Notifications"])


@router.post("/admin/users", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def admin_create_user(
    payload: AdminCreateUserRequest,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> UserOut:
    """Create a CUSTOMER, AGENT, or ADMIN account (ADMIN only)."""
    if user_repo.get_user_by_email(db, payload.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already exists.")
    user = user_repo.create_user(
        db=db,
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
        role=payload.role,
    )
    audit_repo.write_audit_log(
        db=db,
        user_id=current_user.user_id,
        action="ADMIN_CREATED_USER",
        entity_type="USER",
        entity_id=str(user.user_id),
        details={"role": user.role},
    )
    return UserOut.model_validate(user)


@router.get("/admin/users", response_model=list[UserOut])
def admin_list_users(
    role: Optional[str] = Query(default=None),
    _: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> list[UserOut]:
    return [UserOut.model_validate(u) for u in user_repo.list_users_by_role(db, role=role)]


@router.get("/admin/audit-logs")
def admin_audit_logs(
    limit: int = Query(default=100, ge=1, le=500),
    _: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> list[dict]:
    logs = audit_repo.list_audit_logs(db, limit=limit)
    return [
        {
            "log_id": str(item.log_id),
            "user_id": str(item.user_id) if item.user_id else None,
            "action": item.action,
            "entity_type": item.entity_type,
            "entity_id": item.entity_id,
            "details": item.details,
            "created_at": item.created_at.isoformat(),
        }
        for item in logs
    ]


@router.get("/analytics/summary", response_model=AnalyticsSummaryOut)
def get_analytics_summary(
    _: User = Depends(require_roles("ADMIN", "AGENT")),
    db: Session = Depends(get_db),
) -> AnalyticsSummaryOut:
    """Return live KPIs and chart breakdowns computed from PostgreSQL."""
    return compute_analytics_summary(db)


@router.get("/notifications")
def get_my_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[dict]:
    notifs = audit_repo.list_user_notifications(db, current_user.user_id)
    return [
        {
            "notification_id": str(n.notification_id),
            "title": n.title,
            "message": n.message,
            "event_type": n.event_type,
            "is_read": n.is_read,
            "created_at": n.created_at.isoformat(),
        }
        for n in notifs
    ]


@router.post("/notifications/{notification_id}/read")
def mark_notification_read(
    notification_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    from app.models.audit import Notification

    notif = (
        db.query(Notification)
        .filter(
            Notification.notification_id == notification_id,
            Notification.user_id == current_user.user_id,
        )
        .first()
    )
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    notif.is_read = True
    db.commit()
    return {"status": "read"}
