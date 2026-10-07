"""LoginFlow step order + success URL + enter-apply button."""

from __future__ import annotations

from app.flows.login_flow import (
    LOGIN_URL,
    LoginFlow,
    is_login_success_url,
)

SUCCESS_URL = (
    "https://pxks.hnsajj.com:8443/hnksweb/index"
    "?openid=415854920224998376&cardNum=410224200211271615"
)


class FakeTab:
    def __init__(self, url: str = SUCCESS_URL) -> None:
        self.url = url


class FakeGateway:
    def __init__(self, url: str = SUCCESS_URL) -> None:
        self.calls: list[tuple] = []
        self.tab = FakeTab(url)

    def open(self) -> None:
        self.calls.append(("open",))

    def sleep_s(self, seconds: float) -> None:
        self.calls.append(("sleep_s", seconds))

    def goto(self, url: str) -> None:
        self.calls.append(("goto", url))


class FakeLoginPage:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def wait_ready(self) -> None:
        self.calls.append(("wait_ready",))

    def lock_form(self) -> None:
        self.calls.append(("lock_form",))

    def type_account(self, text: str) -> None:
        self.calls.append(("type_account", text))

    def type_password(self, text: str) -> None:
        self.calls.append(("type_password", text))

    def click_login(self) -> None:
        self.calls.append(("click_login",))


class FakeApplyPage:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def click_enter_apply(self, timeout: float = 10.0) -> None:
        self.calls.append(("click_enter_apply",))

    def click_save_next(self, timeout: float = 10.0) -> None:
        self.calls.append(("click_save_next",))

    def check_agree_and_next(self, timeout: float = 10.0) -> None:
        self.calls.append(("check_agree_and_next",))

    def select_first_row_and_next(self, timeout: float = 10.0) -> None:
        self.calls.append(("select_first_row_and_next",))


class FakeExamFormPage:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def fill_exam_choices(self, **kwargs) -> dict[str, str]:
        self.calls.append(("fill_exam_choices",))
        return {
            "examCenter": "郑州航空港实验区安全生产考试中心",
            "examVenue": "航空港区安全生产考试点",
            "practicalExamDate": "2026-10-01",
            "sessionType": "上午场",
        }


class FakeCaptchaSolver:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def arm(self) -> None:
        self.calls.append(("arm",))

    def solve(self) -> bool:
        self.calls.append(("solve",))
        return True

    def is_captcha_visible(self) -> bool:
        return False


def test_login_url_includes_backurl() -> None:
    assert LOGIN_URL.startswith("https://login.hnzwfw.gov.cn/login/index?")
    assert (
        "backUrl=https://pxks.hnsajj.com:8443/prod-api/examinee/stuLogin/receiveTicket"
        in LOGIN_URL
    )


def test_is_login_success_url_matches_hnksweb() -> None:
    assert is_login_success_url(SUCCESS_URL) is True
    assert is_login_success_url(
        "https://pxks.hnsajj.com:8443/hnksweb/index?openid=abc&cardNum=123"
    )
    assert is_login_success_url(
        "https://login.hnzwfw.gov.cn/login/index?backUrl=..."
    ) is False
    assert is_login_success_url("") is False
    # path 必须是 /hnksweb/，不能只靠 host
    assert is_login_success_url("https://pxks.hnsajj.com:8443/prod-api/other") is False


def test_run_follows_fixed_order_with_fixed_sleeps() -> None:
    gw = FakeGateway()
    page = FakeLoginPage()
    apply_page = FakeApplyPage()
    exam_page = FakeExamFormPage()
    flow = LoginFlow(
        gw, page, apply_page=apply_page, exam_form_page=exam_page, success_timeout=0.05
    )

    result = flow.run("user01", "secret")

    assert result.success is True
    assert result.step == "done"
    assert gw.calls == [
        ("open",),
        ("sleep_s", 2),
        ("goto", LOGIN_URL),
        ("sleep_s", 3),
    ]
    assert page.calls == [
        ("wait_ready",),
        ("lock_form",),
        ("type_account", "user01"),
        ("type_password", "secret"),
        ("click_login",),
    ]
    assert apply_page.calls == [
        ("click_enter_apply",),
        ("click_save_next",),
        ("check_agree_and_next",),
        ("select_first_row_and_next",),
    ]
    assert exam_page.calls == [("fill_exam_choices",)]


