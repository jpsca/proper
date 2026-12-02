"""
Jx Filters.
Invoked from components using the pipe syntax. e.g., `"hello"|capitalize`
"""

import html
import json as _json
import random as _random
import re
import textwrap
import typing as t
from collections import abc
from itertools import groupby as _groupby
from urllib.parse import quote

from .runtime import UNDEFINED, Markup, escape, getattr_, soft_str


FILTER_NAMES = (
    "abs",
    "attr",
    "batch",
    "capitalize",
    "default",
    "dictsort",
    "enumerate",
    "escape",
    "first",
    "forceescape",
    "float",
    "groupby",
    "indent",
    "int",
    "join",
    "join_ae",
    "last",
    "len",
    "list",
    "lower",
    "map",
    "max",
    "min",
    "random",
    "round",
    "range",
    "replace",
    "replace_ae",
    "reverse",
    "safe",
    "slice",
    "sort",
    "str",
    "striptags",
    "sum",
    "title",
    "tojson",
    "trim",
    "truncate",
    "unique",
    "upper",
    "urlencode",
    "wordcount",
    "wordwrap",
    "zip",
)


def _ignore_case(value: t.Any) -> t.Any:
    return value.lower() if isinstance(value, str) else value


def _prepare_attribute_parts(attr):
    if attr is None:
        return []
    if isinstance(attr, str):
        return [int(x) if x.isdigit() else x for x in attr.split(".")]
    return [attr]


def _make_attrgetter(attribute, postprocess=None, default=None):
    """Same as jinja2.filters.make_attrgetter, using getattr_ for lookups."""
    parts = _prepare_attribute_parts(attribute)

    def attrgetter(item):
        for part in parts:
            item = getattr_(item, part, default)
        if postprocess is not None:
            item = postprocess(item)
        return item

    return attrgetter


def _make_multi_attrgetter(attribute, postprocess=None):
    if isinstance(attribute, str):
        split = attribute.split(",")
    else:
        split = [attribute]
    parts = [_prepare_attribute_parts(item) for item in split]

    def attrgetter(item):
        items = [None] * len(parts)
        for i, attribute_part in enumerate(parts):
            item_i = item
            for part in attribute_part:
                item_i = getattr_(item_i, part, None)
            if postprocess is not None:
                item_i = postprocess(item_i)
            items[i] = item_i
        return items

    return attrgetter


# ---------------------------------------------------------------------------


def do_abs(value: t.Any) -> int:
    """Return the absolute value of the given number.

    Arguments:
        value:
            The number to get the absolute value of.

    """
    return abs(value)


def do_attr(value: t.Any, name: t.Any, default: t.Any = None) -> t.Any:
    """Get an attribute or item from an object or a dict, or from each one
    in a list of them.

    ```html+jinja
    {{ user | attr("name") }}
    {{ user | attr("nickname", default="?") }}
    ```

    It is the same as `user.name`, but with a default, and the name can
    be a variable:

    ```html+jinja
    {% for column in ["name", "email", "phone"] %}
      <td>{{ user | attr(column, default="-") }}</td>
    {% endfor %}
    ```

    Use dots to go deeper, in objects and in dicts:

    ```html+jinja
    {{ user | attr("address.city", default="?") }}
    {{ {"address": {"city": "Lima"}} | attr("address.city") }}  {# Lima #}
    ```

    With a list, or anything else you can loop over (a tuple, a query...),
    you get a list with the value of each one:

    ```html+jinja
    Users on this page: {{ users | attr("name", default="?") | join(", ") }}
    Cities: {{ users | attr("address.city") | unique | sort | join(", ") }}
    Total: {{ order.lines | attr("price") | sum }}
    ```

    Arguments:
        value:
            An object, a dict, or a list of them. A string or a dict is
            never treated as a list.
        name:
            The name of the attribute or item to get. Use dots to go
            deeper: `"address.city"`.
        default:
            The value to use where the attribute or item doesn't exist.

    Returns:
        The value, or a list of values if `value` is a list.
    """
    get = _make_attrgetter(name, default=default)
    if isinstance(value, (str, bytes, abc.Mapping)) or not isinstance(value, abc.Iterable):
        return get(value)
    return [get(item) for item in value]


