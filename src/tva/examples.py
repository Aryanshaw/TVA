"""`tva test`: every checked rule must catch its `bad` examples and pass its `good` ones."""
from pathlib import Path
from typing import Optional

from .checks import run_checks
from .rules import Env, Rule, RuleSet
from .trees import DictTree


def find_any_typescript(root: Path) -> Optional[Path]:
    """For examples, whose paths may not exist on disk: any compiler near the root."""
    for found in [root / "node_modules" / "typescript", *sorted(root.glob("*/node_modules/typescript"))]:
        if (found / "package.json").is_file():
            return found
    return None


def run_examples(rs: RuleSet, typescript: Optional[Path]) -> "list[str]":
    """One sentence for each failure."""
    failures = []
    for rule in rs.rules:
        if rule.kind == "manual":
            continue
        name = f"{rule.title} [{rule.id}]"
        if not rule.examples["bad"]:
            failures.append(f"{name}: has no bad example, so nothing shows that it works")
        for kind, expect_hit in (("bad", True), ("good", False)):
            for number, example in enumerate(rule.examples[kind], 1):
                hit, problem = _run(rs, rule, example, typescript)
                if problem:
                    failures.append(f"{name}: {kind} example {number} could not run ({problem})")
                elif hit != expect_hit:
                    verdict = "passes the check" if expect_hit else "is reported"
                    failures.append(f"{name}: {kind} example {number} {verdict}")
    return failures


def _run(rs: RuleSet, rule: Rule, example: dict, typescript: Optional[Path]) -> "tuple[bool, str]":
    files = example["files"]
    result = run_checks(RuleSet(rs.python_roots, (rule,)), DictTree(files), set(files),
                        Env(typescript=typescript))
    if result.no_typescript:
        return False, "the typescript package or node is not installed"
    if result.unchecked:
        return False, result.unchecked[0]
    return bool(result.findings), ""
