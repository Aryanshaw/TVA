from helpers import call_rule, check, doc_rule, lines, with_call


def test_forbid_call_ignores_strings_and_comments():
    src = "# asyncio.create_task(x)\ns = 'asyncio.create_task('\nasyncio.create_task(x)\n"
    r = check(call_rule(["asyncio.create_task"]), {"a.py": src})
    assert [f.line for f in r.findings] == [3]
    assert r.findings[0].key == ("B2", "asyncio.create_task(x)")


def test_call_names_take_wildcards():
    r = check(call_rule(["*.record_exception"]), {"a.py": "span.record_exception(e)\nrecord_exception(e)\n"})
    assert [f.line for f in r.findings] == [1]


def test_commit_outside_try():
    src = ("async def f(s):\n    await s.commit()\n"
           "async def g(s):\n    try:\n        await s.commit()\n    except Exception:\n        raise\n")
    r = check(with_call(call="*.commit", inside="try"), {"a.py": src})
    assert [f.line for f in r.findings] == [2]


def test_except_block_and_nested_function_are_not_inside_try():
    src = ("def f(s):\n    try:\n        pass\n    except E:\n        s.commit()\n"
           "def g(s):\n    try:\n        def h():\n            s.commit()\n    except E:\n        pass\n")
    r = check(with_call(call="*.commit", inside="try"), {"a.py": src})
    assert [f.line for f in r.findings] == [5, 9]


def test_span_without_input():
    src = ("def bad(t):\n    with t.start_as_current_span('x'):\n        pass\n"
           "def good(t):\n    with t.start_as_current_span('y') as s:\n        s.set_attribute('in', 1)\n")
    rule = with_call(call="*.start_as_current_span", also_calls=["*.set_attribute"])
    assert [f.line for f in check(rule, {"a.py": src}).findings] == [2]


def test_require_doc():
    src = ("def bare(a):\n    a += 1\n    return a\n\n"
           "# does x\ndef ok(a):\n    \"\"\"Do x.\"\"\"\n    a += 1\n    return a\n\n"
           "def one(): return 1\n")
    r = check(doc_rule(["comment", "docstring"]), {"a.py": src})
    assert [f.key[1] for f in r.findings] == ["bare"]


def test_require_doc_names_methods_and_can_ask_for_one_kind():
    src = "# c\nclass A:\n    def m(self):\n        x = 1\n        return x\n"
    r = check(doc_rule(["comment"]), {"a.py": src})
    assert [(f.key[1], f.line) for f in r.findings] == [("A.m", 3)]
    assert lines(check(doc_rule(["docstring"]), {"a.py": src})) == [("a.py", 2), ("a.py", 3)]


def test_long_single_statement_is_not_a_one_liner():
    src = "def f(a):\n    if a:\n        return 1\n"
    assert [f.key[1] for f in check(doc_rule(["comment"]), {"a.py": src}).findings] == ["f"]


def test_comment_above_decorator_counts():
    src = "# why\n@dec\n@dec2\ndef f():\n    x = 1\n    return x\n"
    assert not check(doc_rule(["comment"]), {"a.py": src}).findings
    assert check(doc_rule(["comment"]), {"a.py": src.replace("# why\n", "")}).findings


def test_a_moved_definition_is_not_new():
    from tva.compare import new_findings
    before = check(doc_rule(["comment"]), {"a.py": "def f(a):\n    a += 1\n    return a\n"}).findings
    after = check(doc_rule(["comment"]), {"b.py": "x = 1\ndef f(a):\n    a += 1\n    return a\n"}).findings
    assert before and after and new_findings(after, [before], {}) == []
