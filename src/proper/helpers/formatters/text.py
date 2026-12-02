import typing as t

import babel.lists as babel_lists

from .http import format_locale


if t.TYPE_CHECKING:
    from collections.abc import Sequence


def format_list(
    lst: "Sequence[str]",
    *,
    style: t.Literal[
        "standard",
        "standard-short",
        "or",
        "or-short",
        "unit",
        "unit-short",
        "unit-narrow",
    ] = "standard",
    locale: str = "en",
) -> "Sequence[str]":
    """A locale-aware version of the `join` filter.

    ```python
    format_list(['apples', 'oranges', 'pears'], locale='en')
    # => 'apples, oranges, and pears'

    format_list(['apples', 'oranges', 'pears'], locale='zh')
    # => 'apples、oranges和pears'

    format_list(['omena', 'peruna', 'aplari'], style='or', locale='fi')
    # => 'omena, peruna tai aplari'
    ```

    or, as a filter in a template:

    ```html+jinja
    {{ ['apples', 'oranges', 'pears'] | format_list(locale='en') }}
    {# =>  'apples, oranges, and pears' #}

    {{ ['apples', 'oranges', 'pears'] | format_list(locale='zh') }}
    {# =>  'apples、oranges和pears' #}

    {{ ['omena', 'peruna', 'aplari'] | format_list(style='or', locale='fi') }}
    {# =>  'omena, peruna tai aplari' #}
    ```

    Not all styles are necessarily available in all locales.
    The function will attempt to fall back to replacement styles according to the rules
    set forth in the CLDR root XML file, and raise a ValueError if no suitable replacement
    can be found.

    Avaliable styles
    ([from the Unicode TR35-49 spec](https://www.unicode.org/reports/tr35/tr35-49/tr35-general.html#ListPatterns)):

    `standard`
    : A typical 'and' list for arbitrary placeholders. eg. "January, February, and March"

    `standard-short`
    : A short version of an 'and' list, suitable for use with short or abbreviated placeholder values. eg. "Jan., Feb., and Mar."

    `or`
    : A typical 'or' list for arbitrary placeholders. eg. "January, February, or March"

    `or-short`
    : A short version of an 'or' list. eg. "Jan., Feb., or Mar."

    `unit`
    : A list suitable for wide units. eg. "3 feet, 7 inches"

    `unit-short`
    : A list suitable for short units eg. "3 ft, 7 in"

    `unit-narrow`
    : A list suitable for narrow units, where space on the screen is very limited. eg. "3′ 7″"

    Not all styles are necessarily available in all locales.

    Arguments:
        lst:
            A sequence of items to format in to a list
        style:
            The style to format the list with.
        locale:
            Force the locale to use for formatting.

    """
    return babel_lists.format_list(
        lst,
        style=style,
        locale=format_locale(locale) if locale else None,
    )
