"""Runtime configuration. Secrets come from the environment, never from source.

Future FastAPI authentication requirement (fail-closed):
When HTTP endpoints are added in Phase 2, middleware/dependencies MUST call
`settings.require_api_token()` (or deny all requests when `API_TOKEN` is unset)
and MUST NOT silently bypass authentication when `api_token` is empty.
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
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"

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


def get_settings() -> Settings:
    return Settings()
