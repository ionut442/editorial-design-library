from __future__ import annotations

import pytest

from app.auth import verify_password
from app.config import REPO_ROOT, ConfigError, load_settings
from tests.conftest import base_env


def env(tmp_path, **overrides: str | None) -> dict[str, str]:
    values = base_env(tmp_path)
    values.update(overrides)
    return {key: value for key, value in values.items() if value is not None}


def test_sign_in_is_off_by_default(tmp_path):
    settings = load_settings(
        env(
            tmp_path,
            AUTH_ENABLED=None,
            APP_PASSWORD=None,
            INGEST_TOKEN=None,
        )
    )
    assert settings.auth_enabled is False
    assert settings.password_hash is None
    assert settings.ingest_token == ""


def test_enabling_sign_in_requires_a_password(tmp_path):
    with pytest.raises(ConfigError, match="APP_PASSWORD_HASH"):
        load_settings(env(tmp_path, AUTH_ENABLED="1", APP_PASSWORD=None))


def test_missing_password_is_a_config_error(tmp_path):
    with pytest.raises(ConfigError, match="APP_PASSWORD_HASH"):
        load_settings(env(tmp_path, APP_PASSWORD=None))


def test_missing_ingest_token_is_a_config_error(tmp_path):
    with pytest.raises(ConfigError, match="INGEST_TOKEN"):
        load_settings(env(tmp_path, INGEST_TOKEN=None))


def test_short_ingest_token_is_rejected(tmp_path):
    with pytest.raises(ConfigError, match="INGEST_TOKEN"):
        load_settings(env(tmp_path, INGEST_TOKEN="short"))


def test_production_requires_a_session_secret(tmp_path):
    with pytest.raises(ConfigError, match="SESSION_SECRET"):
        load_settings(env(tmp_path, APP_ENV="production", SESSION_SECRET=None))


def test_production_defaults_to_secure_cookies(tmp_path):
    settings = load_settings(env(tmp_path, APP_ENV="production"))
    assert settings.secure_cookies is True


def test_development_allows_an_ephemeral_session_secret(tmp_path):
    settings = load_settings(env(tmp_path, SESSION_SECRET=None))
    assert settings.session_secret_is_ephemeral is True
    assert settings.secure_cookies is False


def test_plaintext_password_is_hashed_on_load(tmp_path):
    settings = load_settings(env(tmp_path, APP_PASSWORD="plain text password"))
    assert settings.password_hash.startswith("scrypt$")
    assert verify_password("plain text password", settings.password_hash)


def test_invalid_password_hash_is_rejected(tmp_path):
    with pytest.raises(ConfigError, match="APP_PASSWORD_HASH"):
        load_settings(env(tmp_path, APP_PASSWORD=None, APP_PASSWORD_HASH="plaintext"))


def test_relative_data_dir_resolves_against_the_code_root(tmp_path):
    settings = load_settings(env(tmp_path, DATA_DIR="data"))
    assert settings.data_dir == (REPO_ROOT / "data").resolve()
    assert settings.database_path.name == "library.sqlite3"
    assert settings.data_dir_inside_repo is True


def test_absolute_data_dir_outside_the_repo_is_not_flagged(tmp_path):
    settings = load_settings(env(tmp_path, DATA_DIR=str(tmp_path / "outside")))
    assert settings.data_dir_inside_repo is False


def test_ingestion_limits_have_defaults(tmp_path):
    settings = load_settings(env(tmp_path))
    assert settings.max_upload_bytes == 8 * 1024 * 1024
    assert settings.max_story_bytes == 64 * 1024 * 1024
    assert settings.max_spreads == 200
    assert settings.max_image_pixels == 40_000_000


def test_upload_limit_is_configurable(tmp_path):
    settings = load_settings(env(tmp_path, MAX_UPLOAD_BYTES="2048"))
    assert settings.max_upload_bytes == 2048


@pytest.mark.parametrize("value", ["not-a-number", "0", "-5"])
def test_invalid_upload_limit_is_rejected(tmp_path, value):
    with pytest.raises(ConfigError, match="MAX_UPLOAD_BYTES"):
        load_settings(env(tmp_path, MAX_UPLOAD_BYTES=value))


def test_altare_environment_implies_production(tmp_path):
    with pytest.raises(ConfigError, match="SESSION_SECRET"):
        load_settings(env(tmp_path, APP_ENV=None, ALTARE="1", SESSION_SECRET=None))
