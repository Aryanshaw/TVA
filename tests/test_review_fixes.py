"""One test for each finding of the final review."""
import io
import json
import subprocess
import sys

import pytest

from conftest import make_repo
from helpers import base_rule, call_rule, check, forbid, lines, rules
from tva.checks import Finding, run_checks
from tva.cli import main
from tva.compare import new_findings
from tva.globs import matches
from tva.rules import CheckError, load_rules
from tva.trees import DictTree, GitTree, WorkTree

NOBAD = forbid(r"bad\(", id="NOBAD", title="No bad calls")


def put(repo, *raw, **top):
    repo.write(".tva/rules.json", json.dumps({"version": 1, "rules": list(raw), **top}))


@pytest.fixture
def project(repo, monkeypatch):
    put(repo, NOBAD)
    repo.write("base.py", "ok()\n")
    repo.commit("base")
    monkeypatch.chdir(repo.root)
    return repo


@pytest.fixture
def run(capsys, monkeypatch):
    def go(*args, stdin=""):
        monkeypatch.setattr(sys, "stdin", io.StringIO(stdin))
        code = main(list(args))
        out, err = capsys.readouterr()
        return code, out, err
    return go


# 1. the same old violation on both sides of a merge is not new
def test_identical_violation_on_each_side_of_a_merge_is_old(project, run):
    project.git("checkout", "-q", "-b", "other")
    project.write("theirs.py", "bad()\n")
    project.commit()
    project.git("checkout", "-q", "main")
    project.write("ours.py", "bad()\n")
    project.commit()
    project.git("merge", "-q", "--no-commit", "--no-ff", "other")
    code, out, _ = run("lint", "--staged")
    assert code == 0 and "0 variants" in out


def test_a_move_between_two_befores_is_still_one_allowance():
    def F(path):
        return Finding("B2", "high", "t", "m", path, 1, ("B2", "x()"))
    assert new_findings([F("c.py")], [[F("a.py")], [F("b.py")]], {}) == []
    assert len(new_findings([F("c.py"), F("d.py")], [[F("a.py")], [F("b.py")]], {})) == 1


# 2. a parser rule says when it could not read a file
@pytest.mark.parametrize("content", [b"eval('1')  # \xe9\n", b"x = 1\0\n", b"a" * 1_048_577],
                         ids=["latin-1", "nul-byte", "over-1-MB"])
def test_parser_rules_list_unreadable_files(project, run, content):
    put(project, call_rule(["eval"]))
    project.write("u.py", content)
    code, out, _ = run("lint")
    assert "Not checked: u.py" in out


# 3. agent hooks pass on what was not checked
def test_agent_hooks_report_unchecked_files(project, capsys, monkeypatch):
    put(project, call_rule(["eval"]))

    def hook(event, **extra):
        payload = {"session_id": "s", "cwd": str(project.root), **extra}
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
        main(["hook", event])
        out = capsys.readouterr().out.strip()
        return json.loads(out) if out else {}

    hook("session-start")
    project.write("u.py", "def (:\n")
    post = hook("post-tool-use", tool_input={"file_path": str(project.root / "u.py")})
    assert "u.py (does not parse)" in post["hookSpecificOutput"]["additionalContext"]
    assert "u.py (does not parse)" in hook("stop")["systemMessage"]


# 4. switching to an old branch during a session does not blame the agent
def test_branch_switch_during_a_session_adds_nothing(project, run):
    project.git("checkout", "-q", "-b", "old")
    project.write("legacy.py", "bad()\n")
    project.commit("old debt")
    project.git("checkout", "-q", "main")
    run("snapshot", "--session", "s")
    project.git("checkout", "-q", "old")
    code, out, _ = run("lint", "--session", "s")
    assert code == 0 and "0 variants" in out
    project.write("new.py", "bad()\n")
    project.commit("by the agent")
    code, out, _ = run("lint", "--session", "s")
    assert code == 1 and "new.py:1" in out and "legacy.py" not in out


# 5. a class rule reads its whole scope only when a parent changed
def test_class_rule_reads_only_changed_files_when_no_parent_changed(project, run, monkeypatch):
    put(project, base_rule(bases=["V"], scope=["agents/**"]))
    project.write("v.py", "class V: pass\n")
    for n in range(20):
        project.write(f"agents/a{n}.py", f"from v import V\nclass A{n}(V): pass\n")
    project.commit()
    from tva.parsers import python
    parsed = []
    real = python.parse
    monkeypatch.setattr(python, "parse", lambda path, *a: parsed.append(path) or real(path, *a))
    project.write("notes.py", "x = 1\n")
    project.git("add", "-A")
    assert run("lint", "--staged")[0] == 0
    assert not [p for p in parsed if p.startswith("agents/")]
    project.write("v.py", "class V2: pass\n")
    project.git("add", "-A")
    run("lint", "--staged")
    assert [p for p in parsed if p.startswith("agents/")]


