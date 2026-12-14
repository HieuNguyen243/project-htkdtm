"""Shared admin configuration and connection behavior, without network calls."""
import importlib
from pathlib import Path
import sys
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bi import database_config
from bi.database_config import load_database_config


def write_config(path, **overrides):
    settings = {"DB_HOST": "pooler.example.invalid", "DB_PORT": "5432", "DB_NAME": "postgres",
                "DB_USER": "postgres.test-project", "DB_PASSWORD": "test-password-only"}
    settings.update(overrides)
    path.write_text("\n".join(f"{key}='{value}'" for key, value in settings.items()), encoding="utf-8")
    return path


def test_shared_admin_config_preserves_raw_password_and_ssl(tmp_path):
    path = write_config(tmp_path / ".env", DB_PASSWORD="test#password@with-symbols")
    config = load_database_config(env_file=path, environ={})
    assert config["user"] == "postgres.test-project"
    assert config["password"] == "test#password@with-symbols"
    assert config["sslmode"] == "require"
    assert "options" not in config


def test_central_config_overrides_legacy_and_environment_overrides_central(tmp_path):
    legacy = tmp_path / ".env.reader"
    legacy.write_text("BI_DB_USER=old-user\nBI_DB_PASSWORD=old-password", encoding="utf-8")
    central = write_config(tmp_path / ".env")
    config = load_database_config(env_file=central, legacy_file=legacy,
                                  environ={"DB_PASSWORD": "environment-test-password"})
    assert config["user"] == "postgres.test-project"
    assert config["password"] == "environment-test-password"


def test_explicit_empty_password_does_not_use_stale_legacy_password(tmp_path):
    legacy = tmp_path / ".env.reader"
    legacy.write_text("BI_DB_PASSWORD=stale-secret", encoding="utf-8")
    central = write_config(tmp_path / ".env", DB_PASSWORD="")
    with pytest.raises(RuntimeError, match="DB_PASSWORD") as error:
        load_database_config(env_file=central, legacy_file=legacy, environ={})
    assert "stale-secret" not in str(error.value)


def test_legacy_names_remain_supported(tmp_path):
    legacy = tmp_path / ".env.reader"
    legacy.write_text("BI_DB_HOST=pooler.example.invalid\nBI_DB_PORT=5432\nBI_DB_NAME=postgres\n"
                      "BI_DB_USER=postgres.project\nBI_DB_PASSWORD=test-only", encoding="utf-8")
    config = load_database_config(env_file=tmp_path / "missing.env", legacy_file=legacy, environ={})
    assert config["user"] == "postgres.project"
    assert config["port"] == 5432


@pytest.mark.parametrize("mode", ["cloud", "cloud_admin"])
def test_importer_accepts_shared_admin_in_both_cloud_modes(tmp_path, monkeypatch, mode):
    central = write_config(tmp_path / ".env")
    monkeypatch.setattr(database_config, "CENTRAL_ENV_FILE", central)
    monkeypatch.setenv("BI_ENV", mode)
    for suffix in database_config.DATABASE_KEYS:
        monkeypatch.delenv("DB_" + suffix, raising=False)
        monkeypatch.delenv("BI_DB_" + suffix, raising=False)
    config = importlib.import_module("bi.importer.config")
    config = importlib.reload(config)
    assert config.DB_CONFIG["user"] == "postgres.test-project"
