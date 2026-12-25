"""Dual-mode application configuration (local prototype vs hosted service)."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
SAMPLE_DATA_DIR = BASE_DIR / "sample_data"
FRONTEND_DIST_DIR = BASE_DIR / "frontend" / "dist"
FAQ_PATH = BASE_DIR / "backend" / "data" / "faq.json"


def _get_bool(name: str, default: bool = False) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_name: str
    app_mode: str  # "local" or "hosted"
    database_url: str
    sqlite_path: Path
    secret_key: str
    session_ttl_hours: int
    session_cookie_name: str
    cookie_secure: bool
    allow_open_signup: bool
    retention_policy_label: str
    host: str
    port: int
    app_base_url: str
    allowed_origins: list[str]
    # Login throttling
    max_login_attempts: int
    login_window_minutes: int
    # Password reset
    reset_token_ttl_minutes: int
    smtp_host: str | None
    smtp_port: int
    smtp_from: str | None
    # Hosted identity provider (placeholder hooks for managed OIDC/Supabase/Auth0)
    oidc_issuer: str | None
    oidc_client_id: str | None
    google_client_id: str | None
    google_client_secret: str | None
    # Optional server-side LLM layer (OFF by default)
    ai_provider: str | None
    ai_provider_api_key: str | None
    ai_provider_model: str | None
    ai_rate_limit_per_hour: int
    # Backup directory (local mode)
    backup_dir: Path

    @property
    def is_hosted(self) -> bool:
        return self.app_mode == "hosted"

    @property
    def ai_enabled(self) -> bool:
        return bool(self.ai_provider and self.ai_provider_api_key)

    @property
    def email_configured(self) -> bool:
        return bool(self.smtp_host and self.smtp_from)

    @property
    def mode_summary(self) -> dict:
        if self.is_hosted:
            return {
                "mode": "hosted",
                "label": "Hosted mode (PostgreSQL + managed configuration)",
                "storage": "PostgreSQL via DATABASE_URL with external backups",
                "auth": (
                    "Google sign-in + salted password hashing + HTTPS secure session cookies"
                    if self.google_client_id and self.google_client_secret
                    else "Managed OIDC provider configured"
                    if self.oidc_issuer
                    else "Salted password hashing + HTTPS secure session cookies"
                ),
                "email_reset": (
                    "Verified email delivery via SMTP"
                    if self.email_configured
                    else "SMTP not configured (configure SMTP_HOST/SMTP_FROM before production)"
                ),
                "ai_layer": (
                    f"Optional LLM layer enabled server-side ({self.ai_provider})"
                    if self.ai_enabled
                    else "Deterministic guided assistant only (external AI disabled)"
                ),
                "google_sign_in": bool(self.google_client_id and self.google_client_secret),
                "durability_note": (
                    "Hosted mode expects a durable managed PostgreSQL database, automated backups, "
                    "TLS termination, and secrets managed in deployment settings."
                ),
            }
        return {
            "mode": "local",
            "label": "Local prototype mode (SQLite)",
            "storage": f"Local SQLite file ({self.sqlite_path.name})",
            "auth": (
                "Google sign-in + salted PBKDF2-SHA256 password hashes + HttpOnly session cookies + owner-scoped queries"
                if self.google_client_id and self.google_client_secret
                else "Salted PBKDF2-SHA256 password hashes + HttpOnly session cookies + owner-scoped queries"
            ),
            "email_reset": (
                "Password-reset links are printed to the server console (no email service configured)"
                if not self.email_configured
                else "SMTP email delivery configured"
            ),
            "ai_layer": (
                f"Optional LLM layer enabled server-side ({self.ai_provider})"
                if self.ai_enabled
                else "Deterministic guided assistant only (no external AI API key configured)"
            ),
            "google_sign_in": bool(self.google_client_id and self.google_client_secret),
            "durability_note": (
                "Local SQLite storage is intended for local development and classroom demos. "
                "Account sign-in alone does not make local file storage durable on ephemeral hosting. "
                "Switch to APP_MODE=hosted with PostgreSQL for multi-user cloud deployments."
            ),
        }


def load_settings() -> Settings:
    on_vercel = bool(os.getenv("VERCEL"))
    if not on_vercel:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
    app_mode = os.getenv("APP_MODE", "local").strip().lower()
    if app_mode not in {"local", "hosted"}:
        app_mode = "local"

    default_sqlite_path = "/tmp/waste_analytics.db" if on_vercel else str(DATA_DIR / "waste_analytics.db")
    sqlite_path = Path(os.getenv("SQLITE_PATH", default_sqlite_path))
    database_url = os.getenv("DATABASE_URL", f"sqlite:///{sqlite_path.as_posix()}")

    secret_file = DATA_DIR / ".local_secret_key"
    secret_key = os.getenv("SECRET_KEY")
    if not secret_key:
        if app_mode == "hosted":
            raise RuntimeError("SECRET_KEY environment variable is required when APP_MODE=hosted.")
        if on_vercel:
            secret_key = secrets.token_urlsafe(48)
        elif secret_file.exists():
            secret_key = secret_file.read_text(encoding="utf-8").strip()
        else:
            secret_key = secrets.token_urlsafe(48)
            secret_file.write_text(secret_key, encoding="utf-8")

    origins_raw = os.getenv(
        "ALLOWED_ORIGINS",
        "http://127.0.0.1:8000,http://localhost:8000,http://127.0.0.1:5173,http://localhost:5173",
    )
    allowed_origins = [o.strip() for o in origins_raw.split(",") if o.strip()]

    return Settings(
        app_name="Waste Management Analytics",
        app_mode=app_mode,
        database_url=database_url,
        sqlite_path=sqlite_path,
        secret_key=secret_key,
        session_ttl_hours=int(os.getenv("SESSION_TTL_HOURS", "24")),
        session_cookie_name=os.getenv("SESSION_COOKIE_NAME", "wma_session"),
        cookie_secure=_get_bool("COOKIE_SECURE", default=(app_mode == "hosted" or on_vercel)),
        allow_open_signup=_get_bool("ALLOW_OPEN_SIGNUP", default=not on_vercel),
        retention_policy_label=os.getenv(
            "RETENTION_POLICY", "Kept until deleted by the workspace owner"
        ),
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
        app_base_url=os.getenv("APP_BASE_URL", "http://127.0.0.1:8000").rstrip("/"),
        allowed_origins=allowed_origins,
        max_login_attempts=int(os.getenv("MAX_LOGIN_ATTEMPTS", "5")),
        login_window_minutes=int(os.getenv("LOGIN_WINDOW_MINUTES", "15")),
        reset_token_ttl_minutes=int(os.getenv("RESET_TOKEN_TTL_MINUTES", "30")),
        smtp_host=os.getenv("SMTP_HOST") or None,
        smtp_port=int(os.getenv("SMTP_PORT", "587")),
        smtp_from=os.getenv("SMTP_FROM") or None,
        oidc_issuer=os.getenv("OIDC_ISSUER") or None,
        oidc_client_id=os.getenv("OIDC_CLIENT_ID") or None,
        google_client_id=os.getenv("GOOGLE_CLIENT_ID") or None,
        google_client_secret=os.getenv("GOOGLE_CLIENT_SECRET") or None,
        ai_provider=os.getenv("AI_PROVIDER") or None,
        ai_provider_api_key=os.getenv("AI_PROVIDER_API_KEY") or None,
        ai_provider_model=os.getenv("AI_PROVIDER_MODEL") or None,
        ai_rate_limit_per_hour=int(os.getenv("AI_RATE_LIMIT_PER_HOUR", "30")),
        backup_dir=Path(os.getenv("BACKUP_DIR", "/tmp/waste_analytics_backups" if on_vercel else str(DATA_DIR / "backups"))),
    )
