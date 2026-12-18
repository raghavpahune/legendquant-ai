"""Portfolio valuation endpoint."""

from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session, require_api_auth
from app.api.schemas import PortfolioSummaryResponse
from app.execution.live_disabled import live_order_routing_enabled
from app.models.tables import Candle, Position
from app.services import get_portfolio_summary

router = APIRouter(
    prefix="/api/v1/portfolio",
    tags=["portfolio"],
    dependencies=[Depends(require_api_auth)],
)


@router.get("/{account_id}", response_model=PortfolioSummaryResponse)
def read_portfolio(
    account_id: str,
    session: Session = Depends(get_db_session),
) -> PortfolioSummaryResponse:
    open_positions = list(
        session.scalars(
            select(Position).where(
                Position.account_id == account_id,
                Position.status == "open",
            )
        ).all()
    )
    mark_prices: dict[str, Decimal] = {}
    for pos in open_positions:
        latest = session.scalar(
            select(Candle)
            .where(Candle.instrument_id == pos.instrument_id)
            .order_by(Candle.bar_time.desc())
            .limit(1)
        )
        if latest is not None:
            mark_prices[pos.instrument_id] = latest.close

    summary = get_portfolio_summary(session, account_id=account_id, mark_prices=mark_prices)
    return PortfolioSummaryResponse(
        account_id=summary.account_id,
        account_name=summary.account_name,
        account_type=summary.account_type,
        initial_cash=summary.initial_cash,
        cash=summary.cash,
        peak_equity=summary.peak_equity,
        open_positions_count=summary.open_positions_count,
        unrealized_pnl=summary.unrealized_pnl,
        realized_pnl=summary.realized_pnl,
        total_equity=summary.total_equity,
        live_trading_enabled=live_order_routing_enabled(),
    )
