import json

from backend.agents.claude_code_hook import build_event, decide, to_claude_output

UNREACHABLE = "http://127.0.0.1:1/api/v1"
TOKEN = "test-token"

PAYLOAD = {
    "session_id": "sess_hook_1",
    "cwd": "C:/project",
    "tool_name": "Bash",
    "tool_input": {"command": "git status"},
}


class FakeResponse:
    def __init__(self, body):
        self._body = body

    def raise_for_status(self):
        return None

    def json(self):
        return self._body


def no_sleep(_seconds):
    return None


def fake_post(response_body):
    return lambda *args, **kwargs: FakeResponse(response_body)


def fake_get_sequence(statuses):
    remaining = list(statuses)

    def get(*args, **kwargs):
        status = remaining.pop(0) if len(remaining) > 1 else remaining[0]
        return FakeResponse({"status": status})

    return get


def test_build_event_maps_claude_fields():
    event = build_event(PAYLOAD)
    assert event["agent"] == "claude_code"
    assert event["workspace"] == "C:/project"
    assert event["tool_name"] == "Bash"
    assert event["session_id"] == "sess_hook_1"
    assert event["schema_version"] == "1.0"


def test_each_build_gets_a_new_request_id():
    assert build_event(PAYLOAD)["request_id"] != build_event(PAYLOAD)["request_id"]


def test_output_uses_pretooluse_shape():
    spec = to_claude_output({"decision": "allow", "reason": "ok"})["hookSpecificOutput"]
    assert spec["hookEventName"] == "PreToolUse"
    assert spec["permissionDecision"] == "allow"
    assert spec["permissionDecisionReason"] == "ok"


def test_immediate_allow_is_returned_without_waiting(monkeypatch):
    monkeypatch.setattr("backend.agents.claude_code_hook.httpx.post",
                        fake_post({"decision": "allow", "reason": "ok"}))
    result = decide(json.dumps(PAYLOAD), base_url=UNREACHABLE, token=TOKEN, sleep=no_sleep)
    assert result["decision"] == "allow"


def test_immediate_deny_is_returned_without_waiting(monkeypatch):
    monkeypatch.setattr("backend.agents.claude_code_hook.httpx.post",
                        fake_post({"decision": "deny", "reason": "blocked"}))
    result = decide(json.dumps(PAYLOAD), base_url=UNREACHABLE, token=TOKEN, sleep=no_sleep)
    assert result == {"decision": "deny", "reason": "blocked"}


def test_dashboard_approval_becomes_allow(monkeypatch):
    monkeypatch.setattr("backend.agents.claude_code_hook.httpx.post",
                        fake_post({"decision": "ask", "reason": "review"}))
    monkeypatch.setattr("backend.agents.claude_code_hook.httpx.get",
                        fake_get_sequence(["pending", "pending", "approved"]))
    result = decide(json.dumps(PAYLOAD), base_url=UNREACHABLE, token=TOKEN,
                    wait_seconds=60, poll_seconds=2, sleep=no_sleep)
    assert result["decision"] == "allow"


def test_dashboard_rejection_becomes_deny(monkeypatch):
    monkeypatch.setattr("backend.agents.claude_code_hook.httpx.post",
                        fake_post({"decision": "ask", "reason": "review"}))
    monkeypatch.setattr("backend.agents.claude_code_hook.httpx.get",
                        fake_get_sequence(["pending", "rejected"]))
    result = decide(json.dumps(PAYLOAD), base_url=UNREACHABLE, token=TOKEN,
                    wait_seconds=60, poll_seconds=2, sleep=no_sleep)
    assert result["decision"] == "deny"


def test_no_decision_in_time_falls_back_to_ask(monkeypatch):
    monkeypatch.setattr("backend.agents.claude_code_hook.httpx.post",
                        fake_post({"decision": "ask", "reason": "review"}))
    monkeypatch.setattr("backend.agents.claude_code_hook.httpx.get",
                        fake_get_sequence(["pending"]))
    result = decide(json.dumps(PAYLOAD), base_url=UNREACHABLE, token=TOKEN,
                    wait_seconds=6, poll_seconds=2, sleep=no_sleep)
    assert result["decision"] == "ask"
    assert "in time" in result["reason"]


def test_unreachable_service_asks():
    result = decide(json.dumps(PAYLOAD), base_url=UNREACHABLE, token=TOKEN, sleep=no_sleep)
    assert result["decision"] == "ask"


def test_invalid_json_asks():
    assert decide("not json", base_url=UNREACHABLE, token=TOKEN, sleep=no_sleep)["decision"] == "ask"


def test_missing_tool_name_asks():
    payload = {k: v for k, v in PAYLOAD.items() if k != "tool_name"}
    result = decide(json.dumps(payload), base_url=UNREACHABLE, token=TOKEN, sleep=no_sleep)
    assert result["decision"] == "ask"


def test_missing_cwd_asks():
    payload = {k: v for k, v in PAYLOAD.items() if k != "cwd"}
    result = decide(json.dumps(payload), base_url=UNREACHABLE, token=TOKEN, sleep=no_sleep)
    assert result["decision"] == "ask"


def test_unexpected_decision_value_asks(monkeypatch):
    monkeypatch.setattr("backend.agents.claude_code_hook.httpx.post",
                        fake_post({"decision": "maybe", "reason": "?"}))
    result = decide(json.dumps(PAYLOAD), base_url=UNREACHABLE, token=TOKEN, sleep=no_sleep)
    assert result["decision"] == "ask"


def test_waiting_never_produces_allow_without_approval(monkeypatch):
    monkeypatch.setattr("backend.agents.claude_code_hook.httpx.post",
                        fake_post({"decision": "ask", "reason": "review"}))
    monkeypatch.setattr("backend.agents.claude_code_hook.httpx.get",
                        fake_get_sequence(["pending"]))
    result = decide(json.dumps(PAYLOAD), base_url=UNREACHABLE, token=TOKEN,
                    wait_seconds=10, poll_seconds=2, sleep=no_sleep)
    assert result["decision"] != "allow"