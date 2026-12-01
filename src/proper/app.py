import copy
import datetime
import functools
import json
import logging
import os
import threading
import time
import types
import typing as t
from importlib import import_module
from pathlib import Path

from . import _native, pipeline, status, tools, views
from .channels import BaseCable
from .cli.app_cli import get_cli
from .compile import install
from .core.app_wsgi import AppWsgi
from .core.config import load_config
from .core.error_handlers import (
    debug_error_handler,
    debug_not_found_handler,
    fallback_error_handler,
    fallback_forbidden_handler,
    fallback_not_found_handler,
)
from .core.request import Request
from .core.response import Response
from .errors import MatchNotFound, MethodNotAllowed
from .global_context import current
from .helpers import DotDict, csp_hash, importmap_json, logger, to_json
from .helpers.logs import LOG_LEVELS, setup_logging
from .models.migrations import pending_migrations
from .router import Route, Router
from .storage import attachment_for
from .types import (
    THandler,
)


if t.TYPE_CHECKING:
    from collections.abc import Callable

    import peewee as pw
    from huey import Huey
    from proper_cli import Cli

    from .auth import Auth
    from .cache import BaseCache
    from .debug_toolbar import Toolbar
    from .emails import BaseMailer
    from .i18n import I18n
    from .pipeline import TrustedHosts
    from .storage import _Attachment
    from .tools.mailer import Mailers


__all__ = ("App",)

# Why `App.loads` refuses a token, for the log
_REJECTED = {
    _native.BAD_SIGNATURE: "BadSignature",
    _native.EXPIRED: "SignatureExpired",
    _native.MALFORMED: "BadData",
}


def _call_around(hook, call_next, request, response):
    """One link of the `around_request` chain."""
    return hook(request, response, call_next)


def _default_max_threads() -> int:
    """Python's own default for a `ThreadPoolExecutor`."""
    return min(32, (os.process_cpu_count() or 1) + 4)


