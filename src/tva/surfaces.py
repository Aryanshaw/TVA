"""What is "before" and what is "after", for each way of running TVA."""
import re
from dataclasses import dataclass, field, replace
from pathlib import Path

from .checks import Result, class_shapes, run_checks
from .compare import new_findings
from .rules import CheckError, Env, RuleSet
from .trees import GitTree, Tree, WorkTree, changed, git, git_dir, snapshot_tree, staged_tree

FIRST = "There is no earlier version to compare with: nothing is blocked."


@dataclass
class Comparison:
    befores: "list[Tree]"
    after: Tree
    changed: "set[str]"
    renames: "dict[str, str]" = field(default_factory=dict)
    may_block: bool = True
    note: str = ""


def resolve(root: Path, ref: str) -> "str | None":
    """The commit `ref` names, or None."""
    try:
        return git(root, "rev-parse", "--verify", "-q", f"{ref}^{{commit}}").strip()
    except CheckError:
        return None


def compare_revs(root: Path, befores: "list[str]", after: Tree, after_rev: "str | None") -> Comparison:
    """Before = each revision in `befores`; `after_rev=None` means the working folder."""
    paths, renames = set(), {}
    for old in befores:
        touched, moved = changed(root, old, after_rev)
        paths |= touched
        renames.update(moved)
    return Comparison([GitTree(root, old) for old in befores], after, paths, renames)


def first_version(after: Tree) -> Comparison:
    return Comparison([], after, set(after.paths()), may_block=False, note=FIRST)


def worktree(root: Path) -> Comparison:
    tree = WorkTree(root)
    return Comparison([], tree, set(tree.paths()))


def since(root: Path, ref: str) -> Comparison:
    if not resolve(root, ref):
        raise CheckError(f"unknown ref {ref!r}")
    base = git(root, "merge-base", ref, "HEAD").strip()
    return compare_revs(root, [base], WorkTree(root), None)


def staged(root: Path) -> Comparison:
    tree = staged_tree(root)
    if not resolve(root, "HEAD"):
        return first_version(GitTree(root, tree))
    befores = ["HEAD"]
    merging = git_dir(root) / "MERGE_HEAD"
    if merging.exists():
        befores += merging.read_text().split()
    return compare_revs(root, befores, GitTree(root, tree), tree)


def remote_default(root: Path) -> "str | None":
    """The remote default branch, as a commit. None without a remote."""
    remotes = git(root, "remote").split()
    remote = "origin" if "origin" in remotes or not remotes else remotes[0]
    try:
        head = git(root, "symbolic-ref", "-q", f"refs/remotes/{remote}/HEAD").strip()
    except CheckError:
        head = None
    for ref in (head, f"refs/remotes/{remote}/main", f"refs/remotes/{remote}/master"):
        if ref and resolve(root, ref):
            return resolve(root, ref)
    return None


def _merge_base(root: Path, one: str, two: str) -> "str | None":
    try:
        return git(root, "merge-base", one, two).strip()
    except CheckError:  # unrelated histories
        return None


def _is_ancestor(root: Path, old: str, new: str) -> bool:
    return _merge_base(root, old, new) == old


def push(root: Path, stdin: str) -> "list[Comparison]":
    """One comparison for each ref in git's pre-push input."""
    out = []
    default = remote_default(root)
    for line in stdin.splitlines():
        fields = line.split()
        if len(fields) != 4 or set(fields[1]) == {"0"}:  # a deleted branch
            continue
        local, remote = fields[1], fields[3]
        known = resolve(root, remote) if set(remote) != {"0"} else None
        befores = [known] if known else []
        base = _merge_base(root, local, default) if default else None
        if base and not (known and _is_ancestor(root, base, known)):
            befores.append(base)
        tree = GitTree(root, local)
        out.append(compare_revs(root, befores, tree, local) if befores else first_version(tree))
    return out


def _session_file(root: Path, session_id: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9._-]*", session_id):
        raise CheckError(f"not a session id: {session_id!r}")
    return git_dir(root) / "tva" / "sessions" / session_id


def has_snapshot(root: Path, session_id: str) -> bool:
    return _session_file(root, session_id).is_file()


def snapshot(root: Path, session_id: str) -> None:
    target = _session_file(root, session_id)
    target.parent.mkdir(parents=True, exist_ok=True)
    tips = git(root, "for-each-ref", "--format=%(objectname)",
               "refs/heads", "refs/remotes", "refs/tags").split()
    head = resolve(root, "HEAD")
    target.write_text("\n".join([snapshot_tree(root), *dict.fromkeys(tips + ([head] if head else []))]))


def session(root: Path, session_id: str) -> Comparison:
    """Before = the state at session start, plus what came in from the remote."""
    target = _session_file(root, session_id)
    if not target.is_file():
        raise CheckError(f"no snapshot for session {session_id}")
    tree, *tips = target.read_text().split()
    befores = [tree]
    if tips and resolve(root, "HEAD"):
        # where today's history meets history that already existed at session start
        boundary = git(root, "rev-list", "--boundary", "HEAD", "--not",
                       *[t for t in tips if resolve(root, t)]).split()
        older = [line[1:] for line in boundary if line.startswith("-")]
        befores += older if boundary else [resolve(root, "HEAD")]
    default = remote_default(root)
    if default and resolve(root, "HEAD"):
        base = _merge_base(root, "HEAD", default)
        if base and base not in befores:
            befores.append(base)
    return compare_revs(root, befores, WorkTree(root), None)


def evaluate(rs: RuleSet, comparison: Comparison, env: Env) -> Result:
    if not comparison.befores:  # nothing to diff against
        rs = replace(rs, rules=tuple(r for r in rs.rules if not r.options.get("diff_only")))
    hierarchy = True
    if comparison.befores and any(r.kind == "require_base" for r in rs.rules):
        shape = class_shapes(rs, comparison.after, comparison.changed, env)
        hierarchy = any(class_shapes(rs, tree, comparison.changed, env) != shape
                        for tree in comparison.befores)
    after = run_checks(rs, comparison.after, comparison.changed, env, hierarchy)
    if comparison.befores:
        befores = [run_checks(rs, tree, comparison.changed, env, hierarchy).findings
                   for tree in comparison.befores]
        after.findings = new_findings(after.findings, befores, comparison.renames)
    else:
        after.findings.sort(key=lambda f: (f.path, f.line, f.rule_id))
    return after