def do_batch(
    value: abc.Iterable[t.Any],
    linecount: int,
    fill_with: t.Any = None,
) -> abc.Generator[list[t.Any], None, None]:
    """
    Batch the given iterable into lists of the specified line count,
    optionally filling the last batch with a specified value.

    ```html+jinja
    <table>
    {%- for row in items | batch(3, '&nbsp;') %}
    <tr>
    {%- for column in row %}
        <td>{{ column }}</td>
    {%- endfor %}
    </tr>
    {%- endfor %}
    </table>
    ```

    Arguments:
        value:
            The iterable to batch.
        linecount:
            The number of items per batch.
        fill_with:
            The value to fill the last batch with if it has fewer items than
            linecount. Defaults to None.

    Yields:
        Lists of items from the iterable, each with length linecount (except
        possibly the last one if fill_with is None).
    """
    tmp = []
    for item in value:
        if len(tmp) == linecount:
            yield tmp
            tmp = []
        tmp.append(item)
    if tmp:
        if fill_with is not None and len(tmp) < linecount:
            tmp += [fill_with] * (linecount - len(tmp))
        yield tmp


def do_capitalize(s: t.Any) -> str:
    """Capitalize the given string.

    Arguments:
        s:
            The string to capitalize.

    """
    return soft_str(s).capitalize()


def do_default(
    value: t.Any,
    default_value: t.Any = "",
    boolean: bool = False,
) -> t.Any:
    """
    Replaces a missing value with the passed default value,
    otherwise the value of the variable:

    ```html+jinja
    {{ data.value | default('value is not defined') }}
    ```

    If you want to use default with variables that evaluate to `False`
    you have to set the `boolean` parameter to `True`:

    ```html+jinja
    {{ '' | default('the string was empty', true) }}
    ```

    Arguments:
        value:
            The value to check for being undefined or falsy.
        default_value:
            The default value to return if the value is undefined or falsy.
        boolean:
            Whether to consider falsy values as missing. Defaults to False.

    """
    if value is UNDEFINED or (boolean and not value):
        return default_value
    return value


def do_dictsort(
    value: dict[t.Any, t.Any],
    case_sensitive: bool = False,
    by: str = "key",
    reverse: bool = False,
) -> list[tuple[t.Any, t.Any]]:
    """
    Sort the given dictionary by key or value, with optional case
    sensitivity and reverse order.

    ```html+jinja
    {# sort the dict by key, case insensitive #}
    {% for key, value in mydict|dictsort %}

    {# sort the dict by key, case insensitive, reverse order #}
    {% for key, value in mydict|dictsort(reverse=true) %}

    {# sort the dict by key, case sensitive #}
    {% for key, value in mydict|dictsort(true) %}

    {# sort the dict by value, case insensitive #}
    {% for key, value in mydict|dictsort(false, 'value') %}
    ```

    Arguments:
        value:
            The dictionary to sort.
        case_sensitive:
            Whether the sorting should be case-sensitive. Defaults to False.
        by:
            Whether to sort by "key" or "value". Defaults to "key".
        reverse:
            Whether to sort in reverse order. Defaults to False.

    Returns:
        A list of tuples representing the sorted dictionary items.
    """
    if by == "key":
        pos = 0
    elif by == "value":
        pos = 1
    else:
        raise ValueError('You can only sort by either "key" or "value"')

    def sort_func(item):
        v = item[pos]
        if not case_sensitive:
            v = _ignore_case(v)
        return v

    return sorted(value.items(), key=sort_func, reverse=reverse)


def do_enumerate(
    value: abc.Iterable[t.Any],
    start: int = 0,
) -> abc.Iterator[tuple[int, t.Any]]:
    """
    Enumerate the given iterable, starting from the specified index.

    Arguments:
        value:
            The iterable to enumerate.
        start:
            The starting index for enumeration. Defaults to 0.

    """
    return enumerate(value, start)


do_escape = escape


def do_first(seq: abc.Iterable[t.Any]) -> t.Any:
    """
    Return the first item of the given iterable, or `None` if it is empty.

    ```html+jinja
    {{ [1, 2, 3] | first }}
    {# =>  1 #}
    ```

    Arguments:
        seq:
            The iterable to take the first item from.

    """
    try:
        return next(iter(seq))
    except StopIteration:
        return None


