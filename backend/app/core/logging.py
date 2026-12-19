"""Application logging. Tokens, DB credentials, and env secrets are redacted."""

from collections.abc import Iterable
import logging
import os
import re
from urllib.parse import unquote, urlsplit

SENSITIVE_ENV_VARS = (
    "API_TOKEN",
    "KITE_API_KEY",
    "KITE_API_SECRET",
    "KITE_ACCESS_TOKEN",
    "UPSTOX_API_SECRET",
    "UPSTOX_ACCESS_TOKEN",
    "ANGEL_API_KEY",
    "ANGEL_API_SECRET",
    "ANGEL_JWT_TOKEN",
    "BROKER_API_SECRET",
    "SECRET_KEY",
)

_URL_PASSWORD_RE = re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^:@/\s]+:)([^@/\s]+)(@)")


def extract_url_secrets(url: str) -> list[str]:
    """Extract embedded password credentials from a database or service URL."""
    if not url or "://" not in url:
        return []
    try:
        parsed = urlsplit(url.strip())
    except ValueError:
        return []
    found: list[str] = []
    if parsed.password:
        found.append(parsed.password)
        decoded = unquote(parsed.password)
        if decoded and decoded != parsed.password:
            found.append(decoded)
    return found


def _normalize_secrets(secrets: Iterable[str]) -> list[str]:
    unique = {item for item in secrets if item}
    return sorted(unique, key=len, reverse=True)


def redact_text(text: str, secrets: Iterable[str]) -> str:
    """Sequentially mask all secrets and URL passwords without restoring prior matches."""
    sanitized = text
    for secret in _normalize_secrets(secrets):
        if secret in sanitized:
            sanitized = sanitized.replace(secret, "***")
    return _URL_PASSWORD_RE.sub(r"\1***\3", sanitized)


class SecretFilter(logging.Filter):
    def __init__(self, secrets: Iterable[str]) -> None:
        super().__init__()
        self.secrets = _normalize_secrets(secrets)

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        record.msg = redact_text(message, self.secrets)
        record.args = ()
        if record.exc_text:
            record.exc_text = redact_text(record.exc_text, self.secrets)
        return True


class RedactingFormatter(logging.Formatter):
    def __init__(self, fmt: str, secrets: Iterable[str]) -> None:
        super().__init__(fmt)
        self.secrets = _normalize_secrets(secrets)

    def format(self, record: logging.LogRecord) -> str:
        rendered = super().format(record)
        return redact_text(rendered, self.secrets)


def collect_runtime_secrets(
    api_token: str = "",
    database_url: str = "",
    extra_secrets: Iterable[str] | None = None,
) -> list[str]:
    """Gather explicit secrets, DB URL credentials, and sensitive env var values."""
    secrets: list[str] = []
    if api_token:
        secrets.append(api_token)
    secrets.extend(extract_url_secrets(database_url))
    secrets.extend(extract_url_secrets(os.environ.get("DATABASE_URL", "")))
    for env_name in SENSITIVE_ENV_VARS:
        val = os.environ.get(env_name, "")
        if val:
            secrets.append(val)
    if extra_secrets:
        secrets.extend(extra_secrets)
    return _normalize_secrets(secrets)


def configure_logging(
    api_token: str = "",
    database_url: str = "",
    extra_secrets: Iterable[str] | None = None,
) -> None:
    secrets = collect_runtime_secrets(
        api_token=api_token,
        database_url=database_url,
        extra_secrets=extra_secrets,
    )
    handler = logging.StreamHandler()
    handler.setFormatter(
        RedactingFormatter(
            "%(asctime)s %(levelname)s %(name)s %(message)s",
            secrets=secrets,
        )
    )
    handler.addFilter(SecretFilter(secrets))
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    logging.getLogger("legendquant").setLevel(logging.INFO)
