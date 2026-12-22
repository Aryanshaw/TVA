"""Claude Code hook input and output. A hook never fails the agent: it exits 0."""
import json
import os
from pathlib import Path
from typing import Optional

from . import surfaces
from .parsers import TYPESCRIPT
from .rules import SEVERITY, CheckError, Env, load_rules
from .trees import repo_root

EVENTS = ("session-start", "post-tool-use", "stop")
_SHOWN = 20  # findings listed in one message


def _lines(findings) -> str:
    shown = [f"{f.path}:{f.line or 1}: {f.severity} {f.title} [{f.rule_id}] — {f.message}"
             for f in findings[:_SHOWN]]
    if len(findings) > _SHOWN:
        shown.append(f"... and {len(findings) - _SHOWN} more (run `tva lint`)")
    return "\n".join(shown)


def _findings(root: Path, session_id: str):
    try:
        comparison = surfaces.session(root, session_id)
    except CheckError:  # no snapshot: the plugin started in the middle of a session
        comparison = (surfaces.since(root, "HEAD") if surfaces.resolve(root, "HEAD")
                      else surfaces.worktree(root))
    rs = load_rules((root / ".tva" / "rules.json").read_text(encoding="utf-8"))
    env = Env(root=root, typescript=None)
    return surfaces.evaluate(rs, comparison, env)


def _notes(result, path: Optional[str] = None) -> str:
    """What could not be checked, for the whole change or for one file."""
    notes = [f"Not checked: {item}" for item in result.unchecked
             if path is None or item.startswith(path + " (")]
    if result.no_typescript and (path is None or path.endswith(TYPESCRIPT)):
        notes.append("TypeScript parser rules not checked: " + ", ".join(result.no_typescript))
    return "\n".join(notes)


def _context(event: str, text: str) -> dict:
    return {"hookSpecificOutput": {"hookEventName": event, "additionalContext": text}}


def handle(event: str, payload: dict) -> Optional[dict]:
    try:
        root = repo_root(Path(payload.get("cwd") or os.getcwd()))
    except (CheckError, OSError):
        return None
    if not (root / ".tva" / "rules.json").is_file():
        return None
    session_id = str(payload.get("session_id") or "default")

    try:
        if event == "session-start":
            if not surfaces.has_snapshot(root, session_id):  # a compact or resume keeps it
                surfaces.snapshot(root, session_id)
            return None
        result = _findings(root, session_id)
        findings = result.findings
        if event == "post-tool-use":
            edited = (payload.get("tool_input") or {}).get("file_path")
            wanted = None
            if edited:
                try:
                    wanted = Path(edited).resolve().relative_to(root).as_posix()
                except ValueError:
                    return None
                findings = [f for f in findings if f.path == wanted]
            parts = []
            if findings:
                parts.append("TVA: your codebase rules are broken here:\n" + _lines(findings))
            notes = _notes(result, wanted)
            if notes:
                parts.append("TVA: " + notes)
            return _context("PostToolUse", "\n".join(parts)) if parts else None
        blocking = [f for f in findings if SEVERITY[f.severity] >= SEVERITY["high"]]
        notes = _notes(result)
        if not blocking or payload.get("stop_hook_active"):
            return {"systemMessage": "TVA: " + notes} if notes else None
        return {"decision": "block",
                "reason": f"TVA: {len(blocking)} variant(s) introduced this session. Fix them:\n"
                          + _lines(blocking) + ("\n" + notes if notes else "")}
    except Exception as error:  # say so; do not block and do not stay silent
        message = f"tva could not check: {error}"
        if event == "post-tool-use":
            return _context("PostToolUse", message)
        return {"systemMessage": message}


def run(event: str, raw: str) -> None:
    try:
        payload = json.loads(raw or "{}")
    except ValueError:
        return
    out = handle(event, payload)
    if out:
        print(json.dumps(out))
