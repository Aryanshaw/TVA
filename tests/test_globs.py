import pytest

from tva.globs import group_of, matches


@pytest.mark.parametrize(
    "path,glob,expected",
    [
        ("api/app/crud.py", "api/app/**/crud.py", True),
        ("api/app/a/b/crud.py", "api/app/**/crud.py", True),
        ("api/app/a/x.py", "api/app/*.py", False),
        ("client/src/app/item/[id]/page.tsx", "client/src/**/[id]/*.tsx", True),
        ("c/(home)/a b/é.ts", "c/(home)/**", True),
        ("x/alpha/a.py", "x/{alpha,beta}/*.py", True),
    ],
)
def test_matches(path, glob, expected):
    assert matches(path, [glob]) is expected


def test_group_of():
    assert group_of("src/features/billing/a.ts", "src/features/*") == "billing"
    assert group_of("src/lib/a.ts", "src/features/*") is None
