from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.api.auth import load_or_create_token, tokens_match
from backend.database.models import SystemSetting
from backend.database.session import make_engine, session_factory
from backend.api.app import create_app

TOKEN = "test-token-value"


@pytest.fixture
def client(tmp_path):
    app = create_app(db_path=tmp_path / "api.db", token=TOKEN)
    with TestClient(app) as test_client:
        yield test_client


def event(**overrides):
    data = {
        "schema_version": "1.0",
        "event_id": "evt_1",
        "request_id": "req_1",
        "agent": "claude_code",
        "session_id": "sess_1",
        "tool_name": "Bash",
        "tool_input": {"command": "git status"},
        "workspace": "C:/project",
        "created_at": datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc).isoformat(),
    }
    data.update(overrides)
    return data


def auth(token=TOKEN):
    return {"X-Avyra-Token": token}


def test_health_needs_no_token(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200


def test_event_without_token_is_rejected(client):
    response = client.post("/api/v1/events", json=event())
    assert response.status_code == 401


def test_event_with_wrong_token_is_rejected(client):
    response = client.post("/api/v1/events", json=event(), headers=auth("wrong"))
    assert response.status_code == 401


def test_safe_command_is_allowed(client):
    response = client.post("/api/v1/events", json=event(), headers=auth())
    assert response.status_code == 200
    assert response.json()["decision"] == "allow"


def test_risky_command_asks(client):
    body = event(request_id="req_2", tool_input={"command": "git push"})
    response = client.post("/api/v1/events", json=body, headers=auth())
    assert response.json()["decision"] == "ask"


def test_unknown_tool_asks(client):
    body = event(request_id="req_3", tool_name="SomeNewTool", tool_input={})
    response = client.post("/api/v1/events", json=body, headers=auth())
    assert response.json()["decision"] == "ask"


def test_invalid_event_is_rejected(client):
    response = client.post("/api/v1/events", json=event(schema_version="9.9"), headers=auth())
    assert response.status_code == 422


def test_duplicate_request_id_is_rejected(client):
    client.post("/api/v1/events", json=event(), headers=auth())
    response = client.post("/api/v1/events", json=event(), headers=auth())
    assert response.status_code == 409


def test_pause_turns_allow_into_ask(tmp_path):
    app = create_app(db_path=tmp_path / "paused.db", token=TOKEN)
    engine = make_engine(tmp_path / "paused.db")
    with session_factory(engine)() as session:
        session.add(SystemSetting(key="paused", value="true", updated_at=datetime.now(timezone.utc).replace(tzinfo=None)))
        session.commit()
    with TestClient(app) as client:
        response = client.post("/api/v1/events", json=event(request_id="req_p"), headers=auth())
    assert response.json()["decision"] == "ask"


def test_token_file_is_created_and_reused(tmp_path):
    path = tmp_path / "token.txt"
    first = load_or_create_token(path)
    second = load_or_create_token(path)
    assert first == second
    assert len(first) >= 32


def test_tokens_match_rejects_missing_and_wrong():
    assert tokens_match(None, "abc") is False
    assert tokens_match("", "abc") is False
    assert tokens_match("abd", "abc") is False
    assert tokens_match("abc", "abc") is True