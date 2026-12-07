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


def test_service_decision_is_passed_through(monkeypatch):
    monkeypatch.setattr(
        "backend.agents.claude_code_hook.httpx.post",
        lambda *args, **kwargs: FakeResponse({"decision": "deny", "reason": "blocked"}),
    )
    result = decide(json.dumps(PAYLOAD), base_url=UNREACHABLE, token=TOKEN)
    assert result == {"decision": "deny", "reason": "blocked"}


def test_unreachable_service_asks():
    result = decide(json.dumps(PAYLOAD), base_url=UNREACHABLE, token=TOKEN)
    assert result["decision"] == "ask"


def test_invalid_json_asks():
    assert decide("not json", base_url=UNREACHABLE, token=TOKEN)["decision"] == "ask"


def test_missing_tool_name_asks():
    payload = {k: v for k, v in PAYLOAD.items() if k != "tool_name"}
    assert decide(json.dumps(payload), base_url=UNREACHABLE, token=TOKEN)["decision"] == "ask"


def test_missing_cwd_asks():
    payload = {k: v for k, v in PAYLOAD.items() if k != "cwd"}
    assert decide(json.dumps(payload), base_url=UNREACHABLE, token=TOKEN)["decision"] == "ask"


def test_unexpected_decision_value_asks(monkeypatch):
    monkeypatch.setattr(
        "backend.agents.claude_code_hook.httpx.post",
        lambda *args, **kwargs: FakeResponse({"decision": "maybe", "reason": "?"}),
    )
    assert decide(json.dumps(PAYLOAD), base_url=UNREACHABLE, token=TOKEN)["decision"] == "ask"