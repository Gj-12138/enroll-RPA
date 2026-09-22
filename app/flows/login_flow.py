"""Login flow: fixed step order from docs/登录操作流程.md.

open browser → sleep 2 → goto LOGIN_URL → sleep 3 → wait_ready →
lock form → type account → type password → click login →
(if captcha_solver) listen gen → ddddocr match → drag slider.

Browser open/goto/sleep go through the gateway so tests can mock them.
"""

from __future__ import annotations

from typing import Any, NamedTuple, Optional

LOGIN_URL = (
    "https://login.hnzwfw.gov.cn/login/index"
    "?backUrl=https://pxks.hnsajj.com:8443/prod-api/examinee/stuLogin/receiveTicket"
)


class LoginResult(NamedTuple):
    success: bool
    message: str
    step: str


class LoginFlow:
    """Drive one login attempt against the HNZWFW login page."""

    LOGIN_URL = LOGIN_URL

    def __init__(
        self,
        gateway: Any,
        login_page: Any,
        captcha_solver: Optional[Any] = None,
    ) -> None:
        self.gateway = gateway
        self.login_page = login_page
        self.captcha_solver = captcha_solver

    def run(self, username: str, password: str) -> LoginResult:
        step = "open_browser"
        try:
            # 1. open independent user-data browser
            self.gateway.open()

            # 2. fixed sleep 2s (browser settle)
            step = "sleep_after_open"
            self.gateway.sleep_s(2)

            # 3. navigate to login URL (keep backUrl)
            step = "goto"
            self.gateway.goto(self.LOGIN_URL)

            # 4. fixed sleep 3s (SPA first paint)
            step = "sleep_after_goto"
            self.gateway.sleep_s(3)

            # 5. wait for form + three controls
            step = "wait_ready"
            self.login_page.wait_ready()

            # 6. lock form.el-form region
            step = "lock_form"
            self.login_page.lock_form()

            # 7. click account → type char-by-char
            step = "type_account"
            self.login_page.type_account(username)

            # 8. click password → type char-by-char (do not toggle plain text)
            step = "type_password"
            self.login_page.type_password(password)

            # 9. real click on login button (captcha/gen fires right after)
            step = "click_login"
            if self.captcha_solver is not None:
                # 监听必须在点击前挂上，否则可能丢包
                self.captcha_solver.arm()
            self.login_page.click_login()

            # 10. slider captcha (login.hnzwfw.gov.cn / tianai-captcha)
            if self.captcha_solver is not None:
                step = "solve_slider"
                self.captcha_solver.solve()

            return LoginResult(True, "登录完成（含滑块）" if self.captcha_solver else "登录按钮已点击", "done")
        except Exception as exc:  # noqa: BLE001 — report step failure to caller
            return LoginResult(False, str(exc) or type(exc).__name__, step)
