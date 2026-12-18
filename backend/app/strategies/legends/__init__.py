"""Named research modules. None of these produce orders in this build."""

LEGEND_STATUS = {
    "minervini": "NOT_IMPLEMENTED",
    "oneil": "NOT_IMPLEMENTED",
    "ryan": "NOT_IMPLEMENTED",
    "weinstein": "NOT_IMPLEMENTED",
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


def run_legend(name: str) -> None:
    key = name.strip().lower()
    if key not in LEGEND_STATUS:
        raise KeyError(f"Unknown research module: {name}")
    raise NotImplementedError(f"{key} is not implemented. No signal was generated.")
