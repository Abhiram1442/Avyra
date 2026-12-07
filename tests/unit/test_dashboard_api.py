from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient

from backend.api.app import create_app

TOKEN = "dash-test-token"
AUTH = {"X-Avyra-Token": TOKEN}


@pytest.fixture
def client(tmp_path):
    app = create_app(db_path=tmp_path / "dash.db", token=TOKEN)
    with TestClient(app) as test_client:
        yield test_client


def event(request_id, command):
    return {
        "schema_version": "1.0",
        "event_id": f"evt_{request_id}",
        "request_id": request_id,
        "agent": "claude_code",
        "session_id": "sess_dash",
        "tool_name": "Bash",
        "tool_input": {"command": command},
        "workspace": "C:/project",
        "created_at": datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc).isoformat(),
    }


def send(client, request_id, command):
    return client.post("/api/v1/events", json=event(request_id, command), headers=AUTH).json()


def test_dashboard_routes_require_token(client):
    assert client.get("/api/v1/approvals").status_code == 401
    assert client.get("/api/v1/activity").status_code == 401
    assert client.post("/api/v1/system/pause").status_code == 401


def test_ask_decision_appears_as_pending(client):
    send(client, "req_p1", "git push origin main")
    rows = client.get("/api/v1/approvals?status=pending", headers=AUTH).json()
    assert [row["id"] for row in rows] == ["req_p1"]
    assert rows[0]["status"] == "pending"


def test_allowed_request_is_not_pending(client):
    send(client, "req_a1", "git status")
    assert client.get("/api/v1/approvals?status=pending", headers=AUTH).json() == []


def test_unknown_request_returns_404(client):
    assert client.get("/api/v1/approvals/nope", headers=AUTH).status_code == 404
    response = client.post("/api/v1/approvals/nope/decision",
                           json={"outcome": "approved"}, headers=AUTH)
    assert response.status_code == 404


def test_approve_pending_request(client):
    send(client, "req_p2", "git push")
    response = client.post("/api/v1/approvals/req_p2/decision",
                           json={"outcome": "approved"}, headers=AUTH)
    assert response.status_code == 200
    assert response.json()["status"] == "approved"
    assert response.json()["resolved_at"] is not None


def test_second_decision_is_rejected(client):
    send(client, "req_p3", "git push")
    client.post("/api/v1/approvals/req_p3/decision", json={"outcome": "approved"}, headers=AUTH)
    response = client.post("/api/v1/approvals/req_p3/decision",
                           json={"outcome": "rejected"}, headers=AUTH)
    assert response.status_code == 409


def test_policy_decided_request_cannot_be_overridden(client):
    send(client, "req_a2", "git status")
    response = client.post("/api/v1/approvals/req_a2/decision",
                           json={"outcome": "rejected"}, headers=AUTH)
    assert response.status_code == 409


def test_invalid_outcome_is_rejected(client):
    send(client, "req_p4", "git push")
    response = client.post("/api/v1/approvals/req_p4/decision",
                           json={"outcome": "maybe"}, headers=AUTH)
    assert response.status_code == 422


def test_pause_and_resume_change_automatic_decisions(client):
    assert client.post("/api/v1/system/pause", headers=AUTH).json() == {"paused": True}
    assert send(client, "req_pause1", "git status")["decision"] == "ask"
    assert client.get("/api/v1/system/status", headers=AUTH).json() == {"paused": True}
    assert client.post("/api/v1/system/resume", headers=AUTH).json() == {"paused": False}
    assert send(client, "req_pause2", "git status")["decision"] == "allow"


def test_activity_records_decisions_and_controls(client):
    send(client, "req_act1", "git status")
    client.post("/api/v1/system/pause", headers=AUTH)
    kinds = {entry["kind"] for entry in client.get("/api/v1/activity", headers=AUTH).json()}
    assert {"decision", "system"} <= kinds