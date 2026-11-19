from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "GREENVITA Enterprise Manager"
    environment: str = "development"
    api_v1_prefix: str = "/api/v1"
    database_url: str = "sqlite:///./greenvita_dev.db"
    jwt_secret_key: str = "development-only-change-this-secret"
    access_token_expire_minutes: int = 60
    bootstrap_admin_token: str = ""
    bootstrap_admin_email: str = "lawrencewainaina066@gmail.com"
    bootstrap_admin_name: str = "Lawrence Wainaina"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    ai_provider: str = "disabled"
    openai_api_key: str = ""
    ai_model: str = "gpt-5.5"
    ollama_base_url: str = "http://host.docker.internal:11434"
    ollama_model: str = "qwen2.5:3b"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]


settings = Settings()
