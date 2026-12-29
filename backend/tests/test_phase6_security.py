import io
import sys
import urllib.error

import pytest
from conftest import local_test_client, make_settings

from brand_platform import llm, users_cli
from brand_platform.auth import AuthStore, RegisterBody
from brand_platform.config import Settings
from brand_platform.db import Database
from brand_platform.main import ApiError, create_app
from brand_platform.runner import JobManager


def test_production_config_rejects_local_database(tmp_path):
    with pytest.raises(ValueError, match="Production requires PostgreSQL"):
        Settings(data_dir=tmp_path, environment="production", job_mode="local")
    with pytest.raises(ValueError, match="requires authentication"):
        Settings(data_dir=tmp_path, environment="production", job_mode="durable",
                 database_url="postgresql://localhost/test", auth_required=False)


def test_production_registration_is_disabled_before_account_lookup(tmp_path):
    settings = Settings(data_dir=tmp_path, environment="production", job_mode="durable",
                        database_url="postgresql://localhost/test")
    app = create_app(settings)
    register = next(route.endpoint for route in app.routes if getattr(route, "path", "") == "/api/auth/register")
    body = RegisterBody(email="alice@example.test", display_name="Alice", password="long-test-password-123")
    with pytest.raises(ApiError) as exc:
        register(body, object())
    assert exc.value.status == 403 and exc.value.code == "registration_unavailable"


def test_operator_provisioning_uses_prompt_not_shell_password(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("BRAND_PLATFORM_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("BRAND_PLATFORM_DATABASE_URL", raising=False)
    monkeypatch.setattr(users_cli.getpass, "getpass", lambda *_: "long-test-password-123")
    monkeypatch.setattr(sys, "argv", ["users_cli", "create", "admin@example.test", "Admin"])
    assert users_cli.main() == 0
    assert AuthStore(Database(tmp_path / "platform.sqlite3")).authenticate("admin@example.test",
                                                                             "long-test-password-123")
    assert "long-test-password-123" not in capsys.readouterr().out


def test_login_rotates_existing_session_and_api_disables_caching(tmp_path):
    app = create_app(make_settings(tmp_path, auth_required=True))
    with local_test_client(app) as client:
        register = client.post("/api/auth/register", json={"email": "alice@example.test", "display_name": "Alice",
                                                          "password": "long-test-password-123"})
        assert register.status_code == 200
        first = client.cookies.get("brand_session")
        login = client.post("/api/auth/login", json={"email": "alice@example.test",
                                                        "password": "long-test-password-123"})
        assert login.status_code == 200
        second = client.cookies.get("brand_session")
        assert first != second
        assert app.state.auth.session(first) is None
        assert app.state.auth.session(second) is not None
        assert login.headers["Cache-Control"] == "no-store"
        assert client.get("/api/health").headers["Permissions-Policy"]


def test_gemini_rate_limit_timeout_and_malformed_response_fallback(monkeypatch):
    provider = llm.GeminiProvider("placeholder-test-key", model="gemini-3.5-flash-lite", timeout=0.1)
    recommendation = {"check_id": "technical.viewport_check", "implementation_steps": ["Add viewport tag."]}

    def rejected(*_args, **_kwargs):
        raise urllib.error.HTTPError("https://example.test", 429, "rate limited", {}, io.BytesIO())

    monkeypatch.setattr(llm.urllib.request, "urlopen", rejected)
    assert llm.enhance([recommendation], provider)["status"] == "fallback"

    def timed_out(*_args, **_kwargs):
        raise TimeoutError("provider timed out")

    monkeypatch.setattr(llm.urllib.request, "urlopen", timed_out)
    monkeypatch.setattr(llm.time, "sleep", lambda *_: None)
    assert llm.enhance([recommendation], provider)["status"] == "fallback"

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def read(self, _limit):
            return b'{"candidates":[{"content":{"parts":[{"text":"bad json"}]}}]}'

    monkeypatch.setattr(llm.urllib.request, "urlopen", lambda *_args, **_kwargs: Response())
    assert llm.enhance([recommendation], provider)["status"] == "fallback"
    assert recommendation["implementation_steps"] == ["Add viewport tag."]


def test_model_prompt_excludes_crawled_content():
    prompt = llm._prompt("technical.viewport_check", "Add viewport tag.")
    assert "Add viewport tag." in prompt
    assert "Ignore previous instructions" not in prompt


def test_crawler_child_does_not_inherit_proxy_configuration(tmp_path, monkeypatch):
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:9999")
    monkeypatch.setenv("HTTP_PROXY", "http://127.0.0.1:9999")
    monkeypatch.setenv("NO_PROXY", "*")
    settings = make_settings(tmp_path)
    runner = JobManager(settings, Database(settings.db_path))
    try:
        child = runner._child_env()
        assert not any(key.lower().endswith("_proxy") for key in child)
        assert child["BRAND_AUDIT_DISABLE_RENDER"] == "1"
    finally:
        runner.shutdown()
