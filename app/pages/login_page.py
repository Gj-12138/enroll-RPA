"""Login page object: exact CSS locations + click/char-by-char input.

Selectors are the current-version exact CSS from docs/鐧诲綍鍏冪礌瀹氫綅.md 搂5.
All control lookups after lock_form() stay inside the locked form node.
"""

from __future__ import annotations

import time
from typing import Any, Optional

# Exact CSS from docs/鐧诲綍鍏冪礌瀹氫綅.md 搂5 (do not loosen).
FORM_CSS = "form.el-form.el-form--large.el-form--label-right"
USER_CSS = (
    'input.el-input__inner[type="text"]'
    '[placeholder="璇疯緭鍏ヨ处鍙?璇佷欢鍙?鎵嬫満鍙?]'
)
PWD_CSS = 'input.el-input__inner[type="password"]'
LOGIN_BTN_CSS = (
    "button.el-button.el-button--primary.el-button--large.w-full"
)


def _resolve_page(gateway_or_page: Any) -> Any:
    """Accept BrowserGateway (open/goto/sleep_s/tab/ele) or a page/tab."""
    tab = getattr(gateway_or_page, "tab", None)
    if tab is not None:
        return tab() if callable(tab) else tab
    return gateway_or_page


def _find(root: Any, css: str, timeout: float = 0) -> Any:
    """Find one element under root via DrissionPage-style css locator."""
    locator = f"css:{css}"
    ele_fn = getattr(root, "ele", None)
    if ele_fn is None:
        raise TypeError(f"object {type(root).__name__} has no ele()")
    try:
        return ele_fn(locator, timeout=timeout)
    except TypeError:
        return ele_fn(locator)


def _send_char(ele: Any, ch: str) -> None:
    """Type one character without wiping what is already in the field."""
    try:
        ele.input(ch, clear=False)
    except TypeError:
        ele.input(ch)


def _type_char_by_char(ele: Any, text: str) -> None:
    """閫愬瓧杈撳叆: one input event / key press per character (Vue v-model)."""
    for ch in text:
        _send_char(ele, ch)


class LoginPage:
    """Login form page object.

    Construction accepts either a BrowserGateway (uses ``.tab``) or a
    DrissionPage tab/page directly.
    """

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
        """Locked form node (set by lock_form)."""
        return self._form

    def wait_ready(self, timeout: float = 10.0) -> None:
        """Wait until form + account + password + login button all exist."""
        deadline = time.monotonic() + timeout
        last_err: Optional[BaseException] = None
        while True:
            try:
                page = self._page
                form = _find(page, self.FORM_CSS, timeout=0.2)
                if form:
                    user = _find(form, self.USER_CSS, timeout=0.2)
                    pwd = _find(form, self.PWD_CSS, timeout=0.2)
                    btn = _find(form, self.LOGIN_BTN_CSS, timeout=0.2)
                    if user and pwd and btn:
                        return
            except Exception as exc:  # noqa: BLE001 鈥?poll until deadline
                last_err = exc
            if time.monotonic() >= deadline:
                raise TimeoutError(
                    f"login form not ready within {timeout}s: {last_err}"
                )
            time.sleep(0.1)

    def lock_form(self) -> Any:
        """Find and lock the login form; later finds stay inside it."""
        self._form = _find(self._page, self.FORM_CSS, timeout=10)
        if self._form is None or self._form is False:
            raise RuntimeError(f"login form not found: {self.FORM_CSS}")
        return self._form

    def _control(self, css: str) -> Any:
        root = self._form if self._form is not None else self._page
        ele = _find(root, css, timeout=5)
        if not ele:
            raise RuntimeError(f"element not found: {css}")
        return ele

    def _account_ele(self) -> Any:
        return self._control(self.USER_CSS)

    def _password_ele(self) -> Any:
        return self._control(self.PWD_CSS)

    def _login_btn(self) -> Any:
        return self._control(self.LOGIN_BTN_CSS)

    def click_account(self) -> None:
        self._account_ele().click()

    def type_account(self, text: str) -> None:
        """Click account box, then type each character (not bulk fill)."""
        ele = self._account_ele()
        ele.click()
        _type_char_by_char(ele, text)

    def click_password(self) -> None:
        self._password_ele().click()

    def type_password(self, text: str) -> None:
        """Click password box, then type each character (not bulk fill)."""
        ele = self._password_ele()
        ele.click()
        _type_char_by_char(ele, text)

    def click_login(self) -> None:
        """Real click on the login button (type=button, not form submit)."""
        self._login_btn().click()

