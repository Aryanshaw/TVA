from helpers import (Unreadable, check, forbid, lines, path_rule, require,
                     rules)

from tva.checks import run_checks


def test_url_does_not_hide_the_rest_of_the_line():
    r = check(forbid(r"\bfetch\("), {"a.ts": 'const u = "https://x"; fetch(u)\n'})
    assert lines(r) == [("a.ts", 1)]


def test_comments_and_docstrings_never_match():
    assert not check(forbid(r"session"), {"a.py": '"""a session"""\nx = 1  # session\n'}).findings
    assert not check(forbid(r"session"), {"a.ts": "/* session */\n// session\n"}).findings


def test_string_contents_still_match():
    assert check(forbid(r"gpt-\d"), {"a.py": 'm = "gpt-5"\n'}).findings


def test_code_only_off_matches_comments():
    assert check(forbid(r"TODO", code_only=False), {"a.py": "# TODO\n"}).findings


def test_line_numbers_survive_a_block_comment():
    assert lines(check(forbid(r"bad"), {"a.ts": "/*\nbad\n*/\nbad\n"})) == [("a.ts", 4)]


def test_scope_and_exclude():
    rule = forbid("bad", scope=["src/**"], exclude=["src/ok.py"])
    r = check(rule, {"src/a.py": "bad\n", "src/ok.py": "bad\n", "other.py": "bad\n"})
    assert lines(r) == [("src/a.py", 1)]


def test_tva_ignore_same_line_and_line_above():
    assert not check(forbid(r"bad"), {"a.py": "bad()  # tva-ignore: B2 — ok\n"}).findings
    assert not check(forbid(r"bad"), {"a.py": "# tva-ignore: B2 — ok\nbad()\n"}).findings
    assert check(forbid(r"bad"), {"a.py": "# tva-ignore: OTHER — x\nbad()\n"}).findings
    assert check(forbid(r"bad"), {"a.py": "# tva-ignore: B22 — x\nbad()\n"}).findings


def test_tva_ignore_anywhere_for_a_file_level_rule():
    files = {"crud.py": "def f(): pass\n# tva-ignore: B2 — ok\n"}
    assert not check(require(r"^class "), files).findings


def test_require_pattern_reports_line_zero():
    r = check(require(r"^class \w+Service"), {"crud.py": "def f(): pass\n"})
    assert lines(r) == [("crud.py", 0)]
    assert not check(require(r"^class \w+Service"), {"crud.py": "x = 1\nclass AService: pass\n"}).findings


def test_path_names_from():
    rule = path_rule(scope=["tools/**/*.py"], allowed=["tools/{name}/*.py"], names_from="agents/*")
    r = check(rule, {"agents/search.py": "", "tools/search/a.py": "", "tools/tax/a.py": "", "tools/b.py": ""})
    assert sorted(p for p, _ in lines(r)) == ["tools/b.py", "tools/tax/a.py"]


def test_path_names_from_uses_folders_and_every_file():
    rule = path_rule(scope=["tools/**"], allowed=["tools/{name}/*"], names_from="agents/*")
    tree_files = {"agents/search/agent.py": "", "tools/search/a.py": ""}
    r = run_checks(rules(rule), __import__("tva.trees").trees.DictTree(tree_files), {"tools/search/a.py"})
    assert not r.findings


def test_path_rule_with_nothing_allowed():
    r = check(path_rule(scope=["**/helpers.py"], allowed=[]), {"a/helpers.py": "", "a/x.py": ""})
    assert lines(r) == [("a/helpers.py", 0)]


def test_broken_python_is_still_text_checked():
    assert check(forbid(r"bad\("), {"a.py": "bad(\ndef (:\n"}).findings


def test_unreadable_file_is_listed_not_passed():
    r = run_checks(rules(forbid("x")), Unreadable(["a.py"]), {"a.py"})
    assert "a.py" in r.unchecked[0] and not r.findings


def test_paths_missing_from_the_tree_are_skipped():
    r = run_checks(rules(forbid("x")), Unreadable([]), {"gone.py"})
    assert not r.findings and not r.unchecked


def test_finding_keys():
    line = check(forbid("bad"), {"a.py": "  bad()\n"}).findings[0]
    assert line.key == ("B2", "bad()") and line.severity == "high" and line.title == "title of B2"
    whole = check(require("zzz"), {"a.py": ""}).findings[0]
    assert whole.key == ("B2", "a.py")


def test_tvas_own_folder_is_never_checked():
    assert not check(forbid("zzz"), {".tva/rules.json": '{"pattern": "zzz"}\n'}).findings


def test_images_and_fonts_are_not_reported_as_unchecked():
    r = run_checks(rules(forbid("x")), Unreadable(["a.png", "b.woff2", "c.ico", "d.py"]),
                   {"a.png", "b.woff2", "c.ico", "d.py"})
    assert len(r.unchecked) == 1 and r.unchecked[0].startswith("d.py")


def test_each_file_is_read_and_stripped_once_for_all_rules():
    class Counting:
        reads = 0

        def paths(self):
            return frozenset({"a.py"})

        def read(self, path):
            Counting.reads += 1
            return "x = 1\n"

    run_checks(rules(forbid("q", id="A"), forbid("r", id="B"), require("x", id="C")), Counting(), {"a.py"})
    assert Counting.reads == 1
