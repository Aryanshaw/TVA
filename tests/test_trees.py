import os

import pytest

from tva.rules import CheckError
from tva.trees import (DictTree, GitTree, WorkTree, changed, git, repo_root,
                       snapshot_tree, staged_tree)


def test_dict_tree():
    tree = DictTree({"a.py": "x"})
    assert tree.paths() == {"a.py"} and tree.read("a.py") == "x" and tree.read("b") is None


def test_git_tree_reads_committed_content(repo):
    repo.write("a b/[id]/é.py", "old\n")
    sha = repo.commit("1")
    repo.write("a b/[id]/é.py", "new\n")
    assert GitTree(repo.root, sha).read("a b/[id]/é.py") == "old\n"
    assert WorkTree(repo.root).read("a b/[id]/é.py") == "new\n"
    assert "a b/[id]/é.py" in WorkTree(repo.root).paths()


def test_work_tree_drops_deleted_and_ignored(repo):
    repo.write(".gitignore", "skip.py\n")
    repo.write("a.py", "1\n")
    repo.commit()
    repo.write("skip.py", "1\n")
    os.remove(repo.root / "a.py")
    assert WorkTree(repo.root).paths() == {".gitignore"}


def test_snapshot_includes_untracked_and_leaves_index(repo):
    repo.write("a.py", "1\n")
    repo.commit()
    repo.write("new.py", "2\n")
    sha = snapshot_tree(repo.root)
    assert GitTree(repo.root, sha).read("new.py") == "2\n"
    assert git(repo.root, "diff", "--cached", "--name-only") == ""


def test_symlink_is_skipped(repo):
    repo.write("a.py", "1\n")
    os.symlink("a.py", repo.root / "link.py")
    sha = repo.commit()
    assert GitTree(repo.root, sha).paths() == {"a.py"}
    assert WorkTree(repo.root).paths() == {"a.py"}


def test_binary_and_large_files_read_as_none(repo):
    repo.write("bin.py", b"\xff\x00")
    repo.write("big.py", "a" * 1_048_577)
    sha = repo.commit()
    for tree in (GitTree(repo.root, sha), WorkTree(repo.root)):
        assert tree.read("bin.py") is None and tree.read("big.py") is None
        assert {"bin.py", "big.py"} <= tree.paths()


def test_rename_is_reported(repo):
    repo.write("a.py", "x = 1\ny = 2\n")
    old = repo.commit()
    repo.git("mv", "a.py", "b.py")
    paths, renames = changed(repo.root, old, repo.commit())
    assert renames == {"a.py": "b.py"} and paths == {"a.py", "b.py"}


def test_changed_includes_deleted_and_old_names(repo):
    repo.write("a.py", "x = 1\ny = 2\n")
    repo.write("c.py", "z = 3\n")
    old = repo.commit()
    repo.git("mv", "a.py", "b.py")
    repo.git("rm", "-q", "c.py")
    assert changed(repo.root, old, None)[0] == {"a.py", "b.py", "c.py"}


def test_changed_includes_untracked_when_comparing_the_working_folder(repo):
    old = repo.commit()
    repo.write("u.py", "1\n")
    assert changed(repo.root, old, None)[0] == {"u.py"}


def test_not_a_repository_and_unknown_ref(tmp_path, repo):
    with pytest.raises(CheckError):
        repo_root(tmp_path)
    with pytest.raises(CheckError):
        GitTree(repo.root, "no-such-ref").paths()


def test_repo_root_from_a_subfolder(repo):
    repo.write("a/b/c.py", "")
    assert repo_root(repo.root / "a" / "b") == repo.root.resolve()


def test_git_keeps_the_callers_environment(repo, monkeypatch, tmp_path):
    repo.write("a.py", "1\n")
    repo.commit()
    other = tmp_path / "other-index"
    monkeypatch.setenv("GIT_INDEX_FILE", str(other))
    git(repo.root, "read-tree", "HEAD")
    repo.write("b.py", "2\n")
    git(repo.root, "add", "b.py")
    assert "b.py" in GitTree(repo.root, staged_tree(repo.root)).paths()
    monkeypatch.delenv("GIT_INDEX_FILE")
    assert "b.py" not in GitTree(repo.root, staged_tree(repo.root)).paths()


def test_user_diff_config_has_no_effect(repo):
    repo.git("config", "diff.noprefix", "true")
    repo.write("a.py", "1\n")
    a = repo.commit()
    repo.write("a.py", "2\n")
    assert changed(repo.root, a, None)[0] == {"a.py"}
