"""One adapter per language, each built on that language's own parser.

Every adapter turns a file into the same `Facts`.
"""
from dataclasses import dataclass
from typing import Optional

from ..rules import Env
from ..trees import Tree


@dataclass(frozen=True)
class Import:
    target: str  # a file of the project
    line: int


@dataclass(frozen=True)
class Parent:
    name: str
    path: Optional[str]  # the project file that defines it, when known
    lookup: Optional[str] = None  # the name to look for in that file, when it differs


@dataclass(frozen=True)
class ClassFact:
    name: str
    line: int
    parents: "tuple[Parent, ...]"
    default: bool = False  # `export default class`


@dataclass(frozen=True)
class Reexport:
    """A name a file passes on from another file. `*` passes everything."""
    name: str
    target: str
    original: str


@dataclass(frozen=True)
class Call:
    name: str
    line: int
    in_try: bool
    function: str  # "" at module level


@dataclass(frozen=True)
class Definition:
    name: str
    line: int
    has_comment: bool
    has_docstring: bool
    one_liner: bool


@dataclass(frozen=True)
class Facts:
    imports: "tuple[Import, ...]" = ()
    classes: "tuple[ClassFact, ...]" = ()
    calls: "tuple[Call, ...]" = ()
    definitions: "tuple[Definition, ...]" = ()
    reexports: "tuple[Reexport, ...]" = ()


class ParserMissing(Exception):
    """The language's compiler is not installed."""


PYTHON = (".py",)
TYPESCRIPT = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts")
NO_TYPESCRIPT = "typescript"  # marker in the unchecked list


def facts(tree: Tree, paths: "set[str]", python_roots: "tuple[str, ...]",
          env: Env) -> "tuple[dict[str, Facts], list[str]]":
    """Facts for every parsable file in `paths`, and the files that did not parse."""
    from . import python, typescript

    found: "dict[str, Facts]" = {}
    unchecked: "list[str]" = []
    files = tree.paths()
    for path in sorted(paths):
        if not path.endswith(PYTHON):
            continue
        source = tree.read(path)
        if source is None:
            continue
        try:
            found[path] = python.parse(path, source, files, python_roots)
        except (SyntaxError, ValueError, RecursionError):
            unchecked.append(f"{path} (does not parse)")
    ours = [p for p in sorted(paths) if p.endswith(TYPESCRIPT)]
    if ours:
        more, broken, missing = typescript.analyze(tree, ours, env)
        found.update(more)
        unchecked += broken
        if missing:
            unchecked.append(NO_TYPESCRIPT)
    return found, unchecked
