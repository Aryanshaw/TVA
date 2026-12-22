from tva.checks import Finding
from tva.compare import new_findings


def F(path, line, text):
    """A line finding: identified by rule and text, not by file."""
    return Finding("B2", "high", "t", "m", path, line, ("B2", text))


def whole(path):
    return Finding("B2", "high", "t", "m", path, 0, ("B2", path))


def test_moved_line_is_not_new():
    assert new_findings([F("b.py", 9, "x()")], [[F("a.py", 1, "x()")]], {}) == []


def test_second_copy_is_new():
    out = new_findings([F("a.py", 1, "x()"), F("b.py", 1, "x()")], [[F("a.py", 1, "x()")]], {})
    assert [f.path for f in out] == ["b.py"]


def test_present_in_any_before_is_not_new():
    assert new_findings([F("a.py", 1, "x()")], [[], [F("a.py", 1, "x()")]], {}) == []


def test_two_befores_are_not_added_together():
    after = [F("a.py", 1, "x()"), F("a.py", 2, "x()")]
    assert len(new_findings(after, [[F("a.py", 1, "x()")], [F("a.py", 1, "x()")]], {})) == 1


def test_rename_maps_file_keys():
    assert new_findings([whole("b.py")], [[whole("a.py")]], {"a.py": "b.py"}) == []


def test_no_befores_reports_everything_in_order():
    after = [F("b.py", 2, "y()"), F("a.py", 1, "x()")]
    assert [f.path for f in new_findings(after, [], {})] == ["a.py", "b.py"]