def do_forceescape(value: t.Any) -> str:
    """Escape even what is already markup.

    Arguments:
        value:
            The value to escape.

    """
    if hasattr(value, "__html__"):
        value = value.__html__()
    return escape(str(value))


def do_float(value: t.Any, default: float = 0.0) -> float:
    """
    Convert the value into a floating point number.
    **If the conversion doesn’t work it will return `0.0`**.
    You can override this default using the `default` parameter.

    ```html+jinja
    {{ "123" | float }}
    {# =>  123.0 #}

    {{ "abc" | float }}
    {# =>  0.0 #}
    ```

    Arguments:
        value:
            The value to convert to a float.
        default:
            The default value to return if conversion fails.
            Defaults to 0.0.

    """
    try:
        return float(value)
    except TypeError, ValueError:
        return default


class _GroupTuple(t.NamedTuple):
    grouper: t.Any
    list: list[t.Any]


def do_groupby(
    value: abc.Iterable[t.Any],
    attribute: str,
    default: t.Any = None,
    case_sensitive: bool = False,
) -> list[_GroupTuple]:
    """
    Group a sequence of objects by an attribute using Python’s
    itertools.groupby().

    The attribute can use dot notation for nested access, like "address.city".
    Unlike Python’s groupby, the values are sorted first so only one group is
    returned for each unique value.

    For example, a list of User objects with a city attribute can be rendered
    in groups. In this example, grouper refers to the city value of the group.

    ```html+jinja
    <ul>{% for city, items in users|groupby("city") %}
    <li>{{ city }}
        <ul>{% for user in items %}
        <li>{{ user.name }}
        {% endfor %}</ul>
    </li>
    {% endfor %}</ul>
    ```

    `groupby` yields namedtuples of `(grouper, list)`, which can be used instead
    of the tuple unpacking above. grouper is the value of the attribute, and list
    is the items with that value.

    ```html+jinja
    <ul>{% for group in users|groupby("city") %}
    <li>{{ group.grouper }}: {{ group.list|join(", ") }}
    {% endfor %}</ul>
    ```

    You can specify a default value to use if an object in the list does not have
    the given attribute.

    ```html+jinja
    <ul>{% for city, items in users|groupby("city", default="NY") %}
    <li>{{ city }}: {{ items|attr("name")|join(", ") }}</li>
    {% endfor %}</ul>
    ```

    Like the `sort` filter, sorting and grouping is case-insensitive by default.
    The key for each group will have the case of the first item in that group of values.
    For example, if a list of users has cities `["CA", "NY", "ca"]`, the `“CA”`
    group will have two values. This can be disabled by passing `case_sensitive=True`.

    Arguments:
        value:
            The iterable of items to group.
        attribute:
            The attribute to group by.
        default:
            The default value to use if the attribute is missing. Defaults to None.
        case_sensitive:
            Whether the grouping should be case-sensitive. Defaults to False.

    """
    expr = _make_attrgetter(
        attribute,
        postprocess=_ignore_case if not case_sensitive else None,
        default=default,
    )
    rv = [
        _GroupTuple(key, list(values))
        for key, values in _groupby(sorted(value, key=expr), expr)
    ]
    if not case_sensitive:
        # the grouper is the first item's original (not lowercased) value
        output_expr = _make_attrgetter(attribute, default=default)
        rv = [_GroupTuple(output_expr(values[0]), values) for _, values in rv]
    return rv


def do_indent(
    s: str | Markup,
    width: int = 4,
    first: bool = False,
    blank: bool = False,
) -> str:
    """
    Indent the given string or markup by a specified width, with options
    for the first line and blank lines.

    Arguments:
        s:
            The string or markup to indent.
        width:
            The number of spaces to use for indentation, or a string to
            use as the indentation. Defaults to 4.
        first:
            Whether to indent the first line. Defaults to False.
        blank:
            Whether to indent blank lines. Defaults to False.

    Returns:
        A copy of the string with each line indented by the specified width.
        The first line and blank lines are not indented by default unless specified.

    """
    if isinstance(width, str):
        indention = width
    else:
        indention = " " * width
    indention = str(indention)

    newline = "\n"
    if isinstance(s, Markup):
        indention = Markup(indention)
        newline = Markup(newline)
    s += newline  # this quirk is necessary for splitlines method
    if blank:
        rv = (newline + indention).join(s.splitlines())
    else:
        lines = s.splitlines()
        rv = lines.pop(0)
        if lines:
            rv += newline + newline.join(
                indention + line if line else line for line in lines
            )
    if first:
        rv = indention + rv
    return rv


