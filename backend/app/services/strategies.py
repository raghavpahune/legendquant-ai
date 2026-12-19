"""Strategy definition persistence service."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.tables import StrategyDefinition
from app.strategies.legends.minervini import (
    STRATEGY_CODE as MINERVINI_CODE,
    MinerviniTrendTemplateStrategy,
)
from app.strategies.legends.oneil import (
    ONeilCanSlimStrategy,
    STRATEGY_CODE as ONEIL_CODE,
)
from app.strategies.legends.weinstein import (
    STRATEGY_CODE as WEINSTEIN_CODE,
    WeinsteinStageAnalysisStrategy,
)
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


def ensure_strategy_for_code(session: Session, strategy_code: str) -> StrategyDefinition:
    """Idempotently register any framework-implemented strategy into SQLAlchemy."""
    key = strategy_code.strip().lower()
    if key == STRATEGY_CODE:
        return ensure_sample_strategy(session)
    if key == MINERVINI_CODE:
        meta = MinerviniTrendTemplateStrategy().metadata
        return get_or_create_strategy(
            session,
            code=meta.code,
            name=meta.name,
            category="sepa_trend_template",
            origin="mark_minervini",
            status="implemented",
            summary=meta.published_methodology,
        )
    if key == ONEIL_CODE:
        meta = ONeilCanSlimStrategy().metadata
        return get_or_create_strategy(
            session,
            code=meta.code,
            name=meta.name,
            category="canslim_growth",
            origin="william_oneil",
            status="implemented",
            summary=meta.published_methodology,
        )
    if key == WEINSTEIN_CODE:
        meta = WeinsteinStageAnalysisStrategy().metadata
        return get_or_create_strategy(
            session,
            code=meta.code,
            name=meta.name,
            category="stage_analysis",
            origin="stan_weinstein",
            status="implemented",
            summary=meta.published_methodology,
        )
    raise ValueError(f"Strategy '{strategy_code}' is not implemented.")


def seed_available_strategies(session: Session) -> list[StrategyDefinition]:
    """Seed all currently implemented strategies idempotently."""
    return [
        ensure_strategy_for_code(session, STRATEGY_CODE),
        ensure_strategy_for_code(session, MINERVINI_CODE),
        ensure_strategy_for_code(session, ONEIL_CODE),
        ensure_strategy_for_code(session, WEINSTEIN_CODE),
    ]
