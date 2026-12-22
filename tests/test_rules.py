import json

import pytest

from tva.rules import CheckError, load_rules

RULE = {
    "id": "B2", "kind": "forbid_pattern",
    "title": "Database queries outside crud.py",
    "severity": "high", "lane": "refactor",
    "scope": ["api/app/**"], "exclude": ["api/app/**/crud.py"],
    "pattern": "\\bsession\\.(?:get|execute|add)\\(",
    "code_only": True, "diff_only": False,
    "message": "All database access goes in crud.py.",
}


def load(*rules, **top):
    return load_rules(json.dumps({"version": 1, "rules": list(rules), **top}))


def test_loads_rule_and_defaults():
    minimal = {k: RULE[k] for k in ("id", "kind", "title", "severity", "scope", "pattern", "message")}
    rs = load(minimal)
    rule = rs.rules[0]
    assert rule.exclude == () and rule.lane == "local" and rs.python_roots == (".",)
    assert rule.options["code_only"] is True and rule.options["diff_only"] is False
    assert rule.examples == {"bad": [], "good": []}


def test_manual_rule_needs_little():
    rs = load({"id": "C6", "kind": "manual", "title": "Plain words", "why": "judgment"})
    assert rs.rules[0].options["why"] == "judgment"


def test_require_doc_defaults():
    rule = load({"id": "C1", "kind": "require_doc", "title": "t", "severity": "low",
                 "scope": ["**"], "message": "m", "needs": ["comment"]}).rules[0]
    assert rule.options["diff_only"] is True and rule.options["skip_one_liners"] is True


@pytest.mark.parametrize("change,needle", [
    ({"pattern": "("}, "B2"),
    ({"kind": "invented"}, "invented"),
    ({"severity": "urgent"}, "urgent"),
    ({"scope": "api/**"}, "scope"),
])
def test_rejects(change, needle):
    with pytest.raises(CheckError, match=needle):
        load({**RULE, **change})


@pytest.mark.parametrize("rule,needle", [
    ({"kind": "forbid_import"}, "targets"),
    ({"kind": "require_with_call", "call": "x"}, "inside"),
    ({"kind": "require_with_call", "call": "x", "inside": "try", "also_calls": ["y"]}, "inside"),
    ({"kind": "require_doc", "needs": ["poem"]}, "needs"),
])
def test_rejects_missing_fields(rule, needle):
    base = {"id": "R", "title": "t", "severity": "low", "scope": ["**"], "message": "m"}
    with pytest.raises(CheckError, match=needle):
        load({**base, **rule})


def test_rejects_duplicate_id_and_bad_json():
    with pytest.raises(CheckError):
        load_rules("{")
    with pytest.raises(CheckError, match="B2"):
        load(RULE, RULE)
