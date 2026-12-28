from brand_platform.db import Database


def test_rate_limit_survives_database_reopen_and_scopes_keys(tmp_path):
    path = tmp_path / "platform.sqlite3"
    first = Database(path)
    assert first.allow_rate_limit("login_key", "127.0.0.1:alice@example.com", 2, 900)
    second = Database(path)
    assert second.allow_rate_limit("login_key", "127.0.0.1:alice@example.com", 2, 900)
    assert not second.allow_rate_limit("login_key", "127.0.0.1:alice@example.com", 2, 900)
    assert second.allow_rate_limit("login_key", "127.0.0.1:bob@example.com", 2, 900)
    assert second.allow_rate_limit("register", "127.0.0.1:alice@example.com", 2, 900)
    with second.connect() as conn:
        rows = [dict(row) for row in conn.execute("SELECT * FROM rate_limits")]
    assert len(rows) == 3
    assert "alice@example.com" not in str(rows)
