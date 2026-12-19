"""Quantitative strategy framework and implemented strategy modules."""

from app.strategies.framework import (
    BaseStrategy,
    FundamentalSnapshot,
    PositionSizingInputs,
    RuleCheck,
    SignalAction,
    StrategyClassification,
    StrategyEvaluationInput,
    StrategyMetadata,
    StrategySignalResult,
)
from app.strategies.legends.minervini import (
    MinerviniParameters,
    MinerviniTrendTemplateStrategy,
)
from app.strategies.legends.oneil import (
    ONeilCanSlimStrategy,
    ONeilParameters,
)
from app.strategies.legends.weinstein import (
    WeinsteinParameters,
    WeinsteinStage,
    WeinsteinStageAnalysisStrategy,
)
from app.strategies.registry import (
    STRATEGY_REGISTRY,
    get_strategy,
    is_strategy_implemented,
    list_implemented_strategies,
    list_strategy_metadata,
)
from app.strategies.sample_sma import SampleSmaVolumeStrategy

__all__ = [
    "BaseStrategy",
    "FundamentalSnapshot",
    "MinerviniParameters",
    "MinerviniTrendTemplateStrategy",
    "ONeilCanSlimStrategy",
    "ONeilParameters",
    "PositionSizingInputs",
    "RuleCheck",
    "STRATEGY_REGISTRY",
    "SampleSmaVolumeStrategy",
    "SignalAction",
    "StrategyClassification",
    "StrategyEvaluationInput",
    "StrategyMetadata",
    "StrategySignalResult",
    "WeinsteinParameters",
    "WeinsteinStage",
    "WeinsteinStageAnalysisStrategy",
    "get_strategy",
    "is_strategy_implemented",
    "list_implemented_strategies",
    "list_strategy_metadata",
]
