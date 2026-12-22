"""Paper-account management and synthetic demo account protection."""

from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.money import money
from app.models.tables import (
    Account,
    DailyRiskPositionBaseline,
    DailyRiskSession,
    Execution,
    JournalEntry,
    Order,
    Position,
    RiskDecision,
    RiskLimit,
)
from app.risk.engine import RiskLimits
from app.services.audit import record_audit
from app.services.exceptions import DemoAccountProtectionError, LiveAccountForbiddenError

DEMO_ACCOUNT_NAME = "demo_synthetic"


def create_paper_account(
    session: Session,
    *,
    name: str,
    initial_cash: Decimal,
    currency: str = "INR",
    account_type: str = "user_paper",
    is_paper: int = 1,
    limits: RiskLimits | None = None,
    exchange: str | None = None,
) -> tuple[Account, RiskLimit]:
    if is_paper != 1:
        raise LiveAccountForbiddenError("Live accounts are prohibited; only paper accounts (is_paper=1) are allowed.")
    if account_type not in {"synthetic_demo", "user_paper"}:
        raise ValueError(f"Unsupported account_type: {account_type!r}")
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("Account name cannot be empty")

    cash_val = money(initial_cash, allow_negative=False)
    if cash_val <= 0:
        raise ValueError(f"initial_cash must be positive, got {cash_val}")

    resolved_limits = limits or RiskLimits.demo_defaults()
    account = Account(
        name=clean_name,
        account_type=account_type,
        currency=currency.strip().upper() or "INR",
        initial_cash=cash_val,
        cash=cash_val,
        peak_equity=cash_val,
        is_paper=1,
    )
    session.add(account)
    session.flush()

    risk_limit = RiskLimit(
        account_id=account.id,
        risk_fraction=resolved_limits.risk_fraction,
        stop_fraction=resolved_limits.stop_fraction,
        max_daily_loss_fraction=resolved_limits.max_daily_loss_fraction,
        max_drawdown_fraction=resolved_limits.max_drawdown_fraction,
        max_open_positions=resolved_limits.max_open_positions,
        max_orders_per_run=resolved_limits.max_orders_per_run,
        kill_switch=1 if resolved_limits.kill_switch else 0,
    )
    session.add(risk_limit)
    session.flush()

    from app.services.daily_risk import ensure_daily_risk_session

    if account_type == "synthetic_demo":
        ensure_daily_risk_session(
            session,
            account_id=account.id,
            exchange=exchange or "SAMPLE",
            refresh_existing=False,
        )
    elif exchange is not None:
        ensure_daily_risk_session(
            session,
            account_id=account.id,
            exchange=exchange,
            refresh_existing=False,
        )

    record_audit(
        session,
        actor="account_service",
        action="account_created",
        detail=f"Created paper account '{account.name}' ({account.account_type}) with initial_cash={cash_val} {account.currency}.",
        account_id=account.id,
    )
    return account, risk_limit


def get_account(session: Session, account_id: str) -> Account:
    account = session.get(Account, account_id)
    if account is None:
        raise LookupError(f"Account not found: {account_id}")
    return account


def get_account_by_name(session: Session, name: str) -> Account | None:
    return session.scalar(select(Account).where(Account.name == name.strip()))


def get_account_with_limits(session: Session, account_id: str) -> tuple[Account, RiskLimit]:
    account = get_account(session, account_id)
    limit = session.scalar(select(RiskLimit).where(RiskLimit.account_id == account.id))
    if limit is None:
        raise LookupError(f"RiskLimit not found for account: {account_id}")
    return account, limit


def get_or_create_demo_account(
    session: Session,
    *,
    initial_cash: Decimal = Decimal("1000000.00"),
    limits: RiskLimits | None = None,
) -> tuple[Account, RiskLimit]:
    """Idempotently retrieve or seed the synthetic demo account without touching user accounts."""
    existing = get_account_by_name(session, DEMO_ACCOUNT_NAME)
    if existing is not None:
        if existing.account_type != "synthetic_demo":
            raise DemoAccountProtectionError(
                f"Account '{DEMO_ACCOUNT_NAME}' exists with non-demo type '{existing.account_type}'."
            )
        limit = session.scalar(select(RiskLimit).where(RiskLimit.account_id == existing.id))
        if limit is None:
            resolved = limits or RiskLimits.demo_defaults()
            limit = RiskLimit(
                account_id=existing.id,
                risk_fraction=resolved.risk_fraction,
                stop_fraction=resolved.stop_fraction,
                max_daily_loss_fraction=resolved.max_daily_loss_fraction,
                max_drawdown_fraction=resolved.max_drawdown_fraction,
                max_open_positions=resolved.max_open_positions,
                max_orders_per_run=resolved.max_orders_per_run,
                kill_switch=1 if resolved.kill_switch else 0,
            )
            session.add(limit)
            session.flush()
        return existing, limit

    return create_paper_account(
        session,
        name=DEMO_ACCOUNT_NAME,
        initial_cash=initial_cash,
        currency="INR",
        account_type="synthetic_demo",
        is_paper=1,
        limits=limits,
    )


def reset_demo_account(
    session: Session,
    *,
    account_id: str,
    confirm_reset: bool = False,
    initial_cash: Decimal | None = None,
) -> Account:
    """Explicitly reset only the synthetic demo account while preserving all audit logs."""
    if not confirm_reset:
        raise DemoAccountProtectionError(
            "Demo reset requires explicit confirmation (confirm_reset=True)."
        )
    account = get_account(session, account_id)
    if account.account_type != "synthetic_demo":
        raise DemoAccountProtectionError(
            f"Refusing to reset user paper account '{account.name}' ({account.account_type})."
        )

    target_cash = (
        money(initial_cash, allow_negative=False)
        if initial_cash is not None
        else money(account.initial_cash, allow_negative=False)
    )
    if target_cash <= 0:
        raise ValueError(f"initial_cash must be positive, got {target_cash}")

    # Delete strictly in FK order only for this synthetic demo account; never touch AuditLog.
    order_ids = list(
        session.scalars(select(Order.id).where(Order.account_id == account.id)).all()
    )
    session_ids = list(
        session.scalars(
            select(DailyRiskSession.id).where(DailyRiskSession.account_id == account.id)
        ).all()
    )
    if session_ids:
        session.execute(
            delete(DailyRiskPositionBaseline).where(
                DailyRiskPositionBaseline.session_id.in_(session_ids)
            )
        )
    session.execute(delete(DailyRiskSession).where(DailyRiskSession.account_id == account.id))
    session.execute(delete(JournalEntry).where(JournalEntry.account_id == account.id))
    session.execute(delete(Position).where(Position.account_id == account.id))
    if order_ids:
        session.execute(delete(Execution).where(Execution.order_id.in_(order_ids)))
    session.execute(delete(Order).where(Order.account_id == account.id))
    session.execute(delete(RiskDecision).where(RiskDecision.account_id == account.id))

    account.initial_cash = target_cash
    account.cash = target_cash
    account.peak_equity = target_cash
    session.flush()

    from app.services.daily_risk import ensure_daily_risk_session

    ensure_daily_risk_session(
        session,
        account_id=account.id,
        exchange="SAMPLE",
        refresh_existing=False,
    )

    record_audit(
        session,
        actor="account_service",
        action="demo_account_reset",
        detail=f"Reset synthetic demo account '{account.name}' to cash={target_cash}; audit logs preserved.",
        account_id=account.id,
    )
    return account
