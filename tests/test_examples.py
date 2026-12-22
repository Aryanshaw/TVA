import json

from helpers import boundary, forbid, rules
from tva.cli import main
from tva.examples import run_examples


def ex(path, code):
    return {"files": {path: code}}


def test_passing_rules_return_nothing():
    rule = forbid(r"bad\(", examples={"bad": [ex("a.py", "bad()\n")], "good": [ex("a.py", "ok()\n")]})
    assert run_examples(rules(rule), None) == []


def test_bad_example_that_passes_is_a_failure():
    rule = forbid("marginTopX", examples={"bad": [ex("a.ts", "marginTop: 1")], "good": []})
    failures = run_examples(rules(rule), None)
    assert len(failures) == 1 and "bad example 1" in failures[0] and "title of B2" in failures[0]


def test_good_example_that_is_reported_is_a_failure():
    rule = forbid("x", examples={"bad": [ex("a.py", "x")], "good": [ex("a.py", "ok"), ex("a.py", "x")]})
    assert "good example 2" in run_examples(rules(rule), None)[0]


def test_checked_rule_without_examples_is_a_failure():
    assert "no bad example" in run_examples(rules(forbid("x")), None)[0]


def test_manual_rules_need_no_examples():
    rs = rules({"id": "C", "kind": "manual", "title": "t", "why": "judgment"})
    assert run_examples(rs, None) == []


def test_example_outside_the_scope_of_the_rule_is_said_so():
    rule = forbid("x", scope=["src/**"], examples={"bad": [ex("a.py", "x")], "good": []})
    assert "bad example 1" in run_examples(rules(rule), None)[0]


def test_parser_rule_examples_use_several_files():
    bad = {"files": {"a/x.py": "import b.y\n", "b/y.py": ""}}
    rule = boundary(targets=["b/**"], examples={"bad": [bad], "good": [ex("a/x.py", "import os\n")]})
    assert run_examples(rules(rule), None) == []


def test_typescript_example_without_a_compiler_is_not_a_pass():
    rule = boundary(targets=["b.ts"], examples={
        "bad": [{"files": {"a.ts": "import './b';\n", "b.ts": ""}}], "good": [ex("a.ts", "")]})
    assert any("could not run" in f for f in run_examples(rules(rule), None))


def put(repo, rule):
    repo.write(".tva/rules.json", json.dumps({"version": 1, "rules": [rule]}))


def test_command_exit_codes(repo, monkeypatch, capsys):
    monkeypatch.chdir(repo.root)
    good = {"bad": [ex("a.py", "bad")], "good": [ex("a.py", "ok")]}
    put(repo, forbid("bad", examples=good))
    assert main(["test"]) == 0
    assert "1 rule passed" in capsys.readouterr().out
    put(repo, forbid("nomatch", examples=good))
    assert main(["test"]) == 1
    put(repo, {**forbid("("), "examples": good})
    assert main(["test"]) == 2
