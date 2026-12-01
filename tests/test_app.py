import subprocess

import pytest

from app.main import app, init_db


@pytest.fixture
def client(tmp_path):
    app.config["TESTING"] = True
    app.config["DATABASE"] = str(tmp_path / "test.db")
    init_db()
    with app.test_client() as client:
        yield client


def test_health_returns_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_list_all_users(client):
    response = client.get("/users")
    assert response.status_code == 200
    assert len(response.get_json()) == 3


def test_filter_users_by_name(client):
    response = client.get("/users?name=alice")
    assert response.get_json() == [{"id": 1, "name": "alice", "role": "admin"}]


def test_get_user_by_id(client):
    response = client.get("/users/1")
    assert response.status_code == 200
    assert response.get_json()["name"] == "alice"


def test_unknown_user_returns_404(client):
    response = client.get("/users/99")
    assert response.status_code == 404
    assert response.get_json() == {"error": "not found"}


def test_sql_injection_payload_is_treated_as_data(client):
    response = client.get("/users", query_string={"name": "' OR '1'='1"})
    assert response.status_code == 200
    assert response.get_json() == []


def test_search_finds_partial_name(client):
    response = client.get("/search", query_string={"q": "li"})
    assert response.status_code == 200
    assert response.get_json() == [{"id": 1, "name": "alice", "role": "admin"}]


def test_search_single_quote_does_not_crash(client):
    response = client.get("/search", query_string={"q": "'"})
    assert response.status_code == 200
    assert response.get_json() == []


def test_search_injection_payload_is_treated_as_data(client):
    response = client.get("/search", query_string={"q": "' OR 1=1 --"})
    assert response.status_code == 200
    assert response.get_json() == []


def test_search_union_payload_does_not_leak_schema(client):
    payload = "' UNION SELECT name, sql, type FROM sqlite_master --"
    response = client.get("/search", query_string={"q": payload})
    assert response.status_code == 200
    assert response.get_json() == []    


def test_search_treats_wildcards_as_literal_characters(client):
    for wildcard in ["%", "_"]:
        response = client.get("/search", query_string={"q": wildcard})
        assert response.status_code == 200
        assert response.get_json() == []   


@pytest.mark.parametrize(
    "host",
    ["127.0.0.1; whoami", "127.0.0.1 && id", "$(whoami)", "-c 3 127.0.0.1", "localhost", ""],
)
def test_ping_rejects_invalid_host(client, host):
    response = client.get("/ping", query_string={"host": host})
    assert response.status_code == 400
    assert response.get_json() == {"error": "invalid host"}


def test_ping_runs_without_shell(client, monkeypatch):
    calls = []

    def fake_run(*args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args[0], 0, stdout="pong", stderr="")

    monkeypatch.setattr("app.main.subprocess.run", fake_run)
    response = client.get("/ping", query_string={"host": "127.0.0.1"})
    assert response.status_code == 200
    assert response.get_json() == {"returncode": 0, "output": "pong"}
    command, options = calls[0][0][0], calls[0][1]
    assert command == ["ping", "-c", "1", "127.0.0.1"]
    assert options.get("shell", False) is False


LEAKED_TOKEN = "9f2c4e7a1b8d3f6e0a5c2b9d4e7f1a3c"
NEW_TOKEN = "test-token-for-unit-tests"


def test_admin_disabled_without_configured_token(client, monkeypatch):
    monkeypatch.delenv("ADMIN_TOKEN", raising=False)
    response = client.delete("/admin/users/3", headers={"X-Admin-Token": LEAKED_TOKEN})
    assert response.status_code == 503


def test_admin_rejects_missing_or_wrong_token(client, monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", NEW_TOKEN)
    assert client.delete("/admin/users/3").status_code == 401
    wrong = {"X-Admin-Token": "guess"}
    assert client.delete("/admin/users/3", headers=wrong).status_code == 401


def test_admin_rejects_leaked_token(client, monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", NEW_TOKEN)
    leaked = {"X-Admin-Token": LEAKED_TOKEN}
    assert client.delete("/admin/users/3", headers=leaked).status_code == 401


def test_admin_deletes_user_with_valid_token(client, monkeypatch):
    monkeypatch.setenv("ADMIN_TOKEN", NEW_TOKEN)
    valid = {"X-Admin-Token": NEW_TOKEN}
    response = client.delete("/admin/users/3", headers=valid)
    assert response.status_code == 200
    assert response.get_json() == {"deleted": 3}
    assert len(client.get("/users").get_json()) == 2