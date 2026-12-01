import typing as t
from functools import partial

from .. import views
from ..global_context import current
from ..helpers import csp_meta_tag, csp_nonce, dom_id, render_importmap
from ..helpers.formatters import truncate
from ..turbo import turbo_frame, turbo_stream
from ..turbo.tags import TAGS as TURBO_TAGS


def setup(app):
    TEMPLATE_FILTERS: dict[str, t.Any] = {
        "truncate": truncate,
    }

    TEMPLATE_GLOBALS: dict[str, t.Any] = {
        "app": app,
        "current": current,
        "url_for": app.url_for,
        "url_is": app.url_is,
        "url_startswith": app.url_startswith,
        "render_importmap": partial(render_importmap, app),
        "csp_nonce": csp_nonce,
        "csp_meta_tag": csp_meta_tag,
        "dom_id": dom_id,
        "truncate": truncate,
        "frame": turbo_frame,
        "stream": turbo_stream,
        "turbo_frame": turbo_frame,
        "turbo_stream": turbo_stream,
    }

    # The views are compiled to Python modules in `COMPILED_PATH`, one folder
    # per folder of views (`_compiled/views/...`). With DEBUG, a view that
    # changes is compiled again when rendered.
    app.catalog = views.Catalog(
        auto_reload=app.config.DEBUG,
        output=app.root_path.parent / app.config.COMPILED_PATH,
        filters=TEMPLATE_FILTERS,
        tags={**TURBO_TAGS, **(app.config.get("TEMPLATE_TAGS") or {})},
        # The same route and arguments give the same URL while the app
        # runs: the views compute each one once. Not with DEBUG
        # (`auto_reload`), where the URL of an asset changes when it is edited
        pure=("url_for",),
        **TEMPLATE_GLOBALS,
    )
