---
title: Jx in Proper
description: What Proper adds to Jx — `app.catalog`, where the views are compiled, its globals, filters and block tags (`TEMPLATE_TAGS`), asset URLs, checks, rendering outside a controller
last_verified: 2026-12-03
sources:
  - src/proper/tools/catalog.py
---

# Jx in Proper

The views of a Proper app are Jx components: `.jx` files that the `jx` library (a dependency of Proper) compiles to Python functions.

**The language is not described here.** Component syntax (imports, `{#def}`, `content` and slots, `attrs`, `{#css}`/`{#js}`), the template syntax (statements, filters, how it differs from Jinja), the `jx.Catalog` class and UI component patterns are in the `jx` skill, which comes in the same download as this one (the `jx` folder, next to `proper`). If it is missing, read the docs at [jx.scaletti.dev](https://jx.scaletti.dev/).

This file is what a Proper app does differently from a standalone `jx.Catalog`.

## Table of Contents

- [The Catalog](#the-catalog)
- [Where the Views Are Compiled](#where-the-views-are-compiled)
- [Globals](#globals)
- [Filters](#filters)
- [Block Tags](#block-tags)
- [Assets and JavaScript](#assets-and-javascript)
- [Checks](#checks)
- [Rendering Outside a Controller](#rendering-outside-a-controller)
- [What the jx Skill Says That Doesn't Apply](#what-the-jx-skill-says-that-doesnt-apply)


## The Catalog

In a Proper app the catalog is `app.catalog`, a `jx.Catalog` already set up. Don't create another one.

| Option of `jx.Catalog` | In Proper |
|---|---|
| folder | The app's `views/` folder, if it exists (an API has none). |
| `auto_reload` | `DEBUG`. |
| `output` | `COMPILED_PATH` (`_compiled`), next to the app package. |
| `tags` | `frame`, `stream`, `cache`, plus the `TEMPLATE_TAGS` setting. |
| `pure` | `url_for`. |
| globals | See [Globals](#globals). |
| `autoescape` | The default: `.jx`, `.html.jx` and `.xml.jx` files are escaped; `.txt.jx` and `.json.jx` are not. |

`url_for` is a pure global: outside of `DEBUG`, a call with the same literal arguments is computed once and remembered while the app runs. With `DEBUG` every call is made, so the URL of an asset follows its edits.

Controllers render through the catalog: an action that returns `None` renders its inferred view, and `self.render()` renders another one ([rendering.md](rendering.md)). Layouts and the `views/` folder are in [frontend.md](frontend.md).


## Where the Views Are Compiled

The compiled modules go to `COMPILED_PATH/views/` (`_compiled/views/`), not next to the `.jx` files.

- With `DEBUG`, every view is compiled at startup, so the errors of all of them are reported, and a view that changes is compiled again when rendered.
- Outside of `DEBUG`, the views that are already compiled are not compiled again at startup.
- `proper jx compile` compiles every view now, and fails listing the ones that don't compile. Run it in the deploy.
- `proper jx info` lists the folders, autoescape, tags and views of the catalog (`--format=json`).


## Globals

Every view has `app`, `current`, `url_for`, `url_is`, `url_startswith`, `dom_id`, `csp_nonce`, `csp_meta_tag`, `render_importmap`, `frame`/`turbo_frame`, `stream`/`turbo_stream`, and the i18n helpers (`_`, `format_date`...). The table with what each one does is in [frontend.md](frontend.md#template-globals).

Add your own in `main.py`, after the app is created:

```python {title="main.py"}
app = App(__name__, config)
app.catalog.globals["site_name"] = "Acme"
```

A view never receives `request`, the user or the CSRF token as arguments: they are in `current` (`current.request`, `current.user`, `current.csrf_token`).


## Filters

Proper adds the Babel formatters as filters, besides being globals: `format_date`, `format_time`, `format_timedelta`, `format_interval`, `format_skeleton`, `format_decimal`, `format_compact_decimal`, `format_currency`, `format_compact_currency`, `format_percent`, `format_scientific`, `format_size`, `format_list` ([i18n.md](i18n.md)).

```html+jinja
{{ post.created_at | format_date }}
{{ file.size | format_size }}
```

Add your own in `main.py` too. A view that uses a filter that doesn't exist doesn't compile:

```python
app.catalog.add_filters({"money": format_money})
```

Form fields render as markup, so `{{ form.title.text_input() }}` is not escaped again ([forms.md](forms.md)).


## Block Tags

Proper's own block tags:

| Tag | Does | Read |
|---|---|---|
| `{% cache key %}...{% endcache %}` | Stores the rendered fragment in the cache. | [caching.md](caching.md#fragment-caching) |
| `{% frame id %}...{% endframe %}` | Wraps the body in a `<turbo-frame>`. | [turbo.md](turbo.md#turbo-frames) |
| `{% stream "append", "messages" %}...{% endstream %}` | Wraps the body in a `<turbo-stream>`. | [turbo.md](turbo.md#turbo-streams) |

Add your own with the `TEMPLATE_TAGS` setting. `{% name args %}body{% endname %}` calls `function(args, caller=..., template=...)`:

```python {title="config/main.py"}
TEMPLATE_TAGS = {"card_box": card_box}
```

```python
from markupsafe import Markup, escape

def card_box(title, *, caller, template):
    return Markup(f'<section class="box"><h2>{escape(title)}</h2>{caller()}</section>')
```

- `caller()` renders the body, only if the function calls it. What it returns is already escaped.
- `template` is the path of the component the tag is in.
- What the function returns is output as it is, not escaped: escape the data you put in it (`escape(title)`).


## Assets and JavaScript

Jx collects the files declared with `{#css}` and `{#js}` exactly as written. In Proper the layout passes each one through `url_for('assets', file=url)`:

```html+jinja {title="views/layouts/base.jx"}
{% for url in assets.collect_css() -%}
  <link rel="stylesheet" href="{{ url_for('assets', file=url) }}">
{% endfor -%}

{% for url in assets.collect_js() -%}
  <script src="{{ url_for('assets', file=url) }}" type="module"></script>
{% endfor -%}
```

- Declare paths relative to `assets/`: `{#css css/card.css #}`. With the generated layout, only those work. For an absolute path or a full URL, change the layout's loop.
- Don't use `assets.render()`, `assets.render_css()` or `assets.render_js()`: they write the paths as declared, without `url_for`, so the files are not fingerprinted.
- The JavaScript of a component is a Stimulus controller declared with `{#js #}`, never inline vanilla JavaScript ([frontend.md, Stimulus](frontend.md#stimulus)).


## Checks

`proper check` compiles the views and reports what Jx reports: syntax errors, imports that don't resolve, missing or mistyped arguments in a component tag, unknown filters. It also checks the literal route names of the `url_for` calls in the views, and reports each with the line of the `.jx` file.


## Rendering Outside a Controller

```python
from proper import current

html = current.app.catalog.render("emails/welcome.jx", user=user)
```

- The keyword arguments are for that component only, not for the ones it imports.
- `globals={...}` adds variables for the component and everything it imports, for this render.
- It returns `Markup` for an escaped component, `str` otherwise.
- `app.catalog.has_component("card/show.jx")` tells if a view exists.

The debug toolbar sets `app.catalog.tracer` to list and time the components of a page; setting another one replaces it.


## What the jx Skill Says That Doesn't Apply

| The `jx` skill says | In Proper |
|---|---|
| Create a `Catalog("components/")` | Use `app.catalog`; the folder is `views/`. |
| `jx check module:catalog` | `proper check`. |
| `catalog.compile()` at deploy | `proper jx compile`. |
| Add `components/**/*.py` to `.gitignore` | The modules are in `_compiled/`. |
| `{{ assets.render() }}` in the layout | The `collect_css()` / `collect_js()` loops with `url_for('assets', file=url)`. |
| Vanilla JS as ES modules | Stimulus controllers. |
| Framework-agnostic: no `url_for`, no `csrf_token()` | The views of an app use `url_for`, `current` and the form helpers freely. |
| Pass `request` in `globals` on every render | `current.request` is always there. |
| The Flask / Django / FastAPI integration | None of it: Proper already integrates Jx. |
