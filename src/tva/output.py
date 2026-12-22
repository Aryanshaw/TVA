"""Text, JSON, and GitHub annotation output."""
import json

from .checks import Result
from .rules import SEVERITY, RuleSet


def _manual(rs: RuleSet) -> "list[str]":
    return [r.title for r in rs.rules if r.kind == "manual"]


def _summary(count: int) -> str:
    return f"{count} variant{'' if count == 1 else 's'} detected."


def _place(finding) -> str:
    return f"{finding.path}:{finding.line or 1}"


def _footer(rs: RuleSet, result: Result, note: str) -> "list[str]":
    lines = [f"Not checked: {item}" for item in result.unchecked]
    if result.no_typescript:
        lines.append(f"TypeScript parser rules not checked: {', '.join(result.no_typescript)} "
                     "(the typescript package or node is not installed)")
    lines += [f"Not checked (needs judgment): {title}" for title in _manual(rs)]
    return lines + ([note] if note else [])


def text(rs: RuleSet, result: Result, note: str, quiet: bool) -> str:
    if quiet:
        return _summary(len(result.findings))
    lines = [f"{_place(f)}:1: {f.severity} {f.title} [{f.rule_id}]" for f in result.findings]
    return "\n".join(lines + _footer(rs, result, note) + [_summary(len(result.findings))])


def report(rs: RuleSet, result: Result) -> str:
    """`tva audit`: grouped by severity, then by rule."""
    lines = []
    for severity in sorted(SEVERITY, key=SEVERITY.get, reverse=True):
        found = [f for f in result.findings if f.severity == severity]
        if not found:
            continue
        lines.append(f"— {severity.upper()} —")
        for rule_id in dict.fromkeys(f.rule_id for f in found):
            hits = [f for f in found if f.rule_id == rule_id]
            files = len({f.path for f in hits})
            lines.append(f"  {hits[0].title}  [{rule_id}]")
            lines.append(f"    {len(hits)} place{'s' if len(hits) > 1 else ''} "
                         f"in {files} file{'s' if files > 1 else ''}")
            lines += [f"      {_place(f)}" for f in hits]
    return "\n".join(lines + _footer(rs, result, "") + [_summary(len(result.findings))])


def as_json(rs: RuleSet, result: Result, note: str) -> str:
    return json.dumps({
        "findings": [{"rule": f.rule_id, "severity": f.severity, "title": f.title,
                      "message": f.message, "path": f.path, "line": f.line}
                     for f in result.findings],
        "unchecked": result.unchecked,
        "no_typescript": result.no_typescript,
        "manual": _manual(rs),
        "note": note,
    }, indent=1)


def _escape(value: str, is_property: bool = False) -> str:
    value = value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    if is_property:
        value = value.replace(":", "%3A").replace(",", "%2C")
    return value


def github(rs: RuleSet, result: Result, note: str) -> str:
    lines = []
    for f in result.findings:
        level = "error" if SEVERITY[f.severity] >= SEVERITY["high"] else "warning"
        lines.append(f"::{level} file={_escape(f.path, True)},line={f.line or 1}::"
                     f"{_escape(f'{f.title} [{f.rule_id}]')}")
    lines += [f"::warning::{_escape(item)}" for item in _footer(rs, result, note)]
    return "\n".join(lines + [_summary(len(result.findings))])
