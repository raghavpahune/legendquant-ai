"""Portfolio cash, peak equity, and valuation service."""

from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.money import money
from app.models.tables import Account, Position
from app.services.exceptions import InsufficientCashError


@dataclass(frozen=True)
class PortfolioSummary:
    account_id: str
    account_name: str
    account_type: str
    initial_cash: Decimal
    cash: Decimal
    peak_equity: Decimal
    open_positions_count: int
    unrealized_pnl: Decimal
    realized_pnl: Decimal
    total_equity: Decimal


def debit_for_buy(
    session: Session,
    account: Account,
    *,
    notional: Decimal,
    fee: Decimal,
) -> Account:
    gross_notional = money(notional, allow_negative=False)
    fee_val = money(fee, allow_negative=False)
    total_cost = money(gross_notional + fee_val, allow_negative=False)
    current_cash = money(account.cash, allow_negative=False)
    if total_cost > current_cash:
        raise InsufficientCashError(
            f"Account '{account.name}' has cash={current_cash}, cannot debit {total_cost}"
        )
    account.cash = money(current_cash - total_cost, allow_negative=False)
    session.flush()
    return account


def credit_from_sell(
    session: Session,
    account: Account,
    *,
    notional: Decimal,
    fee: Decimal,
    open_mtm: Decimal = Decimal("0.00"),
) -> Account:
    gross_notional = money(notional, allow_negative=False)
    fee_val = money(fee, allow_negative=False)
    proceeds = money(gross_notional - fee_val)
    new_cash = money(money(account.cash, allow_negative=False) + proceeds, allow_negative=False)
    account.cash = new_cash
    equity = money(new_cash + money(open_mtm, allow_negative=False))
    if equity > money(account.peak_equity, allow_negative=False):
        account.peak_equity = equity
    session.flush()
    return account


def update_peak_equity(session: Session, account: Account, *, equity: Decimal) -> Account:
    eq = money(equity, allow_negative=False)
    if eq > money(account.peak_equity, allow_negative=False):
        account.peak_equity = eq
        session.flush()
    return account


def get_portfolio_summary(
    session: Session,
    *,
    account_id: str,
    mark_prices: dict[str, Decimal] | None = None,
) -> PortfolioSummary:
    account = session.get(Account, account_id)
    if account is None:
        raise LookupError(f"Account not found: {account_id}")

    all_positions = list(
        session.scalars(select(Position).where(Position.account_id == account_id)).all()
    )
    open_positions = [p for p in all_positions if p.status == "open"]
    realized = money(sum((p.realized_pnl for p in all_positions), Decimal("0.00")))

    marks = mark_prices or {}
    open_market_value = Decimal("0.00")
    cost_basis = Decimal("0.00")
    for pos in open_positions:
        mark = marks.get(pos.instrument_id, pos.average_price)
        open_market_value += money(mark * Decimal(pos.quantity), allow_negative=False)
        cost_basis += money(pos.average_price * Decimal(pos.quantity), allow_negative=False)

    unrealized = money(open_market_value - cost_basis)
    cash_val = money(account.cash, allow_negative=False)
    total_eq = money(cash_val + open_market_value)

    return PortfolioSummary(
        account_id=account.id,
        account_name=account.name,
        account_type=account.account_type,
        initial_cash=money(account.initial_cash, allow_negative=False),
        cash=cash_val,
        peak_equity=money(account.peak_equity, allow_negative=False),
        open_positions_count=len(open_positions),
        unrealized_pnl=unrealized,
        realized_pnl=realized,
        total_equity=total_eq,
    )
