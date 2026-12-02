"""
The output file naming and the runtime Catalog.
"""

import os
import time
import traceback

import pytest

from proper.views import (
    Catalog,
    CompileError,
    ComponentNotCompiledError,
    ComponentNotFoundError,
)
from proper.views.catalog import module_path
from .helpers import BIN, collapse, run_jxc


def write(folder, files):
    for name, source in files.items():
        p = folder / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(source, encoding="utf-8")


def touch_later(path, seconds=5):
    """Move a file's mtime forward, so the test does not depend on clock resolution."""
    t = time.time() + seconds
    os.utime(path, (t, t))


# Output naming


def test_dots_in_the_name_become_underscores(tmp_path):
    write(tmp_path, {"sitemap.xml.jx": "<urlset/>", "sub/robots.txt.jx": "User-agent: *", "plain.jx": "x"})
    result = run_jxc(tmp_path)
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "sitemap_xml.py").is_file()
    assert (tmp_path / "sub" / "robots_txt.py").is_file()
    assert (tmp_path / "plain.py").is_file()
    assert not (tmp_path / "sitemap.xml.py").exists()


def test_two_sources_for_one_output_is_an_error(tmp_path):
    write(tmp_path, {"a.b.jx": "one", "a_b.jx": "two"})
    result = run_jxc(tmp_path)
    assert result.returncode == 1
    assert "a_b.py would overwrite the one compiled from" in result.stderr


def test_module_path_matches_the_compiler(tmp_path):
    assert module_path(tmp_path / "x" / "sitemap.xml.jx") == tmp_path / "x" / "sitemap_xml.py"
    assert module_path(tmp_path / "card.jx") == tmp_path / "card.py"


# Catalog


@pytest.fixture
def components(tmp_path):
    folder = tmp_path / "components"
    write(folder, {
        "layout.jx": """{# css "layout.css" #}{# js "layout.js" #}{# def title #}
<html><head><title>{{ title }} · {{ site_name }}</title>{{ assets.render() }}</head>
<body {{ attrs.render(class="page") }}>{{ content }}</body></html>
""",
        "pages/home.jx": """{# import "layout.jx" as Layout #}{# import "./card.jx" as Card #}
{# css "home.css" #}{# def items=[] #}
<Layout title="Home"><Card title={{ user }} />{% for i in items %}<i>{{ i }}</i>{% endfor %}</Layout>
""",
        "pages/card.jx": '{# css "card.css" #}{# def title #}<div class="card">{{ title | upper }}</div>',
        "sitemap.xml.jx": "{# def urls #}<urlset>{% for u in urls %}<url>{{ u }}</url>{% endfor %}</urlset>",
    })
    result = run_jxc(folder)
    assert result.returncode == 0, result.stderr
    return folder


def test_render_by_name(components):
    catalog = Catalog(components, site_name="Demo")
    html = catalog.render("pages/home.jx", globals={"user": "ana"}, items=[1, 2], id="main")
    assert "<title>Home · Demo</title>" in html
    assert '<div class="card">ANA</div>' in html
    assert "<i>1</i><i>2</i>" in html


def test_slot_filled(tmp_path):
    write(tmp_path, {
        "card.jx": """{# def kind="title" #}
<div>
{%- if slot_filled("title") %}<h1>{% slot title %}{% endslot %}</h1>{% endif -%}
{%- if not slot_filled("footer") %}<hr>{% endif -%}
{%- if slot_filled(kind) %}<i>{{ kind }}</i>{% endif -%}
<p>{{ content }}</p></div>""",
        "page.jx": """{# import "card.jx" as Card #}
<Card>one</Card>
<Card>{% fill title %}Hi{% endfill %}two</Card>
<Card kind="footer">{% fill footer %}{% endfill %}three</Card>""",
    })
    result = run_jxc(tmp_path)
    assert result.returncode == 0, result.stderr
    html = Catalog(tmp_path).render("page.jx")
    assert html.splitlines() == [
        "<div><hr><p>one</p></div>",
        "<div><h1>Hi</h1><hr><i>title</i><p>two</p></div>",
        "<div><i>footer</i><p>three</p></div>",
    ]
    # rendered on its own, a component has no slot filled
    assert Catalog(tmp_path).render("card.jx") == "<div><hr><p></p></div>"


