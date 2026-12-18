"""Paper-account endpoints."""

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session, require_api_auth
from app.api.schemas import (
    AccountCreateRequest,
    AccountResetRequest,
    AccountResponse,
    AccountWithLimitsResponse,
    DemoSeedRequest,
    RiskLimitResponse,
)
from app.models.tables import Account
from app.services import (
    create_paper_account,
    get_account_with_limits,
    get_or_create_demo_account,
    reset_demo_account,
)

router = APIRouter(
    prefix="/api/v1/accounts",
    tags=["accounts"],
    dependencies=[Depends(require_api_auth)],
)


@router.get("", response_model=list[AccountResponse])
def list_accounts(session: Session = Depends(get_db_session)) -> list[AccountResponse]:
    rows = list(session.scalars(select(Account).order_by(Account.created_at.asc())).all())
    return [AccountResponse.model_validate(row) for row in rows]


@router.post("", response_model=AccountWithLimitsResponse, status_code=status.HTTP_201_CREATED)
def create_account(
    payload: AccountCreateRequest,
    session: Session = Depends(get_db_session),
) -> AccountWithLimitsResponse:
    account, limit = create_paper_account(
        session,
        name=payload.name,
        initial_cash=payload.initial_cash,
        currency=payload.currency,
        is_paper=payload.is_paper,
    )
    return AccountWithLimitsResponse(
        account=AccountResponse.model_validate(account),
        risk_limits=RiskLimitResponse.model_validate(limit),
    )


@router.post("/demo/seed", response_model=AccountWithLimitsResponse)
def seed_demo_account(
    payload: DemoSeedRequest | None = None,
    session: Session = Depends(get_db_session),
) -> AccountWithLimitsResponse:
    req = payload or DemoSeedRequest()
    account, limit = get_or_create_demo_account(session, initial_cash=req.initial_cash)
    return AccountWithLimitsResponse(
        account=AccountResponse.model_validate(account),
        risk_limits=RiskLimitResponse.model_validate(limit),
    )


@router.post("/{account_id}/reset", response_model=AccountWithLimitsResponse)
def reset_demo(
    account_id: str,
    payload: AccountResetRequest,
    session: Session = Depends(get_db_session),
) -> AccountWithLimitsResponse:
    reset_demo_account(
        session,
        account_id=account_id,
        confirm_reset=payload.confirm_reset,
        initial_cash=payload.initial_cash,
    )
    account, limit = get_account_with_limits(session, account_id)
    return AccountWithLimitsResponse(
        account=AccountResponse.model_validate(account),
        risk_limits=RiskLimitResponse.model_validate(limit),
    )
