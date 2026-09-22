"""Login page object: exact CSS + click/char-by-char input."""

from __future__ import annotations

import time
from typing import Any, Optional

FORM_CSS = "form.el-form.el-form--large.el-form--label-right"
USER_CSS = (
    'input.el-input__inner[type="text"]'
    '[placeholder="请输入账号/证件号/手机号"]'
)
PWD_CSS = 'input.el-input__inner[type="password"]'
LOGIN_BTN_CSS = "button.el-button.el-button--primary.el-button--large.w-full"


def _is_scope(obj: Any) -> bool:
    """True when ``obj`` looks like a DrissionPage page/element (has ``.ele()``)."""
    try:
        return callable(getattr(obj, "ele", None))
    except Exception:  # noqa: BLE001 — NoneElement raises on attribute access
        return False


def _resolve_page(gateway_or_page: Any) -> Any:
    """Return the DrissionPage scope to query.

    Accepts a page/element (returned as-is) or a gateway exposing ``tab``.

    Careful: a DrissionPage page is itself callable (``page(locator)``), so
    ``callable(tab)`` is *not* a reliable "it is an accessor method" test —
    calling ``tab()`` on a page raises
    ``TypeError: __call__() missing 1 required positional argument: 'locator'``.
    Only invoke ``tab`` when it is not already a usable scope.
    """
    if gateway_or_page is None or _is_scope(gateway_or_page):
        return gateway_or_page
    try:
        tab = getattr(gateway_or_page, "tab", None)
    except Exception:  # noqa: BLE001
        return gateway_or_page
    if tab is None or tab is gateway_or_page:
        return gateway_or_page
    if _is_scope(tab):  # property already handed back a page
        return tab
    if callable(tab):  # plain accessor method: gateway.tab()
        return tab()
    return tab


def _find(root: Any, css: str, timeout: float = 0) -> Any:
    """Find one element under ``root``; return it, else ``None``.

    ``root`` is a DrissionPage page or element. ``ele()`` itself waits
    intelligently for the element to reach the DOM, so ``timeout`` is passed
    straight through (DrissionPage signature:
    ``ele(locator, index=1, timeout=None)``).
    """
    locator = css if css.startswith("css:") else f"css:{css}"
    ele = root.ele(locator, index=1, timeout=timeout if timeout else None)
    return ele if ele else None  # NoneElement is falsy -> normalise to None


def _type_char_by_char(ele: Any, text: str) -> None:
    for ch in text:
        try:
            ele.input(ch, clear=False)
        except TypeError:
            ele.input(ch)


class LoginPage:
    FORM_CSS = FORM_CSS
    USER_CSS = USER_CSS
    PWD_CSS = PWD_CSS
    LOGIN_BTN_CSS = LOGIN_BTN_CSS

    def __init__(self, gateway_or_page: Any) -> None:
        self._source = gateway_or_page
        self._form: Optional[Any] = None

    @property
    def _page(self) -> Any:
        return _resolve_page(self._source)

    @property
    def form(self) -> Optional[Any]:
        return self._form

    def _wait_loaded(self, page: Any, deadline: float) -> None:
        """Best effort: let DrissionPage's own wait watch the DOM for us."""
        wait = getattr(page, "wait", None)
        loader = getattr(wait, "eles_loaded", None) if wait is not None else None
        if not callable(loader):
            return
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return
        locators = [
            f"css:{css}"
            for css in (self.FORM_CSS, self.USER_CSS, self.PWD_CSS, self.LOGIN_BTN_CSS)
        ]
        try:
            loader(locators, timeout=remaining, any_one=False, raise_err=False)
        except Exception:  # noqa: BLE001 — fake scopes / transient CDP errors
            pass

    def wait_ready(self, timeout: float = 10.0) -> Any:
        """Block until the login form and its three controls are in the DOM.

        Returns the form element and caches it for :meth:`lock_form`.

        Raises ``TimeoutError`` when nothing shows up in time. A broken scope
        (no page attached, wrong object) raises immediately instead of being
        retried until the timeout — a wait loop must never hide a code bug.
        """
        timeout = max(0.0, float(timeout))
        page = self._page  # resolved once, outside the retry loop -> fail fast
        if not _is_scope(page):
            raise RuntimeError(
                "browser page not ready: expected a DrissionPage page/tab "
                f"with .ele(), got {type(page).__name__!r} "
                "(call gateway.open() before wait_ready())"
            )

        deadline = time.monotonic() + timeout
        self._wait_loaded(page, deadline)

        last_err: Optional[BaseException] = None
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                detail = (
                    f"{type(last_err).__name__}: {last_err}"
                    if last_err is not None
                    else f"{self.FORM_CSS} (+ account/password/button) not in DOM"
                )
                raise TimeoutError(f"login form not ready within {timeout}s: {detail}")
            slice_s = min(remaining, 0.5)
            try:
                form = _find(page, self.FORM_CSS, timeout=slice_s)
                if form:
                    user = _find(form, self.USER_CSS, timeout=slice_s)
                    pwd = _find(form, self.PWD_CSS, timeout=slice_s)
                    btn = _find(form, self.LOGIN_BTN_CSS, timeout=slice_s)
                    if user and pwd and btn:
                        self._form = form
                        return form
            except Exception as exc:  # noqa: BLE001 — page may still be mutating
                last_err = exc
            time.sleep(0.05)

    def lock_form(self) -> Any:
        if self._form is None:
            self._form = _find(self._page, self.FORM_CSS, timeout=10)
        if self._form is None:
            raise RuntimeError(f"login form not found: {self.FORM_CSS}")
        return self._form

    def _control(self, css: str) -> Any:
        root = self._form if self._form is not None else self._page
        ele = _find(root, css, timeout=5)
        if not ele:
            raise RuntimeError(f"element not found: {css}")
        return ele

    def click_account(self) -> None:
        self._control(self.USER_CSS).click()

    def type_account(self, text: str) -> None:
        ele = self._control(self.USER_CSS)
        ele.click()
        _type_char_by_char(ele, text)

    def click_password(self) -> None:
        self._control(self.PWD_CSS).click()

    def type_password(self, text: str) -> None:
        ele = self._control(self.PWD_CSS)
        ele.click()
        _type_char_by_char(ele, text)

    def click_login(self) -> None:
        self._control(self.LOGIN_BTN_CSS).click()