def do_int(value: t.Any, default: int = 0, base: int = 10) -> int:
    """
    Convert the given value to an integer.
    **If the conversion doesn’t work it will return `0`**.
    You can override this default using the `default` parameter.

    You can also override the default base (10), which handles input
    with prefixes such as `0b`, `0o` and `0x` for bases 2, 8 and 16
    respectively. The base is ignored for decimal numbers and non-string values.

    ```html+jinja
    {{ "123" | int }}
    {# =>  123 #}

    {{ "abc" | int }}
    {# =>  0 #}

    {{ "abc" | int(base=16) }}
    {# =>  2748 #}

    {{ "0xabc" | int }}
    {# =>  2748 #}
    ```

    Arguments:
        value:
            The value to convert to an integer.
        default:
            The default value to return if conversion fails.
            Defaults to 0.
        base:
            The base to use for conversion if the value is a string.
            Defaults to 10.

    Returns:
        The converted integer, or the default value if conversion fails.
    """
    try:
        if isinstance(value, str):
            return int(value, base)
        return int(value)
    except TypeError, ValueError:
        try:
            return int(float(value))
        except TypeError, ValueError, OverflowError:
            return default


def do_join(
    value: abc.Iterable,
    joiner: str = "",
    attribute: str | None = None,
) -> str:
    """
    Return a string which is the concatenation of the strings
    in the sequence. The separator between elements is an empty
    string per default, you can define it with the optional parameter:

    ```html+jinja
    {{ [1, 2, 3] | join('|') }}
    {# =>  1|2|3 #}

    {{ [1, 2, 3] | join }}
    {# =>  123 #}
    ```

    It is also possible to join certain attributes of an object:

    ```html+jinja
    {{ users |join(', ', attribute='username') }}
    ```

    Arguments:
        value:
            The iterable whose elements are to be joined.
        joiner:
            The string to use as a separator between elements.
            Defaults to an empty string.
        attribute:
            The attribute to use for each element, if applicable.

    """
    if attribute is not None:
        value = map(_make_attrgetter(attribute), value)
    return str(joiner).join(str(x) for x in value)


def do_join_ae(
    value: abc.Iterable,
    joiner: str = "",
    attribute: str | None = None,
) -> str:
    """
    `join` with autoescape, as Jinja's: when an item is markup, the
    others and the separator are escaped and the result is markup.
    """
    if attribute is not None:
        value = map(_make_attrgetter(attribute), value)
    if hasattr(joiner, "__html__"):
        return soft_str(joiner).join(map(soft_str, value))
    value = list(value)
    has_markup = False
    for idx, item in enumerate(value):
        if hasattr(item, "__html__"):
            has_markup = True
        else:
            value[idx] = str(item)
    return (escape(joiner) if has_markup else str(joiner)).join(value)


def do_last(seq: abc.Reversible[t.Any]) -> t.Any:
    """
    Return the last item of the given sequence, or `None` if it is empty.

    ```html+jinja
    {{ [1, 2, 3] | last }}
    {# =>  3 #}
    ```

    It doesn't work with a generator, like the result of `map` or `unique`:
    make it a list first, with the `list` filter.

    Arguments:
        seq:
            The sequence to take the last item from.

    """
    try:
        return next(iter(reversed(seq)))
    except StopIteration:
        return None


def do_len(value: t.Any) -> int:
    """
    Return the length of the given value.

    Arguments:
        value:
            The value whose length is to be determined.

    """
    return len(value)


def do_list(value: abc.Iterable[t.Any]) -> list[t.Any]:
    """
    Convert the given iterable into a list. With a string, the result is
    a list of its characters.

    ```html+jinja
    {{ titles | map("upper") | list }}
    ```

    Arguments:
        value:
            The iterable to convert.

    """
    return list(value)


