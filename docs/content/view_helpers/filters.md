---
title: Filters
section: View Helpers
description:
number_headers: true
---

# Filters

These are invoked with the pipe (`|`) syntax, for example:

```html+jinja
{{ "hello" | capitalize }}
{{ [1, 2, 3]|join('|') }}
```

## Text

### capitalize

Capitalize a value. The first character will be uppercase, all others lowercase.

### escape

Replace the characters `&`, `<`, `>`, `'`, and `"` in the string with HTML-safe sequences. Use this if you need to display text that might contain such characters in HTML.

If the object has an `__html__` method, it is called and the return value is assumed to already be safe for HTML.

### indent

::: api proper.views.filters.do_indent
:show_name: false
:::

### replace

::: api proper.views.filters.do_replace
:show_name: false
:::

### safe

Mark a value as safe HTML, preventing it from being escaped.

### str

Convert an object to a string if it isn’t already.
  This preserves a `Markup` string rather than converting
  it back to a basic string, so it will still be marked as
  safe and won’t be escaped again.

### striptags

Strip HTML tags from a string and unescape HTML entities.

### title

Convert a string to title case.

### tojson

::: api proper.views.filters.do_tojson
:show_name: false
:::

### trim

Trim leading and trailing characters from a string.

### truncate

::: api proper.views.filters.do_truncate
:show_name: false
:::

### lower

Convert a string to lowercase.

### upper

Convert a string to uppercase.

### urlencode

URL-encode a string or an iterable of key-value pairs.

### wordcount

Count the number of words in a string.

### wordwrap

::: api proper.views.filters.do_wordwrap
:show_name: false
:::

---

## Numbers

### abs

Return the absolute value of the argument.

### float

::: api proper.views.filters.do_float
:show_name: false
:::

### int

::: api proper.views.filters.do_int
:show_name: false
:::

### max

::: api proper.views.filters.do_max
:show_name: false
:::

### min

::: api proper.views.filters.do_min
:show_name: false
:::

### round

::: api proper.views.filters.do_round
:show_name: false
:::

### range

::: api proper.views.filters.do_range
:show_name: false
:::

### sum

::: api proper.views.filters.do_sum
:show_name: false
:::

---

## Objects & Collections

### attr

::: api proper.views.filters.do_attr
:show_name: false
:::

### batch

::: api proper.views.filters.do_batch
:show_name: false
:::

### default

::: api proper.views.filters.do_default
:show_name: false
:::

### dictsort

::: api proper.views.filters.do_dictsort
:show_name: false
:::

### enumerate

Enumerate a given iterable, starting from the specified index.

### first

Return the first item of the given iterable, or `None` if it is empty.

```html+jinja
{{ [1, 2, 3] | first }}
{# =>  1 #}
```

### groupby

::: api proper.views.filters.do_groupby
:show_name: false
:::

### join

::: api proper.views.filters.do_join
:show_name: false
:::

### last

::: api proper.views.filters.do_last
:show_name: false
:::

### len

Return the length of the given value.

### list

::: api proper.views.filters.do_list
:show_name: false
:::

### map

Applies a filter to each item of a list, or of anything else you can loop over.
Pass the name of the filter, and its arguments after it:

```html+jinja
{{ titles | map("upper") | join(", ") }}
{{ prices | map("round", 2) | join(", ") }}
```

Instead of the name of a filter you can pass a function, or anything else
you can call, that the component has: a global or one of its arguments.
Each item is its first argument.

```html+jinja
{# def format_price #}
{{ prices | map(format_price) | join(", ") }}
```

To get an attribute of each item, use the [`attr`](#attr) filter instead:
`users | attr("name")`.

### random

Return a random item from the sequence.

### reverse

Reverse an iterable.

### slice

::: api proper.views.filters.do_slice
:show_name: false
:::

### sort

::: api proper.views.filters.do_sort
:show_name: false
:::

### unique

::: api proper.views.filters.do_unique
:show_name: false
:::

### zip

::: api proper.views.filters.do_zip
:show_name: false
:::

