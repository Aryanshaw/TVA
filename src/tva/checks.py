"""Evaluate rules against the files of one tree."""
import re
from dataclasses import dataclass, field
from fnmatch import fnmatchcase

from .globs import compile_glob, group_of, matches
from .parsers import NO_TYPESCRIPT, PYTHON, TYPESCRIPT, facts
from .rules import Env, Rule, RuleSet
from .text import ignored, strip_comments
from .trees import Tree


@dataclass(frozen=True)
class Finding:
    rule_id: str
    severity: str
    title: str
    message: str
    path: str
    line: int  # 0 = the whole file
    key: tuple  # what makes it "the same violation" in another version


@dataclass
class Result:
    findings: "list[Finding]" = field(default_factory=list)
    unchecked: "list[str]" = field(default_factory=list)  # sentences for people
    no_typescript: "list[str]" = field(default_factory=list)  # titles of rules it stopped


# not code: skipped without a note
_NOT_CODE = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".icns", ".pdf", ".zip", ".gz",
             ".woff", ".woff2", ".ttf", ".otf", ".eot", ".mp3", ".mp4", ".mov", ".webm", ".wasm")


class _Run:
    def __init__(self, tree: Tree, env: Env, python_roots: "tuple[str, ...]"):
        self.tree, self.env, self.python_roots = tree, env, python_roots
        self.result = Result()
        self._unreadable: "set[str]" = set()
        self._facts: dict = {}
        self._source: dict = {}
        self._code: dict = {}
        self._no_compiler: "set[str]" = set()
        self.rule: "Rule | None" = None

    def facts(self, paths: "list[str]") -> dict:
        """{path: Facts}, parsed once for each run."""
        missing = [p for p in paths if p not in self._facts]
        for path in missing:
            if path.endswith(PYTHON + TYPESCRIPT):
                self.read(path)  # says so when the file cannot be read
        if missing:
            found, unchecked = facts(self.tree, set(missing), self.python_roots, self.env)
            self._facts.update({p: found.get(p) for p in missing})
            if NO_TYPESCRIPT in unchecked:
                self._no_compiler.update(p for p in missing if p.endswith(TYPESCRIPT) and p not in found)
            self.result.unchecked += [u for u in unchecked
                                      if u != NO_TYPESCRIPT and u not in self.result.unchecked]
        stopped = self._no_compiler.intersection(paths)
        if stopped and self.rule and self.rule.title not in self.result.no_typescript:
            self.result.no_typescript.append(self.rule.title)
        return {p: self._facts[p] for p in paths if self._facts[p] is not None}

    def ignored(self, rule: Rule, path: str, line: int) -> bool:
        source = self.source(path)
        return source is not None and ignored(source.split("\n"), line, rule.id)

    def source(self, path: str):
        if path not in self._source:
            self._source[path] = self.tree.read(path)
        return self._source[path]

    def read(self, path: str):
        """Like `source`, and says so when a file of code cannot be checked."""
        source = self.source(path)
        if source is None and path not in self._unreadable and not path.lower().endswith(_NOT_CODE):
            self._unreadable.add(path)
            self.result.unchecked.append(f"{path} (binary, not UTF-8, or over 1 MB)")
        return source

    def lines(self, path: str, code_only: bool):
        """(raw lines, lines to match), or None when the file cannot be read."""
        source = self.read(path)
        if source is None:
            return None
        raw = source.split("\n")
        if not code_only:
            return raw, raw
        if path not in self._code:
            self._code[path] = strip_comments(source, path).split("\n")
        return raw, self._code[path]

    def report(self, rule: Rule, path: str, line: int, key: tuple) -> None:
        self.result.findings.append(Finding(
            rule.id, rule.severity, rule.title, rule.message, path, line, (rule.id, *key)))


def class_shapes(rs: RuleSet, tree: Tree, paths: "set[str]", env: Env) -> dict:
    """What `paths` say about class parents. Equal shapes cannot change who inherits what."""
    present = tree.paths()
    found, _ = facts(tree, {p for p in paths if p in present and p.endswith(PYTHON + TYPESCRIPT)},
                     rs.python_roots, env)
    shapes = {}
    for path in paths:
        fact = found.get(path)
        classes = tuple((c.name, c.parents, c.default) for c in fact.classes) if fact else ()
        shapes[path] = (classes, fact.reexports if fact and classes == () else ())
    return shapes


def run_checks(rs: RuleSet, tree: Tree, paths: "set[str]", env: Env = Env(),
               hierarchy_changed: bool = True) -> Result:
    """Findings of every rule for `paths`. Paths that are not in the tree are skipped."""
    run = _Run(tree, env, rs.python_roots)
    present = tree.paths()
    for rule in rs.rules:
        check = _CHECKS.get(rule.kind)
        if check is None:
            continue
        # these two can be broken by a change to another file, so they read their whole scope
        whole = rule.options.get("names_from") or (rule.kind == "require_base" and hierarchy_changed)
        candidates = present if whole else present & set(paths)
        scoped = sorted(p for p in candidates
                        if matches(p, rule.scope) and not matches(p, rule.exclude)
                        and not p.startswith(".tva/"))  # TVA's own files quote the patterns
        run.rule = rule
        check(run, rule, scoped)
    return run.result


def _forbid_pattern(run: _Run, rule: Rule, paths: "list[str]") -> None:
    pattern = re.compile(rule.options["pattern"])
    for path in paths:
        found = run.lines(path, rule.options["code_only"])
        if not found:
            continue
        raw, code = found
        for number, line in enumerate(code, 1):
            if pattern.search(line) and not ignored(raw, number, rule.id):
                run.report(rule, path, number, (raw[number - 1].strip(),))


