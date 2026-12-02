"""
Proper's views: Jx components compiled to Python functions.

The compiler, jxc, is Free Pascal (`proper/_native/views/`), built with
Proper's native code as `proper/_native/jxc`; this package is the runtime
the modules it generates import (`proper.views.runtime`, `.filters`),
and the catalog that compiles and loads them.
"""

# What `jxc --version` says (`_native/build.py`)
__version__ = "proper"

from .attrs import Attrs
from .catalog import (
    Catalog,
    CompileError,
    Component,
    ComponentNotCompiledError,
    ComponentNotFoundError,
)
from .loop import Loop
from .runtime import (
    InvalidPropType,
    concat,
    escape,
    getattr_,
    getitem,
    has_attr,
)


__all__ = [
    "Catalog",
    "Component",
    "ComponentNotCompiledError",
    "ComponentNotFoundError",
    "CompileError",
    "Attrs",
    "InvalidPropType",
    "Loop",
    "concat",
    "escape",
    "getattr_",
    "getitem",
    "has_attr",
]
