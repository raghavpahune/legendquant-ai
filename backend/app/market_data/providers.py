"""Broker adapters.

Kite Connect 3 documents historical candles at
https://kite.trade/docs/connect/v3/historical/
and streaming at https://kite.trade/docs/connect/v3/websocket/.

Upstox documents a v3 market-data feed, and its v2 historical candle page is
marked deprecated. No adapter calls either vendor until that client is written
against the page that is current at implementation time.
"""


class ProviderNotImplemented(NotImplementedError):
    pass


class KiteConnectProvider:
    name = "kite_connect"

    def load_bars(self) -> list:
        raise ProviderNotImplemented(
            "Kite Connect is not implemented. No request was sent to Zerodha."
        )


class UpstoxProvider:
    name = "upstox"

    def load_bars(self) -> list:
        raise ProviderNotImplemented(
            "Upstox is not implemented. No request was sent to Upstox. "
            "Re-check the historical endpoint before writing this client; "
            "the v2 historical page has been marked deprecated by the vendor."
        )
