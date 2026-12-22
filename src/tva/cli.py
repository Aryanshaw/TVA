"""`tva`: read-only. Exit 0 nothing to block, 1 blocked, 2 could not check."""
import argparse
import sys
from pathlib import Path

from . import claude, output, surfaces
from .examples import find_any_typescript, run_examples
from .globs import matches
from .rules import SEVERITY, CheckError, Env, RuleSet, load_rules
from .trees import Tree, WorkTree, repo_root

RULES = ".tva/rules.json"


class NoRules(CheckError):
    pass


def read_rules(root: Path, after: Tree) -> RuleSet:
    text = after.read(RULES)
    if text is None:
        local = root / RULES
        if not local.is_file():
            raise NoRules(f"no {RULES} in {root}. Run /tva:init to create it.")
        try:
            text = local.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise CheckError(f"{RULES} is not UTF-8")
    return load_rules(text)


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tva", description="Your codebase rules, enforced on the change.")
    commands = parser.add_subparsers(dest="command", required=True)
    lint = commands.add_parser("lint", help="check for violations")
    which = lint.add_mutually_exclusive_group()
    which.add_argument("--since", metavar="REF", help="only what changed since REF")
    which.add_argument("--staged", action="store_true", help="only what is staged")
    which.add_argument("--push", action="store_true", help="what git is about to push (pre-push hook)")
    which.add_argument("--session", metavar="ID", help="only what changed since `tva snapshot`")
    lint.add_argument("--format", choices=["text", "json", "github"], default="text")
    lint.add_argument("--fail-on", choices=list(SEVERITY), default="low",
                      help="lowest severity that exits 1 (default: any)")
    lint.add_argument("--quiet", action="store_true", help="summary only")
    lint.add_argument("--require-typescript", action="store_true",
                      help="exit 2 when TypeScript parser rules cannot run (for CI)")
    commands.add_parser("test", help="run every rule on its own examples")
    hook = commands.add_parser("hook", help="Claude Code hook (reads JSON on standard input)")
    hook.add_argument("event", choices=claude.EVENTS)
    snap = commands.add_parser("snapshot", help="remember the state at the start of a session")
    snap.add_argument("--session", metavar="ID", required=True)
    audit = commands.add_parser("audit", help="report the whole repository")
    audit.add_argument("--format", choices=["text", "json"], default="text")
    return parser


def _snapshot(args, root: Path) -> int:
    surfaces.snapshot(root, args.session)
    return 0


def _test(args, root: Path) -> int:
    rs = read_rules(root, WorkTree(root))
    failures = run_examples(rs, find_any_typescript(root))
    for failure in failures:
        print(failure)
    if failures:
        return 1
    count = sum(r.kind != "manual" for r in rs.rules)
    print(f"{count} rule{'' if count == 1 else 's'} passed their examples.")
    return 0


def _lint(args, root: Path) -> int:
    if args.push:
        comparisons = surfaces.push(root, sys.stdin.read())
        return max((_run(args, root, c) for c in comparisons), default=0)
    if args.session:
        comparison = surfaces.session(root, args.session)
    elif args.since:
        comparison = surfaces.since(root, args.since)
    elif args.staged:
        comparison = surfaces.staged(root)
    else:
        comparison = surfaces.worktree(root)
    return _run(args, root, comparison)


def _run(args, root: Path, comparison: surfaces.Comparison) -> int:
    try:
        rs = read_rules(root, comparison.after)
    except NoRules:
        if not (args.staged or args.push or args.session):
            raise
        # a hook on a branch from before TVA: nothing to enforce, and say so
        print(f"tva: no {RULES} here, so nothing was checked")
        return 0
    result = surfaces.evaluate(rs, comparison, Env(root=root))
    if args.format == "json":
        print(output.as_json(rs, result, comparison.note))
    elif args.format == "github":
        print(output.github(rs, result, comparison.note))
    else:
        print(output.text(rs, result, comparison.note, args.quiet))
    if args.require_typescript and result.no_typescript:
        print("tva could not check: the TypeScript parser rules need node and the typescript package",
              file=sys.stderr)
        return 2
    threshold = SEVERITY[args.fail_on]
    blocked = comparison.may_block and any(SEVERITY[f.severity] >= threshold for f in result.findings)
    return 1 if blocked else 0


def _audit(args, root: Path) -> int:
    comparison = surfaces.worktree(root)
    rs = read_rules(root, comparison.after)
    result = surfaces.evaluate(rs, comparison, Env(root=root))
    files = comparison.after.paths()
    result.unchecked += [
        f"rule {r.title} [{r.id}]: its scope matches no file" for r in rs.rules
        if r.kind != "manual" and not any(
            matches(p, r.scope) and not matches(p, r.exclude) for p in files)]
    print(output.as_json(rs, result, "") if args.format == "json" else output.report(rs, result))
    return 1 if result.findings else 0


def main(argv: "list[str] | None" = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "hook":  # never fails the agent
        claude.run(args.event, sys.stdin.read())
        return 0
    try:
        root = repo_root(Path.cwd())
        return {"lint": _lint, "audit": _audit, "snapshot": _snapshot, "test": _test}[args.command](args, root)
    except CheckError as error:
        print(f"tva could not check: {error}", file=sys.stderr)
        return 2
    except Exception as error:  # a crash must not look like "blocked" (exit 1)
        print(f"tva could not check: {type(error).__name__}: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
