from pathlib import Path

import pytest
import yaml

from backend.engine.policy import PolicyError, load_policy

DEFAULT_POLICY = Path(__file__).resolve().parents[2] / "config" / "default_policy.yaml"


def base_rule(**overrides):
    rule = {
        "id": "allow-git-status",
        "tier": "allow",
        "action": "shell",
        "match": {"executable": "git", "args_prefix": ["status"]},
        "decision": "allow",
        "reason": "Read-only git status.",
    }
    rule.update(overrides)
    return rule


def base_policy(**overrides):
    doc = {"version": 1, "rules": [base_rule()]}
    doc.update(overrides)
    return doc


def load_doc(tmp_path, doc):
    path = tmp_path / "policy.yaml"
    if isinstance(doc, str):
        path.write_text(doc, encoding="utf-8")
    else:
        path.write_text(yaml.safe_dump(doc), encoding="utf-8")
    return load_policy(path)


def test_default_policy_loads():
    policy = load_policy(DEFAULT_POLICY)
    assert policy.version == 1
    assert len(policy.rules) > 0


def test_default_policy_has_all_three_tiers():
    tiers = {rule.tier for rule in load_policy(DEFAULT_POLICY).rules}
    assert tiers == {"hard_deny", "mandatory_ask", "allow"}


def test_minimal_valid_policy_loads(tmp_path):
    policy = load_doc(tmp_path, base_policy())
    assert policy.rules[0].id == "allow-git-status"


def test_invalid_yaml_is_rejected(tmp_path):
    with pytest.raises(PolicyError):
        load_doc(tmp_path, "version: [unclosed")


def test_top_level_must_be_mapping(tmp_path):
    with pytest.raises(PolicyError, match="mapping"):
        load_doc(tmp_path, "- just\n- a list\n")


def test_unknown_top_level_key_rejected(tmp_path):
    with pytest.raises(PolicyError, match="Unknown top-level"):
        load_doc(tmp_path, base_policy(admin_override=True))


@pytest.mark.parametrize("bad_version", [0, -1, "1", True, None])
def test_version_must_be_positive_integer(tmp_path, bad_version):
    with pytest.raises(PolicyError, match="version"):
        load_doc(tmp_path, base_policy(version=bad_version))


def test_empty_rules_rejected(tmp_path):
    with pytest.raises(PolicyError, match="rules"):
        load_doc(tmp_path, base_policy(rules=[]))


def test_duplicate_rule_id_rejected(tmp_path):
    with pytest.raises(PolicyError, match="Duplicate"):
        load_doc(tmp_path, {"version": 1, "rules": [base_rule(), base_rule()]})


def test_unknown_rule_key_rejected(tmp_path):
    with pytest.raises(PolicyError, match="unknown keys"):
        load_doc(tmp_path, base_policy(rules=[base_rule(priority=1)]))


def test_missing_reason_rejected(tmp_path):
    rule = base_rule()
    del rule["reason"]
    with pytest.raises(PolicyError, match="missing keys"):
        load_doc(tmp_path, base_policy(rules=[rule]))


def test_unknown_tier_rejected(tmp_path):
    with pytest.raises(PolicyError, match="tier"):
        load_doc(tmp_path, base_policy(rules=[base_rule(tier="maybe")]))


def test_decision_must_match_tier(tmp_path):
    with pytest.raises(PolicyError, match="requires decision"):
        load_doc(tmp_path, base_policy(rules=[base_rule(decision="deny")]))


def test_shell_rule_needs_executable(tmp_path):
    rule = base_rule(match={"args_prefix": ["status"]})
    with pytest.raises(PolicyError, match="executable"):
        load_doc(tmp_path, base_policy(rules=[rule]))


def test_path_pattern_is_not_valid_on_shell_rule(tmp_path):
    rule = base_rule(match={"executable": "git", "path_pattern": "*.py"})
    with pytest.raises(PolicyError, match="not valid"):
        load_doc(tmp_path, base_policy(rules=[rule]))


def test_executable_is_not_valid_on_file_rule(tmp_path):
    rule = base_rule(action="file_read", match={"executable": "git"})
    with pytest.raises(PolicyError, match="not valid"):
        load_doc(tmp_path, base_policy(rules=[rule]))