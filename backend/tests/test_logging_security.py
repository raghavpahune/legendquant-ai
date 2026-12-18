"""Tests for secret redaction in logging and fail-closed token validation."""

import logging

import pytest

from app.core.config import Settings
from app.core.logging import SecretFilter, configure_logging


def test_secret_filter_redacts_multiple_secrets_without_restoring_earlier_ones() -> None:
    flt = SecretFilter(["token-alpha-123", "db-pass-xyz"])
    record = logging.LogRecord(
        name="legendquant",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="connecting with api=%s and password=%s",
        args=("token-alpha-123", "db-pass-xyz"),
        exc_info=None,
    )
    assert flt.filter(record) is True
    rendered = record.getMessage()
    assert "token-alpha-123" not in rendered
    assert "db-pass-xyz" not in rendered
    assert rendered == "connecting with api=*** and password=***"


def test_secret_filter_handles_overlapping_secret_lengths() -> None:
    flt = SecretFilter(["secret", "secret-longer-token"])
    record = logging.LogRecord(
        name="legendquant",
        level=logging.INFO,
        pathname=__file__,
        lineno=10,
        msg="header=secret-longer-token",
        args=(),
        exc_info=None,
    )
    flt.filter(record)
    assert record.getMessage() == "header=***"


def test_configure_logging_redacts_db_credentials_and_tracebacks(
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("KITE_API_SECRET", "kite-secret-999")
    configure_logging(
        api_token="api-secret-111",
        database_url="postgresql+psycopg://legendquant:pg-secret-222@127.0.0.1:5432/legendquant",
    )
    logger = logging.getLogger("legendquant.test")
    try:
        raise RuntimeError(
            "failed token=api-secret-111 url=postgresql+psycopg://legendquant:pg-secret-222@127.0.0.1:5432/legendquant env=kite-secret-999"
        )
    except RuntimeError:
        logger.exception("auth failure for token=%s", "api-secret-111")

    captured = capsys.readouterr().err
    assert "api-secret-111" not in captured
    assert "pg-secret-222" not in captured
    assert "kite-secret-999" not in captured
    assert "***" in captured


def test_settings_api_token_fail_closed_check() -> None:
    empty_settings = Settings(api_token="")
    with pytest.raises(RuntimeError):
        empty_settings.require_api_token()

    valid_settings = Settings(api_token="strong-dev-token")
    assert valid_settings.require_api_token() == "strong-dev-token"
