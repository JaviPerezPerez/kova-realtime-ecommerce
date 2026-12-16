from functools import lru_cache
from typing import Literal

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    environment: Literal["development", "test", "production"] = "development"

    supabase_url: str
    supabase_publishable_key: str
    supabase_secret_key: SecretStr
    # JWT service_role. Realtime valida el token del canal como JWT y no acepta
    # claves sb_secret_. Sin él la API funciona, pero sin eventos en vivo.
    supabase_realtime_key: SecretStr = SecretStr("")
    supabase_jwt_audience: str = "authenticated"
    # Solo hace falta si la URL con la que el backend alcanza Supabase no es la
    # que firma los tokens (p. ej. host.docker.internal frente a 127.0.0.1).
    supabase_jwt_issuer: str = ""

    cors_origins: str = "http://localhost:5173"
    demo_seed_enabled: bool = False

    @property
    def base_url(self) -> str:
        return self.supabase_url.rstrip("/")

    @property
    def rest_url(self) -> str:
        return f"{self.base_url}/rest/v1"

    @property
    def jwks_url(self) -> str:
        return f"{self.base_url}/auth/v1/.well-known/jwks.json"

    @property
    def jwt_issuer(self) -> str:
        return self.supabase_jwt_issuer or f"{self.base_url}/auth/v1"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip().rstrip("/") for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
