import json
import time

import pytest

from helpers import doc_rule, forbid
from tva.cli import main

BAD = forbid(r"bad\(", id="NOBAD", title="No bad calls", scope=["src/**"])


def put_rules(repo, *raw):
    repo.write(".tva/rules.json", json.dumps({"version": 1, "rules": list(raw)}))


@pytest.fixture
def project(repo, monkeypatch):
    put_rules(repo, BAD)
    monkeypatch.chdir(repo.root)
    return repo


@pytest.fixture
def run(capsys):
    def go(*args):
        code = main(list(args))
        out, err = capsys.readouterr()
        return code, out, err
    return go


def test_only_new_violations(project, run):
    project.write("src/a.py", "bad(1)\n")
    project.commit()
    project.write("src/a.py", "bad(1)\nbad(2)\n")
    code, out, _ = run("lint", "--since", "HEAD")
    assert code == 1 and "src/a.py:2:1: high No bad calls [NOBAD]" in out
    assert "1 variant detected." in out and "a.py:1" not in out


def test_clean_change_exits_zero(project, run):
    project.write("src/a.py", "bad(1)\n")
    project.commit()
    project.write("src/a.py", "bad(1)\nfine()\n")
    code, out, _ = run("lint", "--since", "HEAD")
    assert code == 0 and "0 variants detected." in out


def test_subfolder_gives_same_result(project, run, monkeypatch):
    project.write("src/deep/a.py", "ok()\n")
    project.commit()
    project.write("src/deep/a.py", "bad()\n")
    monkeypatch.chdir(project.root / "src" / "deep")
    assert run("lint", "--since", "HEAD")[0] == 1


def test_moved_into_forbidden_folder_is_new(project, run):
    project.write("lib/ok.py", "bad()\nx = 1\ny = 2\n")
    project.commit()
    (project.root / "src").mkdir()
    project.git("mv", "lib/ok.py", "src/x.py")
    assert run("lint", "--since", "HEAD")[0] == 1
    assert run("lint", "--staged")[0] == 1


def test_rename_inside_scope_adds_nothing(project, run):
    project.write("src/a.py", "bad()\nx = 1\ny = 2\n")
    project.commit()
    project.git("mv", "src/a.py", "src/b.py")
    code, out, _ = run("lint", "--staged")
    assert code == 0 and "0 variants detected." in out


def test_file_split_inside_scope_adds_nothing(project, run):
    project.write("src/a.py", "bad(1)\nbad(2)\n")
    project.commit()
    project.write("src/a.py", "bad(1)\n")
    project.write("src/b.py", "bad(2)\n")
    assert run("lint", "--since", "HEAD")[0] == 0


def test_staged_looks_only_at_what_is_staged(project, run):
    project.write("src/a.py", "ok()\n")
    project.commit()
    project.write("src/a.py", "bad()\n")
    assert run("lint", "--staged")[0] == 0
    project.git("add", "src/a.py")
    assert run("lint", "--staged")[0] == 1


def test_commit_of_10_files_is_fast(project, run):
    project.commit()
    for n in range(10):
        project.write(f"src/f{n}.py", "x = 1\n" * 500)
    project.git("add", "-A")
    started = time.time()
    assert run("lint", "--staged")[0] == 0
    assert time.time() - started < 1.0


def test_unknown_ref_exits_2(project, run):
    project.commit()
    code, _, err = run("lint", "--since", "nope")
    assert code == 2 and "could not check" in err


def test_not_a_repository_exits_2(tmp_path, monkeypatch, run):
    monkeypatch.chdir(tmp_path)
    assert run("lint")[0] == 2


def test_no_rules_file_exits_2(repo, monkeypatch, run):
    monkeypatch.chdir(repo.root)
    code, _, err = run("lint")
    assert code == 2 and ".tva/rules.json" in err


def test_no_commits_reports_and_does_not_block(project, run):
    project.write("src/a.py", "bad()\n")
    project.git("add", "-A")
    code, out, _ = run("lint", "--staged", "--fail-on", "high")
    assert code == 0 and "bad" in out + "" and "src/a.py:1" in out and "no earlier version" in out


def test_fail_on_high_warns_for_medium(project, run):
    put_rules(project, {**BAD, "severity": "medium"})
    project.commit()
    project.write("src/a.py", "bad()\n")
    code, out, _ = run("lint", "--since", "HEAD", "--fail-on", "high")
    assert code == 0 and "src/a.py:1" in out


def test_bare_lint_and_audit_report_all(project, run):
    project.write("src/a.py", "bad()\n")
    project.commit()
    assert run("lint")[0] == 1
    code, out, _ = run("audit")
    assert code == 1 and "No bad calls" in out and "src/a.py:1" in out


def test_diff_only_rules_are_skipped_without_a_before(project, run):
    put_rules(project, {**BAD, "diff_only": True})
    project.write("src/a.py", "bad()\n")
    assert run("lint")[0] == 0


def test_manual_rules_are_listed(project, run):
    put_rules(project, BAD, {"id": "C6", "kind": "manual", "title": "Plain words", "why": "judgment"})
    assert "Not checked (needs judgment): Plain words" in run("lint")[1]


def test_unchecked_files_are_listed(project, run):
    project.write("src/a.py", b"\xff")
    assert "Not checked: src/a.py" in run("lint")[1]


def test_json_format(project, run):
    project.write("src/a.py", "bad()\n")
    data = json.loads(run("lint", "--format", "json")[1])
    assert data["findings"][0]["rule"] == "NOBAD" and data["findings"][0]["line"] == 1


def test_github_format(project, run):
    project.write("src/a.py", "bad()\n")
    assert run("lint", "--format", "github")[1].startswith("::error file=src/a.py,line=1")


def test_quiet_prints_only_the_summary(project, run):
    project.write("src/a.py", "bad()\n")
    assert run("lint", "--quiet")[1].strip() == "1 variant detected."
