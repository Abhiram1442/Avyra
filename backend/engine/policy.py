"""Loads and validates the policy file. Any malformed rule stops loading."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

VALID_TIERS = ("hard_deny", "mandatory_ask", "allow")
TIER_DECISION = {"hard_deny": "deny", "mandatory_ask": "ask", "allow": "allow"}
SHELL_ACTION = "shell"
VALID_ACTIONS = ("shell", "file_read", "file_write", "file_delete")
RULE_KEYS = {"id", "tier", "action", "match", "decision", "reason"}
SHELL_MATCH_KEYS = {"executable", "args_prefix"}
FILE_MATCH_KEYS = {"path_pattern"}


class PolicyError(ValueError):
    """The policy file is malformed. Callers must never fall back to allowing."""


@dataclass(frozen=True)
class Rule:
    id: str
    tier: str
    action: str
    match: dict[str, Any]
    decision: str
    reason: str


@dataclass(frozen=True)
class Policy:
    version: int
    rules: tuple[Rule, ...]


def load_policy(path: str | Path) -> Policy:
    try:
        data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise PolicyError(f"Cannot read policy file: {exc}") from exc

    if not isinstance(data, dict):
        raise PolicyError("Policy file must be a mapping at the top level.")
    unknown = set(data) - {"version", "rules"}
    if unknown:
        raise PolicyError(f"Unknown top-level keys: {sorted(unknown)}")

    version = data.get("version")
    if not _is_int(version) or version < 1:
        raise PolicyError("'version' must be a positive integer.")

    raw_rules = data.get("rules")
    if not isinstance(raw_rules, list) or not raw_rules:
        raise PolicyError("'rules' must be a non-empty list.")

    rules: list[Rule] = []
    seen: set[str] = set()
    for index, raw in enumerate(raw_rules, start=1):
        rule = _parse_rule(raw, index)
        if rule.id in seen:
            raise PolicyError(f"Duplicate rule id: {rule.id}")
        seen.add(rule.id)
        rules.append(rule)

    return Policy(version=version, rules=tuple(rules))


def _parse_rule(raw: Any, index: int) -> Rule:
    where = f"rule #{index}"
    if not isinstance(raw, dict):
        raise PolicyError(f"{where} must be a mapping.")
    unknown = set(raw) - RULE_KEYS
    if unknown:
        raise PolicyError(f"{where} has unknown keys: {sorted(unknown)}")
    missing = RULE_KEYS - set(raw)
    if missing:
        raise PolicyError(f"{where} is missing keys: {sorted(missing)}")

    rule_id = raw["id"]
    if not _is_text(rule_id):
        raise PolicyError(f"{where}: 'id' must be non-empty text.")
    where = f"rule '{rule_id}'"

    tier = raw["tier"]
    if tier not in VALID_TIERS:
        raise PolicyError(f"{where}: tier must be one of {VALID_TIERS}.")

    action = raw["action"]
    if action not in VALID_ACTIONS:
        raise PolicyError(f"{where}: action must be one of {VALID_ACTIONS}.")

    decision = raw["decision"]
    if decision != TIER_DECISION[tier]:
        raise PolicyError(f"{where}: tier '{tier}' requires decision '{TIER_DECISION[tier]}'.")

    reason = raw["reason"]
    if not _is_text(reason):
        raise PolicyError(f"{where}: 'reason' must be non-empty text.")

    match = raw["match"]
    _check_match(match, action, where)

    return Rule(rule_id, tier, action, match, decision, reason)


def _check_match(match: Any, action: str, where: str) -> None:
    if not isinstance(match, dict):
        raise PolicyError(f"{where}: 'match' must be a mapping.")

    if action == SHELL_ACTION:
        unknown = set(match) - SHELL_MATCH_KEYS
        if unknown:
            raise PolicyError(f"{where}: match keys {sorted(unknown)} are not valid for shell rules.")
        if not _is_text(match.get("executable")):
            raise PolicyError(f"{where}: shell rules need an 'executable'.")
        prefix = match.get("args_prefix", [])
        if not isinstance(prefix, list) or not all(isinstance(arg, str) for arg in prefix):
            raise PolicyError(f"{where}: 'args_prefix' must be a list of text.")
    else:
        unknown = set(match) - FILE_MATCH_KEYS
        if unknown:
            raise PolicyError(f"{where}: match keys {sorted(unknown)} are not valid for file rules.")
        if "path_pattern" in match and not _is_text(match["path_pattern"]):
            raise PolicyError(f"{where}: 'path_pattern' must be non-empty text.")


def _is_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_text(value: Any) -> bool:
    return isinstance(value, str) and value.strip() != ""