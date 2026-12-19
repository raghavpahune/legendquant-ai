"""Runtime configuration. Secrets come from the environment, never from source.

Authentication is fail-closed via `settings.require_api_token()`. Broker
market-data credentials are optional environment variables and default to empty.
"""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    database_url: str = ""
    api_token: str = ""
    host: str = "127.0.0.1"
    port: int = 8000
    rate_limit_per_minute: int = 300
    sample_csv: str = ""
    historical_data_dir: str = ""
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"
    market_data_timeout_seconds: float = 10.0

    # Optional provider credentials (strictly env/.env supplied, never hardcoded)
    kite_api_key: str = ""
    kite_access_token: str = ""
    upstox_access_token: str = ""
    angel_api_key: str = ""
    angel_jwt_token: str = ""

    model_config = SettingsConfigDict(
        env_file=str(REPO_ROOT / ".env"),
        extra="ignore",
    )

    def resolved_cors_origins(self) -> list[str]:
        origins = [item.strip() for item in self.cors_origins.split(",") if item.strip()]
        if "*" in origins:
            raise ValueError("Wildcard CORS origin '*' is prohibited.")
        return origins

    def is_auth_configured(self) -> bool:
        return bool(self.api_token.strip())

    def require_api_token(self) -> str:
        """Fail closed when API_TOKEN is unset or blank."""
        token = self.api_token.strip()
        if not token:
            raise RuntimeError(
                "API_TOKEN is not configured; API authentication fails closed."
            )
        return token

    def resolved_database_url(self) -> str:
        if self.database_url.strip():
            return self.database_url.strip()
        db_path = (REPO_ROOT / "data" / "legendquant.db").as_posix()
        return f"sqlite:///{db_path}"

    def resolved_sample_csv(self) -> Path:
        if self.sample_csv.strip():
            return Path(self.sample_csv)
        return REPO_ROOT / "data" / "sample" / "lqdemo_daily.csv"

    def resolved_historical_data_dir(self) -> Path:
        if self.historical_data_dir.strip():
            return Path(self.historical_data_dir.strip()).resolve()
        return (REPO_ROOT / "data" / "historical").resolve()

    def sensitive_secrets(self) -> list[str]:
        """Collect configured secret strings for log and traceback redaction."""
        candidates = (
            self.api_token,
            self.kite_api_key,
            self.kite_access_token,
            self.upstox_access_token,
            self.angel_api_key,
            self.angel_jwt_token,
        )
        return [val.strip() for val in candidates if val and val.strip()]


def get_settings() -> Settings:
    return Settings()
