"""Strategy definition persistence service."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.tables import StrategyDefinition
from app.strategies.sample_sma import PERIOD, STRATEGY_CODE, STRATEGY_NAME


def get_or_create_strategy(
    session: Session,
    *,
    code: str,
    name: str,
    category: str,
    origin: str,
    status: str,
    summary: str,
) -> StrategyDefinition:
    existing = session.scalar(
        select(StrategyDefinition).where(StrategyDefinition.code == code.strip())
    )
    if existing is not None:
        return existing

    strategy = StrategyDefinition(
        code=code.strip(),
        name=name.strip(),
        category=category.strip(),
        origin=origin.strip(),
        status=status.strip(),
        summary=summary.strip(),
    )
    session.add(strategy)
    session.flush()
    return strategy


def ensure_sample_strategy(session: Session) -> StrategyDefinition:
    return get_or_create_strategy(
        session,
        code=STRATEGY_CODE,
        name=STRATEGY_NAME,
        category="experimental_trend",
        origin="internal_sample",
        status="experimental",
        summary=(
            f"Experimental sample rule: close crosses above SMA({PERIOD}) with volume "
            f"above its {PERIOD}-bar average; exits on protective stop, optional target, "
            "or close below SMA."
        ),
    )
