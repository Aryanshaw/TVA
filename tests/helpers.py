"""Rule builders and check runners shared by the tests."""
import json
from pathlib import Path

from tva.checks import run_checks
from tva.rules import Env, load_rules
from tva.trees import DictTree


def _rule(kind, id="B2", **fields):
    base = {"id": id, "kind": kind, "title": f"title of {id}", "severity": "high",
            "scope": ["**"], "message": "m"}
    return {**base, **fields}


def rules(*raw, **top):
    return load_rules(json.dumps({"version": 1, "rules": list(raw), **top}))


def forbid(pattern, **fields):
    return _rule("forbid_pattern", pattern=pattern, **fields)


def require(pattern, **fields):
    return _rule("require_pattern", pattern=pattern, **fields)


def path_rule(**fields):
    return _rule("path_must_match", **fields)


def boundary(**fields):
    return _rule("forbid_import", **fields)


def base_rule(**fields):
    return _rule("require_base", **fields)


def call_rule(calls, **fields):
    return _rule("forbid_call", calls=calls, **fields)


def with_call(**fields):
    return _rule("require_with_call", **fields)


def doc_rule(needs, **fields):
    return _rule("require_doc", needs=needs, **fields)


def check(rule, files, env=Env(), **top):
    return run_checks(rules(rule, **top), DictTree(files), set(files), env)


def lines(result):
    return [(f.path, f.line) for f in result.findings]


def fixture_files(name):
    folder = Path(__file__).parent / "fixtures" / name
    return {p.relative_to(folder).as_posix(): p.read_text(encoding="utf-8")
            for p in folder.rglob("*") if p.is_file() and p.name != "expected.txt"}


class Unreadable:
    def __init__(self, paths):
        self._paths = frozenset(paths)

    def paths(self):
        return self._paths

    def read(self, path):
        return None
