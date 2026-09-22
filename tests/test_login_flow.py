"""LoginFlow step order: open → 2s → goto → 3s → wait → lock → user → pwd → login."""

from __future__ import annotations

from app.flows.login_flow import LOGIN_URL, LoginFlow


class FakeGateway:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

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


def test_login_url_includes_backurl() -> None:
    assert LOGIN_URL.startswith("https://login.hnzwfw.gov.cn/login/index?")
    assert (
        "backUrl=https://pxks.hnsajj.com:8443/prod-api/examinee/stuLogin/receiveTicket"
        in LOGIN_URL
    )


def test_run_follows_fixed_order_with_fixed_sleeps() -> None:
    gw = FakeGateway()
    page = FakeLoginPage()
    flow = LoginFlow(gw, page)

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


class FakeCaptchaSolver:
    def __init__(self) -> None:
        self.calls: list[tuple] = []

    def arm(self) -> None:
        self.calls.append(("arm",))

    def solve(self) -> bool:
        self.calls.append(("solve",))
        return True


def test_run_solves_slider_after_click_login() -> None:
    gw = FakeGateway()
    page = FakeLoginPage()
    captcha = FakeCaptchaSolver()
    result = LoginFlow(gw, page, captcha).run("user01", "secret")

    assert result.success is True
    assert result.step == "done"
    assert captcha.calls == [("arm",), ("solve",)]
    # arm 必须在 click_login 之前
    assert page.calls[-1] == ("click_login",)


def test_run_reports_failing_step() -> None:
    gw = FakeGateway()
    page = FakeLoginPage()

    def boom(*_a, **_k) -> None:
        raise RuntimeError("pwd missing")

    page.type_password = boom  # type: ignore[method-assign]
    result = LoginFlow(gw, page).run("u", "p")

    assert result.success is False
    assert result.step == "type_password"
    assert "pwd missing" in result.message


def test_run_reports_slider_failure_step() -> None:
    gw = FakeGateway()
    page = FakeLoginPage()

    class BoomCaptcha(FakeCaptchaSolver):
        def solve(self) -> bool:
            raise RuntimeError("match failed")

    result = LoginFlow(gw, page, BoomCaptcha()).run("u", "p")
    assert result.success is False
    assert result.step == "solve_slider"
    assert "match failed" in result.message
