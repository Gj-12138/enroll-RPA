"""Login flow: fixed step order from docs/登录操作流程.md + 登录后滑块.

open browser → sleep 2 → goto LOGIN_URL → sleep 3 → wait_ready →
lock form → type account → type password → click login →
**处理点击登录后弹出的滑块验证码**（监听 gen → 缺口匹配 → 拟人拖拽 → check）→
**等待跳转业务首页**并判定登录成功 → **点击「点击报名」** →
**点击「保存并下一步」** → **勾选「同意以上协议」并点「下一步」** →
**选中表格首行并点「下一步」** → **选择考试中心/考点/日期/场次**。

登录成功 URL（实测）::

    https://pxks.hnsajj.com:8443/hnksweb/index?openid=...&cardNum=...

判定条件：host 含 ``pxks.hnsajj.com`` 且路径含 ``/hnksweb/``（query 中
openid/cardNum 随会话变化，不参与匹配）。

每个步骤都是独立方法（``step_*``），可被 UI 分步按钮单独触发；
``run()`` 只是按固定顺序串起全部步骤。
"""

from __future__ import annotations

import time
from typing import Any, Callable, NamedTuple, Optional
from urllib.parse import urlparse

LOGIN_URL = (
    "https://login.hnzwfw.gov.cn/login/index"
    "?backUrl=https://pxks.hnsajj.com:8443/prod-api/examinee/stuLogin/receiveTicket"
)

# 登录成功后落地的业务首页特征（host + path；query 不参与）
SUCCESS_HOST_HINT = "pxks.hnsajj.com"
SUCCESS_PATH_HINT = "/hnksweb/"

# 与任务页步骤表顺序一致（含「滑块验证」）
STEP_OPEN_BROWSER = "open_browser"
STEP_GOTO = "goto"
STEP_WAIT_FORM = "wait_form"
STEP_TYPE_ACCOUNT = "type_account"
STEP_TYPE_PASSWORD = "type_password"
STEP_CLICK_LOGIN = "click_login"
STEP_SOLVE_SLIDER = "solve_slider"
STEP_VERIFY = "verify"
STEP_ENTER_APPLY = "enter_apply"
STEP_SAVE_NEXT = "save_next"
STEP_AGREE_NEXT = "agree_next"
STEP_SELECT_ROW_NEXT = "select_row_next"
STEP_FILL_EXAM = "fill_exam"
STEP_DONE = "done"

STEP_UI_INDEX: dict[str, int] = {
    STEP_OPEN_BROWSER: 0,
    STEP_GOTO: 1,
    STEP_WAIT_FORM: 2,
    STEP_TYPE_ACCOUNT: 3,
    STEP_TYPE_PASSWORD: 4,
    STEP_CLICK_LOGIN: 5,
    STEP_SOLVE_SLIDER: 6,
    STEP_VERIFY: 7,
    STEP_ENTER_APPLY: 8,
    STEP_SAVE_NEXT: 9,
    STEP_AGREE_NEXT: 10,
    STEP_SELECT_ROW_NEXT: 11,
    STEP_FILL_EXAM: 12,
    STEP_DONE: 12,
}

STEP_LABELS: dict[str, str] = {
    STEP_OPEN_BROWSER: "打开浏览器",
    STEP_GOTO: "打开登录页",
    STEP_WAIT_FORM: "等待登录页元素",
    STEP_TYPE_ACCOUNT: "填写账号",
    STEP_TYPE_PASSWORD: "填写密码",
    STEP_CLICK_LOGIN: "点击登录",
    STEP_SOLVE_SLIDER: "滑块验证",
    STEP_VERIFY: "校验结果",
    STEP_ENTER_APPLY: "点击报名",
    STEP_SAVE_NEXT: "保存并下一步",
    STEP_AGREE_NEXT: "勾选协议并下一步",
    STEP_SELECT_ROW_NEXT: "选中首行并下一步",
    STEP_FILL_EXAM: "选择考试信息",
    STEP_DONE: "选择考试信息",
}

# 分步测试按钮顺序（不含 done）
STEP_BUTTON_ORDER: tuple[str, ...] = (
    STEP_OPEN_BROWSER,
    STEP_GOTO,
    STEP_WAIT_FORM,
    STEP_TYPE_ACCOUNT,
    STEP_TYPE_PASSWORD,
    STEP_CLICK_LOGIN,
    STEP_SOLVE_SLIDER,
    STEP_VERIFY,
    STEP_ENTER_APPLY,
    STEP_SAVE_NEXT,
    STEP_AGREE_NEXT,
    STEP_SELECT_ROW_NEXT,
    STEP_FILL_EXAM,
)


