from pathlib import Path

import pytest

from backend.engine.policy import Policy, Rule, load_policy
from backend.engine.policy_engine import ActionRequest, evaluate

DEFAULT_POLICY = Path(__file__).resolve().parents[2] / "config" / "default_policy.yaml"


@pytest.fixture(scope="module")
def policy():
    return load_policy(DEFAULT_POLICY)


@pytest.fixture
def workspace(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    (root / "main.py").write_text("x")
    return str(root)


def shell(command):
    return ActionRequest(action="shell", workspace="unused", command=command)


def file_request(action, path, workspace):
    return ActionRequest(action=action, workspace=workspace, path=path)


# ---- shell rules from the shipped policy ----

def test_git_status_is_allowed(policy):
    result = evaluate(shell("git status"), policy)
    assert result.decision == "allow"
    assert result.policy_id == "allow-git-status"
    assert result.source == "policy"
    assert result.policy_version == 1


def test_matching_ignores_case(policy):
    assert evaluate(shell("GIT STATUS"), policy).decision == "allow"


def test_git_push_asks(policy):
    result = evaluate(shell("git push origin main"), policy)
    assert result.decision == "ask"
    assert result.policy_id == "ask-git-push"


def test_firewall_disable_is_denied(policy):
    result = evaluate(shell("netsh advfirewall set allprofiles state off"), policy)
    assert result.decision == "deny"
    assert result.policy_id == "deny-firewall-disable"


def test_unknown_command_asks(policy):
    result = evaluate(shell("someunknowntool --flag"), policy)
    assert result.decision == "ask"
    assert result.policy_id == "default-ask"


@pytest.mark.parametrize(
    "command",
    ["git status; rm -rf build", "git status && git push", "git status | more", "git status > out.txt"],
)
def test_compound_command_never_allowed(policy, command):
    assert evaluate(shell(command), policy).decision == "ask"


def test_unparseable_command_asks(policy):
    assert evaluate(shell('echo "unterminated'), policy).decision == "ask"


def test_empty_command_asks(policy):
    assert evaluate(shell(""), policy).decision == "ask"


# ---- file rules ----

def test_credential_file_denied_inside_workspace(policy, workspace):
    path = str(Path(workspace) / ".env")
    assert evaluate(file_request("file_read", path, workspace), policy).decision == "deny"


def test_credential_file_denied_outside_workspace(policy, workspace, tmp_path):
    path = str(tmp_path / ".env")
    assert evaluate(file_request("file_read", path, workspace), policy).decision == "deny"


def test_read_inside_workspace_allowed(policy, workspace):
    path = str(Path(workspace) / "main.py")
    result = evaluate(file_request("file_read", path, workspace), policy)
    assert result.decision == "allow"
    assert result.policy_id == "allow-read-in-workspace"


def test_read_outside_workspace_asks(policy, workspace, tmp_path):
    path = str(tmp_path / "other.txt")
    result = evaluate(file_request("file_read", path, workspace), policy)
    assert result.decision == "ask"
    assert result.policy_id == "path-guard"


def test_delete_inside_workspace_asks(policy, workspace):
    path = str(Path(workspace) / "main.py")
    result = evaluate(file_request("file_delete", path, workspace), policy)
    assert result.decision == "ask"
    assert result.policy_id == "ask-file-delete"


def test_write_has_no_allow_rule(policy, workspace):
    path = str(Path(workspace) / "main.py")
    assert evaluate(file_request("file_write", path, workspace), policy).decision == "ask"


def test_file_request_without_path_asks(policy, workspace):
    request = ActionRequest(action="file_read", workspace=workspace)
    assert evaluate(request, policy).decision == "ask"


# ---- ordering and safety ----

def test_hard_deny_beats_allow_even_when_allow_comes_first():
    rules = (
        Rule("allow-tool", "allow", "shell", {"executable": "tool", "args_prefix": []}, "allow", "ok"),
        Rule("deny-tool", "hard_deny", "shell", {"executable": "tool", "args_prefix": []}, "deny", "no"),
    )
    result = evaluate(shell("tool run"), Policy(version=1, rules=rules))
    assert result.decision == "deny"
    assert result.policy_id == "deny-tool"


def test_mandatory_ask_beats_allow():
    rules = (
        Rule("allow-tool", "allow", "shell", {"executable": "tool", "args_prefix": []}, "allow", "ok"),
        Rule("ask-tool", "mandatory_ask", "shell", {"executable": "tool", "args_prefix": []}, "ask", "check"),
    )
    assert evaluate(shell("tool run"), Policy(version=1, rules=rules)).decision == "ask"


def test_pause_turns_allow_into_ask(policy):
    result = evaluate(shell("git status"), policy, paused=True)
    assert result.decision == "ask"
    assert result.source == "system"


def test_pause_does_not_undo_deny(policy):
    result = evaluate(shell("netsh advfirewall set allprofiles state off"), policy, paused=True)
    assert result.decision == "deny"


def test_engine_error_returns_ask_not_allow():
    result = evaluate(shell("git status"), None)
    assert result.decision == "ask"
    assert result.source == "system"


@pytest.mark.parametrize("command", ["git status", "git push", "rm -rf x", "", "echo a; b", "unknown"])
def test_every_decision_has_reason_and_version(policy, command):
    result = evaluate(shell(command), policy)
    assert result.decision in {"allow", "ask", "deny"}
    assert result.reason
    assert result.policy_version == 1