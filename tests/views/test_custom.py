"""
Custom filters passed to the catalog.
"""

import pytest

from proper.views import Catalog


def shout(value, suffix="!"):
    return str(value).upper() + suffix


def wrap(value, left="[", right="]"):
    return f"{left}{value}{right}"


FILTERS = {"shout": shout, "wrap": wrap}


# Custom filters


def test_custom_filters(project):
    project.write({
        "page.jx": """{# def words #}
{{ "hi" | shout }} {{ "hi" | shout("?") }} {{ "x" | wrap(left="<", right=">") }}
{% filter shout | wrap %}block{% endfilter %}
{{ words | map("shout") | join(",") }}
"""
    })
    html = project.render("page.jx", filters=FILTERS, words=["a", "abc", "abcdef"])
    if project.autoescape:
        assert html == "HI! HI? &lt;x&gt;\n[BLOCK!]\nA!,ABC!,ABCDEF!"
    else:
        assert html == "HI! HI? <x>\n[BLOCK!]\nA!,ABC!,ABCDEF!"


def test_custom_filter_replaces_a_builtin(project):
    project.write({"page.jx": '{{ "abc" | upper }} {{ ["x", "y"] | map("upper") | join }}'})
    html = project.render("page.jx", filters={"upper": lambda s: f"<{s}>"})
    if project.autoescape:
        assert html == "&lt;abc&gt; &lt;x&gt;&lt;y&gt;"
    else:
        assert html == "<abc> <x><y>"


def test_custom_filters_reach_imported_components_and_fills(project):
    project.write({
        "child.jx": "{# def v #}<b>{{ v | shout }}</b>{% slot s %}{% endslot %}",
        "page.jx": """{# import "child.jx" as Child #}
{% for v in ["a", "b"] %}<Child v={{ v | wrap }}>{% fill s %}{{ v | shout("?") }}{% endfill %}</Child>{% endfor %}
<ul>{% for n in [{"k": "x", "c": [{"k": "y", "c": []}]}] recursive %}<li>{{ n.k | shout }}{{ loop(n.c) }}</li>{% endfor %}</ul>
""",
    })
    assert project.render("page.jx", filters=FILTERS) == "<b>[A]!</b>A?<b>[B]!</b>B?\n<ul><li>X!<li>Y!</li></li></ul>"


def test_def_defaults_are_python(project):
    """`|` in a default is Python's bitwise or, not a filter; names are limited."""
    project.write({
        "page.jx": """{# def
    flags=1 | 2,
    n=pow(2, 3) + range(10)[-1] + 1,
    s="a#b" + 'c',  # a comment
    t=true and not false,
    items=[x * 2 for x in (1, 2)],
    pairs={k: v for k, v in [("a", 1)]},
    g=(lambda y, z=1: y + z)(1),
    d={"k": (1, 2)}["k"][0],
    f=1e3,
#}
{{ flags }} {{ n }} {{ s | shout }} {{ t }} {{ items }} {{ pairs }} {{ g }} {{ d }} {{ f }}"""
    })
    html = project.render("page.jx", filters=FILTERS)
    if project.autoescape:
        assert html == "3 18 A#BC! True [2, 4] {&#39;a&#39;: 1} 2 1 1000.0"
    else:
        assert html == "3 18 A#BC! True [2, 4] {'a': 1} 2 1 1000.0"


def test_without_a_catalog_the_builtins_are_used(project):
    project.write({"page.jx": '{{ "a" | upper }}'})
    assert project.render("page.jx") == "A"


def test_unknown_filter_at_render_time(project):
    project.write({"page.jx": '{{ "a" | nope }}'})
    with pytest.raises(KeyError, match="nope"):
        project.render("page.jx")

    project.write({"page.jx": '{{ ["a"] | map("nope") | join }}'})
    with pytest.raises(KeyError, match="Unknown filter 'nope'"):
        project.render("page.jx", filters=FILTERS)


def test_filters_must_be_callable(tmp_path):
    with pytest.raises(TypeError, match="'shout' is not callable"):
        Catalog(tmp_path, filters={"shout": "nope"})


def test_map_can_use_callable(project):
    project.write({"page.jx": '{{ ["a", "b"] | map(nope) | join }}'})
    result = project.render("page.jx", globals={"nope": lambda x: x * 3})
    assert result == "aaabbb"

    project.write({"page.jx": '{# def nope #}\n{{ ["a", "b"] | map(nope) | join }}'})
    result = project.render("page.jx", nope=(lambda x: x * 3))
    assert result == "aaabbb"


def test_map_passes_its_arguments_to_the_callable(project):
    project.write({"page.jx": '{{ ["a", "b"] | map(rep, 2, sep="-") | join(" ") }}'})
    result = project.render("page.jx", globals={"rep": lambda x, n, sep: sep.join([x] * n)})
    assert result == "a-a b-b"


def test_map_callable_must_be_defined(project):
    # `str` is not a name the views have: the lookup of the name fails,
    # before `map` is called
    project.write({"page.jx": '{{ ["a", "b"] | map(str) | join }}'})
    with pytest.raises(KeyError, match="str"):
        project.render("page.jx")


def test_map_does_not_get_attributes(project):
    project.write({"page.jx": '{{ [{"a": 1}] | map(attribute="a") | join }}'})
    with pytest.raises(TypeError, match="filter_or_callable"):
        project.render("page.jx")


# Forwarding `attrs`: its values also fill the declared arguments


def test_forwarded_attrs_fill_the_declared_arguments(project):
    """The layout pattern: a page passes `title` to a layout that forwards
    its `attrs` to the base layout, which declares `title`."""
    project.write({
        "base.jx": "{# def title='' #}<title>{{ title or 'Site' }}</title><body {{ attrs.render() }}>{{ content }}</body>",
        "auth.jx": '{# import "base.jx" as Base #}{% do attrs.set(class="auth") %}<Base attrs={{ attrs }}><main>{{ content }}</main></Base>',
        "page.jx": '{# import "auth.jx" as Auth #}<Auth title="Sign in" data-x="1">form</Auth>',
    })
    assert project.render("page.jx") == '<title>Sign in</title><body class="auth" data-x="1"><main>form</main></body>'


def test_explicit_arguments_win_over_forwarded_ones(project):
    project.write({
        "card.jx": "{# def title, size='md' #}<b {{ attrs.render(class='card') }}>{{ title }} {{ size }}</b>",
        "wrap.jx": '{# import "card.jx" as Card #}<Card attrs={{ attrs }} size="lg" />',
        "page.jx": '{# import "wrap.jx" as Wrap #}<Wrap title="T" size="sm" class="big" disabled />',
    })
    assert project.render("page.jx") == '<b class="card big" disabled>T lg</b>'


def test_forwarded_dict(project):
    project.write({
        "card.jx": "{# def title #}<b {{ attrs.render() }}>{{ title }}</b>",
        "page.jx": '{# import "card.jx" as Card #}{# def extra #}<Card attrs={{ extra }} />',
    })
    assert project.render("page.jx", extra={"title": "T", "data-id": "7"}) == '<b data-id="7">T</b>'


def test_attrs_given_to_catalog_render(project):
    project.write({"card.jx": "{# def title #}<b {{ attrs.render() }}>{{ title }}</b>"})
    assert project.compile().returncode == 0
    catalog = Catalog(project.mini, compiler=False, autoescape=project.autoescape)
    html = catalog.render("card.jx", attrs={"title": "T", "class": "x"})
    assert html == '<b class="x">T</b>'
