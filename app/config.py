"""Environment-driven configuration.

Every value has a documented default except the credentials: the app refuses to
start without a password and, outside local development, without a session
secret. Failing at startup is intentional -- a deploy with a missing secret must
not serve requests with a silently rotating session key.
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


@dataclass(frozen=True)
class Settings:
    """Resolved application configuration."""

    data_dir: Path
    database_path: Path
    media_dir: Path
    password_hash: str
    session_secret: str
    session_secret_is_ephemeral: bool
    secure_cookies: bool
    app_env: str
    diagnostics_enabled: bool
    max_upload_bytes: int
    app_version: str = APP_VERSION

    def ensure_directories(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        (self.media_dir / "assets").mkdir(parents=True, exist_ok=True)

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

    password_hash = _read(env, "APP_PASSWORD_HASH")
    password = _read(env, "APP_PASSWORD")
    if password_hash is None:
        if password is None:
            raise ConfigError(
                "Set APP_PASSWORD_HASH (preferred) or APP_PASSWORD. "
                "Generate a hash with: python -m app.auth hash"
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

    raw_limit = _read(env, "MAX_UPLOAD_BYTES")
    try:
        max_upload_bytes = int(raw_limit) if raw_limit is not None else DEFAULT_MAX_UPLOAD_BYTES
    except ValueError as exc:
        raise ConfigError("MAX_UPLOAD_BYTES must be an integer number of bytes.") from exc
    if max_upload_bytes <= 0:
        raise ConfigError("MAX_UPLOAD_BYTES must be greater than zero.")

    return Settings(
        data_dir=data_dir,
        database_path=data_dir / "library.sqlite3",
        media_dir=data_dir / "media",
        password_hash=password_hash,
        session_secret=session_secret,
        session_secret_is_ephemeral=ephemeral,
        secure_cookies=_flag(env, "SECURE_COOKIES", default=not is_local),
        app_env=app_env,
        diagnostics_enabled=_flag(env, "ENABLE_DIAGNOSTICS", default=True),
        max_upload_bytes=max_upload_bytes,
    )
