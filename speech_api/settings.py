"""Configuration, from environment variables or .env, under the names the ecosystem's APIs use (Jwt__Key ...)."""

from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_JWT_KEY_BYTES = 32  # HMAC-SHA256


class PathSettings(BaseSettings):
    """What downloading the models needs: no key."""

    model_config = SettingsConfigDict(
        env_file=".env", extra="ignore", populate_by_name=True, env_ignore_empty=True, hide_input_in_errors=True
    )

    models_dir: Path = Field(Path("models"), validation_alias="Speech__ModelsDir")


class Settings(PathSettings):
    # The same three values as Core.Users: whoever has the key can sign a token for anyone, so there is no default.
    jwt_key: str = Field(validation_alias="Jwt__Key", repr=False)
    jwt_issuer: str = Field("MyFirstApi", validation_alias="Jwt__Issuer")
    jwt_audience: str = Field("MyFirstApiClient", validation_alias="Jwt__Audience")

    # Empty: whether a session is still open is not asked.
    core_users_base_url: str = Field("", validation_alias="CoreUsers__BaseUrl")
    session_cache_seconds: int = Field(60, ge=0, validation_alias="CoreUsers__SessionCacheSeconds")

    # Where the page's login goes, as the browser reaches it. Empty: CoreUsers__BaseUrl.
    auth_base_url: str = Field("", validation_alias="Auth__BaseUrl")

    cors_origins: list[str] = Field([], validation_alias="Cors__AllowedOrigins")

    config_dir: Path | None = Field(None, validation_alias="Speech__ConfigDir")
    cache_dir: Path = Field(Path("cache"), validation_alias="Speech__CacheDir")
    cache_hours: float = Field(24, ge=0, validation_alias="Speech__CacheHours")
    cache_max_mb: int = Field(500, ge=1, validation_alias="Speech__CacheMaxMb")
    docs: bool = Field(False, validation_alias="Speech__Docs")
    host: str = Field("127.0.0.1", validation_alias="Speech__Host")
    # 10xxx: this project's thousand; block 21, API = 1. See "Port" in docs/running.md before changing it.
    port: int = Field(10211, validation_alias="Speech__Port")

    @field_validator("jwt_key")
    @classmethod
    def _long_enough(cls, key: str) -> str:
        if len(key.encode()) < MIN_JWT_KEY_BYTES:
            raise ValueError(f"Jwt__Key must be the signing key of Core.Users, at least {MIN_JWT_KEY_BYTES} bytes")
        return key
