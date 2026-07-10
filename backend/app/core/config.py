from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Central app config. Values are pulled from environment variables
    (see .env.example). Kept deliberately small on Day 1 — auth and
    agent-related keys get used starting Day 2 / Day 5.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "development"
    log_level: str = "INFO"

    database_url: str = (
        "postgresql+psycopg://sentinelops:sentinelops_dev_password@postgres:5432/sentinelops"
    )
    redis_url: str = "redis://redis:6379/0"

    jwt_secret_key: str = "change_me_in_day2"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    anthropic_api_key: str = ""
    openai_api_key: str = ""


settings = Settings()
