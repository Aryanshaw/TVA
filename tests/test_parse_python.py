import json
from pathlib import Path

from helpers import boundary, check, fixture_files, lines
from tva.cli import main
from tva.parsers import facts
from tva.rules import Env
from tva.trees import DictTree

FIXTURES = Path(__file__).parent / "fixtures"


def facts_for(files, roots=(".",)):
    found, _ = facts(DictTree(files), set(files), roots, Env())
    return found


def test_trap_imports():
    found = facts_for(fixture_files("imports"), roots=("api", "py", "."))
    got = {f"{p} -> {i.target}" for p, fc in found.items() if p.endswith(".py") for i in fc.imports}
    text = (FIXTURES / "imports" / "expected.txt").read_text()
    want = {line for line in text.splitlines() if line and not line.startswith("web/")}
    assert got == want and len(want) == 13


def test_from_package_import_module_depends_on_module_only():
    found = facts_for({"p/__init__.py": "", "p/m.py": "", "a.py": "from p import m\n",
                       "b.py": "import p.m as z\n", "c.py": "from p import missing\n"})
    assert [i.target for i in found["a.py"].imports] == ["p/m.py"]
    assert [i.target for i in found["b.py"].imports] == ["p/m.py"]
    assert [i.target for i in found["c.py"].imports] == ["p/__init__.py"]


def test_broken_file_is_named_not_parsed():
    found, unchecked = facts(DictTree({"a.py": "def (:\n"}), {"a.py"}, (".",), Env())
    assert found == {} and "a.py" in unchecked[0]


FILES = {
    "f/a/x.py": "from f.b.inner import z\nfrom f.a.y import q\nfrom f.b import pub\n",
    "f/a/y.py": "q = 1",
    "f/b/inner.py": "z = 1",
    "f/b/__init__.py": "pub = 1",
}


def test_forbid_import_group():
    r = check(boundary(targets=["f/**"], group="f/*", allow=["f/*/__init__.py"]), FILES)
    assert lines(r) == [("f/a/x.py", 1)]
    assert r.findings[0].key == ("B2", "f/a/x.py", "f/b/inner.py")


def test_forbid_import_without_group_and_with_ignore():
    rule = boundary(scope=["f/a/**"], targets=["f/b/**"])
    assert lines(check(rule, FILES)) == [("f/a/x.py", 1), ("f/a/x.py", 3)]
    ignored = dict(FILES)
    ignored["f/a/x.py"] = "from f.b.inner import z  # tva-ignore: B2 — ok\n"
    assert not check(rule, ignored).findings


def test_broken_file_in_after_is_listed_not_blocked(repo, monkeypatch, capsys):
    repo.write(".tva/rules.json", json.dumps(
        {"version": 1, "rules": [boundary(targets=["b.py"])]}))
    repo.write("b.py", "")
    repo.commit()
    monkeypatch.chdir(repo.root)
    repo.write("a.py", "def (:\n")
    assert main(["lint", "--since", "HEAD"]) == 0
    assert "Not checked: a.py" in capsys.readouterr().out


def test_commit_that_fixes_a_broken_file_is_allowed(repo, monkeypatch):
    repo.write(".tva/rules.json", json.dumps(
        {"version": 1, "rules": [boundary(targets=["b.py"])]}))
    repo.write("a.py", "def (:\n")
    repo.commit()
    monkeypatch.chdir(repo.root)
    repo.write("a.py", "x = 1\n")
    repo.git("add", "-A")
    assert main(["lint", "--staged"]) == 0
