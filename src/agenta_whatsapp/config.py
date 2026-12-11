from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "dev"
    app_secret: str = "change-me"
    log_level: str = "INFO"

    database_url: str = "postgresql+asyncpg://agenta:agenta@localhost:5432/agenta_whatsapp"
    redis_url: str = "redis://localhost:6379/0"

    llm_model: str = "gpt-6-luna"
    llm_api_key: str = ""
    llm_base_url: str = "https://api.openai.com/v1"

    wa_phone_number_id: str = ""
    wa_access_token: str = ""
    wa_verify_token: str = ""
    wa_app_secret: str = ""

    erp_adapter: str = "aliados_movil"
    erp_base_url: str = ""
    erp_api_key: str = ""

    bancard_api_key: str = ""
    bancard_base_url: str = ""
    pagopar_api_key: str = ""
    pagopar_base_url: str = ""


settings = Settings()
