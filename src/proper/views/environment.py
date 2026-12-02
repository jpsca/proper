"""
Views runtime: the filters a catalog renders with.

The generated code looks filters up by name, in the dict it finds in
`_globals` under `__views_filters__` (or `__views_filters_ae__` for
components compiled with autoescape), or in the builtin ones. A catalog
with custom filters builds its dicts here.
"""

import typing as t

from .filters import FILTERS, FILTERS_AE, bound_to


FILTERS_KEY = "__views_filters__"
FILTERS_AE_KEY = "__views_filters_ae__"


def build(
    filters: "dict[str, t.Callable] | None" = None,
) -> "tuple[dict[str, t.Callable], dict[str, t.Callable]]":
    """
    The builtin filters plus the custom ones, which win on a name clash (as
    in Jx, a custom filter can replace a builtin one).

    Returns the filters, and the filters for components compiled with
    autoescape.
    """
    filters = dict(filters or {})
    for name, value in filters.items():
        if not callable(value):
            raise TypeError(f"{name!r} is not callable")

    all_filters = {**FILTERS, **filters}
    ae_filters = {**FILTERS_AE, **filters}

    for table in (all_filters, ae_filters):
        table.update(bound_to(table))

    return all_filters, ae_filters
