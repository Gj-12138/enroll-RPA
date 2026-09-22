"""LoginPage: exact selectors match fixture HTML + char-by-char typing."""

from __future__ import annotations

import re
from pathlib import Path

from app.pages.login_page import (
    FORM_CSS,
    LOGIN_BTN_CSS,
    PWD_CSS,
    USER_CSS,
    LoginPage,
)

FIXTURE = Path(__file__).parent / "fixtures" / "login_form.html"


class FakeEle:
    def __init__(self, tag: str) -> None:
        self.tag = tag
        self.clicks = 0
        self.inputs: list[str] = []

    def click(self) -> None:
        self.clicks += 1

    def input(self, text: str, clear: bool = True) -> None:
        if clear:
            self.inputs.clear()
        self.inputs.append(text)


class FakeRoot:
    def __init__(self, mapping: dict) -> None:
        self._mapping = mapping
        self.requested: list[str] = []

    def ele(self, locator: str, timeout: float = 0):
        assert locator.startswith("css:")
        css = locator[4:]
        self.requested.append(css)
        return self._mapping.get(css)


class Source:
    def __init__(self, form: FakeRoot) -> None:
        self.tab = FakeRoot({FORM_CSS: form})


def _attr(tag: str, name: str) -> str | None:
    m = re.search(rf'{name}="([^"]*)"', tag)
    return m.group(1) if m else None


def test_selectors_match_fixture_html() -> None:
    html = FIXTURE.read_text(encoding="utf-8")

    # form
    assert re.search(
        r'<form[^>]*class="el-form el-form--large el-form--label-right"', html
    )

    # account input: type=text + exact placeholder
    assert (
        'placeholder="请输入账号/证件号/手机号"' in html
    )
    assert re.search(
        r'<input[^>]*type="text"[^>]*placeholder="请输入账号/证件号/手机号"', html
    ) or re.search(
        r'<input[^>]*placeholder="请输入账号/证件号/手机号"[^>]*type="text"', html
    )

    # password
    assert re.search(r'<input[^>]*type="password"', html)

    # login button classes
    assert "el-button--primary el-button--large w-full" in html


def test_selector_constants_are_exact() -> None:
    assert FORM_CSS == "form.el-form.el-form--large.el-form--label-right"
    assert USER_CSS == (
        'input.el-input__inner[type="text"]'
        '[placeholder="请输入账号/证件号/手机号"]'
    )
    assert PWD_CSS == 'input.el-input__inner[type="password"]'
    assert LOGIN_BTN_CSS == "button.el-button.el-button--primary.el-button--large.w-full"


def test_type_account_is_char_by_char_and_clicks_first() -> None:
    user = FakeEle("input")
    form = FakeRoot({USER_CSS: user, PWD_CSS: FakeEle("input"), LOGIN_BTN_CSS: FakeEle("button")})
    page = LoginPage(Source(form))
    page.lock_form()
    page.type_account("abc12")

    assert user.clicks == 1
    assert user.inputs == ["a", "b", "c", "1", "2"]


def test_type_password_is_char_by_char_and_does_not_bulk_fill() -> None:
    pwd = FakeEle("input")
    form = FakeRoot({USER_CSS: FakeEle("input"), PWD_CSS: pwd, LOGIN_BTN_CSS: FakeEle("button")})
    page = LoginPage(Source(form))
    page.lock_form()
    page.type_password("Pw!9")

    assert pwd.clicks == 1
    assert pwd.inputs == ["P", "w", "!", "9"]
    assert pwd.inputs != ["Pw!9"]


def test_click_login_uses_button_click() -> None:
    btn = FakeEle("button")
    form = FakeRoot({USER_CSS: FakeEle("input"), PWD_CSS: FakeEle("input"), LOGIN_BTN_CSS: btn})
    page = LoginPage(Source(form))
    page.lock_form()
    page.click_login()
    assert btn.clicks == 1


def test_lock_form_lookup_stays_inside_form() -> None:
    user = FakeEle("input")
    form = FakeRoot({USER_CSS: user, PWD_CSS: FakeEle("input"), LOGIN_BTN_CSS: FakeEle("button")})
    page = LoginPage(Source(form))
    locked = page.lock_form()
    assert locked is form
    page.type_account("x")
    assert USER_CSS in form.requested
    assert user.inputs == ["x"]
