"""Environment-based application configuration (A1).

Everything that varies between machines (database URL, API keys, model name,
pricing file) comes from environment variables or a local ``.env`` file.
No secret is ever stored in the repository.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", str(REPO_DIR / ".env")), extra="ignore")

    app_name: str = "RoleLens"
    app_version: str = "0.1.0"
    environment: str = Field(default="development", alias="ENVIRONMENT")

    # Database. SQLite is used for local dev/tests; docker-compose sets PostgreSQL.
    database_url: str = Field(default=f"sqlite:///{(REPO_DIR / 'rolelens.db').as_posix()}", alias="DATABASE_URL")

    cors_origins: str = Field(default="http://localhost:3000", alias="CORS_ORIGINS")

    # --- LLM (shared client) -------------------------------------------------
    llm_provider: str = Field(default="mock", alias="LLM_PROVIDER")  # mock | anthropic | openai
    llm_model: str = Field(default="mock-model", alias="LLM_MODEL")
    llm_model_version: str | None = Field(default=None, alias="LLM_MODEL_VERSION")
    llm_temperature: float = Field(default=0.0, alias="LLM_TEMPERATURE")
    llm_max_output_tokens: int = Field(default=1024, alias="LLM_MAX_OUTPUT_TOKENS")
    llm_pricing_file: str = Field(default=str(BACKEND_DIR / "config" / "llm_pricing.json"), alias="LLM_PRICING_FILE")
    anthropic_api_key: str | None = Field(default=None, alias="ANTHROPIC_API_KEY")
    openai_api_key: str | None = Field(default=None, alias="OPENAI_API_KEY")
    openai_base_url: str | None = Field(default=None, alias="OPENAI_BASE_URL")

    # --- Experimental controls (identical for every condition) ---------------
    step_budget: int = Field(default=35, alias="STEP_BUDGET")
    run_token_budget: int = Field(default=400_000, alias="RUN_TOKEN_BUDGET")
    # Spend guard per experiment (USD of priced model calls). 0 disables. Protects a small prepaid credit.
    experiment_cost_cap_usd: float = Field(default=2.0, alias="EXPERIMENT_COST_CAP_USD")

    # --- Paths ----------------------------------------------------------------
    artifacts_dir: str = Field(default=str(REPO_DIR / "artifacts"), alias="ARTIFACTS_DIR")
    dashboards_config: str = Field(default=str(BACKEND_DIR / "config" / "dashboards.json"), alias="DASHBOARDS_CONFIG")
    persona_engine_config_dir: str = Field(default=str(BACKEND_DIR / "config" / "persona_engine"), alias="PERSONA_ENGINE_CONFIG_DIR")
    headless: bool = Field(default=True, alias="HEADLESS")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


def reset_settings_cache() -> None:
    get_settings.cache_clear()
