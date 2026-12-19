"""Named research modules.

Only modules explicitly verified with signal-generation tests are marked IMPLEMENTED.
All remaining modules stay NOT_IMPLEMENTED and produce no signals or orders.
"""

from app.strategies.framework import StrategyEvaluationInput, StrategySignalResult
from app.strategies.legends.minervini import MinerviniTrendTemplateStrategy
from app.strategies.legends.oneil import ONeilCanSlimStrategy
from app.strategies.legends.weinstein import WeinsteinStageAnalysisStrategy

LEGEND_STATUS = {
    "minervini": "IMPLEMENTED",
    "oneil": "IMPLEMENTED",
    "ryan": "NOT_IMPLEMENTED",
    "weinstein": "IMPLEMENTED",
    "seykota": "NOT_IMPLEMENTED",
    "simons": "NOT_IMPLEMENTED",
    "tudor_jones": "NOT_IMPLEMENTED",
    "druckenmiller": "NOT_IMPLEMENTED",
    "dalio": "NOT_IMPLEMENTED",
    "buffett": "NOT_IMPLEMENTED",
    "munger": "NOT_IMPLEMENTED",
    "lynch": "NOT_IMPLEMENTED",
    "graham": "NOT_IMPLEMENTED",
    "greenblatt": "NOT_IMPLEMENTED",
    "bogle": "NOT_IMPLEMENTED",
    "pabrai": "NOT_IMPLEMENTED",
    "jhunjhunwala": "NOT_IMPLEMENTED",
    "kedia": "NOT_IMPLEMENTED",
    "veliyath": "NOT_IMPLEMENTED",
}


def run_legend(
    name: str, eval_input: StrategyEvaluationInput | None = None
) -> StrategySignalResult:
    key = name.strip().lower()
    if key not in LEGEND_STATUS:
        raise KeyError(f"Unknown research module: {name}")
    if LEGEND_STATUS[key] != "IMPLEMENTED":
        raise NotImplementedError(f"{key} is not implemented. No signal was generated.")
    if eval_input is None:
        raise ValueError(f"eval_input is required to run implemented module '{key}'.")
    if key == "minervini":
        return MinerviniTrendTemplateStrategy().evaluate(eval_input)
    if key == "oneil":
        return ONeilCanSlimStrategy().evaluate(eval_input)
    if key == "weinstein":
        return WeinsteinStageAnalysisStrategy().evaluate(eval_input)
    raise NotImplementedError(f"{key} dispatcher is not configured.")
