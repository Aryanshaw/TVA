"""Python facts from the standard library `ast` module."""
import ast
from posixpath import dirname, join, normpath
from typing import Optional

from . import Call, ClassFact, Definition, Facts, Import, Parent, Reexport


class _Modules:
    """Turn a module name into a project file."""

    def __init__(self, path: str, files: "frozenset[str]", roots: "tuple[str, ...]"):
        self.path, self.files, self.roots = path, files, roots

    def _file(self, base: str) -> Optional[str]:
        for candidate in (base + ".py", join(base, "__init__.py")):
            candidate = normpath(candidate)
            if candidate in self.files:
                return candidate
        return None

    def find(self, module: str, level: int = 0) -> Optional[str]:
        parts = module.split(".") if module else []
        if level:  # relative to the file's own folder
            folder = dirname(self.path)
            for _ in range(level - 1):
                folder = dirname(folder)
            return self._file(join(folder, *parts) if parts else folder)
        for root in self.roots:
            found = self._file(join("" if root == "." else root, *parts))
            if found:
                return found
        return None

    def names(self, node: ast.stmt) -> "dict[str, tuple[Optional[str], Optional[str]]]":
        """{local name: (file, name inside the file)} for one import statement."""
        if isinstance(node, ast.Import):
            return {a.asname or a.name: (self.find(a.name), None) for a in node.names}
        out = {}
        for alias in node.names:
            module = f"{node.module}.{alias.name}" if node.module else alias.name
            submodule = self.find(module, node.level)
            if submodule:  # `from pkg import mod` depends on mod only
                out[alias.asname or alias.name] = (submodule, None)
            else:
                out[alias.asname or alias.name] = (self.find(node.module or "", node.level), alias.name)
        return out


def parse(path: str, source: str, files: "frozenset[str]", roots: "tuple[str, ...]") -> Facts:
    tree = ast.parse(source)
    modules = _Modules(path, files, roots)
    names: dict = {}
    imports = []
    for node in ast.walk(tree):  # also imports inside functions and blocks
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            found = modules.names(node)
            names.update(found)
            for target in dict.fromkeys(f for f, _ in found.values() if f and f != path):
                imports.append(Import(target, node.lineno))
    return Facts(imports=tuple(sorted(imports, key=lambda i: (i.line, i.target))),
                 classes=tuple(_classes(tree, path, names)),
                 reexports=tuple(_reexports(tree, modules)),
                 **_calls_and_definitions(tree, source.split("\n")))


def _reexports(tree: ast.Module, modules: _Modules):
    for node in tree.body:
        if isinstance(node, ast.ImportFrom):
            for local, (target, original) in modules.names(node).items():
                if target and original:
                    yield Reexport(local, target, original)


def _classes(tree: ast.Module, path: str, names: dict):
    """Top-level classes, with each parent's name and the file that defines it."""
    local = {n.name for n in tree.body if isinstance(n, ast.ClassDef)}
    star = "*" in names
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        parents = []
        for base in node.bases:
            text = ast.unparse(base.value if isinstance(base, ast.Subscript) else base)
            head, _, tail = text.rpartition(".")
            if head:  # module.Base
                parents.append(Parent(tail, names.get(head, (None, None))[0]))
            elif tail in local:
                parents.append(Parent(tail, path))
            else:
                owner, original = names.get(tail, (path if star else None, None))
                parents.append(Parent(original or tail, owner))
        yield ClassFact(node.name, node.lineno, tuple(parents))


_TRY = (ast.Try, getattr(ast, "TryStar", ast.Try))
_FUNCTION = (ast.FunctionDef, ast.AsyncFunctionDef)


def _calls_and_definitions(tree: ast.Module, lines: "list[str]") -> dict:
    calls: list = []
    definitions: list = []

    def walk(node: ast.AST, scope: "tuple[str, ...]", function: str, in_try: bool) -> None:
        if isinstance(node, _FUNCTION + (ast.ClassDef,)):
            scope = scope + (node.name,)
            definitions.append(_definition(node, ".".join(scope), lines))
            if isinstance(node, _FUNCTION):  # a try outside does not protect a later call
                function, in_try = ".".join(scope), False
        elif isinstance(node, ast.Call):
            calls.append(Call(ast.unparse(node.func), node.lineno, in_try, function))
        for field_name, value in ast.iter_fields(node):
            inside = in_try or (isinstance(node, _TRY) and field_name == "body")
            for child in value if isinstance(value, list) else [value]:
                if isinstance(child, ast.AST):
                    walk(child, scope, function, inside)

    walk(tree, (), "", False)
    return {"calls": tuple(sorted(calls, key=lambda c: c.line)),
            "definitions": tuple(sorted(definitions, key=lambda d: d.line))}


def _definition(node, name: str, lines: "list[str]") -> Definition:
    first = min([node.lineno] + [d.lineno for d in node.decorator_list])
    docstring = ast.get_docstring(node) is not None
    body = node.body[1:] if docstring else node.body
    return Definition(
        name, node.lineno,
        has_comment=first > 1 and lines[first - 2].lstrip().startswith("#"),
        has_docstring=docstring,
        one_liner=len(body) <= 1 and all(s.lineno == s.end_lineno for s in body),
    )