def test_class_rule_still_catches_a_parent_change(project, run):
    put(project, base_rule(bases=["Validator"], scope=["agents/**"]))
    project.write("base.py", "class Validator: pass\nclass Base(Validator): pass\n")
    project.write("agents/a.py", "from base import Base\nclass A(Base): pass\n")
    project.commit()
    project.write("base.py", "class Validator: pass\nclass Base: pass\n")
    project.git("add", "-A")
    code, out, _ = run("lint", "--staged")
    assert code == 1 and "agents/a.py:2" in out


# 6. `//` is not a comment in CSS
def test_css_url_does_not_hide_the_rest_of_the_line():
    css = ".a { background: url(http://x/y.png); color: #ff0000; }\n/* #000000 */\n"
    assert lines(check(forbid("#[0-9a-f]{6}"), {"a.css": css})) == [("a.css", 1)]


# 7. a branch without rules is not blocked by the hooks
def test_hooks_without_a_rules_file_say_so_and_pass(repo, monkeypatch, run):
    monkeypatch.chdir(repo.root)
    repo.write("a.py", "x\n")
    repo.git("add", "-A")
    code, out, _ = run("lint", "--staged")
    assert code == 0 and "nothing was checked" in out
    assert run("lint")[0] == 2


# 8. anything unexpected is "could not check", never "blocked"
@pytest.mark.parametrize("change,needle", [
    ({"scope": [1]}, "scope"),
    ({"severity": ["high"]}, "severity"),
    ({"examples": ["x"]}, "examples"),
    ({"examples": {"bad": ["x"]}}, "examples"),
    ({"exlude": ["a"]}, "exlude"),
])
def test_bad_rule_fields_are_named(change, needle):
    with pytest.raises(CheckError, match=needle):
        load_rules(json.dumps({"version": 1, "rules": [{**NOBAD, **change}]}))


def test_group_and_python_roots_are_validated():
    with pytest.raises(CheckError, match="group"):
        rules({"id": "I", "kind": "forbid_import", "title": "t", "severity": "low",
               "scope": ["**"], "message": "m", "targets": ["a"], "group": "src/features"})
    with pytest.raises(CheckError, match="python_roots"):
        rules(NOBAD, python_roots="src")


def test_a_crash_exits_2_not_1(project, run, monkeypatch):
    from tva import surfaces
    monkeypatch.setattr(surfaces, "evaluate", lambda *a: 1 / 0)
    code, _, err = run("lint")
    assert code == 2 and "could not check" in err


def test_rules_file_that_is_not_utf8_exits_2(project, run):
    project.write(".tva/rules.json", b"\xff\xfe")
    assert run("lint")[0] == 2


# 9. CRLF, lone CR and a BOM read like plain lines
@pytest.mark.parametrize("data", [b"x = 1;\r\n", b"x = 1;\r", b"\xef\xbb\xbfx = 1;\n"])
def test_line_endings_and_bom(project, data):
    project.write("w.py", data)
    sha = project.commit()
    for tree in (WorkTree(project.root), GitTree(project.root, sha), DictTree({"w.py": data.decode()})):
        assert tree.read("w.py") == "x = 1;\n"


# promoted minors: each lets a violation through without a word
def test_push_of_a_new_branch_to_a_remote_not_named_origin(project, run, tmp_path):
    bare = tmp_path / "up.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    project.git("remote", "add", "upstream", str(bare))
    project.git("push", "-q", "upstream", "main")
    project.git("checkout", "-q", "-b", "f")
    project.write("n.py", "bad()\n")
    head = project.commit()
    code, _, _ = run("lint", "--push", stdin=f"refs/heads/f {head} refs/heads/f {'0' * 40}\n")
    assert code == 1


@pytest.mark.parametrize("path,glob", [
    ("src/a.py", "./src/**"),
    ("a/b.ts", "**/{*.py,*.ts}"),
])
def test_globs_that_used_to_match_nothing(path, glob):
    assert matches(path, [glob])


def test_audit_says_when_a_rule_matches_no_file(project, run):
    put(project, forbid("x", id="GONE", scope=["nowhere/**"]))
    assert "matches no file" in run("audit")[1]
