"""
Every runtime filter is compared with Jinja's own.

What Jinja returns is fixed: each case has, as its last value, what Jinja
3.1.6 returned for it. It was recorded once, from the tests that passed:
each value is one the views matched.
"""

import copy
import types

import pytest

from proper.views import filters as F


def same(a, b):
    """Generators/iterators compare by content; namedtuples by tuple."""
    if isinstance(a, (types.GeneratorType, map, filter, reversed)) or hasattr(a, "__next__"):
        a = list(a)
    if isinstance(b, (types.GeneratorType, map, filter, reversed)) or hasattr(b, "__next__"):
        b = list(b)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y) for x, y in zip(a, b, strict=True))
    if isinstance(a, tuple) and isinstance(b, tuple):
        return tuple(a) == tuple(b)
    return a == b


PEOPLE = [
    {"name": "Ana", "age": 30, "tags": ["x"]},
    {"name": "bob", "age": 25, "tags": []},
    {"name": "Cid", "age": 35, "tags": ["y", "z"]},
]

FILTER_CASES = [
    ("abs", -3, (), {}, 3),
    ("attr", types.SimpleNamespace(x=1), ("x",), {}, 1),
    ("batch", [1, 2, 3, 4, 5], (2,), {}, [[1, 2], [3, 4], [5]]),
    ("batch", [1, 2, 3, 4, 5], (2, 0), {}, [[1, 2], [3, 4], [5, 0]]),
    ("capitalize", "hello WORLD", (), {}, "Hello world"),
    ("default", None, ("x",), {}, None),
    ("default", None, ("x", True), {}, "x"),
    ("default", "", ("x",), {}, ""),
    ("default", "", ("x", True), {}, "x"),
    ("default", 0, ("x",), {}, 0),
    ("dictsort", {"b": 1, "A": 2, "c": 0}, (), {}, [("A", 2), ("b", 1), ("c", 0)]),
    ("dictsort", {"b": 1, "A": 2, "c": 0}, (True,), {}, [("A", 2), ("b", 1), ("c", 0)]),
    ("dictsort", {"b": 1, "A": 2, "c": 0}, (), {"by": "value", "reverse": True}, [("A", 2), ("b", 1), ("c", 0)]),
    ("escape", "<a href='x'>&\"</a>", (), {}, "&lt;a href=&#39;x&#39;&gt;&amp;&#34;&lt;/a&gt;"),
    ("float", "1.5", (), {}, 1.5),
    ("float", "x", (), {}, 0.0),
    ("float", "x", (2.0,), {}, 2.0),
    ("forceescape", "<b>", (), {}, "&lt;b&gt;"),
    ("groupby", PEOPLE, ("age",), {}, [(25, [PEOPLE[1]]), (30, [PEOPLE[0]]), (35, [PEOPLE[2]])]),
    ("groupby", [{"g": "A"}, {"g": "a"}, {"g": "b"}], ("g",), {}, [("A", [{"g": "A"}, {"g": "a"}]), ("b", [{"g": "b"}])]),
    ("groupby", [{"g": "A"}, {"g": "a"}, {"g": "b"}], ("g",), {"case_sensitive": True}, [("A", [{"g": "A"}]), ("a", [{"g": "a"}]), ("b", [{"g": "b"}])]),
    ("indent", "a\nb\n\nc", (), {}, "a\n    b\n\n    c"),
    ("indent", "a\nb\n\nc", (2, True, True), {}, "  a\n  b\n  \n  c"),
    ("first", [1, 2, 3], (), {}, 1),
    ("first", iter("abc"), (), {}, "a"),
    ("first", [], (), {}, None),
    ("indent", "a\nb", ("--",), {}, "a\n--b"),
    ("int", "42", (), {}, 42),
    ("int", "4.7", (), {}, 4),
    ("int", "x", (9,), {}, 9),
    ("int", "ff", (0, 16), {}, 255),
    ("join", [1, 2], ("-",), {}, "1-2"),
    ("join", PEOPLE, (", ", "name"), {}, "Ana, bob, Cid"),
    ("last", [1, 2, 3], (), {}, 3),
    ("last", "abc", (), {}, "c"),
    ("last", [], (), {}, None),
    ("list", iter("abc"), (), {}, ["a", "b", "c"]),
    ("list", (1, 2), (), {}, [1, 2]),
    ("map", ["a", "b"], ("upper",), {}, ["A", "B"]),
    ("replace", "aaa", ("a", "b"), {}, "bbb"),
    ("replace", "aaa", ("a", "b", 2), {}, "bba"),
    ("reverse", "abc", (), {}, "cba"),
    ("reverse", [1, 2, 3], (), {}, [3, 2, 1]),
    ("safe", "<b>", (), {}, "<b>"),
    ("slice", [1, 2, 3, 4, 5], (2,), {}, [[1, 2, 3], [4, 5]]),
    ("slice", [1, 2, 3, 4, 5], (3, None), {}, [[1, 2], [3, 4], [5]]),
    ("slice", [1, 2, 3, 4, 5], (3, 0), {}, [[1, 2], [3, 4], [5, 0]]),
    ("sort", [3, 1, 2], (), {}, [1, 2, 3]),
    ("sort", ["b", "A", "c"], (), {}, ["A", "b", "c"]),
    ("sort", ["b", "A", "c"], (False, True), {}, ["A", "b", "c"]),
    ("sort", PEOPLE, (), {"attribute": "age", "reverse": True}, [PEOPLE[2], PEOPLE[0], PEOPLE[1]]),
    ("sort", PEOPLE, (), {"attribute": "tags,name"}, [PEOPLE[1], PEOPLE[0], PEOPLE[2]]),
    ("str", 12, (), {}, "12"),
    ("striptags", "<p>Hi <b>there</b>&amp;  you</p>", (), {}, "Hi there& you"),
    ("sum", [1, 2, 3], (), {}, 6),
    ("sum", PEOPLE, ("age",), {}, 90),
    ("sum", PEOPLE, ("age", 100), {}, 190),
    ("title", "hello-world foo_bar (baz)", (), {}, "Hello-World Foo_bar (Baz)"),
    ("title", "o'neil mcDonald", (), {}, "O'neil Mcdonald"),
    ("trim", "  x  ", (), {}, "x"),
    ("trim", "xxhixx", ("x",), {}, "hi"),
    ("truncate", "hello world this is long", (12,), {}, "hello..."),
    ("truncate", "hello world this is long", (12, True), {}, "hello wor..."),
    ("truncate", "hello world this is long", (12, False, "…", 0), {}, "hello…"),
    ("truncate", "short", (12,), {}, "short"),
    ("unique", [1, 2, 1, 3, 2], (), {}, [1, 2, 3]),
    ("unique", ["a", "A", "b"], (), {}, ["a", "b"]),
    ("unique", ["a", "A", "b"], (True,), {}, ["a", "A", "b"]),
    ("unique", PEOPLE + [{"name": "ana", "age": 1, "tags": []}], (), {"attribute": "name"}, [PEOPLE[0], PEOPLE[1], PEOPLE[2]]),
    ("upper", "abc", (), {}, "ABC"),
    ("urlencode", "a b/c?d=é", (), {}, "a%20b/c%3Fd%3D%C3%A9"),
    ("urlencode", {"a": "b c", "d": "é"}, (), {}, "a=b+c&d=%C3%A9"),
    ("urlencode", [("a", 1), ("b", "x y")], (), {}, "a=1&b=x+y"),
    ("wordcount", "hello big world", (), {}, 3),
    ("wordwrap", "the quick brown fox jumps over the lazy dog", (10,), {}, "the quick\nbrown fox\njumps over\nthe lazy\ndog"),
    ("wordwrap", "a\nbb ccc dddd eeeee", (5, False), {}, "a\nbb\nccc\ndddd\neeeee"),
    ("wordwrap", "aaaaaaaaaa bbb", (4,), {"wrapstring": "|"}, "aaaa|aaaa|aa|bbb"),
    ("tojson", {"a": [1, "<b>", "'x'", "&"]}, (), {}, '{"a": [1, "\\u003cb\\u003e", "\\u0027x\\u0027", "\\u0026"]}'),
    ("tojson", {"a": 1}, (2,), {}, '{\n  "a": 1\n}'),
    ("tojson", {"b": 1, "a": {"d": "é", "c": None}}, (), {}, '{"a": {"c": null, "d": "\\u00e9"}, "b": 1}'),
    ("tojson", {"b": 1, "a": 2}, (2,), {}, '{\n  "a": 2,\n  "b": 1\n}'),
]


