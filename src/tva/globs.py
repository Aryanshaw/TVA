"""Globs over repository paths: `*` stays in one folder, `**` crosses folders.

`[` and `(` are literal, because Next.js puts them in folder names.
"""
import re
from functools import lru_cache
from typing import Iterable, Optional


@lru_cache(maxsize=None)
def compile_glob(glob: str) -> "re.Pattern[str]":
    if glob.startswith("./"):
        glob = glob[2:]
    return re.compile(_translate(glob) + r"\Z")


def _translate(glob: str) -> str:
    out, i = [], 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif glob.startswith("**", i):
            out.append(".*")
            i += 2
        elif glob[i] == "*":
            out.append("[^/]*")
            i += 1
        elif glob[i] == "{" and "}" in glob[i:]:
            end = glob.index("}", i)
            out.append("(?:%s)" % "|".join(map(_translate, glob[i + 1:end].split(","))))
            i = end + 1
        else:
            out.append(re.escape(glob[i]))
            i += 1
    return "".join(out)


def matches(path: str, globs: Iterable[str]) -> bool:
    return any(compile_glob(g).match(path) for g in globs)


def group_of(path: str, group: str) -> Optional[str]:
    """The text the `*` in `group` matched, when `path` is inside that folder."""
    pattern = "([^/]*)".join(map(re.escape, group.split("*", 1))) + "/"
    found = re.match(pattern, path)
    return found.group(1) if found else None
