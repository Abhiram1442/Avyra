from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError

from backend.database.models import (
    ActivityLog,
    ApprovalDecision,
    ApprovalRequest,
    SystemSetting,
    utcnow,
)
from backend.database.session import default_db_path, init_db, make_engine, session_factory
from backend.security.redaction import redact


@pytest.fixture
def db(tmp_path):
    engine = make_engine(tmp_path / "test.db")
    init_db(engine)
    return session_factory(engine)


def make_request(request_id="req_1", **overrides):
    data = dict(
        id=request_id,
        event_id="evt_1",
        agent="claude_code",
        session_id="sess_1",
        tool_name="Bash",
        workspace="C:/project",
        summary="git status",
        decision="allow",
        decision_reason="Read-only git status.",
        policy_id="allow-git-status",
        policy_version=1,
        decision_source="policy",
        status="auto_allowed",
    )
    data.update(overrides)
    return ApprovalRequest(**data)


def test_all_tables_are_created(tmp_path):
    engine = make_engine(tmp_path / "t.db")
    init_db(engine)
    names = set(inspect(engine).get_table_names())
    assert {"approval_requests", "approval_decisions", "activity_logs", "system_settings"} <= names


def test_request_round_trip(db):
    with db() as session:
        session.add(make_request())
        session.commit()
    with db() as session:
        row = session.get(ApprovalRequest, "req_1")
        assert row.decision == "allow"
        assert row.policy_version == 1
        assert row.status == "auto_allowed"


def test_second_decision_for_same_request_is_rejected(db):
    with db() as session:
        session.add(make_request())
        session.commit()
        session.add(ApprovalDecision(request_id="req_1", outcome="approved", actor="user"))
        session.commit()
    with db() as session:
        session.add(ApprovalDecision(request_id="req_1", outcome="rejected", actor="user"))
        with pytest.raises(IntegrityError):
            session.commit()


def test_decision_for_unknown_request_is_rejected(db):
    with db() as session:
        session.add(ApprovalDecision(request_id="missing", outcome="approved", actor="user"))
        with pytest.raises(IntegrityError):
            session.commit()


def test_activity_log_for_unknown_request_is_rejected(db):
    with db() as session:
        session.add(ActivityLog(kind="test", message="x", request_id="missing"))
        with pytest.raises(IntegrityError):
            session.commit()


def test_pause_setting_defaults_to_absent_and_can_be_set(db):
    with db() as session:
        assert session.get(SystemSetting, "paused") is None
        session.add(SystemSetting(key="paused", value="true", updated_at=utcnow()))
        session.commit()
    with db() as session:
        assert session.get(SystemSetting, "paused").value == "true"


def test_timestamps_are_naive_utc():
    stamp = utcnow()
    assert stamp.tzinfo is None
    now_utc = datetime.now(timezone.utc).replace(tzinfo=None)
    assert abs(now_utc - stamp) < timedelta(seconds=5)


def test_default_db_path_uses_localappdata(monkeypatch, tmp_path):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert default_db_path() == tmp_path / "AVYRA" / "avyra.db"


def test_redacts_environment_style_secret():
    assert "abc123" not in redact("set GITHUB_TOKEN=abc123 now")


def test_redacts_bearer_token():
    assert "xyz789" not in redact("curl -H 'Authorization: Bearer xyz789'")


def test_redacts_api_key_pattern():
    assert "sk-abcdefghijklmnopqrstu" not in redact("key sk-abcdefghijklmnopqrstu")


def test_ordinary_text_is_unchanged():
    assert redact("git status") == "git status"
    assert redact("npm run test") == "npm run test"