@pytest.mark.parametrize(
    "name,value,args,kwargs,expected",
    FILTER_CASES,
    ids=[case[0] for case in FILTER_CASES],
)
def test_filter_matches_jinja(name, value, args, kwargs, expected):
    actual = getattr(F, f"do_{name}")(copy.deepcopy(value), *args, **kwargs)
    assert same(actual, expected), (actual, expected)


# `attr` is not Jinja's: it also reads the items of a dict, follows dotted
# names, and takes a list of objects or dicts.
ATTR_CASES = [
    (types.SimpleNamespace(x=1), ("x",), {}, 1),
    (types.SimpleNamespace(x=1), ("y",), {}, None),
    (types.SimpleNamespace(x=1), ("y",), {"default": "?"}, "?"),
    ({"name": "Ana"}, ("name",), {}, "Ana"),
    ({"name": "Ana"}, ("age",), {"default": 0}, 0),
    ({"a": {"b": 1}}, ("a.b",), {}, 1),
    ("abc", ("nope",), {"default": "?"}, "?"),
    (b"abc", ("nope",), {"default": "?"}, "?"),
    (PEOPLE, ("name",), {}, ["Ana", "bob", "Cid"]),
    (tuple(PEOPLE), ("age",), {}, [30, 25, 35]),
    ([types.SimpleNamespace(x=1), {"x": 2}, {}], ("x",), {"default": "?"}, [1, 2, "?"]),
    ([{"a": {"b": 1}}, {"a": {}}], ("a.b",), {"default": 0}, [1, 0]),
    ([], ("x",), {}, []),
]


@pytest.mark.parametrize("value,args,kwargs,expected", ATTR_CASES)
def test_attr(value, args, kwargs, expected):
    actual = F.do_attr(value, *args, **kwargs)
    assert type(actual) is type(expected)
    assert actual == expected


def test_attr_of_a_generator_is_a_list():
    actual = F.do_attr((item for item in PEOPLE), "name")
    assert actual == ["Ana", "bob", "Cid"]


def test_map_of_nothing_is_empty():
    assert list(F.do_map([], "upper")) == []
    assert list(F.do_map((), "nope")) == []


def test_map_with_a_callable():
    assert list(F.do_map(["a", "b"], str.upper)) == ["A", "B"]
    assert list(F.do_map([1.26, 2.31], round, 1)) == [1.3, 2.3]


def test_map_unknown_filter():
    with pytest.raises(KeyError, match="Unknown filter 'nope'"):
        list(F.do_map(["a"], "nope"))
