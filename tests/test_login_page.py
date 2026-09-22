"""LoginPage: exact selectors + char-by-char typing (no live site)."""

from __future__ import annotations

from pathlib import Path

import pytest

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


@pytest.fixture
def fixture_html() -> str:
    return FIXTURE.read_text(encoding="utf-8")


def test_fixture_contains_exact_selectors(fixture_html: str) -> None:
    for token in (
        "el-form el-form--large el-form--label-right",
        'type="text"',
        'type="password"',
        "el-button--primary el-button--large w-full",
    ):
        assert token in fixture_html


def test_selector_constants_match_spec() -> None:
    assert FORM_CSS == "form.el-form.el-form--large.el-form--label-right"
    assert "type=\"text\"" in USER_CSS
    assert "placeholder=" in USER_CSS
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


def test_lock_form_sets_form_and_lookup_stays_inside_form() -> None:
    user = FakeEle("input")
    form = FakeRoot({USER_CSS: user, PWD_CSS: FakeEle("input"), LOGIN_BTN_CSS: FakeEle("button")})
    page = LoginPage(Source(form))
    locked = page.lock_form()
    assert locked is form
    page.type_account("x")
    assert USER_CSS in form.requested
    assert user.inputs == ["x"]