def test_run_solves_slider_after_click_login() -> None:
    gw = FakeGateway()
    page = FakeLoginPage()
    captcha = FakeCaptchaSolver()
    apply_page = FakeApplyPage()
    exam_page = FakeExamFormPage()
    result = LoginFlow(
        gw, page, captcha, apply_page=apply_page, exam_form_page=exam_page, success_timeout=0.05
    ).run("user01", "secret")

    assert result.success is True
    assert result.step == "done"
    assert captcha.calls == [("arm",), ("solve",)]
    # arm 必须在 click_login 之前；solve 在 click_login 之后
    assert page.calls[-1] == ("click_login",)


def test_run_reports_steps_including_slider_and_apply() -> None:
    """点击登录后：滑块 → 校验跳转 hnksweb → 点击报名。"""
    gw = FakeGateway()
    page = FakeLoginPage()
    captcha = FakeCaptchaSolver()
    apply_page = FakeApplyPage()
    exam_page = FakeExamFormPage()
    events: list[tuple[str, str]] = []
    result = LoginFlow(
        gw,
        page,
        captcha,
        on_step=lambda s, st: events.append((s, st)),
        apply_page=apply_page,
        exam_form_page=exam_page,
        success_timeout=0.05,
    ).run("user01", "secret")

    assert result.success is True
    finished = [s for s, st in events if st == "完成"]
    assert finished == [
        "open_browser",
        "goto",
        "wait_form",
        "type_account",
        "type_password",
        "click_login",
        "solve_slider",
        "verify",
        "enter_apply",
        "save_next",
        "agree_next",
        "select_row_next",
        "fill_exam",
        "done",
    ]
    assert finished.index("solve_slider") > finished.index("click_login")
    assert finished.index("verify") > finished.index("solve_slider")
    assert finished.index("enter_apply") > finished.index("verify")
    assert finished.index("save_next") > finished.index("enter_apply")
    assert finished.index("agree_next") > finished.index("save_next")
    assert finished.index("select_row_next") > finished.index("agree_next")
    assert finished.index("fill_exam") > finished.index("select_row_next")
    assert LoginFlow.STEP_UI_INDEX["select_row_next"] == 11
    assert LoginFlow.STEP_UI_INDEX["fill_exam"] == 12
    assert LoginFlow.STEP_LABELS["fill_exam"] == "选择考试信息"
    assert "登录成功" in result.message
    assert "examCenter=" in result.message


def test_run_fails_when_not_on_hnksweb() -> None:
    """未跳转业务首页则校验失败，不点报名。"""
    gw = FakeGateway(
        url="https://login.hnzwfw.gov.cn/login/index?backUrl=x"
    )
    page = FakeLoginPage()
    apply_page = FakeApplyPage()
    events: list[tuple[str, str]] = []
    result = LoginFlow(
        gw,
        page,
        on_step=lambda s, st: events.append((s, st)),
        apply_page=apply_page,
        success_timeout=0.0,
    ).run("u", "p")

    assert result.success is False
    assert result.step == "verify"
    assert apply_page.calls == []
    assert events[-1] == ("verify", "失败")


