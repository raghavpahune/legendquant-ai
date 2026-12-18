"""Audit logging persistence service."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.tables import AuditLog


def record_audit(
    session: Session,
    *,
    actor: str,
    action: str,
    detail: str,
    account_id: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        account_id=account_id,
        actor=actor.strip(),
        action=action.strip(),
        detail=detail.strip(),
    )
    session.add(entry)
    session.flush()
    return entry


def list_audit_logs(
    session: Session,
    *,
    account_id: str | None = None,
) -> list[AuditLog]:
    stmt = select(AuditLog).order_by(AuditLog.created_at.asc())
    if account_id is not None:
        stmt = stmt.where(AuditLog.account_id == account_id)
    return list(session.scalars(stmt).all())
