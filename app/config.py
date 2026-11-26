"""Environment-driven configuration.

Sign-in is off by default so the library runs locally without a password. In that
mode pages, images and the browser API are open, and ingestion accepts requests
from this machine only. Set ``AUTH_ENABLED=1`` together with ``APP_PASSWORD`` (or
``APP_PASSWORD_HASH``) and ``INGEST_TOKEN`` before exposing the app to anyone
else; outside local development a session secret is required either way.
"""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from app import APP_VERSION

APP_ROOT = Path(__file__).resolve().parent
REPO_ROOT = APP_ROOT.parent
DEFAULT_DATA_DIR = REPO_ROOT / "data"
DEFAULT_MAX_UPLOAD_BYTES = 8 * 1024 * 1024
DEFAULT_MAX_STORY_BYTES = 64 * 1024 * 1024
DEFAULT_MAX_SPREADS = 200
DEFAULT_MAX_IMAGE_PIXELS = 40_000_000
LOCAL_ENVIRONMENTS = {"development", "dev", "local", "test"}


class ConfigError(RuntimeError):
    """The environment cannot produce a usable configuration."""


def _read(env: Mapping[str, str], name: str, default: str | None = None) -> str | None:
    raw = env.get(name)
    if raw is None:
        return default
    raw = raw.strip()
    return raw or default


def _flag(env: Mapping[str, str], name: str, default: bool) -> bool:
    raw = _read(env, name)
    if raw is None:
        return default
    return raw.lower() in {"1", "true", "yes", "on"}


def _integer(
    env: Mapping[str, str], name: str, default: int, *, minimum: int = 1
) -> int:
    raw = _read(env, name)
    try:
        value = int(raw) if raw is not None else default
    except ValueError as exc:
        raise ConfigError(f"{name} must be an integer.") from exc
    if value < minimum:
        raise ConfigError(f"{name} must be at least {minimum}.")
    return value


@dataclass(frozen=True)
class Settings:
    """Resolved application configuration."""

    data_dir: Path
    database_path: Path
    media_dir: Path
    auth_enabled: bool
    password_hash: str | None
    session_secret: str
    session_secret_is_ephemeral: bool
    ingest_token: str
    secure_cookies: bool
    app_env: str
    max_upload_bytes: int
    max_story_bytes: int
    max_spreads: int
    max_image_pixels: int
    app_version: str = APP_VERSION

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.media_dir / "assets").mkdir(parents=True, exist_ok=True)
        (self.media_dir / "staging").mkdir(parents=True, exist_ok=True)

    @property
    def data_dir_inside_repo(self) -> bool:
        """True when storage sits under the code root that a deploy replaces."""
        try:
            self.data_dir.relative_to(REPO_ROOT)
        except ValueError:
            return False
        return True


def load_settings(env: Mapping[str, str] | None = None) -> Settings:
    """Build settings from a mapping (the process environment by default)."""
    env = os.environ if env is None else env

    app_env = (
        _read(env, "APP_ENV")
        or ("production" if env.get("ALTARE") else "development")
    ).lower()
    is_local = app_env in LOCAL_ENVIRONMENTS

    raw_data_dir = _read(env, "DATA_DIR")
    if raw_data_dir is None:
        data_dir = DEFAULT_DATA_DIR
    else:
        data_dir = Path(raw_data_dir).expanduser()
        if not data_dir.is_absolute():
            data_dir = REPO_ROOT / data_dir
    data_dir = data_dir.resolve()

    auth_enabled = _flag(env, "AUTH_ENABLED", default=False)

    password_hash: str | None = None
    if auth_enabled:
        password_hash = _read(env, "APP_PASSWORD_HASH")
        password = _read(env, "APP_PASSWORD")
        if password_hash is None:
            if password is None:
                raise ConfigError(
                    "Set APP_PASSWORD_HASH (preferred) or APP_PASSWORD when "
                    "AUTH_ENABLED=1. Generate a hash with: python -m app.auth hash"
                )
            from app.auth import hash_password

            password_hash = hash_password(password)
        elif not password_hash.startswith("scrypt$"):
            raise ConfigError(
                "APP_PASSWORD_HASH is not a value produced by: python -m app.auth hash"
            )

    session_secret = _read(env, "SESSION_SECRET")
    ephemeral = session_secret is None
    if ephemeral:
        if not is_local:
            raise ConfigError(
                "SESSION_SECRET must be set outside local development, otherwise "
                "every restart and deploy silently signs the owner out."
            )
        session_secret = secrets.token_urlsafe(32)

    ingest_token = _read(env, "INGEST_TOKEN") or ""
    if auth_enabled and not ingest_token:
        raise ConfigError(
            "Set INGEST_TOKEN, the bearer token used by the upload client, when "
            "AUTH_ENABLED=1. Generate one with: "
            'python -c "import secrets; print(secrets.token_urlsafe(32))"'
        )
    if ingest_token and len(ingest_token) < 16:
        raise ConfigError("INGEST_TOKEN must be at least 16 characters long.")

    return Settings(
        data_dir=data_dir,
        database_path=data_dir / "library.sqlite3",
        media_dir=data_dir / "media",
        auth_enabled=auth_enabled,
        password_hash=password_hash,
        session_secret=session_secret,
        session_secret_is_ephemeral=ephemeral,
        ingest_token=ingest_token,
        secure_cookies=_flag(env, "SECURE_COOKIES", default=not is_local),
        app_env=app_env,
        max_upload_bytes=_integer(env, "MAX_UPLOAD_BYTES", DEFAULT_MAX_UPLOAD_BYTES),
        max_story_bytes=_integer(env, "MAX_STORY_BYTES", DEFAULT_MAX_STORY_BYTES),
        max_spreads=_integer(env, "MAX_SPREADS", DEFAULT_MAX_SPREADS),
        max_image_pixels=_integer(
            env, "MAX_IMAGE_PIXELS", DEFAULT_MAX_IMAGE_PIXELS, minimum=1
        ),
    )
