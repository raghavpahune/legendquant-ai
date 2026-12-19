"""Risk limit management and risk decision persistence service."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.money import money
from app.models.tables import RiskDecision, RiskLimit
from app.risk.engine import EntryApproval, RiskLimits
from app.services.audit import record_audit


def to_domain_limits(row: RiskLimit) -> RiskLimits:
    return RiskLimits(
        risk_fraction=row.risk_fraction,
        stop_fraction=row.stop_fraction,
        max_daily_loss_fraction=row.max_daily_loss_fraction,
        max_drawdown_fraction=row.max_drawdown_fraction,
        max_open_positions=row.max_open_positions,
        max_orders_per_run=row.max_orders_per_run,
        kill_switch=bool(row.kill_switch),
    )


def update_risk_limits(
    session: Session,
    *,
    account_id: str,
    limits: RiskLimits,
    actor: str = "risk_service",
) -> RiskLimit:
    row = session.scalar(select(RiskLimit).where(RiskLimit.account_id == account_id))
    if row is None:
        raise LookupError(f"RiskLimit not found for account: {account_id}")

    row.risk_fraction = limits.risk_fraction
    row.stop_fraction = limits.stop_fraction
    row.max_daily_loss_fraction = limits.max_daily_loss_fraction
    row.max_drawdown_fraction = limits.max_drawdown_fraction
    row.max_open_positions = limits.max_open_positions
    row.max_orders_per_run = limits.max_orders_per_run
    row.kill_switch = 1 if limits.kill_switch else 0
    row.updated_at = datetime.now(timezone.utc)
    session.flush()

    from app.services.daily_risk import ensure_daily_risk_session

    ensure_daily_risk_session(session, account_id=account_id, refresh_existing=True)

    record_audit(
        session,
        actor=actor,
        action="risk_limits_updated",
        detail=f"Updated risk limits for account={account_id}; kill_switch={row.kill_switch}.",
        account_id=account_id,
    )
    return row


def record_risk_decision(
    session: Session,
    *,
    account_id: str,
    signal_id: str | None,
    approval: EntryApproval | None = None,
    verdict: str | None = None,
    reason: str | None = None,
    quantity: int | None = None,
    potential_loss=None,
) -> RiskDecision:
    if approval is not None:
        resolved_verdict = "approved" if approval.approved else "rejected"
        resolved_reason = approval.reason
        resolved_qty = approval.quantity
        resolved_loss = money(approval.potential_loss, allow_negative=False)
    else:
        resolved_verdict = (verdict or "").strip().lower()
        if resolved_verdict not in {"approved", "rejected"}:
            raise ValueError(f"Invalid verdict: {verdict!r}")
        resolved_reason = (reason or "").strip() or resolved_verdict
        resolved_qty = 0 if quantity is None else quantity
        resolved_loss = money(
            potential_loss if potential_loss is not None else "0.00",
            allow_negative=False,
        )

    decision = RiskDecision(
        account_id=account_id,
        signal_id=signal_id,
        verdict=resolved_verdict,
        reason=resolved_reason,
        quantity=resolved_qty,
        potential_loss=resolved_loss,
    )
    session.add(decision)
    session.flush()
    return decision
