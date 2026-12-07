from datetime import datetime, timedelta, timezone

import pytest
from pydantic import ValidationError

from backend.schemas import EventIn


def valid_payload(**overrides):
    data = {
        "schema_version": "1.0",
        "event_id": "evt_1",
        "request_id": "req_1",
        "agent": "claude_code",
        "session_id": "sess_1",
        "tool_name": "Bash",
        "tool_input": {"command": "git status"},
        "workspace": r"C:\Users\Admin\Projects\demo",
        "created_at": datetime(2026, 12, 7, 12, 0, tzinfo=timezone.utc),
    }
    data.update(overrides)
    return data


def test_valid_event_passes():
    event = EventIn(**valid_payload())
    assert event.tool_name == "Bash"


def test_wrong_schema_version_fails():
    with pytest.raises(ValidationError):
        EventIn(**valid_payload(schema_version="2.0"))


def test_unknown_extra_field_fails():
    with pytest.raises(ValidationError):
        EventIn(**valid_payload(admin_override=True))


def test_naive_datetime_fails():
    with pytest.raises(ValidationError):
        EventIn(**valid_payload(created_at=datetime(2026, 12, 7, 12, 0)))


def test_non_utc_timezone_fails():
    ist = timezone(timedelta(hours=5, minutes=30))
    with pytest.raises(ValidationError):
        EventIn(**valid_payload(created_at=datetime(2026, 12, 7, 12, 0, tzinfo=ist)))