def do_max(
    value: abc.Iterable,
    case_sensitive: bool = False,
    attribute: str | None = None,
) -> t.Any:
    """
    Return the maximum element from an iterable, optionally considering
    case sensitivity and an attribute.

    Arguments:
        value:
            The iterable from which to find the maximum element.
        case_sensitive:
            Treat upper and lower case strings as distinct.
        attribute:
            The attribute to use for comparison, if applicable.

    """
    key_func = _make_attrgetter(
        attribute, postprocess=_ignore_case if not case_sensitive else None
    )
    return max(value, key=key_func, default=None)


def do_min(
    value: abc.Iterable,
    case_sensitive: bool = False,
    attribute: str | None = None,
) -> t.Any:
    """
    Return the minimum element from an iterable, optionally considering
    case sensitivity and an attribute.

    Arguments:
        value:
            The iterable from which to find the minimum element.
        case_sensitive:
            Treat upper and lower case strings as distinct.
        attribute:
            The attribute to use for comparison, if applicable.

    """
    key_func = _make_attrgetter(
        attribute, postprocess=_ignore_case if not case_sensitive else None
    )
    return min(value, key=key_func, default=None)


def do_random(seq: abc.Sequence) -> t.Any:
    """
    Return a random element from a sequence.

    Arguments:
        seq:
            The sequence from which to choose a random element.

    """
    return _random.choice(seq)


def do_round(value: float, ndigits: int | None = None) -> float:
    """
    Round a floating-point number to a specified number of decimal places.

    Arguments:
        value:
            The number to round.
        ndigits:
            The number of decimal places to round to. If None,
            rounds to the nearest integer.

    """
    return round(value, ndigits)


def do_range(
    start: int,
    stop: int | None = None,
    step: int = 1,
) -> range:
    """
    Return a range object based on the given start, stop, and step values.

    Arguments:
        start:
            The starting value of the range.
        stop:
            The ending value of the range. If None, the range starts from 0.
        step:
            The step size between consecutive values in the range.

    """
    if stop is None:
        start, stop = 0, start
    return range(start, stop, step)


def do_replace(
    s: t.Any,
    old: t.Any,
    new: t.Any,
    count: int | None = None,
) -> str:
    """
    Return a copy of the value with all occurrences of a substring
    replaced with a new one. The first argument is the substring that
    should be replaced, the second is the replacement string.

    If the optional third argument `count` is given, only the first
    count occurrences are replaced:

    ```html+jinja
    {{ "Hello World"|replace("Hello", "Goodbye") }}
    {# =>  Goodbye World #}

    {{ "aaaaargh"|replace("a", "d'oh, ", 2) }}
    {# =>  d'oh, d'oh, aaargh #}
    ```

    Arguments:
        s:
            The string in which to perform the replacement.
        old:
            The substring to be replaced.
        new:
            The substring to replace with.
        count:
            The maximum number of replacements to perform.
            Defaults to replacing all occurrences.

    """
    if count is None:
        count = -1
    return str(s).replace(str(old), str(new), count)


def do_replace_ae(
    s: t.Any,
    old: t.Any,
    new: t.Any,
    count: int | None = None,
) -> str:
    """`replace` with autoescape, as Jinja's: markup in `old` or `new`
    escapes a plain `s` first, so the result is markup."""
    if count is None:
        count = -1
    if (
        hasattr(old, "__html__")
        or hasattr(new, "__html__")
        and not hasattr(s, "__html__")
    ):
        s = escape(s)
    else:
        s = soft_str(s)
    return s.replace(soft_str(old), soft_str(new), count)


def do_reverse(value: abc.Reversible) -> abc.Iterable:
    """
    Reverse an iterable.

    Arguments:
        value:
            The iterable to reverse.

    """
    if isinstance(value, str):
        return value[::-1]
    try:
        return reversed(value)
    except TypeError:
        try:
            rv = list(value)
            rv.reverse()
            return rv
        except TypeError:
            raise TypeError("argument must be iterable") from None


def do_safe(value: t.Any) -> Markup:
    """
    Mark a value as safe HTML, preventing it from being escaped.

    Arguments:
        value:
            The value to mark as safe.

    """
    return Markup(value)