def test_slot_filled_in_a_fill_and_a_macro_is_about_the_component_they_are_in(tmp_path):
    write(tmp_path, {
        "box.jx": "[{% slot a %}{% endslot %}|{{ content }}]",
        "panel.jx": """{# import "box.jx" as Box #}
{%- macro mark() %}{{ "+" if slot_filled("a") else "-" }}{% endmacro -%}
<Box>{% fill a %}{{ mark() }}{% endfill %}{{ slot_filled("a") }}</Box>""",
        "page.jx": """{# import "panel.jx" as Panel #}
<Panel /><Panel>{% fill a %}x{% endfill %}</Panel>""",
    })
    result = run_jxc(tmp_path)
    assert result.returncode == 0, result.stderr
    assert Catalog(tmp_path).render("page.jx") == "[-|False][+|True]"


def test_a_name_set_in_the_template_replaces_slot_filled(tmp_path):
    write(tmp_path, {"a.jx": '{# def f #}{% set slot_filled = f %}{{ slot_filled("title") }}'})
    result = run_jxc(tmp_path)
    assert result.returncode == 0, result.stderr
    assert Catalog(tmp_path).render("a.jx", f=str) == "title"


def test_is_defined(tmp_path):
    write(tmp_path, {
        "a.jx": """{# def user, data #}
{{- is_defined(site) }} {{ is_defined(user) }} {{ is_defined(user.name) }} {{ is_defined(user.age) }}
{{- " " }}{{ is_defined(data["k"]) }} {{ is_defined(data["z"]) }} {{ is_defined(data.k.upper()) }}
{{- " " }}{% if not is_defined(site) %}no site{% endif %}""",
    })
    result = run_jxc(tmp_path)
    assert result.returncode == 0, result.stderr
    catalog = Catalog(tmp_path)
    html = catalog.render("a.jx", user={"name": "ana"}, data={"k": "v"})
    assert html == "False True True False True False True no site"
    html = catalog.render("a.jx", globals={"site": None}, user={}, data={"k": "v"})
    assert html.startswith("True True False")


def test_a_name_set_in_the_template_replaces_is_defined(tmp_path):
    write(tmp_path, {"a.jx": "{# def f #}{% set is_defined = f %}{{ is_defined(1) }}"})
    result = run_jxc(tmp_path)
    assert result.returncode == 0, result.stderr
    assert Catalog(tmp_path).render("a.jx", f=str) == "1"


def test_is_compares_identity(tmp_path):
    write(tmp_path, {
        "a.jx": """{# def a, b, c #}
{{- a is b }} {{ a is not b }} {{ a is c }} {{ c is none }} {{ c is not None }} {{ not a is b }}
{{- " " }}{{ a is b is not c }} {{ a == b is not c }} {{ "y" if a is c else "n" }} {{ odd is a }}""",
    })
    result = run_jxc(tmp_path)
    assert result.returncode == 0, result.stderr
    item = [1]
    html = Catalog(tmp_path).render("a.jx", globals={"odd": item}, a=item, b=item, c=None)
    assert html == "True False False True False False True True n True"


def test_render_name_without_extension_and_double_extension(components):
    catalog = Catalog(components)
    assert catalog.render("sitemap.xml", urls=["/a"]) == "<urlset><url>/a</url></urlset>"
    assert catalog.render("sitemap.xml.jx", urls=[]) == "<urlset></urlset>"
    assert catalog.render("/pages\\card.jx", title="x") == '<div class="card">X</div>'


def test_extra_kwargs_become_attrs(components):
    catalog = Catalog(components, site_name="S")
    html = catalog.render("layout.jx", title="T", id="b", **{"class": "dark"}, data_x=1)
    assert '<body class="page dark" data-x="1" id="b">' in html


def test_assets_global_lists_the_whole_tree(components):
    catalog = Catalog(components, site_name="S")
    html = catalog.render("pages/home.jx", globals={"user": "u"})
    # Assets belong to the component the catalog rendered, in Jx's order:
    # its own first, then each import's.
    assert (
        '<link rel="stylesheet" href="home.css">\n'
        '<link rel="stylesheet" href="layout.css">\n'
        '<link rel="stylesheet" href="card.css">\n'
        '<script type="module" src="layout.js"></script>'
    ) in html
    co = catalog.get_component("pages/home.jx")
    assert co.collect_css() == ["home.css", "layout.css", "card.css"]
    assert co.render_js(module=False, defer=True) == '<script src="layout.js" defer></script>'


def test_render_globals_override_catalog_globals(components):
    catalog = Catalog(components, site_name="Catalog")
    html = catalog.render("layout.jx", globals={"site_name": "Render"}, title="t")
    assert "t · Render" in html


