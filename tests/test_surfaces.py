import io
import json
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import make_repo
from helpers import forbid
from tva.cli import main

ZERO = "0" * 40
SRC = str(Path(__file__).resolve().parent.parent / "src")


def put_rules(repo):
    repo.write(".tva/rules.json", json.dumps(
        {"version": 1, "rules": [forbid(r"bad\(", id="NOBAD", scope=["src/**"])]}))


@pytest.fixture
def origin(repo, tmp_path):
    bare = tmp_path / "origin.git"
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(bare)], check=True)
    repo.git("remote", "add", "origin", str(bare))
    return bare


@pytest.fixture
def project(repo, monkeypatch):
    put_rules(repo)
    repo.write("src/a.py", "ok()\n")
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


def ref_line(repo, remote_sha, branch="main"):
    return f"refs/heads/{branch} {repo.git('rev-parse', 'HEAD')} refs/heads/{branch} {remote_sha}\n"


def pushed(repo, branch="main"):
    repo.git("push", "-q", "origin", branch)
    return repo.git("rev-parse", "HEAD")


def test_push_reports_only_commits_not_on_remote(project, origin, run):
    project.write("src/a.py", "ok()\nbad(1)\n")
    project.commit("old debt")
    remote = pushed(project)
    project.write("src/b.py", "bad(2)\n")
    project.commit("new")
    code, out, _ = run("lint", "--push", "--fail-on", "high", stdin=ref_line(project, remote))
    assert code == 1 and "src/b.py:1" in out and "src/a.py" not in out


def test_push_checks_the_commit_not_the_working_folder(project, origin, run):
    remote = pushed(project)
    project.write("src/a.py", "bad()\n")
    assert run("lint", "--push", stdin=ref_line(project, remote))[0] == 0


def test_rebase_does_not_blame_main_violations(project, origin, run):
    pushed(project)
    project.git("checkout", "-q", "-b", "feature")
    project.write("src/feature.py", "ok()\n")
    project.commit("feature")
    remote_feature = pushed(project, "feature")
    project.git("checkout", "-q", "main")
    project.write("src/main_debt.py", "bad()\n")
    project.commit("someone else")
    pushed(project)
    project.git("checkout", "-q", "feature")
    project.git("rebase", "-q", "main")
    code, out, _ = run("lint", "--push", stdin=ref_line(project, remote_feature, "feature"))
    assert code == 0 and "0 variants" in out


def test_merge_commit_in_progress(project, run):
    project.git("checkout", "-q", "-b", "other")
    project.write("src/theirs.py", "bad()\n")
    project.commit("theirs")
    project.git("checkout", "-q", "main")
    project.write("src/ours.py", "ok()\n")
    project.commit("ours")
    project.git("merge", "-q", "--no-commit", "--no-ff", "other")
    code, out, _ = run("lint", "--staged")
    assert code == 0 and "0 variants" in out


def test_new_branch_uses_merge_base(project, origin, run):
    project.write("src/a.py", "bad(1)\n")
    project.commit("debt on main")
    pushed(project)
    project.git("checkout", "-q", "-b", "feature")
    project.write("src/b.py", "bad(2)\n")
    project.commit("new")
    code, out, _ = run("lint", "--push", stdin=ref_line(project, ZERO, "feature"))
    assert code == 1 and "src/b.py:1" in out and "src/a.py" not in out


def test_first_push_warns_without_blocking(project, origin, run):
    project.write("src/a.py", "bad()\n")
    project.commit("first")
    code, out, _ = run("lint", "--push", stdin=ref_line(project, ZERO))
    assert code == 0 and "src/a.py:1" in out and "no earlier version" in out


def test_deleted_branch_line_is_skipped(project, origin, run):
    remote = pushed(project)
    code, _, _ = run("lint", "--push", stdin=f"(delete) {ZERO} refs/heads/x {remote}\n")
    assert code == 0


def test_no_remote_session_works(project, run):
    assert run("snapshot", "--session", "s1")[0] == 0
    project.write("src/b.py", "bad()\n")
    assert run("lint", "--session", "s1")[0] == 1


def test_session_counts_commits_made_after_start(project, run):
    run("snapshot", "--session", "s1")
    project.write("src/b.py", "bad()\n")
    project.commit("by the agent")
    code, out, _ = run("lint", "--session", "s1")
    assert code == 1 and "1 variant detected." in out


def test_session_ignores_what_was_dirty_at_start(project, run):
    project.write("src/a.py", "bad(1)\n")
    project.write("src/untracked.py", "bad(2)\n")
    run("snapshot", "--session", "s1")
    code, out, _ = run("lint", "--session", "s1")
    assert code == 0 and "0 variants" in out


def test_unknown_session_exits_2(project, run):
    assert run("lint", "--session", "nope")[0] == 2


def test_session_id_cannot_leave_the_folder(project, run):
    assert run("snapshot", "--session", "../../x")[0] == 2


# --- real hooks, real git commands -------------------------------------------

def install_hook(repo, name, *args):
    hook = repo.root / ".git" / "hooks" / name
    command = " ".join(shlex.quote(a) for a in (sys.executable, "-m", "tva", *args))
    hook.write_text(f"#!/bin/sh\nPYTHONPATH={shlex.quote(SRC)} {command}\n")
    hook.chmod(0o755)


def git_fails(repo, *args):
    done = subprocess.run(["git", "-C", str(repo.root), *args], capture_output=True, text=True)
    return done.returncode != 0 and "NOBAD" in done.stdout + done.stderr


def test_real_commit_am_is_blocked(project):
    install_hook(project, "pre-commit", "lint", "--staged", "--fail-on", "high")
    project.write("src/a.py", "bad()\n")
    assert git_fails(project, "commit", "-am", "x")


def test_real_commit_of_one_path_is_blocked(project):
    install_hook(project, "pre-commit", "lint", "--staged", "--fail-on", "high")
    project.write("src/a.py", "bad()\n")
    assert git_fails(project, "commit", "-m", "x", "src/a.py")


def test_real_commit_of_clean_code_passes(project):
    install_hook(project, "pre-commit", "lint", "--staged", "--fail-on", "high")
    project.write("src/a.py", "ok(2)\n")
    project.git("commit", "-qam", "clean")


def test_real_push_is_blocked(project, origin):
    pushed(project)
    install_hook(project, "pre-push", "lint", "--push", "--fail-on", "high")
    project.write("src/a.py", "bad()\n")
    project.commit("x")
    assert git_fails(project, "push", "origin", "main")


def test_real_commit_in_a_worktree_is_blocked(project, tmp_path):
    install_hook(project, "pre-commit", "lint", "--staged", "--fail-on", "high")
    other = tmp_path / "wt"
    project.git("worktree", "add", "-q", str(other), "-b", "side")
    (other / "src" / "a.py").write_text("bad()\n")
    done = subprocess.run(["git", "-C", str(other), "commit", "-am", "x"],
                          capture_output=True, text=True)
    assert done.returncode != 0 and "NOBAD" in done.stdout + done.stderr