class App(AppWsgi):
    """
    A Proper app core.

    Arguments:
        import_name:
            The name of the application package. Eg.: `foobar.web`.
        config:
            Optional dict-like with the config.

    """

    # A list of functions that are called if a request
    # raises an exception
    _on_error: tuple[THandler, ...] = ()

    # A list of functions that are all *always* called at the end of a request,
    # even if an exception was raised before.
    _on_teardown: tuple[THandler, ...] = ()

    # A list of functions that wrap the whole run of a request, and the
    # chain made of them, built once when they are added.
    _around_request: tuple[THandler, ...] = ()
    _wrapped_pipeline: "Callable[[Request, Response], Response] | None" = None
    # The last import map hashed, and its hash (see `importmap_csp_hash`)
    _importmap_csp_hash: tuple[str, str] = ("", "")
    # The hosts the app answers to (see `pipeline.host_is_trusted`)
    _trusted_hosts: "TrustedHosts | None" = None

    name: str
    root_path: Path
    views_path: Path
    config_path: Path
    assets_path: Path
    locales_path: Path
    storage_path: Path

    router: Router
    config: DotDict
    CLI: "type[Cli]"
    # The signing of `dumps` and `loads`, per salt
    _signings: "dict[str | None, _native.Signing]"
    catalog: views.Catalog

    pipeline: tuple[types.FunctionType, ...] = (
        pipeline.check_host,
        pipeline.head_to_get,
        pipeline.method_override,
        pipeline.match,
        pipeline.redirect,
        pipeline.copy_session,
        pipeline.dispatch,
        pipeline.update_session_cookie,
    )

    tools: tuple[types.ModuleType, ...] = (
        tools.catalog,
        tools.cable,
        tools.db,
        tools.queue,
        tools.cache,
        tools.mailer,
        tools.i18n,
        tools.auth,
        tools.storage,
    )

    #: The debug toolbar, after `install_debug_toolbar()`
    debug_toolbar: "Toolbar | None" = None

    db: "dict[str, pw.Database]"
    queue: "Huey"
    cache: "BaseCache"
    mailer: "BaseMailer"
    mailers: "Mailers"
    auth: "Auth"
    i18n: "I18n | None"
    cable: BaseCable

    request_cls: type[Request] = Request
    response_cls: type[Response] = Response

    max_threads: int

    def __init__(
        self,
        import_name: str,
        config: dict[str, t.Any] | type | types.ModuleType | None = None,
    ) -> None:
        self.env = os.getenv("APP_ENV", "dev")
        self.import_name = import_name
        self.config = load_config(config or {})
        # Every `logger.debug` call builds a full record when the level lets
        # it through, handlers or not, so the "debug" level costs time on the
        # request path.
        logger.setLevel(LOG_LEVELS[self.config.LOG_LEVEL])
        setup_logging(self.config.LOG_FORMAT)
        self.max_threads = self.config.MAX_THREADS or _default_max_threads()
        self._attachment_class_cache: "dict[type, type[_Attachment]]" = {}
        self._attachment_lock = threading.Lock()
        self._setup_paths(import_name)
        self.router = Router()
        self.CLI = get_cli(self)
        self._setup_signing()

        for tool_module in self.tools:
            tool_module.setup(self)

        # An app without views (an API) has no folder for them.
        if self.views_path.is_dir():
            self.catalog.add_folder(self.views_path)

        current.app = self

    @property
    def routes(self) -> list[Route]:
        return self.router._routes

    @property
    def debug(self) -> bool:
        return self.config.DEBUG

    @property
    def importmap_csp_hash(self) -> str:
        """The source that allows the script of `render_importmap()` in a
        `Content-Security-Policy`: `'sha256-...'`, with its quotes, to put
        in `script-src`. It changes when the import map does, a
        fingerprinted URL of an asset included."""
        text = importmap_json(self)
        cached_text, cached_hash = self._importmap_csp_hash
        if text != cached_text:
            cached_hash = csp_hash(text)
            self._importmap_csp_hash = (text, cached_hash)
        return cached_hash

    @debug.setter
    def debug(self, value: bool) -> None:
        value = bool(value)
        self.config.DEBUG = value
        self.router.debug = value
        self.catalog.auto_reload = value

    def lower(self) -> None:
        """Take now every decision about dispatching that does not depend on
        the request, and compile every view (see `proper.compile`). Raises
        `LoweringError` for a callback that names a method its controller
        does not have, and, outside of debug mode, `proper.views.CompileError`
        listing every view that does not compile; in debug mode those errors
        are logged, and each shows when its view is rendered."""
        install(self, strict=not self.config.DEBUG)

    def has_migrations_pending(self) -> bool:
        """Whether a database has migrations in `db/<name>/` that were not
        applied to it (see `pending_migrations`)."""
        return bool(pending_migrations(self))

    def url_for(
        self,
        _name: str,
        /,
        object: t.Any = None,
        *,
        _anchor: str = "",
        _full: bool = False,
        **kw,
    ) -> str:
        """Proxy for `self.router.url_for()`."""
        return self.router.url_for(_name, object, _anchor=_anchor, _full=_full, **kw)

    def url_is(
        self,
        _name: str,
        /,
        object: t.Any = None,
        *,
        curr_url: str = "",
        **kw,
    ) -> bool:
        """Proxy for `self.router.url_is()`."""
        return self.router.url_is(_name, object, curr_url=curr_url, **kw)

    def url_startswith(
        self,
        _name: str,
        /,
        object: t.Any = None,
        *,
        curr_url: str = "",
        **kw,
    ) -> bool:
        """Proxy for `self.router.url_startswith()`."""
        return self.router.url_startswith(_name, object, curr_url=curr_url, **kw)

    def dumps(self, obj: t.Any, salt: str | None = None, *, timed: bool = True) -> str:
        """Returns a signed string serialized with the internal
        serializer, using the newest secret key: the last one in
        `SECRET_KEYS`. `loads` accepts every key in the list, so a new key
        goes at the end and the oldest can be dropped later.

        With `timed=False` the token carries no timestamp, so it is
        deterministic (same input, same token) and can never expire. Read it
        back with `loads(..., timed=False)`.

        The tokens are those of itsdangerous' `URLSafeTimedSerializer` (and
        `URLSafeSerializer`, untimed) with HMAC-SHA256 key derivation: the
        JSON, compressed with zlib when that makes it shorter, in URL-safe
        base64, then the timestamp and the signature. Python makes the JSON;
        the native code (`proper._native`), the rest.
        """
        payload = to_json(obj).encode()
        return (
            self._signing(salt)
            .sign_json(payload, int(time.time()) if timed else None)
            .decode()
        )

    def loads(
        self,
        value: str | bytes,
        *,
        max_age: int | None = None,
        return_timestamp: bool = False,
        salt: str | None = None,
        timed: bool = True,
    ) -> t.Any:
        """Reverse of `dumps`. Tries decoding the value with
        every secret key, in order, and returns `None` if the
        signature is outdated or not valid for any of the keys, or if
        the signed value or its timestamp can't be decoded.

        If `return_timestamp` is `True` this method will return a tuple
        `(value, timestamp)`, with the timestamp as a timezone-aware
        `datetime.datetime` in UTC.

        Use `timed=False` for values made with `dumps(..., timed=False)`.
        The two kinds are not interchangeable: each one rejects the other's
        tokens. `max_age` and `return_timestamp` need a timestamp, so they
        can't be combined with `timed=False`.
        """
        if not timed and (max_age is not None or return_timestamp):
            raise ValueError("Untimed values have no timestamp to check or return")
        token = value.encode() if isinstance(value, str) else value
        try:
            data, signed_at = self._signing(salt).unsign(
                token,
                timed=timed,
                now=int(time.time()),
                # A negative one refuses every token, below
                max_age=None if max_age is None or max_age < 0 else int(max_age),
            )
            obj = json.loads(data.decode())
        except _native.Rejected as rejected:
            logger.debug("%s %s...", _REJECTED[rejected.code], str(value)[:10])
            return None
        except ValueError:  # not UTF-8, or not JSON
            logger.debug("BadData %s...", str(value)[:10])
            return None
        if max_age is not None and max_age < 0:
            logger.debug("SignatureExpired %s...", str(value)[:10])
            return None
        if return_timestamp:
            return obj, datetime.datetime.fromtimestamp(signed_at, tz=datetime.UTC)
        return obj

    def _signing(self, salt: str | None) -> "_native.Signing":
        """The signing of `salt` (the app's namespace when `None`), with
        every secret key: made once per salt."""
        signing = self._signings.get(salt)
        if signing is None:
            signing = self._signings[salt] = _native.Signing(
                [
                    key.encode() if isinstance(key, str) else key
                    for key in self.config.SECRET_KEYS
                ],
                (self._namespace if salt is None else salt).encode(),
            )
        return signing

    def on_error(self, func: THandler) -> THandler:
        """Decorator to add a function that runs if a request
        raises an exception."""
        self._on_error = self._on_error + (func,)
        return func

    def on_teardown(self, func: THandler) -> THandler:
        """Decorator to add a function that *always* run at the end of
        a request, even if an exception was raised before."""
        self._on_teardown = self._on_teardown + (func,)
        return func

    def around_request(self, func: THandler) -> THandler:
        """Decorator to add a function that wraps the whole run of a request.

        It is called as `func(request, response, call_next)` and must return
        a response, normally the one from `call_next(request, response)`.
        Use it to do something before and after every request, like timing
        it or reporting it to a monitoring service.

        ```python
        @app.around_request
        def timer(request, response, call_next):
            start = time.perf_counter()
            response = call_next(request, response)
            print(request.path, time.perf_counter() - start)
            return response
        ```

        If the request failed, `response.error` has the exception, even
        when the app already showed an error page for it.

        The first function added is the outermost one.
        """
        self._around_request = self._around_request + (func,)
        call_next = self._run_pipeline_steps
        for hook in reversed(self._around_request):
            call_next = functools.partial(_call_around, hook, call_next)
        self._wrapped_pipeline = call_next
        return func

    def install_debug_toolbar(self) -> "Toolbar":
        """Record what each request does (route, timings, SQL queries,
        calls to the cache, rendered views, log lines) and add a bar with a
        summary to the HTML pages. The pages of the toolbar are served at
        `/__debug__`. For development only:

        ```python
        if app.config.DEBUG:
            app.install_debug_toolbar()
        ```

        Returns the toolbar, also kept in `app.debug_toolbar`. Calling it
        again returns the same one.
        """
        # Here, because the toolbar imports `proper`
        from .debug_toolbar import DebugToolbarController, Toolbar

        if self.debug_toolbar is None:
            toolbar = Toolbar(self)
            toolbar.install()
            DebugToolbarController.connect(self.router)
            self.debug_toolbar = toolbar
        return self.debug_toolbar

    def attachment_for(self, base_model_cls: type) -> "type[_Attachment]":
        """Build an Attachment model subclass of `base_model_cls`.

        Used by the storage addon's seed `models/attachment.py`:

        ```python
        class Attachment(app.attachment_for(BaseModel)):
            ...
        ```

        The returned class carries all of the storage behavior (URLs, signed
        tokens, variants, purge, lookups) while inheriting `_meta.database`
        from `base_model_cls` - no separate `Meta` declaration needed on the
        consumer's class. Its `Reference` attribute is the model of the
        records that embed each attachment in a rich text field; the app
        exports it too, so `proper db create` makes its table.

        Calls are memoized per-`(app, base_model_cls)` so repeated invocations
        return the same class. This keeps `VARIANTS_ENABLED_FOR` and the
        service-instance cache stable, and prevents accidentally creating
        duplicate peewee model classes for the same `attachment` table.
        """
        # Requests run in threads, so two first calls for the same model can
        # overlap; without the lock each would build its own class and one of
        # them would end up with a duplicate peewee model for the same table.
        with self._attachment_lock:
            cls = self._attachment_class_cache.get(base_model_cls)
            if cls is None:
                cls = attachment_for(
                    base_model_cls,
                    app=self,
                    default_service_name=self.config.get("STORAGE", ""),
                )
                self._attachment_class_cache[base_model_cls] = cls
            return cls

    # ---- Private ----

    def _setup_paths(self, import_name: str) -> None:
        module = import_module(import_name)
        module_file = module.__file__
        if not module_file:
            raise ValueError(f"Cannot determine file path for module {import_name!r}")
        path = Path(module_file)
        if path.is_file():
            path = path.parent
        self.root_path = path.resolve()
        self.name = self.root_path.stem

        self.views_path = self.root_path / "views"
        self.config_path = self.root_path / "config"
        self.assets_path = self.root_path.parent / "assets"
        self.locales_path = self.config_path / "locales"
        self.storage_path = self.root_path.parent / "storage"

    def _setup_signing(self, namespace: str = "") -> None:
        """Forget the keys of `dumps` and `loads`: they are derived again
        from `SECRET_KEYS`, as they are now. `namespace` is the salt of
        `dumps` and `loads` without one."""
        self._namespace = namespace
        self._signings = {}

    def _with_db(self, work, *, on_error=None) -> None:
        """Run `work()` with DB connections, error/teardown hooks, and cleanup.

        If `on_error` is provided, it is called with the exception when `work()`
        raises. If it is not provided, the exception propagates.

        If `on_error` itself raises (or a teardown hook raises), the DB is
        rolled back and the exception propagates to the caller.

        DB connections are always closed in the finally block.
        """
        try:
            try:
                self._dbs_connect()
                return work()
            except Exception as error:
                logger.debug(
                    "Error: %s: %s",
                    type(error).__name__,
                    error,
                )
                for func in self._on_error:
                    func()
                if on_error:
                    on_error(error)
                else:
                    raise
            finally:
                for func in self._on_teardown:
                    func()
        except Exception as error:
            logger.exception(
                "Unhandled error: %s: %s",
                type(error).__name__,
                error,
            )
            self._dbs_rollback()
            raise
        finally:
            self._dbs_close()

    def _run_pipeline(self, request, response) -> Response:
        wrapped = self._wrapped_pipeline
        if wrapped is None:
            return self._run_pipeline_steps(request, response)
        return wrapped(request, response)

    def _run_pipeline_steps(self, request, response) -> Response:
        # Asked once here rather than on every step: each check is cheap,
        # but there are several per request.
        debug = logger.isEnabledFor(logging.DEBUG)

        def work():
            if response.error:
                raise response.error
            try:
                for func in self.pipeline:
                    if debug:
                        logger.debug(
                            "[pipeline] %s %s -> %s",
                            request.request_method,
                            request.path,
                            func.__name__,
                        )
                    early_response = func(request, response)
                    if early_response is not None:
                        if debug:
                            logger.debug(
                                "[pipeline] %s returned early response",
                                func.__name__,
                            )
                        return early_response
            except Exception as error:
                # Set before the `on_error` hooks run, so they can read it.
                response.error = error
                raise

        def on_error(error):
            self._handle_app_error(request, response)

        try:
            early_response = self._with_db(work, on_error=on_error)
            if early_response is not None:
                return early_response
        except Exception as error:
            response.error = error
            self._default_error_handler(request, response)

        return response

    def _handle_app_error(self, request, response) -> None:
        """Call the registered exception handler if exists or the fallback
        handlers if there isn't one for this error.

        When handlers for several of the error's classes are registered, the
        one for the closest class in the error's hierarchy wins, whatever
        the registration order.
        """
        logger.error(
            "❌ %s: %s",
            type(response.error).__name__,
            response.error,
        )

        # Do not call the custom error handlers while in DEBUG
        # Otherwise you would never see the debug pages.
        if not self.config.DEBUG:
            error_handlers = self.router.error_handlers
            if error_handlers:
                # The most specific handler wins, as with `except` clauses:
                # walk the error's class hierarchy, from its own class up,
                # and use the first class with a handler.
                for error_cls in type(response.error).__mro__:
                    handler = error_handlers.get(error_cls)
                    if handler is not None:
                        self._custom_error_handler(handler, request, response)
                        return

        self._default_error_handler(request, response)

    def _default_error_handler(self, request, response) -> None:
        if self.config.DEBUG:
            self._default_error_handler_debug(request, response)
        elif self.config.CATCH_ALL_ERRORS:
            self._default_error_handler_production(response)
        else:
            raise response.error

    def _default_error_handler_debug(self, request, response) -> None:
        if isinstance(response.error, (MatchNotFound, MethodNotAllowed)):
            debug_not_found_handler(self, request, response)
        else:
            debug_error_handler(self, request, response)

    def _default_error_handler_production(self, response) -> None:
        if response.status in (status.not_found, status.gone):
            fallback_not_found_handler(response)
        elif response.status == status.forbidden:
            fallback_forbidden_handler(response)
        else:
            fallback_error_handler(response)

    def _custom_error_handler(self, handler, request, response) -> None:
        # `matched_route` is the registered Route object shared by every request,
        # so it must not be mutated: dispatch through a copy that points at the
        # handler instead. The handler runs on the class that defines it, not
        # on the controller of a resource route, so the copy forgets that one.
        if request.matched_route:
            request.matched_route = copy.copy(request.matched_route)
            request.matched_route._controller = None
            request.matched_route.to = handler
        else:
            request.matched_route = Route(method="", path="", to=handler)
        request.matched_params = {}
        pipeline.dispatch(request, response)

    def _dbs_op(self, op: str, *, when_closed: bool = False) -> None:
        for db in self.db.values():
            if db and not db.autoconnect and db.is_closed() == when_closed:
                getattr(db, op)()

    def _dbs_connect(self) -> None:
        self._dbs_op("connect", when_closed=True)

    def _dbs_close(self) -> None:
        self._dbs_op("close")

    def _dbs_rollback(self) -> None:
        self._dbs_op("rollback")
