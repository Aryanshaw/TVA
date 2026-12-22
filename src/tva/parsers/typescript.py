"""Run the Node adapter. One `node` process serves a whole `tva` run."""
import atexit
import json
import shutil
import subprocess
from pathlib import Path, PurePosixPath
from typing import Optional

from ..rules import CheckError, Env
from ..trees import Tree
from . import Call, ClassFact, Definition, Facts, Import, Parent, ParserMissing, Reexport

ADAPTER = Path(__file__).with_name("ts_adapter.js")
_process: "Optional[subprocess.Popen]" = None


def find_typescript(root: Optional[Path], folder: str) -> Optional[Path]:
    """The `typescript` package of the project that owns `folder`, up to the repository root."""
    if root is None:
        return None
    here = root / folder
    while True:
        found = here / "node_modules" / "typescript"
        if (found / "package.json").is_file():
            return found
        if here == root:
            return None
        here = here.parent


def _ask(request: dict) -> dict:
    global _process
    if _process is None or _process.poll() is not None:
        node = shutil.which("node")
        if not node:
            raise ParserMissing("node is not installed")
        _process = subprocess.Popen([node, str(ADAPTER)], stdin=subprocess.PIPE,
                                    stdout=subprocess.PIPE, text=True, encoding="utf-8")
        atexit.register(_stop, _process)
    _process.stdin.write(json.dumps(request) + "\n")
    _process.stdin.flush()
    line = _process.stdout.readline()
    if not line:
        raise CheckError("the TypeScript adapter stopped")
    answer = json.loads(line)
    if "error" in answer:
        raise CheckError(f"the TypeScript adapter failed: {answer['error']}")
    return answer["files"]


def _stop(process: subprocess.Popen) -> None:
    if process.poll() is None:
        process.stdin.close()
        process.wait()
    process.stdout.close()


def _is_config(path: str) -> bool:
    name = PurePosixPath(path).name
    return name in ("package.json", "jsconfig.json") or (name.startswith("tsconfig") and name.endswith(".json"))


def _facts(raw: dict) -> Facts:
    return Facts(
        imports=tuple(Import(**i) for i in raw["imports"]),
        classes=tuple(ClassFact(c["name"], c["line"], tuple(Parent(**p) for p in c["parents"]), c["default"])
                      for c in raw["classes"]),
        calls=tuple(Call(**c) for c in raw["calls"]),
        definitions=tuple(Definition(**d) for d in raw["definitions"]),
        reexports=tuple(Reexport(**r) for r in raw["reexports"]),
    )


def analyze(tree: Tree, paths: "list[str]", env: Env) -> "tuple[dict[str, Facts], list[str], bool]":
    """(facts, files that did not parse, whether a compiler was missing)."""
    projects: "dict[Path, list[str]]" = {}
    missing = False
    for path in paths:
        compiler = env.typescript or find_typescript(env.root, str(PurePosixPath(path).parent))
        if compiler is None:
            missing = True
        else:
            projects.setdefault(compiler, []).append(path)

    found: "dict[str, Facts]" = {}
    broken: "list[str]" = []
    if not projects:
        return found, broken, missing
    every = tree.paths()
    configs = {p: tree.read(p) for p in every if _is_config(p)}
    for compiler, group in projects.items():
        parse = {p: tree.read(p) for p in group}
        request = {
            "typescript": str(compiler.resolve()),
            "root": str(env.root or "/tva-virtual"),
            "paths": sorted(every),
            "configs": {p: t for p, t in configs.items() if t is not None},
            "parse": {p: t for p, t in parse.items() if t is not None},
        }
        try:
            answer = _ask(request)
        except ParserMissing:
            return found, broken, True
        for path, raw in answer.items():
            if raw.get("broken"):
                broken.append(f"{path} (does not parse)")
            else:
                found[path] = _facts(raw)
    return found, broken, missing