def test_individual_steps_are_callable() -> None:
    """分步测试：每个 step_* 可单独触发，互不依赖完整 run()。"""
    gw = FakeGateway()
    page = FakeLoginPage()
    captcha = FakeCaptchaSolver()
    apply_page = FakeApplyPage()
    exam_page = FakeExamFormPage()
    events: list[tuple[str, str]] = []
    flow = LoginFlow(
        gw,
        page,
        captcha,
        on_step=lambda s, st: events.append((s, st)),
        apply_page=apply_page,
        exam_form_page=exam_page,
        success_timeout=0.05,
    )

    flow.step_open_browser()
    flow.step_goto()
    flow.step_wait_form()
    flow.step_type_account("u1")
    flow.step_type_password("p1")
    flow.step_click_login()
    flow.step_solve_slider()
    detail = flow.step_verify()
    flow.step_enter_apply()
    flow.step_save_next()
    flow.step_agree_next()
    flow.step_select_row_next()
    picked = flow.step_fill_exam()

    assert ("open_browser", "完成") in events
    assert ("solve_slider", "完成") in events
    assert ("verify", "完成") in events
    assert ("enter_apply", "完成") in events
    assert ("save_next", "完成") in events
    assert ("agree_next", "完成") in events
    assert ("select_row_next", "完成") in events
    assert ("fill_exam", "完成") in events
    assert captcha.calls == [("arm",), ("solve",)]
    assert apply_page.calls == [
        ("click_enter_apply",),
        ("click_save_next",),
        ("check_agree_and_next",),
        ("select_first_row_and_next",),
    ]
    assert exam_page.calls == [("fill_exam_choices",)]
    assert picked["examCenter"] == "郑州航空港实验区安全生产考试中心"
    assert page.calls == [
        ("wait_ready",),
        ("lock_form",),
        ("type_account", "u1"),
        ("type_password", "p1"),
        ("click_login",),
    ]
    assert gw.calls == [
        ("open",),
        ("sleep_s", 2),
        ("goto", LoginFlow.LOGIN_URL),
        ("sleep_s", 3),
    ]
    assert "登录成功" in detail
    assert LoginFlow.STEP_BUTTON_ORDER[-1] == "fill_exam"


def test_run_reports_failing_step() -> None:
    gw = FakeGateway()
    page = FakeLoginPage()

    def boom(*_a, **_k) -> None:
        raise RuntimeError("pwd missing")

    page.type_password = boom  # type: ignore[method-assign]
    result = LoginFlow(gw, page, apply_page=FakeApplyPage()).run("u", "p")

    assert result.success is False
    assert result.step == "type_password"
    assert "pwd missing" in result.message


def test_run_reports_slider_failure_step() -> None:
    gw = FakeGateway()
    page = FakeLoginPage()

    class BoomCaptcha(FakeCaptchaSolver):
        def solve(self) -> bool:
            raise RuntimeError("match failed")

    result = LoginFlow(
        gw, page, BoomCaptcha(), apply_page=FakeApplyPage()
    ).run("u", "p")
    assert result.success is False
    assert result.step == "solve_slider"
    assert "match failed" in result.message


def test_run_marks_failed_step_on_captcha_error() -> None:
    gw = FakeGateway()
    page = FakeLoginPage()
    events: list[tuple[str, str]] = []

    class BoomCaptcha(FakeCaptchaSolver):
        def solve(self) -> bool:
            raise RuntimeError("match failed")

    result = LoginFlow(
        gw,
        page,
        BoomCaptcha(),
        on_step=lambda s, st: events.append((s, st)),
        apply_page=FakeApplyPage(),
    ).run("u", "p")
    assert result.success is False
    assert events[-1] == ("solve_slider", "失败")


def test_run_reports_enter_apply_failure() -> None:
    gw = FakeGateway()
    page = FakeLoginPage()

    class BoomApply(FakeApplyPage):
        def click_enter_apply(self, timeout: float = 10.0) -> None:
            raise RuntimeError("apply btn missing")

    result = LoginFlow(gw, page, apply_page=BoomApply(), success_timeout=0.05).run("u", "p")
    assert result.success is False
    assert result.step == "enter_apply"
    assert "apply btn missing" in result.message


def test_run_reports_save_next_failure() -> None:
    gw = FakeGateway()
    page = FakeLoginPage()

    class BoomApply(FakeApplyPage):
        def click_save_next(self, timeout: float = 10.0) -> None:
            raise RuntimeError("save next missing")

    result = LoginFlow(gw, page, apply_page=BoomApply(), success_timeout=0.05).run("u", "p")
    assert result.success is False
    assert result.step == "save_next"
    assert "save next missing" in result.message


def test_run_reports_agree_next_failure() -> None:
    gw = FakeGateway()
    page = FakeLoginPage()

    class BoomApply(FakeApplyPage):
        def check_agree_and_next(self, timeout: float = 10.0) -> None:
            raise RuntimeError("agree/next missing")

    result = LoginFlow(gw, page, apply_page=BoomApply(), success_timeout=0.05).run("u", "p")
    assert result.success is False
    assert result.step == "agree_next"
    assert "agree/next missing" in result.message


