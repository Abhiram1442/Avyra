"""Deterministic decision engine.

Order of checks: path guard (file requests), hard_deny, mandatory_ask, allow,
then default ask. Errors, unparseable input, and compound commands never allow.
"""

from dataclasses import dataclass
from fnmatch import fnmatch
from pathlib import Path

from backend.engine.command_analyzer import ParsedCommand, parse_command
from backend.engine.policy import Policy, Rule
from backend.schemas import DecisionOut
from backend.security.paths import CREDENTIAL_PATTERNS, check_path

DEFAULT_POLICY_ID = "default-ask"
PATH_GUARD_ID = "path-guard"
TIER_ORDER = ("hard_deny", "mandatory_ask", "allow")


@dataclass(frozen=True)
class ActionRequest:
    action: str  # shell, file_read, file_write, or file_delete
    workspace: str
    command: str | None = None
    path: str | None = None


def evaluate(request: ActionRequest, policy: Policy | None, paused: bool = False) -> DecisionOut:
    try:
        result = _decide(request, policy)
    except Exception:
        # Fail closed: any internal error asks the user, never allows.
        return _make("ask", "Policy evaluation failed; asking for review.",
                     DEFAULT_POLICY_ID, _version(policy), "system")

    if paused and result.decision == "allow":
        return _make("ask", "Automation is paused; asking for review.",
                     DEFAULT_POLICY_ID, _version(policy), "system")
    return result


def _decide(request: ActionRequest, policy: Policy | None) -> DecisionOut:
    version = policy.version

    if request.action == "shell":
        parsed = parse_command(request.command or "")
        if parsed.parse_error:
            return _make("ask", "Command could not be parsed; asking for review.",
                         DEFAULT_POLICY_ID, version)
        if parsed.compound:
            return _make("ask", "Chained, piped, or redirected commands need review.",
                         DEFAULT_POLICY_ID, version)
    else:
        parsed = None
        gate = _file_gate(request, version)
        if gate is not None:
            return gate

    for tier in TIER_ORDER:
        for rule in policy.rules:
            if rule.tier == tier and _matches(rule, request, parsed):
                return _make(rule.decision, rule.reason, rule.id, version)

    return _make("ask", "No rule allows this; asking for review.", DEFAULT_POLICY_ID, version)


def _file_gate(request: ActionRequest, version: int) -> DecisionOut | None:
    if not request.path:
        return _make("ask", "File request has no path.", DEFAULT_POLICY_ID, version)

    # Credential names are denied wherever they are, even outside the workspace.
    name = Path(request.path).resolve().name.lower()
    if any(fnmatch(name, pattern) for pattern in CREDENTIAL_PATTERNS):
        return _make("deny", "Credential-like file; access denied.", PATH_GUARD_ID, version)

    check = check_path(request.path, request.workspace)
    if not check.allowed:
        return _make("ask", check.reason, PATH_GUARD_ID, version)
    return None


def _matches(rule: Rule, request: ActionRequest, parsed: ParsedCommand | None) -> bool:
    if rule.action != request.action:
        return False

    if request.action == "shell":
        if parsed is None or parsed.executable != rule.match["executable"].lower():
            return False
        prefix = [arg.lower() for arg in rule.match.get("args_prefix", [])]
        args = [arg.lower() for arg in parsed.args]
        return args[:len(prefix)] == prefix

    pattern = rule.match.get("path_pattern")
    if pattern is None:
        return True
    name = Path(request.path or "").resolve().name.lower()
    return fnmatch(name, pattern.lower())


def _version(policy: Policy | None) -> int:
    return getattr(policy, "version", 1) or 1


def _make(decision: str, reason: str, policy_id: str, version: int,
          source: str = "policy") -> DecisionOut:
    return DecisionOut(
        decision=decision,
        reason=reason,
        policy_id=policy_id,
        policy_version=version,
        source=source,
    )