def test_random_id_global(tmp_path):
    write(tmp_path, {"a.jx": '{{ _get_random_id("btn") }}'})
    run_jxc(tmp_path)
    html = Catalog(tmp_path).render("a.jx")
    assert html.startswith("btn-") and len(html) == 36


def test_not_found(components):
    catalog = Catalog(components)
    with pytest.raises(ComponentNotFoundError):
        catalog.render("nope.jx")
    assert not catalog.has_component("nope")
    assert catalog.has_component("pages/home")


def test_first_folder_wins(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    write(a, {"x.jx": "from a"})
    write(b, {"x.jx": "from b", "y.jx": "only b"})
    assert run_jxc(a, b).returncode == 0
    catalog = Catalog(a)
    catalog.add_folder(b)
    assert catalog.render("x.jx") == "from a"
    assert catalog.render("y.jx") == "only b"


def test_missing_module_without_compiler(tmp_path):
    write(tmp_path, {"a.jx": "hi"})
    with pytest.raises(ComponentNotCompiledError, match=r"call `catalog\.compile\(\)`"):
        Catalog(tmp_path, compiler=False).render("a.jx")


def test_recompiles_when_a_dependency_changes(tmp_path):
    write(tmp_path, {"a.jx": "old", "b.jx": '{# import "a.jx" as A #}[<A />]'})
    catalog = Catalog(tmp_path, compiler=BIN)
    assert catalog.render("b.jx") == "[old]"
    (tmp_path / "a.jx").write_text("new")
    touch_later(tmp_path / "a.jx")
    # b.py has its own copy of a; only its SOURCES tell it is stale.
    assert catalog.render("b.jx") == "[new]"


def test_stale_module_without_compiler_is_an_error(tmp_path):
    write(tmp_path, {"a.jx": "old"})
    run_jxc(tmp_path)
    catalog = Catalog(tmp_path, compiler=False)
    assert catalog.render("a.jx") == "old"
    touch_later(tmp_path / "a.jx")
    with pytest.raises(ComponentNotCompiledError):
        catalog.render("a.jx")


def test_reloads_a_recompiled_module(tmp_path):
    write(tmp_path, {"a.jx": "one"})
    run_jxc(tmp_path)
    catalog = Catalog(tmp_path)
    assert catalog.render("a.jx") == "one"
    (tmp_path / "a.jx").write_text("two")
    touch_later(tmp_path / "a.jx", 5)
    run_jxc(tmp_path)
    touch_later(tmp_path / "a.py", 10)
    assert catalog.render("a.jx") == "two"


def test_auto_reload_off_keeps_the_loaded_module(tmp_path):
    write(tmp_path, {"a.jx": "one"})
    run_jxc(tmp_path)
    catalog = Catalog(tmp_path, auto_reload=False, compiler=BIN)
    assert catalog.render("a.jx") == "one"
    (tmp_path / "a.jx").write_text("two")
    touch_later(tmp_path / "a.jx")
    assert catalog.render("a.jx") == "one"


def test_render_with_assets(project):
    """A page and its layout, assets included."""
    project.write({
        "layout.jx": '{# css "l.css" #}{# js "l.js" #}{# def title #}<head>{{ assets.render() }}</head><h1>{{ title }}</h1>{{ content }}',
        "page.jx": '{# import "layout.jx" as Layout #}{# css "p.css" #}{# def n #}<Layout title="T">{% for i in range(n) %}<b>{{ i }}</b>{% endfor %}</Layout>',
    })
    assert project.compile().returncode == 0

    html = Catalog(project.mini).render("page.jx", n=3)
    assert html == (
        '<head><link rel="stylesheet" href="p.css">\n'
        '<link rel="stylesheet" href="l.css">\n'
        '<script type="module" src="l.js"></script></head><h1>T</h1><b>0</b><b>1</b><b>2</b>'
    )


def test_a_broken_file_does_not_break_the_others(tmp_path):
    write(tmp_path, {"good.jx": "fine", "bad.jx": "{{ 1 + }}"})
    catalog = Catalog(tmp_path, compiler=BIN)
    assert catalog.render("good.jx") == "fine"
    with pytest.raises(CompileError, match=r"bad\.jx:1:8"):
        catalog.render("bad.jx")


def test_broken_dependency_is_reported_for_the_importer(tmp_path):
    write(tmp_path, {"page.jx": '{# import "dep.jx" as Dep #}<Dep />', "dep.jx": "{% if %}"})
    with pytest.raises(CompileError, match=r"dep\.jx:1:1"):
        Catalog(tmp_path, compiler=BIN).render("page.jx")


# catalog.compile()


def test_compile_builds_everything(tmp_path):
    write(tmp_path, {"page.jx": '{# import "other/x.jx" as X #}[<X />]', "other/x.jx": "x"})
    catalog = Catalog(tmp_path, compiler=BIN, auto_reload=False)
    catalog.compile()
    assert (tmp_path / "page.py").is_file() and (tmp_path / "other" / "x.py").is_file()
    assert catalog.render("page.jx") == "[x]"


def test_compile_reports_every_error(tmp_path):
    write(tmp_path, {"a.jx": "{{ 1 + }}", "b.jx": "{% if x %}", "ok.jx": "ok"})
    catalog = Catalog(tmp_path, compiler=BIN)
    with pytest.raises(CompileError) as err:
        catalog.compile()
    assert "a.jx:1:8" in str(err.value) and "b.jx:1:1" in str(err.value)
    assert (tmp_path / "ok.py").is_file()


def test_default_compiler_is_the_bundled_one(tmp_path):
    from proper.views.catalog import bundled_compiler

    assert bundled_compiler() is not None, "run `make build`: it copies the binary into the package"
    catalog = Catalog(tmp_path)
    assert catalog.compiler == str(bundled_compiler())
    write(tmp_path, {"a.jx": "a"})
    catalog.compile()
    assert (tmp_path / "a.py").is_file()


def test_a_compiler_in_the_path_is_not_used(tmp_path, monkeypatch):
    """Only the one built with Proper: another could be of another version."""
    import proper.views.catalog

    monkeypatch.setattr(proper.views.catalog, "bundled_compiler", lambda: None)
    monkeypatch.setenv("PATH", f"{BIN.parent}{os.pathsep}{os.environ.get('PATH', '')}")
    write(tmp_path, {"a.jx": "a"})
    assert Catalog(tmp_path).compiler is None


def test_compile_without_a_binary(tmp_path, monkeypatch):
    import proper.views.catalog

    monkeypatch.setattr(proper.views.catalog, "bundled_compiler", lambda: None)
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    with pytest.raises(FileNotFoundError, match="No views compiler"):
        Catalog(tmp_path).compile()
    with pytest.raises(FileNotFoundError, match="compiler=False"):
        Catalog(tmp_path, compiler=False).compile()


def fake_compiler(tmp_path, version_line: str):
    script = tmp_path / "fake-jxc"
    script.write_text(f"#!/bin/sh\necho '{version_line}'\n")
    script.chmod(0o755)
    return script


def test_compiler_with_another_module_format_is_refused(tmp_path):
    from proper.views.catalog import MODULE_FORMAT

    fake = fake_compiler(tmp_path, f"jxc 9.9.9 (module format {MODULE_FORMAT + 1})")
    write(tmp_path, {"a.jx": "a"})
    with pytest.raises(CompileError, match=f"generates modules of format {MODULE_FORMAT + 1}"):
        Catalog(tmp_path, compiler=fake).compile()
    with pytest.raises(CompileError, match="generates modules of format"):
        Catalog(tmp_path, compiler=fake).render("a.jx")


def test_something_else_named_jxc_is_refused(tmp_path):
    fake = fake_compiler(tmp_path, "hello")
    with pytest.raises(CompileError, match="does not look like the views compiler"):
        Catalog(tmp_path, compiler=fake).compile()


def test_compiler_args_are_the_folders_in_order(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.mkdir()
    b.mkdir()
    catalog = Catalog(b)
    catalog.add_folder(a)
    assert catalog.compiler_args() == [
        "--autoescape=html,jx,xml", "--tags=", "--pure=", str(b.resolve()), str(a.resolve()),
    ]


def test_module_from_another_version_is_stale(tmp_path):
    write(tmp_path, {"a.jx": "new"})
    # format 2 stored assets as (prefix, url) pairs
    (tmp_path / "a.py").write_text(
        "VIEWS_FORMAT = 2\nCSS = (('', 'x.css'),)\nJS = ()\nSOURCES = ('a.jx',)\n"
        "render = lambda **kw: 'old'\n"
    )
    os.utime(tmp_path / "a.py", (2e9, 2e9))  # newer than a.jx
    with pytest.raises(ComponentNotCompiledError, match="another version"):
        Catalog(tmp_path, compiler=False, auto_reload=False).render("a.jx")
    # checked when first loaded, in any mode: compiled again
    assert Catalog(tmp_path, compiler=BIN, auto_reload=False).render("a.jx") == "new"


# Tracer

TRACED = {
    "card.jx": '{#def title #}<div class="card"><h2>{{ title }}</h2>{{ content }}</div>',
    "badge.jx": "{#def text #}<b>{{ text }}</b>",
    "page.jx": (
        '{#import "card.jx" as Card #}{#import "badge.jx" as Badge #}{#def name #}'
        '<Card title="Hi"><Badge text={{ name }} /></Card><Badge text="end" />'
    ),
}


def recorder(calls):
    def tracer(relpath, render, kwargs):
        calls.append(("start", relpath))
        try:
            return render(**kwargs)
        finally:
            calls.append(("end", relpath))

    return tracer


def test_tracer_gets_every_component(tmp_path):
    write(tmp_path, TRACED)
    plain = Catalog(tmp_path).render("page.jx", name="Lime")
    calls = []
    cat = Catalog(tmp_path)
    assert cat.tracer is None
    cat.tracer = recorder(calls)

    html = cat.render("page.jx", name="Lime")

    assert html == plain
    assert collapse(html) == '<div class="card"><h2>Hi</h2><b>Lime</b></div><b>end</b>'
    # The content of the card is rendered by the page, before the card
    assert calls == [
        ("start", "page.jx"),
        ("start", "badge.jx"),
        ("end", "badge.jx"),
        ("start", "card.jx"),
        ("end", "card.jx"),
        ("start", "badge.jx"),
        ("end", "badge.jx"),
        ("end", "page.jx"),
    ]


def test_tracer_gets_the_arguments(tmp_path):
    write(tmp_path, TRACED)
    seen = {}

    def tracer(relpath, render, kwargs):
        seen.setdefault(relpath, kwargs)
        return render(**kwargs)

    cat = Catalog(tmp_path, site="Limon")
    cat.tracer = tracer
    cat.render("page.jx", name="Lime")

    assert seen["page.jx"]["name"] == "Lime"
    assert seen["page.jx"]["_globals"]["site"] == "Limon"
    assert seen["card.jx"]["title"] == "Hi"
    assert seen["card.jx"]["content"] == "<b>Lime</b>"
    assert seen["badge.jx"]["text"] == "Lime"


def test_tracer_can_change_what_is_rendered(tmp_path):
    write(tmp_path, TRACED)
    cat = Catalog(tmp_path)
    cat.tracer = lambda relpath, render, kwargs: f"[{relpath}]{render(**kwargs)}"

    html = cat.render("badge.jx", text="x")

    assert html == "[badge.jx]<b>x</b>"


def test_tracer_set_after_a_render(tmp_path):
    write(tmp_path, TRACED)
    cat = Catalog(tmp_path, auto_reload=False)
    cat.render("page.jx", name="Lime")
    calls = []

    cat.tracer = recorder(calls)
    cat.render("page.jx", name="Lime")
    assert ("start", "card.jx") in calls

    # And taken away
    cat.tracer = None
    calls.clear()
    assert collapse(cat.render("page.jx", name="Lime")).endswith("<b>end</b>")
    assert calls == []


def test_tracer_of_render_string(tmp_path):
    write(tmp_path, TRACED)
    calls = []
    cat = Catalog(tmp_path)
    source = '{#import "badge.jx" as Badge #}<Badge text="s" />'
    assert cat.render_string(source) == "<b>s</b>"

    cat.tracer = recorder(calls)

    assert cat.render_string(source) == "<b>s</b>"
    assert [relpath for event, relpath in calls if event == "start"][-1] == "badge.jx"
    assert len(calls) == 4


def test_error_in_a_traced_component_points_to_the_template(tmp_path):
    write(tmp_path, {
        "broken.jx": "{#def item #}\n<p>\n{{ item.missing.deeper }}\n</p>",
        "page.jx": '{#import "broken.jx" as Broken #}<Broken item={{ 1 }} />',
    })
    cat = Catalog(tmp_path)
    cat.tracer = lambda relpath, render, kwargs: render(**kwargs)

    with pytest.raises(Exception) as info:
        cat.render("page.jx")

    frames = traceback.extract_tb(info.value.__traceback__)
    templates = [(os.path.basename(f.filename), f.lineno) for f in frames if f.filename.endswith(".jx")]
    assert templates[-1] == ("broken.jx", 3)
    assert ("page.jx", 1) in templates