def do_slice(
    value: abc.Iterable,
    slices: int,
    fill_with: t.Any = None,
) -> abc.Generator[list, None, None]:
    """
    Slice an iterator and return a list of lists containing those items.
    Useful if you want to, for example, create a `<div>` containing
    three `<ul>` tags that represent columns:

    ```html+jinja
    <div class="columnwrapper">
    {%- for column in items|slice(3) %}
        <ul class="column-{{ loop.index }}">
        {%- for item in column %}
        <li>{{ item }}</li>
        {%- endfor %}
        </ul>
    {%- endfor %}
    </div>
    ```

    If you pass it a second argument it’s used to fill missing values on
    the last iteration.

    Arguments:
        value:
            The iterable to slice.
        slices:
            The number of slices to create.
        fill_with:
            An optional value to fill in the slices if they are uneven.

    """
    seq = list(value)
    length_ = len(seq)
    items_per_slice = length_ // slices
    slices_with_extra = length_ % slices
    offset = 0
    for slice_number in range(slices):
        start = offset + slice_number * items_per_slice
        if slice_number < slices_with_extra:
            offset += 1
        end = offset + (slice_number + 1) * items_per_slice
        tmp = seq[start:end]
        if fill_with is not None and slice_number >= slices_with_extra:
            tmp.append(fill_with)
        yield tmp


def do_sort(
    value: abc.Iterable,
    reverse: bool = False,
    case_sensitive: bool = False,
    attribute: str | None = None,
) -> list:
    """
    Sort an iterable using Python’s `sorted()`.

    ```html+jinja
    {% for city in cities|sort %}
        ...
    {% endfor %}
    ```

    The sort is stable, it does not change the relative order of
    elements that compare equal. This makes it is possible to chain
    sorts on different attributes and ordering.

    ```html+jinja
    {% for user in users|sort(attribute="name")
        |sort(reverse=true, attribute="age") %}
        ...
    {% endfor %}
    ```

    As a shortcut to chaining when the direction is the same for all
    attributes, pass a comma separate list of attributes.

    ```html+jinja
    {% for user in users|sort(attribute="age,name") %}
        ...
    {% endfor %}
    ```

    Arguments:
        value:
            The iterable to sort.
        reverse:
            Whether to sort in reverse order. Defaults to `False`.
        case_sensitive:
            Whether the sort should be case-sensitive. Defaults to `False`.
        attribute:
            An optional attribute to extract from each item for sorting.

    """
    key_func = _make_multi_attrgetter(
        attribute, postprocess=_ignore_case if not case_sensitive else None
    )
    return sorted(value, key=key_func, reverse=reverse)


def do_str(value: t.Any) -> str:
    """
    Convert an object to a string if it isn’t already.
    This preserves a `Markup` string rather than converting
    it back to a basic string, so it will still be marked as
    safe and won’t be escaped again.

    Arguments:
        value:
            The value to convert to a string.

    """
    return soft_str(value)


rx_striptags = re.compile(r"(<!--.*?-->|<[^>]*>)")


def do_striptags(value: t.Any) -> str:
    """
    Strip HTML tags from a string and unescape HTML entities.

    Arguments:
        value:
            The value from which to strip HTML tags.

    """
    if hasattr(value, "__html__"):
        value = value.__html__()
    value = rx_striptags.sub("", str(value))
    value = html.unescape(value)
    return " ".join(value.split())


def do_sum(
    iterable: abc.Iterable,
    attribute: str | None = None,
    start: int = 0,
) -> int:
    """
    Returns the sum of a sequence of numbers plus the value of
    parameter ‘start’ (which defaults to `0`). When the sequence
    is empty it returns start.

    It is also possible to sum up only certain attributes:

    ```html+jinja
    Total: {{ items|sum(attribute='price') }}
    ```

    Arguments:
        iterable:
            The iterable of items to sum.
        attribute:
            An optional attribute to extract from each item before summing.
        start:
            The starting value for the sum. Defaults to `0`.

    """
    if attribute is not None:
        iterable = map(_make_attrgetter(attribute), iterable)
    return sum(iterable, start)


def do_title(s: str) -> str:
    """
    Convert a string to title case.

    Arguments:
        s:
            The string to convert.

    """
    return "".join(
        [
            item[0].upper() + item[1:].lower()
            for item in _word_beginning_split_re.split(str(s))
            if item
        ]
    )


def do_tojson(value, indent=None) -> str:
    """
    Convert a value to a JSON string, encoding potentially
    unsafe characters for HTML.

    Arguments:
        value:
            The value to convert to JSON.
        indent:
            The indentation level for pretty-printing the JSON.
            Defaults to `None`.

    """
    return Markup(
        _json.dumps(value, indent=indent, sort_keys=True)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("'", "\\u0027")
    )


