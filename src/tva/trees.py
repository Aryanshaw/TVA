"""A tree is a set of files: in memory, in the working folder, or in git.

Every check reads through a tree, so the same code checks an example, a staged
change, and an old commit.
"""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Optional, Protocol

from .rules import CheckError

MAX_BYTES = 1_048_576  # larger files are generated or minified: listed, not checked
_REGULAR = ("100644", "100755")


def _plain(text: Optional[str]) -> Optional[str]:
    """One kind of line ending and no byte order mark, so patterns see plain lines."""
    if text is None:
        return None
    return text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")


def _decode(data: bytes) -> Optional[str]:
    if len(data) > MAX_BYTES or b"\0" in data:
        return None
    try:
        return _plain(data.decode("utf-8"))
    except UnicodeDecodeError:
        return None


def git(root: Path, *args: str, env: Optional[dict] = None) -> str:
    """Run git. The caller's environment stays: hooks get GIT_INDEX_FILE from it."""
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True,
                          env={**os.environ, **(env or {})})
    if done.returncode:
        why = done.stderr.decode("utf-8", "replace").strip().splitlines()
        raise CheckError(f"git {args[0]} failed: {why[-1] if why else done.returncode}")
    return done.stdout.decode("utf-8", "surrogateescape")


def repo_root(start: Path) -> Path:
    return Path(git(start, "rev-parse", "--show-toplevel").rstrip("\n")).resolve()


def git_dir(root: Path) -> Path:
    return Path(git(root, "rev-parse", "--absolute-git-dir").rstrip("\n"))


def staged_tree(root: Path) -> str:
    return git(root, "write-tree").strip()


def snapshot_tree(root: Path) -> str:
    """The working state, untracked files included, without touching the index."""
    with tempfile.TemporaryDirectory() as folder:
        index = Path(folder) / "index"
        real = git_dir(root) / "index"
        if real.exists():
            shutil.copyfile(real, index)
        env = {"GIT_INDEX_FILE": str(index)}
        git(root, "add", "-A", env=env)
        return git(root, "write-tree", env=env).strip()


def _z(output: str) -> "list[str]":
    return [part for part in output.split("\0") if part]


def changed(root: Path, old: str, new: Optional[str]) -> "tuple[set[str], dict[str, str]]":
    """Every path touched on either side, and {old name: new name} for renames.

    `new=None` compares with the working folder and includes untracked files.
    """
    refs = [old] if new is None else [old, new]
    fields = _z(git(root, "diff", "--name-status", "--no-ext-diff", "-M", "-z", *refs, "--"))
    paths, renames, i = set(), {}, 0
    while i < len(fields):
        status = fields[i][0]
        if status in "RC":
            paths.update(fields[i + 1:i + 3])
            if status == "R":
                renames[fields[i + 1]] = fields[i + 2]
            i += 3
        else:
            paths.add(fields[i + 1])
            i += 2
    if new is None:
        paths.update(_z(git(root, "ls-files", "-z", "-o", "--exclude-standard")))
    return paths, renames


class Tree(Protocol):
    def paths(self) -> "frozenset[str]": ...

    def read(self, path: str) -> Optional[str]:
        """None: missing, binary, not UTF-8, or over 1 MB."""


class DictTree:
    def __init__(self, files: "dict[str, str]"):
        self.files = files

    def paths(self) -> "frozenset[str]":
        return frozenset(self.files)

    def read(self, path: str) -> Optional[str]:
        return _plain(self.files.get(path))


class WorkTree:
    def __init__(self, root: Path):
        self.root = Path(root)
        self._paths: "Optional[frozenset[str]]" = None

    def paths(self) -> "frozenset[str]":
        if self._paths is None:
            listed = _z(git(self.root, "ls-files", "-z", "-co", "--exclude-standard"))
            self._paths = frozenset(
                p for p in listed
                if os.path.isfile(self.root / p) and not os.path.islink(self.root / p))
        return self._paths

    def read(self, path: str) -> Optional[str]:
        if path not in self.paths():
            return None
        target = self.root / path
        if target.stat().st_size > MAX_BYTES:
            return None
        return _decode(target.read_bytes())


class GitTree:
    """The files of one commit or tree object."""

    def __init__(self, root: Path, rev: str):
        self.root, self.rev = Path(root), rev
        self._blobs: "Optional[dict[str, str]]" = None
        self._cat: "Optional[subprocess.Popen]" = None
        self._cache: "dict[str, Optional[str]]" = {}

    def _index(self) -> "dict[str, str]":
        if self._blobs is None:
            blobs = {}
            for entry in _z(git(self.root, "ls-tree", "-r", "-z", "--full-tree", self.rev)):
                meta, path = entry.split("\t", 1)
                mode, _, sha = meta.split()
                if mode in _REGULAR:  # not a symlink, not a submodule
                    blobs[path] = sha
            self._blobs = blobs
        return self._blobs

    def paths(self) -> "frozenset[str]":
        return frozenset(self._index())

    def read(self, path: str) -> Optional[str]:
        sha = self._index().get(path)
        if sha is None:
            return None
        if path not in self._cache:
            self._cache[path] = _decode(self._blob(sha))
        return self._cache[path]

    def _blob(self, sha: str) -> bytes:
        if self._cat is None:
            self._cat = subprocess.Popen(["git", "-C", str(self.root), "cat-file", "--batch"],
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self._cat.stdin.write(sha.encode() + b"\n")
        self._cat.stdin.flush()
        header = self._cat.stdout.readline().split()
        if len(header) != 3:
            raise CheckError(f"git cannot read object {sha}")
        data = self._cat.stdout.read(int(header[2]) + 1)
        return data[:-1]

    def __del__(self):
        if self._cat is not None:
            self._cat.stdin.close()
            self._cat.stdout.close()
            self._cat.wait()
