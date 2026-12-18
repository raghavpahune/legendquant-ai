"""Live routing is intentionally unavailable."""


class LiveTradingDisabled(RuntimeError):
    pass


def submit_live_order(*_args, **_kwargs) -> None:
    raise LiveTradingDisabled(
        "Live trading is disabled. No broker order was sent."
    )


def live_order_routing_enabled() -> bool:
    return False