_word_beginning_split_re = re.compile(r"([-\s({\[<]+)")


def do_trim(value, chars=None) -> str:
    """
    Trim leading and trailing characters from a string.

    Arguments:
        value:
            The string to trim.
        chars:
            The characters to remove from the beginning and end
            of the string. If `None`, whitespace is removed.

    """
    return soft_str(value).strip(chars)


def do_truncate(
    value: str,
    length: int = 255,
    killwords: bool = False,
    end: str = "...",
    leeway: int = 4,
) -> str:
    """Truncate a string to a specified length.

    The length is specified with the second parameter (`length`) which defaults to `255`.
    If the third parameter (`killwords`) is `True` the filter will cut the text at length.
    Otherwise it will discard the last word.

    If the text was in fact truncated it will append an ellipsis sign (`"..."`).
    You can specify a different sign using the fourth (`end`) parameter.

    Strings that only exceed the length by the tolerance margin given in the fifth (`leeway`)
    parameter will not be truncated.

    ```html+jinja
    {{ "foo bar baz qux" | truncate(9) }}
    {# =>  "foo..." #}

    {{ "foo bar baz qux" | truncate(9, True) }}
    {# =>  "foo ba..." #}

    {{ "foo bar baz qux" | truncate(11) }}
    {# =>  "foo bar baz qux" #}

    {{ "foo bar baz qux" | truncate(11, False, '...', 0) }}
    {# =>  "foo bar..." #}
    ```

    Arguments:
        value:
            The string to truncate
        length:
            The maximum length of the returned string,
            including the `end` string if truncation occurs
        killwords:
            Whether to cut the text at length, or discard the last word
        end:
            The string to append if truncation occurs
        leeway:
            The tolerance margin for truncation. Strings that only
            exceed the length by this amount will not be truncated.

    """
    assert length >= len(end), f"expected length >= {len(end)}, got {length}"
    assert leeway >= 0, f"expected leeway >= 0, got {leeway}"

    if len(value) <= length + leeway:
        return value

    if killwords:
        return value[: length - len(end)] + end

    result = value[: length - len(end)].rsplit(" ", 1)[0]
    return result + end


def do_unique(value, case_sensitive=False, attribute=None) -> abc.Iterator:
    """
    Yield unique items from the given iterable.

    ```html+jinja
    {{ ['foo', 'bar', 'foobar', 'FooBar'] | unique }}
    {# =>  ['foo', 'bar', 'foobar'] #}
    ```

    The unique items are yielded in the same order as their first occurrence
    in the iterable passed to the filter.

    Arguments:
        value:
            The iterable to process.
        case_sensitive:
            Whether to consider case when determining uniqueness.
        attribute:
            An optional attribute to use for uniqueness comparison.

    """
    getter = _make_attrgetter(
        attribute, postprocess=_ignore_case if not case_sensitive else None
    )
    seen = set()
    for item in value:
        key = getter(item)
        if key not in seen:
            seen.add(key)
            yield item


def do_lower(s: str) -> str:
    """
    Convert a string to lowercase.

    Arguments:
        s:
            The string to convert.

    """
    return soft_str(s).lower()


def do_upper(s: str) -> str:
    """
    Convert a string to uppercase.

    Arguments:
        s:
            The string to convert.

    """
    return soft_str(s).upper()


def _url_quote(obj: t.Any, charset="utf-8", for_qs=False) -> str:
    if not isinstance(obj, bytes):
        if not isinstance(obj, str):
            obj = str(obj)
        obj = obj.encode(charset)
    safe = b"" if for_qs else b"/"
    rv = quote(obj, safe)
    if for_qs:
        rv = rv.replace("%20", "+")
    return rv


def do_urlencode(value: str | abc.Iterable) -> str:
    """
    URL-encode a string or an iterable of key-value pairs.

    Arguments:
        value:
            The string or iterable to encode.

    """
    if isinstance(value, str) or not isinstance(value, abc.Iterable):
        return _url_quote(value)
    if isinstance(value, dict):
        items_ = value.items()
    else:
        items_ = value
    return "&".join(
        f"{_url_quote(k, for_qs=True)}={_url_quote(v, for_qs=True)}" for k, v in items_
    )


