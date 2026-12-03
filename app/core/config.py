from functools import lru_cache
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_WEAK_JWT_SECRETS = {
    "cambia-este-secreto-por-uno-seguro",
    "secret",
    "changeme",
    "jwt_secret",
    "tu-secreto-jwt",
}


class Settings(BaseSettings):
    # Supabase
    supabase_url: str
    supabase_key: str
    supabase_service_key: str = ""

    # JWT
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    jwt_expire_hours: int = 24

    @field_validator("jwt_secret")
    @classmethod
    def validate_jwt_secret(cls, value: str) -> str:
        """Exige al menos 32 caracteres y rechaza secretos de ejemplo."""
        cleaned = value.strip()
        if len(cleaned) < 32 or cleaned.lower() in _WEAK_JWT_SECRETS:
            raise ValueError(
                "JWT_SECRET debe tener al menos 32 caracteres y no usar valores de ejemplo."
            )
        return cleaned

    # App
    app_name: str = "FundApp API"
    app_version: str = "2.0.0"
    api_v1_prefix: str = "/api/v1"
    debug: bool = False

    # CORS (Web + Móvil)
    cors_origins: str = (
        "https://fund-app-ashen.vercel.app,"
        "http://localhost:3000,"
        "http://localhost:5173,"
        "http://localhost:8000,"
        "http://127.0.0.1:8000,"
        "capacitor://localhost,"
        "ionic://localhost"
    )
    cors_allow_all: bool = True

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    def get_cors_origins(self) -> list[str]:
        if self.cors_allow_all:
            return ["*"]
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache()
def get_settings() -> Settings:
    return Settings()
