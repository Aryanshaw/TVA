from pathlib import Path

import pytest

from helpers import base_rule, check, fixture_files
from tva.checks import ancestors, run_checks
from tva.rules import Env
from tva.trees import DictTree

FIXTURES = Path(__file__).parent / "fixtures"
EXPECTED = [line for line in (FIXTURES / "classes" / "expected.txt").read_text().splitlines()
            if line.startswith("app/")]


@pytest.mark.parametrize("line", EXPECTED)
def test_ancestors_match_the_trap_list(line):
    left, right = line.split(" <- ")
    path, name = left.split(" ")
    want = set() if right == "nothing" else set(right.split(", "))
    tree = DictTree(fixture_files("classes"))
    assert ancestors(tree, path, name, (".",), Env()) == want


def test_require_base_reports_only_missing():
    rule = base_rule(bases=["OutputValidator"], classes="^(?!Mixin|External).*",
                     scope=["app/agents/**"])
    r = check(rule, fixture_files("classes"))
    assert [f.key[2] for f in r.findings] == ["Missing"]
    assert r.findings[0].key == ("B2", "app/agents/missing.py", "Missing")


def test_reads_its_whole_scope_even_when_only_a_parent_changed():
    files = {"base.py": "class Base: pass\n", "agents/a.py": "from base import Base\nclass A(Base): pass\n"}
    from helpers import rules
    rs = rules(base_rule(bases=["Validator"], scope=["agents/**"]))
    r = run_checks(rs, DictTree(files), {"base.py"})
    assert [f.path for f in r.findings] == ["agents/a.py"]


def test_cycle_of_parents_ends():
    files = {"a.py": "from b import B\nclass A(B): pass\n", "b.py": "from a import A\nclass B(A): pass\n"}
    assert check(base_rule(bases=["X"], scope=["a.py"]), files).findings


def test_tva_ignore_on_the_class_line():
    files = {"a.py": "class A:  # tva-ignore: B2 — ok\n    pass\n"}
    assert not check(base_rule(bases=["X"]), files).findings


def test_parent_imported_through_a_re_export():
    files = {
        "core/__init__.py": "from core.base import Base\nfrom core.other import *\n",
        "core/base.py": "from core.v import Validator\nclass Base(Validator): pass\n",
        "core/other.py": "class Other: pass\nfrom core.v import Validator\nclass Deep(Validator): pass\n",
        "core/v.py": "class Validator: pass\n",
        "agents/a.py": "from core import Base\nclass A(Base): pass\n",
        "agents/b.py": "from core import Deep\nclass B(Deep): pass\n",
    }
    assert not check(base_rule(bases=["Validator"], scope=["agents/**"]), files).findings
