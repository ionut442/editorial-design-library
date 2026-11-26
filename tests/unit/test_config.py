from __future__ import annotations

import pytest

from app.auth import verify_password
from app.config import REPO_ROOT, ConfigError, load_settings


def test_missing_password_is_a_config_error():
    with pytest.raises(ConfigError, match="APP_PASSWORD_HASH"):
        load_settings({"APP_ENV": "development"})


def test_production_requires_a_session_secret():
    with pytest.raises(ConfigError, match="SESSION_SECRET"):
        load_settings({"APP_ENV": "production", "APP_PASSWORD": "secret"})


def test_production_defaults_to_secure_cookies(tmp_path):
    settings = load_settings(
        {
            "APP_ENV": "production",
            "APP_PASSWORD": "secret",
            "SESSION_SECRET": "s" * 32,
            "DATA_DIR": str(tmp_path / "data"),
        }
    )
    assert settings.secure_cookies is True
    assert settings.diagnostics_enabled is True


def test_development_allows_an_ephemeral_session_secret(tmp_path):
    settings = load_settings(
        {
            "APP_ENV": "development",
            "APP_PASSWORD": "secret",
            "DATA_DIR": str(tmp_path / "data"),
        }
    )
    assert settings.session_secret_is_ephemeral is True
    assert settings.secure_cookies is False


def test_plaintext_password_is_hashed_on_load(tmp_path):
    settings = load_settings(
        {
            "APP_ENV": "development",
            "APP_PASSWORD": "plain text password",
            "SESSION_SECRET": "s" * 32,
            "DATA_DIR": str(tmp_path / "data"),
        }
    )
    assert settings.password_hash.startswith("scrypt$")
    assert verify_password("plain text password", settings.password_hash)


def test_invalid_password_hash_is_rejected(tmp_path):
    with pytest.raises(ConfigError, match="APP_PASSWORD_HASH"):
        load_settings(
            {
                "APP_ENV": "development",
                "APP_PASSWORD_HASH": "plaintext",
                "SESSION_SECRET": "s" * 32,
                "DATA_DIR": str(tmp_path / "data"),
            }
        )


def test_relative_data_dir_resolves_against_the_code_root():
    settings = load_settings(
        {
            "APP_ENV": "development",
            "APP_PASSWORD": "secret",
            "DATA_DIR": "data",
        }
    )
    assert settings.data_dir == (REPO_ROOT / "data").resolve()
    assert settings.database_path.name == "library.sqlite3"
    assert settings.data_dir_inside_repo is True


def test_absolute_data_dir_outside_the_repo_is_not_flagged(tmp_path):
    settings = load_settings(
        {
            "APP_ENV": "development",
            "APP_PASSWORD": "secret",
            "DATA_DIR": str(tmp_path / "outside"),
        }
    )
    assert settings.data_dir_inside_repo is False


def test_upload_limit_is_configurable(tmp_path):
    settings = load_settings(
        {
            "APP_ENV": "development",
            "APP_PASSWORD": "secret",
            "DATA_DIR": str(tmp_path / "data"),
            "MAX_UPLOAD_BYTES": "2048",
        }
    )
    assert settings.max_upload_bytes == 2048


@pytest.mark.parametrize("value", ["not-a-number", "0", "-5"])
def test_invalid_upload_limit_is_rejected(tmp_path, value):
    with pytest.raises(ConfigError, match="MAX_UPLOAD_BYTES"):
        load_settings(
            {
                "APP_ENV": "development",
                "APP_PASSWORD": "secret",
                "DATA_DIR": str(tmp_path / "data"),
                "MAX_UPLOAD_BYTES": value,
            }
        )


def test_altare_environment_implies_production():
    with pytest.raises(ConfigError, match="SESSION_SECRET"):
        load_settings({"ALTARE": "1", "APP_PASSWORD": "secret"})
