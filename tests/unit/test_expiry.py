from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from backend.api.app import create_app
from backend.database.models import ApprovalRequest
from backend.database.session import make_engine, session_factory

TOKEN = "expiry-test-token"
AUTH = {"X-Avyra-Token": TOKEN}


def event(request_id):
    return {
        "schema_version": "1.0",
        "event_id": f"evt_{request_id}",
        "request_id": request_id,
        "agent": "claude_code",
        "session_id": "sess_expiry",
        "tool_name": "Bash",
        "tool_input": {"command": "git push origin main"},
        "workspace": "C:/project",
        "created_at": datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc).isoformat(),
    }


def test_expired_request_cannot_be_approved(tmp_path):
    db = tmp_path / "expiry.db"
    app = create_app(db_path=db, token=TOKEN)
    with TestClient(app) as client:
        client.post("/api/v1/events", json=event("req_old"), headers=AUTH)

        # Push the deadline into the past, as if the 60-second window had passed.
        session = session_factory(make_engine(db))()
        row = session.get(ApprovalRequest, "req_old")
        row.expires_at = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=1)
        session.commit()
        session.close()

        response = client.post("/api/v1/approvals/req_old/decision",
                               json={"outcome": "approved"}, headers=AUTH)
        assert response.status_code == 409
        assert client.get("/api/v1/approvals/req_old", headers=AUTH).json()["status"] == "expired"


def test_request_within_window_can_still_be_approved(tmp_path):
    app = create_app(db_path=tmp_path / "fresh.db", token=TOKEN)
    with TestClient(app) as client:
        client.post("/api/v1/events", json=event("req_fresh"), headers=AUTH)
        response = client.post("/api/v1/approvals/req_fresh/decision",
                               json={"outcome": "approved"}, headers=AUTH)
        assert response.status_code == 200
        assert response.json()["status"] == "approved"