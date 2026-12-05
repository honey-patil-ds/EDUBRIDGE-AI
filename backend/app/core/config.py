from urllib.parse import urlsplit

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "EduBridge AI"
    database_url: str = "sqlite:///./edubridge-real.db"
    jwt_secret_key: str = "development-only-secret-change-before-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    allowed_origins: str = "http://localhost:5173,http://localhost,http://127.0.0.1:5173,http://127.0.0.1"
    cookie_secure: bool = False
    environment: str = "development"
    seed_demo_data: bool = False
    initial_admin_name: str | None = None
    initial_admin_email: str | None = None
    initial_admin_password: str | None = None

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origins(self) -> list[str]:
        origins = [origin.strip() for origin in self.allowed_origins.split(",") if origin.strip()]
        return [origin if "://" in origin else f"https://{origin}" for origin in origins]

    @model_validator(mode="after")
    def validate_production_security(self):
        if self.environment.lower() == "production":
            if self.jwt_secret_key == "development-only-secret-change-before-production" or len(self.jwt_secret_key) < 32:
                raise ValueError("Production requires a strong JWT_SECRET_KEY of at least 32 characters")
            if not self.cookie_secure:
                raise ValueError("COOKIE_SECURE must be enabled in production")
            origins = [urlsplit(origin) for origin in self.cors_origins]
            if not origins or any(
                origin.scheme != "https"
                or not origin.hostname
                or "*" in origin.netloc
                or origin.path not in {"", "/"}
                or origin.query
                or origin.fragment
                or origin.hostname.lower() in {"localhost", "127.0.0.1", "::1"}
                for origin in origins
            ):
                raise ValueError("Production requires an explicit HTTPS CORS origin allowlist without localhost")
            if self.seed_demo_data:
                raise ValueError("SEED_DEMO_DATA must be disabled in production")

        bootstrap_values = (
            self.initial_admin_name,
            self.initial_admin_email,
            self.initial_admin_password,
        )
        if any(value and value.strip() for value in bootstrap_values):
            if not all(value and value.strip() for value in bootstrap_values):
                raise ValueError("INITIAL_ADMIN_NAME, INITIAL_ADMIN_EMAIL, and INITIAL_ADMIN_PASSWORD must be set together")
            if len(self.initial_admin_password or "") < 14:
                raise ValueError("INITIAL_ADMIN_PASSWORD must be at least 14 characters")
            if "@" not in (self.initial_admin_email or ""):
                raise ValueError("INITIAL_ADMIN_EMAIL must be a valid email address")
        return self


settings = Settings()
