"""Web configuration and security settings."""

import logging
import os
from dataclasses import dataclass, field
from typing import List

from cryptography.fernet import Fernet

from src.settings import Settings as CoreSettings

logger = logging.getLogger(__name__)
core_settings = CoreSettings()

def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _fernet_key_from_env() -> str:
    """Read a Fernet key, tolerating the old `b'...'` env-file notation."""
    value = os.getenv("SECURITY_2FA_KEY", "").strip()
    if value.startswith("b'") and value.endswith("'"):
        logger.warning("Normalizing legacy b'...' notation in SECURITY_2FA_KEY")
        return value[2:-1]
    return value


@dataclass(frozen=True)
class WebSettings:
    # development | production | test
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development").strip().lower()

    # Frontend URL (OAuth redirects, email links). Keep localhost for local SPA.
    FRONTEND_URL: str = os.getenv("FRONTEND_URL", "http://localhost:5173")

    # Extra CORS origins (comma-separated), always includes FRONTEND_URL
    CORS_ORIGINS_EXTRA: str = os.getenv("CORS_ORIGINS", "")

    # Database connection URL
    DATABASE_URL: str = core_settings.POSTGRES_URL

    # JWT & cryptography. These must be supplied through the environment.
    SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "")
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "30"))

    # Fernet key for TOTP / token encryption.
    SECURITY_2FA_KEY: str = field(default_factory=_fernet_key_from_env)

    # Cookies: False for local HTTP; set COOKIE_SECURE=true behind HTTPS
    COOKIE_SECURE: bool = field(
        default_factory=lambda: _env_bool(
            "COOKIE_SECURE",
            os.getenv("ENVIRONMENT", "development").strip().lower() == "production",
        )
    )

    # OpenAPI docs: on in development, off in production unless ENABLE_DOCS=true
    ENABLE_DOCS: bool = field(
        default_factory=lambda: _env_bool(
            "ENABLE_DOCS",
            os.getenv("ENVIRONMENT", "development").strip().lower() != "production",
        )
    )

    # OAuth
    GOOGLE_CLIENT_ID: str = os.getenv("GOOGLE_CLIENT_ID", "")
    GOOGLE_CLIENT_SECRET: str = os.getenv("GOOGLE_CLIENT_SECRET", "")
    GITHUB_CLIENT_ID: str = os.getenv("GITHUB_CLIENT_ID", "")
    GITHUB_CLIENT_SECRET: str = os.getenv("GITHUB_CLIENT_SECRET", "")

    # SMTP
    SMTP_HOST: str = os.getenv("SMTP_HOST", "localhost")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "1025"))
    SMTP_USER: str = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM: str = os.getenv("SMTP_FROM", "noreply@hackflow.dev")

    @property
    def is_production(self) -> bool:
        return self.ENVIRONMENT == "production"

    @property
    def cors_origins(self) -> List[str]:
        origins = {self.FRONTEND_URL.rstrip("/")}
        for part in self.CORS_ORIGINS_EXTRA.split(","):
            part = part.strip().rstrip("/")
            if part:
                origins.add(part)
        # Local Vite defaults when developing against a different FRONTEND_URL
        if not self.is_production:
            origins.add("http://localhost:5173")
            origins.add("http://127.0.0.1:5173")
        return sorted(origins)

    def validate_for_runtime(self) -> None:
        """Fail fast when required security or database configuration is absent."""
        errors: List[str] = []
        if not self.SECRET_KEY:
            errors.append("JWT_SECRET_KEY must be set")
        if not self.SECURITY_2FA_KEY:
            errors.append("SECURITY_2FA_KEY must be set to a valid Fernet key")
        else:
            try:
                Fernet(self.SECURITY_2FA_KEY.encode())
            except (TypeError, ValueError):
                errors.append("SECURITY_2FA_KEY must be a valid Fernet key")
        if not self.DATABASE_URL:
            errors.append("POSTGRES_URL must be set")
        if errors:
            raise RuntimeError(
                "Invalid runtime configuration:\n- " + "\n- ".join(errors)
            )


settings = WebSettings()
