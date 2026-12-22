import json
import time
from pathlib import Path

import pytest

from helpers import base_rule, boundary, check, doc_rule, fixture_files, forbid, with_call
from tva.checks import ancestors
from tva.cli import main
from tva.parsers import facts
from tva.rules import Env
from tva.trees import DictTree

ROOT = Path(__file__).resolve().parent.parent
TYPESCRIPT = ROOT / "node_modules" / "typescript"
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def env():
    assert (TYPESCRIPT / "package.json").is_file(), "run `npm install` in the repository first"
    return Env(typescript=TYPESCRIPT)


def facts_for(files, env):
    found, unchecked = facts(DictTree(files), set(files), (".",), env)
    assert not unchecked
    return found


def web_lines(name):
    text = (FIXTURES / name / "expected.txt").read_text()
    return [line for line in text.splitlines() if line.startswith("web/")]


def test_trap_imports_ts(env):
    found = facts_for(fixture_files("imports"), env)
    got = {f"{p} -> {i.target}" for p, fc in found.items() if p.startswith("web/") for i in fc.imports}
    want = set(web_lines("imports"))
    assert got == want and len(want) == 9


@pytest.mark.parametrize("line", web_lines("classes"))
def test_trap_classes_ts(env, line):
    left, right = line.split(" <- ")
    path, name = left.split(" ")
    want = set() if right == "nothing" else set(right.split(", "))
    assert ancestors(DictTree(fixture_files("classes")), path, name, (".",), env) == want


def test_require_base_through_barrel_and_default_export(env):
    files = {
        "core/v.ts": "export default class Validator {}\n",
        "core/base.ts": "import V from './v';\nexport class Base extends V {}\n",
        "core/index.ts": "export * from './base';\n",
        "agents/a.ts": "import { Base } from '../core';\nexport class A extends Base {}\n",
        "agents/b.ts": "export class B {}\n",
    }
    r = check(base_rule(bases=["V"], scope=["agents/**"]), files, env)
    assert [f.path for f in r.findings] == ["agents/b.ts"]


def test_aliases_from_a_referenced_tsconfig(env):
    files = {
        "app/tsconfig.json": '{"files": [], "references": [{"path": "./tsconfig.app.json"}]}',
        "app/tsconfig.app.json": '// comment\n{"compilerOptions": {"baseUrl": ".", "paths": {"@/*": ["src/*"]}}}',
        "app/src/a/x.ts": "import { y } from '@/b/y';\n",
        "app/src/b/y.ts": "export const y = 1;\n",
    }
    assert [i.target for i in facts_for(files, env)["app/src/a/x.ts"].imports] == ["app/src/b/y.ts"]


def test_forbid_import_ts(env):
    files = {"f/a/x.ts": "import { z } from '../b/inner';\n", "f/b/inner.ts": "export const z = 1;\n"}
    r = check(boundary(targets=["f/**"], group="f/*"), files, env)
    assert [(f.path, f.line) for f in r.findings] == [("f/a/x.ts", 1)]


def test_calls_and_docs_ts(env):
    src = ("async function f(s) {\n  await s.commit();\n  log();\n}\n"
           "// saves\nasync function g(s) {\n  try {\n    await s?.commit();\n  } catch (e) {\n    throw e;\n  }\n}\n"
           "export const h = () => 1;\n"
           "/** Card. */\nexport const Card = () => {\n  const a = 1;\n  return a;\n};\n"
           "class K {\n  run() {\n    const a = 1;\n    return a;\n  }\n}\n")
    r = check(with_call(call="*.commit", inside="try"), {"a.ts": src}, env)
    assert [f.line for f in r.findings] == [2]
    r = check(doc_rule(["comment"]), {"a.ts": src}, env)
    assert [f.key[1] for f in r.findings] == ["f", "K", "K.run"]
    r = check(doc_rule(["docstring"]), {"a.ts": src}, env)
    assert "Card" not in [f.key[1] for f in r.findings]


def test_reads_from_the_tree_not_the_disk(env, tmp_path):
    (tmp_path / "b.ts").write_text("export const y = 1;\n")
    (tmp_path / "a.ts").write_text("export const nothing = 1;\n")
    files = {"a.ts": "import { y } from './b';\n", "b.ts": "export const y = 1;\n"}
    found = facts_for(files, Env(root=tmp_path, typescript=TYPESCRIPT))
    assert [i.target for i in found["a.ts"].imports] == ["b.ts"]


def test_syntax_error_is_listed(env):
    found, unchecked = facts(DictTree({"a.ts": "const = ;\n"}), {"a.ts"}, (".",), env)
    assert found == {} and "a.ts" in unchecked[0]


def put_rules(repo, *raw):
    repo.write(".tva/rules.json", json.dumps({"version": 1, "rules": list(raw)}))


def test_missing_compiler_is_reported_not_passed(repo, monkeypatch, capsys):
    put_rules(repo, boundary(targets=["b.ts"]), forbid("zzz", id="TEXT"))
    repo.write("a.ts", "import './b';\n")
    repo.write("b.ts", "")
    monkeypatch.chdir(repo.root)
    assert main(["lint"]) == 0
    assert "TypeScript parser rules not checked: title of B2" in capsys.readouterr().out
    assert main(["lint", "--require-typescript"]) == 2


def test_the_projects_own_compiler_is_found(repo, monkeypatch, capsys):
    put_rules(repo, boundary(targets=["web/b.ts"]))
    repo.write(".gitignore", "node_modules\n")
    repo.write("web/a.ts", "import './b';\n")
    repo.write("web/b.ts", "export {};\n")
    (repo.root / "web" / "node_modules").mkdir()
    (repo.root / "web" / "node_modules" / "typescript").symlink_to(TYPESCRIPT)
    monkeypatch.chdir(repo.root)
    assert main(["lint"]) == 1
    assert "web/a.ts:1" in capsys.readouterr().out


def test_staged_ts_change_is_fast(repo, monkeypatch, env):
    put_rules(repo, boundary(targets=["b.ts"]))
    repo.write(".gitignore", "node_modules\n")
    repo.write("b.ts", "export {};\n")
    repo.commit()
    (repo.root / "node_modules").mkdir()
    (repo.root / "node_modules" / "typescript").symlink_to(TYPESCRIPT)
    monkeypatch.chdir(repo.root)
    repo.write("a.ts", "import './b';\n")
    repo.git("add", "a.ts")
    started = time.time()
    assert main(["lint", "--staged"]) == 1
    assert time.time() - started < 2.0
