import typing as t

from ..main import app


if t.TYPE_CHECKING:
    from proper_cli import Cli as _BaseCLI
else:
    _BaseCLI = app.CLI


class AppCLI(_BaseCLI):
    """Custom commands for this application"""
    pass
