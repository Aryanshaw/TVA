import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from helpers import forbid
from tva.cli import main

HOOKS = Path(__file__).resolve().parent.parent / "plugin" / "hooks" / "hooks.json"


@pytest.fixture
def project(repo):
    repo.write(".tva/rules.json", json.dumps({"version": 1, "rules": [
        forbid(r"bad\(", id="NOBAD", title="No bad calls"),
        forbid("meh", id="LOW", severity="low"),
    ]}))
    repo.write("a.py", "ok()\n")
    repo.commit()
    return repo


@pytest.fixture
def hook(capsys, monkeypatch):
    def go(event, repo_root, **extra):
        payload = {"session_id": "s1", "cwd": str(repo_root), **extra}
        monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
        assert main(["hook", event]) == 0
        out = capsys.readouterr().out.strip()
        return json.loads(out) if out else {}
    return go


def edit(repo, path, content, hook):
    repo.write(path, content)
    return hook("post-tool-use", repo.root, tool_input={"file_path": str(repo.root / path)})


def test_post_tool_use_warns_about_the_edited_file(project, hook):
    hook("session-start", project.root)
    edit(project, "other.py", "bad(0)\n", hook)
    out = edit(project, "a.py", "bad()\n", hook)
    context = out["hookSpecificOutput"]["additionalContext"]
    assert out["hookSpecificOutput"]["hookEventName"] == "PostToolUse"
    assert "a.py:1" in context and "No bad calls" in context and "other.py" not in context


def test_clean_edit_says_nothing(project, hook):
    hook("session-start", project.root)
    assert edit(project, "a.py", "fine()\n", hook) == {}


def test_stop_blocks_new_high(project, hook):
    hook("session-start", project.root)
    project.write("a.py", "bad()\n")
    out = hook("stop", project.root, stop_hook_active=False)
    assert out["decision"] == "block" and "a.py:1" in out["reason"]


def test_stop_lets_low_severity_through(project, hook):
    hook("session-start", project.root)
    project.write("a.py", "meh\n")
    assert hook("stop", project.root, stop_hook_active=False) == {}


def test_stop_does_not_block_twice(project, hook):
    hook("session-start", project.root)
    project.write("a.py", "bad()\n")
    assert "decision" not in hook("stop", project.root, stop_hook_active=True)


def test_session_start_does_not_move_the_baseline_on_compact(project, hook):
    hook("session-start", project.root)
    project.write("a.py", "bad()\n")
    hook("session-start", project.root, source="compact")
    assert hook("stop", project.root)["decision"] == "block"


def test_could_not_check_never_blocks(project, hook):
    hook("session-start", project.root)
    project.write(".tva/rules.json", "{")
    stop = hook("stop", project.root)
    assert "decision" not in stop and "could not check" in stop["systemMessage"]
    post = edit(project, "a.py", "bad()\n", hook)
    assert "could not check" in post["hookSpecificOutput"]["additionalContext"]


def test_without_a_session_start_it_compares_with_head(project, hook):
    project.write("a.py", "bad()\n")
    assert hook("stop", project.root)["decision"] == "block"


def test_outside_a_tva_repo_is_silent(tmp_path, repo, hook):
    assert hook("stop", tmp_path) == {}
    assert hook("session-start", repo.root) == {}
    assert not (repo.root / ".git" / "tva").exists()


def test_hook_command_without_tva_on_path():
    events = json.loads(HOOKS.read_text())["hooks"]
    assert set(events) == {"SessionStart", "PostToolUse", "Stop"}
    for entries in events.values():
        command = entries[0]["hooks"][0]["command"]
        done = subprocess.run(["/bin/sh", "-c", command], env={"PATH": ""}, input="{}",
                              capture_output=True, text=True)
        assert done.returncode == 0 and done.stdout == "" and done.stderr == ""