def _require_pattern(run: _Run, rule: Rule, paths: "list[str]") -> None:
    pattern = re.compile(rule.options["pattern"])
    for path in paths:
        found = run.lines(path, rule.options["code_only"])
        if not found:
            continue
        raw, code = found
        if not any(map(pattern.search, code)) and not ignored(raw, 0, rule.id):
            run.report(rule, path, 0, (path,))


def _names(tree: Tree, glob: str) -> "set[str]":
    """Names (without extension) of the folders and files that match `glob`."""
    pattern = compile_glob(glob)
    names = set()
    for path in tree.paths():
        parts = path.split("/")
        for end in range(1, len(parts) + 1):
            if pattern.match("/".join(parts[:end])):
                names.add(parts[end - 1].split(".")[0])
    return names - {""}


def _path_must_match(run: _Run, rule: Rule, paths: "list[str]") -> None:
    allowed = rule.options["allowed"]
    source = rule.options.get("names_from")
    if source:
        names = ",".join(sorted(_names(run.tree, source)))
        allowed = [g.replace("{name}", "{%s}" % names) for g in allowed] if names else []
    for path in paths:
        if matches(path, allowed):
            continue
        if not run.ignored(rule, path, 0):
            run.report(rule, path, 0, (path,))


def _forbid_import(run: _Run, rule: Rule, paths: "list[str]") -> None:
    targets, allow = rule.options["targets"], rule.options.get("allow", ())
    group = rule.options.get("group")
    for path, fact in run.facts(paths).items():
        reported = set()
        for found in fact.imports:
            target = found.target
            if target in reported or not matches(target, targets) or matches(target, allow):
                continue
            if group:
                here, there = group_of(path, group), group_of(target, group)
                if not here or not there or here == there:
                    continue
            if not run.ignored(rule, path, found.line):
                reported.add(target)
                run.report(rule, path, found.line, (path, target))


def _ancestors(run: _Run, path: str, name: str, seen: "set[str]",
               visited: "set[tuple[str, str]]") -> "set[str]":
    """Names of every class that `name` inherits, through any number of files."""
    fact = run.facts([path]).get(path)
    if fact is None or (path, name) in visited:
        return seen
    visited.add((path, name))
    matched = [c for c in fact.classes if c.name == name or (name == "default" and c.default)]
    for found in matched:
        for parent in found.parents:
            seen.add(parent.name)
            if parent.path:
                _ancestors(run, parent.path, parent.lookup or parent.name, seen, visited)
    if not matched:  # the file only passes the name on
        for passed in fact.reexports:
            if passed.name in (name, "*"):
                original = name if passed.original == "*" else passed.original
                _ancestors(run, passed.target, original, seen, visited)
    return seen


def ancestors(tree: Tree, path: str, name: str, python_roots: "tuple[str, ...]", env: Env) -> "set[str]":
    return _ancestors(_Run(tree, env, python_roots), path, name, set(), set())


def _require_base(run: _Run, rule: Rule, paths: "list[str]") -> None:
    wanted = {base.rsplit(".", 1)[-1] for base in rule.options["bases"]}
    only = rule.options.get("classes")
    for path, fact in run.facts(paths).items():
        for found in fact.classes:
            if only and not re.search(only, found.name):
                continue
            if wanted & _ancestors(run, path, found.name, set(), set()):
                continue
            if not run.ignored(rule, path, found.line):
                run.report(rule, path, found.line, (path, found.name))


def _report_line(run: _Run, rule: Rule, path: str, line: int) -> None:
    source = run.source(path).split("\n")
    if not ignored(source, line, rule.id):
        run.report(rule, path, line, (source[line - 1].strip(),))


def _named(name: str, patterns: "list[str]") -> bool:
    return any(fnmatchcase(name, pattern) for pattern in patterns)


def _forbid_call(run: _Run, rule: Rule, paths: "list[str]") -> None:
    for path, fact in run.facts(paths).items():
        for line in sorted({c.line for c in fact.calls if _named(c.name, rule.options["calls"])}):
            _report_line(run, rule, path, line)


def _require_with_call(run: _Run, rule: Rule, paths: "list[str]") -> None:
    also = rule.options.get("also_calls")
    for path, fact in run.facts(paths).items():
        lines = set()
        for call in fact.calls:
            if not _named(call.name, [rule.options["call"]]):
                continue
            if also:
                beside = [c.name for c in fact.calls if c.function == call.function]
                ok = all(any(fnmatchcase(n, pattern) for n in beside) for pattern in also)
            else:
                ok = call.in_try
            if not ok:
                lines.add(call.line)
        for line in sorted(lines):
            _report_line(run, rule, path, line)


def _require_doc(run: _Run, rule: Rule, paths: "list[str]") -> None:
    needs = rule.options["needs"]
    for path, fact in run.facts(paths).items():
        for found in fact.definitions:
            if found.one_liner and rule.options["skip_one_liners"]:
                continue
            missing = (("comment" in needs and not found.has_comment)
                       or ("docstring" in needs and not found.has_docstring))
            if missing and not run.ignored(rule, path, found.line):
                run.report(rule, path, found.line, (found.name,))


_CHECKS = {
    "forbid_pattern": _forbid_pattern,
    "require_pattern": _require_pattern,
    "path_must_match": _path_must_match,
    "forbid_import": _forbid_import,
    "require_base": _require_base,
    "forbid_call": _forbid_call,
    "require_with_call": _require_with_call,
    "require_doc": _require_doc,
}
