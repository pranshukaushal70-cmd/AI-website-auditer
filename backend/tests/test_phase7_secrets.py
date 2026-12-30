"""Bounded file-backed secret configuration without leaking values in errors."""

from __future__ import annotations

import os

import pytest

from brand_platform import llm
from brand_platform.config import Settings, read_secret


def test_database_url_from_private_file(tmp_path, monkeypatch):
    secret = tmp_path / "db-url"
    secret.write_text("postgresql://phase7:test@localhost/test\n", encoding="utf-8")
    secret.chmod(0o600)
    monkeypatch.delenv("BRAND_PLATFORM_DATABASE_URL", raising=False)
    monkeypatch.setenv("BRAND_PLATFORM_DATABASE_URL_FILE", str(secret))
    settings = Settings(job_mode="durable")
    assert settings.database_url == "postgresql://phase7:test@localhost/test"
    assert "phase7:test" not in repr(settings)


def test_secret_file_conflicts_and_bad_contents_fail_without_echo(tmp_path, monkeypatch):
    secret = tmp_path / "secret"
    secret.write_text("do-not-print-this\n", encoding="utf-8")
    monkeypatch.setenv("GEMINI_API_KEY_FILE", str(secret))
    monkeypatch.setenv("GEMINI_API_KEY", "also-do-not-print")
    with pytest.raises(ValueError) as conflict:
        read_secret("GEMINI_API_KEY")
    assert "do-not-print" not in str(conflict.value)
    monkeypatch.delenv("GEMINI_API_KEY")
    secret.write_text("first\nsecond", encoding="utf-8")
    with pytest.raises(ValueError) as multiline:
        read_secret("GEMINI_API_KEY")
    assert "first" not in str(multiline.value)


def test_gemini_provider_accepts_private_file_without_live_call(tmp_path, monkeypatch):
    secret = tmp_path / "gemini-key"
    secret.write_text("test-only-key\n", encoding="utf-8")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_API_KEY_FILE", str(secret))
    provider = llm.configured_provider()
    assert isinstance(provider, llm.GeminiProvider)
    assert provider.key == "test-only-key"


@pytest.mark.skipif(os.name == "nt", reason="Windows file ACLs require a platform-specific review")
def test_production_secret_file_refuses_group_or_world_read(tmp_path, monkeypatch):
    secret = tmp_path / "db-url"
    secret.write_text("postgresql://phase7:test@localhost/test", encoding="utf-8")
    secret.chmod(0o644)
    monkeypatch.delenv("BRAND_PLATFORM_DATABASE_URL", raising=False)
    monkeypatch.setenv("BRAND_PLATFORM_DATABASE_URL_FILE", str(secret))
    monkeypatch.setenv("BRAND_PLATFORM_ENV", "production")
    with pytest.raises(ValueError, match="readable only by its owner"):
        Settings(job_mode="durable")
    secret.chmod(0o600)
    assert Settings(job_mode="durable").database_url.startswith("postgresql://")
