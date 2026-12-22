"""Load and validate `.tva/rules.json`."""
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

SEVERITY = {"low": 0, "medium": 1, "high": 2, "critical": 3}


class CheckError(Exception):
    """TVA could not check. The command exits 2."""


@dataclass(frozen=True)
class Rule:
    id: str
    kind: str
    title: str
    severity: str = "medium"
    lane: str = "local"
    scope: "tuple[str, ...]" = ()
    exclude: "tuple[str, ...]" = ()
    message: str = ""
    options: dict = field(default_factory=dict)
    examples: dict = field(default_factory=lambda: {"bad": [], "good": []})


@dataclass(frozen=True)
class RuleSet:
    python_roots: "tuple[str, ...]"
    rules: "tuple[Rule, ...]"


@dataclass(frozen=True)
class Env:
    """What a tree of files cannot answer."""
    root: Optional[Path] = None
    typescript: Optional[Path] = None


_REQUIRED = {
    "forbid_pattern": ("pattern",),
    "require_pattern": ("pattern",),
    "path_must_match": ("allowed",),
    "forbid_import": ("targets",),
    "require_base": ("bases",),
    "forbid_call": ("calls",),
    "require_with_call": ("call",),
    "require_doc": ("needs",),
    "manual": ("why",),
}
_LISTS = ("scope", "exclude", "allowed", "targets", "allow", "bases", "calls", "also_calls", "needs")
_COMMON = ("id", "kind", "title", "severity", "lane", "scope", "exclude", "message", "examples")
_OPTIONAL = {
    "forbid_pattern": ("code_only",), "require_pattern": ("code_only",),
    "path_must_match": ("names_from",), "forbid_import": ("allow", "group"),
    "require_base": ("classes",), "forbid_call": (), "require_with_call": ("inside", "also_calls"),
    "require_doc": ("skip_one_liners",),
}


def load_rules(text: str) -> RuleSet:
    try:
        data = json.loads(text)
    except ValueError as error:
        raise CheckError(f"rules.json is not valid JSON: {error}")
    if not isinstance(data, dict) or not isinstance(data.get("rules"), list):
        raise CheckError('rules.json needs a "rules" list')
    rules, seen = [], set()
    for raw in data["rules"]:
        rule = _load_rule(raw)
        if rule.id in seen:
            raise CheckError(f"rule {rule.id} appears twice")
        seen.add(rule.id)
        rules.append(rule)
    roots = data.get("python_roots") or ["."]
    if not _strings(roots):
        raise CheckError('"python_roots" must be a list of folders')
    return RuleSet(tuple(roots), tuple(rules))


def _strings(value) -> bool:
    return isinstance(value, list) and all(isinstance(item, str) for item in value)


def _examples(value) -> bool:
    if not isinstance(value, dict) or set(value) - {"bad", "good"}:
        return False
    return all(
        isinstance(group, list) and all(
            isinstance(example, dict) and isinstance(example.get("files"), dict)
            and _strings(list(example["files"].values()))
            for example in group)
        for group in value.values())


def _load_rule(raw: dict) -> Rule:
    name = raw.get("id") if isinstance(raw, dict) else None
    if not name:
        raise CheckError('a rule has no "id"')

    def fail(why: str):
        raise CheckError(f"rule {name}: {why}")

    kind = raw.get("kind")
    if kind not in _REQUIRED:
        fail(f"unknown kind {kind!r}")
    if not raw.get("title"):
        fail('missing "title"')
    if kind == "manual":
        if not raw.get("why"):
            fail('missing "why"')
        return Rule(name, kind, raw["title"], options={"why": raw["why"]})

    for key in ("severity", "scope", "message") + _REQUIRED[kind]:
        if key not in raw:
            fail(f'missing "{key}"')
    if not isinstance(raw["severity"], str) or raw["severity"] not in SEVERITY:
        fail(f"unknown severity {raw['severity']!r}")
    for key in _LISTS:
        if key in raw and not _strings(raw[key]):
            fail(f'"{key}" must be a list of strings')
    unknown = set(raw) - set(_COMMON) - set(_REQUIRED[kind]) - set(_OPTIONAL[kind]) - {"diff_only"}
    if unknown:
        fail(f"unknown field(s): {', '.join(sorted(unknown))}")
    if "group" in raw and (not isinstance(raw["group"], str) or raw["group"].count("*") != 1):
        fail('"group" is a glob with exactly one *')
    if "names_from" in raw and not isinstance(raw["names_from"], str):
        fail('"names_from" is one glob')

    options = {k: v for k, v in raw.items() if k not in _COMMON}
    if kind in ("forbid_pattern", "require_pattern"):
        options.setdefault("code_only", True)
        options.setdefault("diff_only", False)
    if kind == "require_with_call":
        if ("inside" in options) == ("also_calls" in options) or options.get("inside", "try") != "try":
            fail('needs exactly one of "inside": "try" or "also_calls"')
    if kind == "require_doc":
        if not set(options["needs"]) <= {"comment", "docstring"} or not options["needs"]:
            fail('"needs" takes "comment", "docstring", or both')
        options.setdefault("diff_only", True)
        options.setdefault("skip_one_liners", True)
    for key in ("pattern", "classes"):
        if key in options:
            try:
                re.compile(options[key])
            except (re.error, TypeError) as error:
                fail(f'invalid regex in "{key}": {error}')

    examples = raw.get("examples") or {}
    if not _examples(examples):
        fail('"examples" is {"bad": [...], "good": [...]}, each item {"files": {path: code}}')
    return Rule(
        name, kind, raw["title"], raw["severity"], raw.get("lane", "local"),
        tuple(raw["scope"]), tuple(raw.get("exclude", ())), raw["message"], options,
        {"bad": examples.get("bad", []), "good": examples.get("good", [])},
    )
