import typing as t
from pathlib import Path

from jx import dom_id

from . import formatters
from .dicts import CIMultiDict, DotDict, MultiDict
from .fileops import copy_file
from .html import (
    csp_hash,
    csp_meta_tag,
    csp_nonce,
    importmap_json,
    render_importmap,
)
from .html2text import html2text
from .imports import (
    ImportStringError,
    get_class,
    get_instance,
    import_string,
)
from .logs import TLogger, logger
from .render import (
    add_dependencies,
    add_to_concerns,
    call,
    printf,
    render_blueprint,
    sort_imports,
    sort_imports_in,
)
from .server import show_banner, show_welcome
from .tojson import to_json


__all__ = (
    "formatters",
    "to_json",
    #
    "copy_file",
    #
    "DotDict",
    "CIMultiDict",
    "MultiDict",
    #
    "csp_hash",
    "csp_meta_tag",
    "csp_nonce",
    "dom_id",
    "importmap_json",
    "render_importmap",
    #
    "html2text",
    #
    "ImportStringError",
    "get_class",
    "get_instance",
    "import_string",
    #
    "add_dependencies",
    "add_to_concerns",
    "call",
    "printf",
    "render_blueprint",
    "sort_imports",
    "sort_imports_in",
    #
    "show_banner",
    "show_welcome",
    #
    "TLogger",
    "logger",
    "BLUEPRINTS",
    "make_list",
)


BLUEPRINTS = (Path(__file__).parent.parent / "_blueprints").resolve()


def make_list(value: t.Any) -> list[t.Any]:
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]
