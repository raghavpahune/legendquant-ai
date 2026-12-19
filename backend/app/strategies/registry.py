"""Central registry of implemented trading and research strategies."""

from collections.abc import Callable

from app.strategies.framework import BaseStrategy, StrategyMetadata
from app.strategies.legends.minervini import (
    MinerviniParameters,
    MinerviniTrendTemplateStrategy,
    STRATEGY_CODE as MINERVINI_CODE,
)
from app.strategies.legends.oneil import (
    ONeilCanSlimStrategy,
    ONeilParameters,
    STRATEGY_CODE as ONEIL_CODE,
)
from app.strategies.legends.weinstein import (
    STRATEGY_CODE as WEINSTEIN_CODE,
    WeinsteinParameters,
    WeinsteinStageAnalysisStrategy,
)
from app.strategies.sample_sma import (
    STRATEGY_CODE as SAMPLE_CODE,
    SampleSmaVolumeStrategy,
)

StrategyBuilder = Callable[[], BaseStrategy]

STRATEGY_REGISTRY: dict[str, StrategyBuilder] = {
    SAMPLE_CODE: lambda: SampleSmaVolumeStrategy(),
    MINERVINI_CODE: lambda: MinerviniTrendTemplateStrategy(),
    ONEIL_CODE: lambda: ONeilCanSlimStrategy(),
    WEINSTEIN_CODE: lambda: WeinsteinStageAnalysisStrategy(),
}


def is_strategy_implemented(code: str) -> bool:
    return code.strip().lower() in STRATEGY_REGISTRY


def get_strategy(
    code: str,
    *,
    minervini_params: MinerviniParameters | None = None,
    oneil_params: ONeilParameters | None = None,
    weinstein_params: WeinsteinParameters | None = None,
) -> BaseStrategy:
    key = code.strip().lower()
    if key == MINERVINI_CODE:
        return MinerviniTrendTemplateStrategy(minervini_params)
    if key == ONEIL_CODE:
        return ONeilCanSlimStrategy(oneil_params)
    if key == WEINSTEIN_CODE:
        return WeinsteinStageAnalysisStrategy(weinstein_params)
    builder = STRATEGY_REGISTRY.get(key)
    if builder is None:
        raise ValueError(f"Strategy '{code}' is not implemented.")
    return builder()


def list_implemented_strategies() -> list[BaseStrategy]:
    return [builder() for builder in STRATEGY_REGISTRY.values()]


def list_strategy_metadata() -> list[StrategyMetadata]:
    return [strat.metadata for strat in list_implemented_strategies()]