def test_run_reports_select_row_next_failure() -> None:
    gw = FakeGateway()
    page = FakeLoginPage()

    class BoomApply(FakeApplyPage):
        def select_first_row_and_next(self, timeout: float = 10.0) -> None:
            raise RuntimeError("row radio missing")

    result = LoginFlow(gw, page, apply_page=BoomApply(), success_timeout=0.05).run("u", "p")
    assert result.success is False
    assert result.step == "select_row_next"
    assert "row radio missing" in result.message


def test_exam_form_defaults() -> None:
    from app.pages.exam_form_page import (
        EXAM_CENTER,
        EXAM_VENUE,
        SESSION_PREFERRED,
        ExamFormPage,
    )

    assert EXAM_CENTER == "郑州航空港实验区安全生产考试中心"
    assert EXAM_VENUE == "航空港区安全生产考试点"
    assert "上午场" in SESSION_PREFERRED
    assert ExamFormPage.PRACTICAL_EXAM_DATE == ""


def test_apply_page_locators() -> None:
    from app.pages.apply_page import (
        AGREE_TEXT,
        ENTRY_TEXT,
        NEXT_TEXT,
        SAVE_NEXT_TEXT,
        ApplyPage,
    )

    assert ApplyPage.ENTRY_TEXT == ENTRY_TEXT == "点击报名"
    assert ApplyPage.SAVE_NEXT_TEXT == SAVE_NEXT_TEXT == "保存并下一步"
    assert ApplyPage.AGREE_TEXT == AGREE_TEXT == "同意以上协议"
    assert ApplyPage.NEXT_TEXT == NEXT_TEXT == "下一步"
    assert ApplyPage.NEXT_CSS == "div.right-btn"
    assert ApplyPage.AGREE_CSS == "label.el-checkbox.checkbox-info"


class _FakeAttrEle:
    def __init__(self, classes: str = "", checked: bool = False) -> None:
        self._classes = classes
        self._checked = checked

    def attr(self, name: str):
        if name == "class":
            return self._classes
        return None

    def property(self, name: str):
        if name == "checked":
            return self._checked
        return None

    def ele(self, locator, timeout=None):
        loc = str(locator)
        if "el-checkbox__input" in loc:
            return _FakeAttrEle(self._classes, self._checked)
        if "el-checkbox__original" in loc or "checkbox" in loc:
            return _FakeAttrEle(self._classes, self._checked)
        return None


def test_is_checked_reads_el_checkbox_input_class() -> None:
    from app.pages.apply_page import ApplyPage

    # is-checked 在 .el-checkbox__input 上才算选中
    checked = _FakeAttrEle(classes="el-checkbox__input is-checked")
    unchecked = _FakeAttrEle(classes="el-checkbox__input")
    assert ApplyPage._is_checked(checked) is True
    assert ApplyPage._is_checked(unchecked) is False
    # property 兜底
    by_prop = _FakeAttrEle(classes="el-checkbox__input", checked=True)
    assert ApplyPage._is_checked(by_prop) is True


def test_check_agree_and_next_requires_checked_before_next() -> None:
    """必须先勾选成功，才会点下一步。"""
    order: list[str] = []

    class FakeApply:
        def check_agree(self, timeout: float = 10.0) -> None:
            order.append("check_agree")

        def _agree_checked(self, ele=None) -> bool:
            return True

        def click_next(self, timeout: float = 10.0) -> None:
            order.append("click_next")

    from app.pages.apply_page import ApplyPage

    page = FakeApply()
    ApplyPage.check_agree_and_next(page)
    assert order == ["check_agree", "click_next"]


def test_find_agree_prefers_label_not_text_span() -> None:
    """必须拿到 label.el-checkbox，不能是内层文案 span。"""

    class FakeSpan:
        tag = "span"
        text = "同意以上协议"

        def attr(self, name):
            return "el-checkbox__label" if name == "class" else None

        def parent(self):
            return FakeLabel()

    class FakeLabel:
        tag = "label"
        text = "同意以上协议"

        def attr(self, name):
            return "el-checkbox checkbox-info" if name == "class" else None

        def parent(self):
            return None

    from app.pages.apply_page import ApplyPage

    root = ApplyPage._ancestor_checkbox_label(FakeSpan())
    assert root is not None
    assert "el-checkbox" in root.attr("class")
    assert root.tag == "label"
