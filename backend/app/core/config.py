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
        return [item.strip().rstrip("/") for item in self.cors_origins.split(",") if item.strip()]

    @property
    def sqlalchemy_database_url(self) -> str:
        if self.database_url.startswith("postgresql://"):
            return self.database_url.replace("postgresql://", "postgresql+psycopg://", 1)
        return self.database_url

    def production_security_issues(self) -> list[str]:
        issues = []
        if len(self.jwt_secret_key) < 32 or self.jwt_secret_key == "development-only-change-this-secret":
            issues.append("JWT_SECRET_KEY must be a unique secret of at least 32 characters")
        if not self.bootstrap_admin_token or len(self.bootstrap_admin_token) < 32:
            issues.append("BOOTSTRAP_ADMIN_TOKEN must be configured with at least 32 characters")
        if not self.database_url.startswith(("postgresql://", "postgresql+psycopg://")):
            issues.append("DATABASE_URL must use PostgreSQL in production")
        origins = self.cors_origin_list
        if not origins or "*" in origins:
            issues.append("CORS_ORIGINS must list explicit trusted origins; wildcard is not allowed")
        if any(not origin.startswith("https://") for origin in origins):
            issues.append("Every production CORS origin must use HTTPS; local HTTP origins are not allowed")
        return issues


settings = Settings()
