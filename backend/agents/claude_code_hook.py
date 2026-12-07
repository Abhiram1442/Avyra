"""Claude Code PreToolUse hook for AVYRA.

Reads the tool call as JSON on stdin, asks the local AVYRA service for a decision,
and prints the decision as JSON on stdout. Any failure produces "ask", never "allow".
"""

import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from backend.api.auth import load_or_create_token  # noqa: E402

DEFAULT_BASE_URL = "http://127.0.0.1:8765/api/v1"
TIMEOUT_SECONDS = 5.0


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


def decide(raw: str, base_url: str = DEFAULT_BASE_URL, token: str | None = None) -> dict:
    try:
        event = build_event(json.loads(raw))
        token = token or load_or_create_token()
        response = httpx.post(
            f"{base_url}/events",
            json=event,
            headers={"X-Avyra-Token": token},
            timeout=TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        body = response.json()
        if body["decision"] not in ("allow", "ask", "deny"):
            raise ValueError("unexpected decision value")
        return {"decision": body["decision"], "reason": body["reason"]}
    except Exception as exc:
        return {
            "decision": "ask",
            "reason": f"AVYRA could not decide ({type(exc).__name__}); asking for review.",
        }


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