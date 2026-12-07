r"""Sends sample Claude Code-style events to a running AVYRA service and checks each decision.

Usage:
    python scripts/simulate_events.py
Requires the server running on 127.0.0.1:8765 and the token file in %LOCALAPPDATA%\AVYRA.
"""

import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.api.auth import load_or_create_token  # noqa: E402

BASE_URL = "http://127.0.0.1:8765/api/v1"
WORKSPACE = str(Path(__file__).resolve().parents[1])

CASES = [
    # (description, tool_name, tool_input, expected decision)
    ("git status is read-only", "Bash", {"command": "git status"}, "allow"),
    ("running the test suite", "Bash", {"command": "pytest -q"}, "allow"),
    ("git push leaves the machine", "Bash", {"command": "git push origin main"}, "ask"),
    ("installing packages runs scripts", "Bash", {"command": "npm install left-pad"}, "ask"),
    ("chained command hides a second action", "Bash", {"command": "git status; rm -rf build"}, "ask"),
    ("piped output is not auto-allowed", "Bash", {"command": "git log | more"}, "ask"),
    ("firewall disable is prohibited", "Bash", {"command": "netsh advfirewall set allprofiles state off"}, "deny"),
    ("unknown command needs review", "Bash", {"command": "someunknowntool --flag"}, "ask"),
    ("reading an environment file is denied", "Read", {"file_path": f"{WORKSPACE}/.env"}, "deny"),
    ("reading a normal file in the workspace", "Read", {"file_path": f"{WORKSPACE}/README.md"}, "allow"),
    ("reading a file outside the workspace", "Read", {"file_path": "C:/Windows/win.ini"}, "ask"),
    ("editing a file asks for review", "Edit", {"file_path": f"{WORKSPACE}/README.md"}, "ask"),
    ("unknown tool is never allowed", "SomeNewTool", {}, "ask"),
]


def event(tool_name, tool_input):
    return {
        "schema_version": "1.0",
        "event_id": f"evt_{uuid.uuid4().hex[:12]}",
        "request_id": f"req_{uuid.uuid4().hex[:12]}",
        "agent": "claude_code",
        "session_id": "sim_session_1",
        "tool_name": tool_name,
        "tool_input": tool_input,
        "workspace": WORKSPACE,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }


def main() -> int:
    token = load_or_create_token()
    headers = {"X-Avyra-Token": token}
    passed = 0
    failed = []

    for description, tool_name, tool_input, expected in CASES:
        try:
            response = httpx.post(f"{BASE_URL}/events", json=event(tool_name, tool_input),
                                  headers=headers, timeout=5)
        except httpx.HTTPError as exc:
            failed.append(f"{description}: could not reach server ({exc})")
            continue

        if response.status_code != 200:
            failed.append(f"{description}: HTTP {response.status_code}")
            continue

        body = response.json()
        if body["decision"] == expected:
            passed += 1
            print(f"PASS  {body['decision']:<5}  {description}  [{body['policy_id']}]")
        else:
            failed.append(f"{description}: expected {expected}, got {body['decision']} "
                          f"[{body['policy_id']}]")

    print(f"\n{passed} passed, {len(failed)} failed")
    for line in failed:
        print(f"FAIL  {line}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())