def is_login_success_url(url: str) -> bool:
    """是否已进入业务首页 ``…/hnksweb/…?openid=…&cardNum=…``。"""
    raw = (url or "").strip()
    if not raw:
        return False
    parsed = urlparse(raw)
    host = (parsed.hostname or "").lower()
    path = parsed.path or ""
    return SUCCESS_HOST_HINT in host and SUCCESS_PATH_HINT in path


class LoginResult(NamedTuple):
    success: bool
    message: str
    step: str


class LoginFlow:
    """Drive one login attempt against the HNZWFW login page."""

    LOGIN_URL = LOGIN_URL
    STEP_UI_INDEX = STEP_UI_INDEX
    STEP_LABELS = STEP_LABELS
    STEP_BUTTON_ORDER = STEP_BUTTON_ORDER
    is_login_success_url = staticmethod(is_login_success_url)

    def __init__(
        self,
        gateway: Any,
        login_page: Any,
        captcha_solver: Optional[Any] = None,
        on_step: Optional[Callable[[str, str], None]] = None,
        success_timeout: float = 15.0,
        apply_page: Optional[Any] = None,
        exam_form_page: Optional[Any] = None,
    ) -> None:
        self.gateway = gateway
        self.login_page = login_page
        self.captcha_solver = captcha_solver
        self.on_step = on_step
        self.success_timeout = success_timeout
        self.apply_page = apply_page
        self.exam_form_page = exam_form_page

    def _get_apply_page(self) -> Any:
        if self.apply_page is None:
            from app.pages.apply_page import ApplyPage

            self.apply_page = ApplyPage(self.gateway)
        return self.apply_page

    def _get_exam_form_page(self) -> Any:
        if self.exam_form_page is None:
            from app.pages.exam_form_page import ExamFormPage

            self.exam_form_page = ExamFormPage(self.gateway)
        return self.exam_form_page

    def _report(self, step: str, status: str) -> None:
        if self.on_step is not None:
            self.on_step(step, status)

    def _run_step(self, step: str, fn: Callable[[], Any]) -> Any:
        """Run one step with 进行中/完成/失败 reporting."""
        self._report(step, "进行中")
        try:
            result = fn()
        except Exception as exc:  # noqa: BLE001
            self._report(step, "失败")
            raise exc
        self._report(step, "完成")
        return result

    def current_url(self) -> str:
        tab = getattr(self.gateway, "tab", None)
        if tab is None:
            return ""
        return str(getattr(tab, "url", "") or "")

    def wait_login_success(self, timeout: Optional[float] = None) -> bool:
        """轮询直到 URL 落到 hnksweb 业务首页，或超时。"""
        limit = self.success_timeout if timeout is None else timeout
        deadline = time.monotonic() + max(0.0, float(limit))
        while True:
            if is_login_success_url(self.current_url()):
                return True
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.2)

    # ---------- 可单独触发的步骤 ----------

    def step_open_browser(self) -> None:
        """打开独立 user-data 浏览器 + 固定 2s。"""

        def _do() -> None:
            self.gateway.open()
            self.gateway.sleep_s(2)

        self._run_step(STEP_OPEN_BROWSER, _do)

    def step_goto(self) -> None:
        """导航到登录 URL（含 backUrl）+ 固定 3s。"""

        def _do() -> None:
            self.gateway.goto(self.LOGIN_URL)
            self.gateway.sleep_s(3)

        self._run_step(STEP_GOTO, _do)

    def step_wait_form(self) -> None:
        """等待表单三控件并锁定 form.el-form。"""

        def _do() -> None:
            self.login_page.wait_ready()
            self.login_page.lock_form()

        self._run_step(STEP_WAIT_FORM, _do)

    def step_type_account(self, username: str) -> None:
        """点击账号框并逐字输入。"""
        self._run_step(STEP_TYPE_ACCOUNT, lambda: self.login_page.type_account(username))

    def step_type_password(self, password: str) -> None:
        """点击密码框并逐字输入（不点明文）。"""
        self._run_step(STEP_TYPE_PASSWORD, lambda: self.login_page.type_password(password))

    def step_click_login(self) -> None:
        """真实 click 登录；有滑块求解器时先 arm 监听。"""

        def _do() -> None:
            if self.captcha_solver is not None:
                # 监听必须在点击前挂上，否则可能丢包
                self.captcha_solver.arm()
            self.login_page.click_login()

        self._run_step(STEP_CLICK_LOGIN, _do)

    def step_solve_slider(self) -> None:
        """处理点击登录后弹出的滑块验证码。"""

        def _do() -> None:
            if self.captcha_solver is None:
                return
            self.captcha_solver.solve()

        self._run_step(STEP_SOLVE_SLIDER, _do)

    def step_verify(self) -> str:
        """等待跳转业务首页 ``hnksweb``，判定登录是否成功。"""

        def _do() -> str:
            ok = self.wait_login_success()
            url = self.current_url()
            captcha_visible: Optional[bool] = None
            if self.captcha_solver is not None:
                try:
                    captcha_visible = bool(self.captcha_solver.is_captcha_visible())
                except Exception:  # noqa: BLE001
                    captcha_visible = None
            if ok:
                return f"登录成功 url={url}"
            raise RuntimeError(
                f"未跳转业务首页({SUCCESS_HOST_HINT}{SUCCESS_PATH_HINT}) "
                f"url={url!r} captcha_visible={captcha_visible}"
            )

        return str(self._run_step(STEP_VERIFY, _do))

    def step_enter_apply(self) -> None:
        """在业务首页点击「点击报名 (进入报名流程)」。"""

        def _do() -> None:
            self._get_apply_page().click_enter_apply()

        self._run_step(STEP_ENTER_APPLY, _do)

    def step_save_next(self) -> None:
        """在报名表单页（hnksweb/index）点击「保存并下一步」。"""

        def _do() -> None:
            self._get_apply_page().click_save_next()

        self._run_step(STEP_SAVE_NEXT, _do)

    def step_agree_next(self) -> None:
        """勾选「同意以上协议」后点击「下一步」。"""

        def _do() -> None:
            self._get_apply_page().check_agree_and_next()

        self._run_step(STEP_AGREE_NEXT, _do)

    def step_select_row_next(self) -> None:
        """选中表格首行单选后点击「下一步」。"""

        def _do() -> None:
            self._get_apply_page().select_first_row_and_next()

        self._run_step(STEP_SELECT_ROW_NEXT, _do)

    def step_fill_exam(self) -> dict[str, str]:
        """依次选择考试中心 → 考试点 → 实操日期 → 场次。"""

        def _do() -> dict[str, str]:
            return self._get_exam_form_page().fill_exam_choices()

        return self._run_step(STEP_FILL_EXAM, _do)

    # ---------- 完整流程 ----------

    def run(self, username: str, password: str) -> LoginResult:
        step = STEP_OPEN_BROWSER
        try:
            step = STEP_OPEN_BROWSER
            self.step_open_browser()
            step = STEP_GOTO
            self.step_goto()
            step = STEP_WAIT_FORM
            self.step_wait_form()
            step = STEP_TYPE_ACCOUNT
            self.step_type_account(username)
            step = STEP_TYPE_PASSWORD
            self.step_type_password(password)
            step = STEP_CLICK_LOGIN
            self.step_click_login()
            if self.captcha_solver is not None:
                step = STEP_SOLVE_SLIDER
                self.step_solve_slider()
            step = STEP_VERIFY
            detail = self.step_verify()
            step = STEP_ENTER_APPLY
            self.step_enter_apply()
            step = STEP_SAVE_NEXT
            self.step_save_next()
            step = STEP_AGREE_NEXT
            self.step_agree_next()
            step = STEP_SELECT_ROW_NEXT
            self.step_select_row_next()
            step = STEP_FILL_EXAM
            picked = self.step_fill_exam()
            step = STEP_DONE
            self._report(STEP_DONE, "完成")
            detail_msg = detail if detail else "登录成功"
            if picked:
                detail_msg += " | " + " ".join(f"{k}={v}" for k, v in picked.items())
            return LoginResult(True, detail_msg, STEP_DONE)
        except Exception as exc:  # noqa: BLE001 — report step failure to caller
            return LoginResult(False, str(exc) or type(exc).__name__, step)