rx_words = re.compile(r"\w+")


def do_wordcount(s) -> int:
    """
    Count the number of words in a string.

    Arguments:
        s:
            The string to count words in.

    """
    return len(rx_words.findall(str(s)))


def do_wordwrap(
    s,
    width=79,
    break_long_words=True,
    wrapstring=None,
    break_on_hyphens=True,
) -> str:
    """
    Wrap a string to a specified width.

    ```html+jinja
    {{ pride_and_prejudice_intro | wordwrap(30) }}
    {# ->
        It is a truth universally ack
        nowledged, that a single man
        in possession of a good fortu
        ne, must be in want of a wife
    #}
    ```

    Arguments:
        s:
            The string to wrap.
        width:
            The maximum line width.
        break_long_words:
            Whether to break long words.
        wrapstring:
            The string to use for line breaks.
        break_on_hyphens:
            Whether to break on hyphens.

    """
    if wrapstring is None:
        wrapstring = "\n"
    return wrapstring.join(
        [
            wrapstring.join(
                textwrap.wrap(
                    line,
                    width=width,
                    expand_tabs=False,
                    replace_whitespace=False,
                    break_long_words=break_long_words,
                    break_on_hyphens=break_on_hyphens,
                )
            )
            for line in s.splitlines()
        ]
    )


def do_zip(*args: abc.Iterable, strict: bool = False) -> abc.Iterator[tuple]:
    """
    Zip multiple iterables together.

    Arguments:
        *args:
            The iterables to zip.
        strict:
            Whether to enforce that all iterables have the same length.

    Returns:
        An iterator of tuples, where the i-th tuple contains
        the i-th element from each of the input iterables.
    """
    return zip(*args, strict=strict)


# ----


def _do_map(
    value: abc.Iterable,
    filter_or_callable: str | abc.Callable,
    args: tuple[t.Any, ...],
    kwargs: dict[str, t.Any],
    valid_filters: dict[str, abc.Callable],
) -> abc.Iterator:
    if value:
        if not isinstance(filter_or_callable, str):
            func = filter_or_callable
        elif filter_or_callable in valid_filters:
            func = valid_filters[filter_or_callable]
        else:
            raise KeyError(f"Unknown filter {filter_or_callable!r}")
        for item in value:
            yield func(item, *args, **kwargs)


def do_map(
    value: abc.Iterable,
    filter_or_callable: str | abc.Callable,
    *args,
    **kwargs,
) -> abc.Iterator:
    """
    Apply a filter to each item of a list, or of anything else you can
    loop over.

    Pass the name of the filter, and its arguments after it:

    ```html+jinja
    {{ titles | map("upper") | join(", ") }}
    {{ prices | map("round", 2) | join(", ") }}
    ```

    Instead of the name of a filter you can pass a function, or anything
    else you can call, that the component has: a global or one of its
    arguments. Each item is its first argument.

    ```html+jinja
    {# def format_price #}
    {{ prices | map(format_price) | join(", ") }}
    ```

    To get an attribute of each item, use the `attr` filter instead:
    `users | attr("name")`.

    Arguments:
        value:
            The list to go over.
        filter_or_callable:
            The name of a filter, or something you can call.
        *args:
            More positional arguments for the filter or callable.
        **kwargs:
            Keyword arguments for the filter or callable.

    Returns:
        An iterator with the result for each item.
    """
    return _do_map(value, filter_or_callable, args, kwargs, FILTERS)


def bound_to(valid_filters: dict) -> dict:
    """
    The module's own are bound to the builtin filters; a catalog with custom filters
    binds its own set (see environment.py).
    """

    def do_map(
        value: abc.Iterable,
        filter_or_callable: str | abc.Callable,
        *args,
        **kwargs,
    ) -> abc.Iterator:
        """`map`, with the filters of a catalog."""
        return _do_map(value, filter_or_callable, args, kwargs, valid_filters)

    return {"map": do_map}


# ----


FILTERS = {name: globals()[f"do_{name}"] for name in FILTER_NAMES}
FILTERS["e"] = do_escape
FILTERS["s"] = do_safe
FILTERS_AE = {**FILTERS, "join": do_join_ae, "replace": do_replace_ae}
