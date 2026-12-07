"""Claude Code PreToolUse hook for AVYRA.

Reads the tool call as JSON on stdin, asks the local AVYRA service for a decision,
and prints the decision as JSON on stdout.

- allow / deny from the service are returned immediately.
- ask is held for up to WAIT_SECONDS while the user decides in the dashboard.
  An approval becomes allow, a rejection becomes deny.
- If nobody decides in time, or anything fails, the result is ask.
  Claude Code then shows its own prompt. Nothing is approved automatically.
"""

import json
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.api.auth import load_or_create_token  # noqa: E402

DEFAULT_BASE_URL = "http://127.0.0.1:8765/api/v1"
TIMEOUT_SECONDS = 5.0
WAIT_SECONDS = 60.0
POLL_INTERVAL_SECONDS = 2.0


def build_event(payload: dict) -> dict:
    return {
        "schema_version": "1.0",
        "event_id": f"evt_{uuid.uuid4().hex[:12]}",
        "request_id": f"req_{uuid.uuid4().hex[:12]}",
        "agent": "claude_code",
        "session_id": payload.get("session_id") or "unknown_session",
        "tool_name": payload["tool_name"],
        "tool_input": payload.get("tool_input") or {},
        "workspace": payload["cwd"],
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def decide(raw: str, base_url: str = DEFAULT_BASE_URL, token: str | None = None,
           wait_seconds: float = WAIT_SECONDS, poll_seconds: float = POLL_INTERVAL_SECONDS,
           sleep=time.sleep) -> dict:
    try:
        event = build_event(json.loads(raw))
        token = token or load_or_create_token()
        headers = {"X-Avyra-Token": token}

        body = _post_event(base_url, event, headers)
        if body["decision"] in ("allow", "deny"):
            return {"decision": body["decision"], "reason": body["reason"]}
        if body["decision"] != "ask":
            raise ValueError("unexpected decision value")

        return _wait_for_user(base_url, event["request_id"], headers,
                              wait_seconds, poll_seconds, sleep)
    except Exception as exc:
        return _ask(f"AVYRA could not decide ({type(exc).__name__}); asking for review.")


def _post_event(base_url, event, headers) -> dict:
    response = httpx.post(f"{base_url}/events", json=event, headers=headers, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


def _wait_for_user(base_url, request_id, headers, wait_seconds, poll_seconds, sleep) -> dict:
    waited = 0.0
    while waited < wait_seconds:
        sleep(poll_seconds)
        waited += poll_seconds
        response = httpx.get(f"{base_url}/approvals/{request_id}", headers=headers,
                             timeout=TIMEOUT_SECONDS)
        response.raise_for_status()
        status = response.json()["status"]
        if status == "approved":
            return {"decision": "allow", "reason": "Approved in the AVYRA dashboard."}
        if status == "rejected":
            return {"decision": "deny", "reason": "Rejected in the AVYRA dashboard."}
    return _ask("No decision in the AVYRA dashboard in time; asking in Claude Code.")


def _ask(reason: str) -> dict:
    return {"decision": "ask", "reason": reason}


def to_claude_output(result: dict) -> dict:
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": result["decision"],
            "permissionDecisionReason": result["reason"],
        }
    }


def main() -> int:
    result = decide(sys.stdin.read())
    print(json.dumps(to_claude_output(result)))
    return 0


if __name__ == "__main__":
    sys.exit(main())