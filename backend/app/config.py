from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "dev"  # set ENVIRONMENT=production on deploys
    database_url: str = "postgresql+psycopg://jobpilot:jobpilot@localhost:5432/jobpilot"
    google_api_key: str = ""
    llm_model_fast: str = "gemini-3.5-flash-lite"
    llm_model_strong: str = "gemini-3.1-flash-lite"
    embedding_model: str = "models/gemini-embedding-001"
    chroma_dir: str = "./.chroma"
    app_password: str = "change-me"
    jwt_secret: str = "change-me-too"
    # configurable product rules (match score thresholds)
    threshold_priority: int = 85
    threshold_recommended: int = 70
    threshold_normal: int = 50
    cors_origins: str = "http://localhost:3000"  # comma-separated
    # automation
    scheduler_enabled: bool = False
    max_analyze_per_run: int = 5
    llm_fast_thinking_budget: int | None = None  # set 0 only for full flash models; lite models reject it
    llm_timeout_s: int = 150
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""
    # USD per 1M tokens for cost estimates (set from your provider's price sheet; 0 = unknown)
    price_in_per_mtok: float = 0.0
    price_out_per_mtok: float = 0.0


settings = Settings()


def assert_safe_for_production(cfg: Settings = settings) -> None:
    """Refuse to start a production deploy with placeholder or weak secrets."""
    if cfg.environment != "production":
        return
    problems = []
    if cfg.app_password.startswith("change-me") or len(cfg.app_password) < 12:
        problems.append("APP_PASSWORD must be set to a strong value (12+ chars)")
    if cfg.jwt_secret.startswith("change-me") or len(cfg.jwt_secret) < 32:
        problems.append("JWT_SECRET must be set to a random value (32+ chars)")
    if problems:
        raise RuntimeError("Unsafe production config: " + "; ".join(problems))
