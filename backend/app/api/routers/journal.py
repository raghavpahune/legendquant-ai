"""Trade journal and audit log endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db_session, require_api_auth
from app.api.schemas import AuditLogResponse, JournalEntryResponse
from app.services import list_audit_logs, list_journal_entries

router = APIRouter(
    prefix="/api/v1",
    tags=["journal"],
    dependencies=[Depends(require_api_auth)],
)


@router.get("/journal", response_model=list[JournalEntryResponse])
def get_journal(
    account_id: str = Query(min_length=1),
    limit: int = Query(default=100, ge=1, le=500),
    session: Session = Depends(get_db_session),
) -> list[JournalEntryResponse]:
    rows = list_journal_entries(session, account_id=account_id, limit=limit)
    return [JournalEntryResponse.model_validate(row) for row in rows]


@router.get("/audit-logs", response_model=list[AuditLogResponse])
def get_audit_logs(
    account_id: str | None = Query(default=None),
    session: Session = Depends(get_db_session),
) -> list[AuditLogResponse]:
    rows = list_audit_logs(session, account_id=account_id)
    return [AuditLogResponse.model_validate(row) for row in rows]
