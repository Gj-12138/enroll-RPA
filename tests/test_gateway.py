from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import pytest

from app.browser import gateway as gateway_mod
from app.browser.gateway import BrowserGateway
from app.core.config import default_config
from app.core import paths


@pytest.fixture
def data_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "app-data"
    monkeypatch.setenv(paths.ENV_APP_DATA_ROOT, str(root))
    root.mkdir(parents=True, exist_ok=True)
    return root


class FakeOptions:
    def __init__(self) -> None:
        self.user_data_dir: str | None = None
        self.local_port: int | None = None
        self.browser_path: str | None = None
        self.headless_calls: list[bool] = []

    def set_user_data_dir(self, path: str) -> None:
        self.user_data_dir = path

    def set_local_port(self, port: int) -> None:
        self.local_port = port

    def set_browser_path(self, path: str) -> None:
        self.browser_path = path

    def headless(self, on_off: bool = True) -> None:
        self.headless_calls.append(on_off)


class FakePage:
    def __init__(self, opts: Any = None) -> None:
        self.opts = opts
        self.urls: list[str] = []
        self.quit_called = False
        self.closed = False

    def get(self, url: str) -> None:
        self.urls.append(url)

    def quit(self) -> None:
        self.quit_called = True

    def ele(self, css: str, timeout: float | None = None) -> None:
        return None


@pytest.fixture
def fake_drission(
    monkeypatch: pytest.MonkeyPatch,
) -> tuple[list[FakeOptions], list[FakePage]]:
    options_created: list[FakeOptions] = []
    pages_created: list[FakePage] = []

    def options_factory() -> FakeOptions:
        o = FakeOptions()
        options_created.append(o)
        return o

    def page_factory(opts: Any = None) -> FakePage:
        p = FakePage(opts)
        pages_created.append(p)
        return p

    monkeypatch.setattr(gateway_mod, "ChromiumOptions", options_factory)
    monkeypatch.setattr(gateway_mod, "ChromiumPage", page_factory)
    return options_created, pages_created


def test_build_options_sets_profile_port_and_visible(
    data_root: Path, fake_drission: tuple[list[FakeOptions], list[FakePage]]
) -> None:
    options_created, _ = fake_drission
    cfg = default_config()
    cfg.browser.debug_port = 9333
    gw = BrowserGateway(cfg)
    gw.open()

    assert len(options_created) == 1
    co = options_created[0]
    assert co.user_data_dir == str(paths.browser_profile_dir())
    assert co.local_port == 9333
    assert co.browser_path is None
    # show_window True and task.headless False => never headless
    assert co.headless_calls == []


def test_build_options_headless_when_show_window_false(
    data_root: Path, fake_drission: tuple[list[FakeOptions], list[FakePage]]
) -> None:
    options_created, _ = fake_drission
    cfg = default_config()
    cfg.browser.show_window = False
    gw = BrowserGateway(cfg)
    gw.open()
    assert options_created[0].headless_calls == [True]


def test_build_options_headless_when_task_headless(
    data_root: Path, fake_drission: tuple[list[FakeOptions], list[FakePage]]
) -> None:
    options_created, _ = fake_drission
    cfg = default_config()
    cfg.task.headless = True
    gw = BrowserGateway(cfg)
    gw.open()
    assert options_created[0].headless_calls == [True]


def test_build_options_executable_path(
    data_root: Path, fake_drission: tuple[list[FakeOptions], list[FakePage]]
) -> None:
    options_created, _ = fake_drission
    cfg = default_config()
    cfg.browser.executable_path = r"C:\Chrome\chrome.exe"
    gw = BrowserGateway(cfg)
    gw.open()
    assert options_created[0].browser_path == r"C:\Chrome\chrome.exe"


def test_open_attaches_or_launches(
    data_root: Path, fake_drission: tuple[list[FakeOptions], list[FakePage]]
) -> None:
    _, pages_created = fake_drission
    gw = BrowserGateway(default_config())
    page = gw.open()
    assert page is gw.tab
    assert len(pages_created) == 1
    assert pages_created[0].opts is not None


def test_goto_navigates_tab(
    data_root: Path, fake_drission: tuple[list[FakeOptions], list[FakePage]]
) -> None:
    _, pages_created = fake_drission
    gw = BrowserGateway(default_config())
    gw.open()
    url = "https://example.test/login"
    gw.goto(url)
    assert pages_created[0].urls == [url]


def test_tab_before_open_raises(data_root: Path) -> None:
    gw = BrowserGateway(default_config())
    with pytest.raises(RuntimeError):
        _ = gw.tab


def test_sleep_s_uses_time_sleep(
    data_root: Path,
    fake_drission: tuple[list[FakeOptions], list[FakePage]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    slept: list[float] = []

    def fake_sleep(seconds: float) -> None:
        slept.append(seconds)

    monkeypatch.setattr(gateway_mod.time, "sleep", fake_sleep)
    gw = BrowserGateway(default_config())
    gw.sleep_s(2)
    gw.sleep_s(3)
    assert slept == [2, 3]


def test_close_quits_and_clears_page(
    data_root: Path, fake_drission: tuple[list[FakeOptions], list[FakePage]]
) -> None:
    _, pages_created = fake_drission
    gw = BrowserGateway(default_config())
    gw.open()
    gw.close()
    assert pages_created[0].quit_called is True
    assert gw._page is None
    gw.close()  # idempotent


def test_missing_drission_raises(data_root: Path) -> None:
    # Simulate uninstall by leaving ChromiumOptions as None via monkeypatch
    import pytest as _pytest

    with _pytest.MonkeyPatch.context() as mp:
        mp.setattr(gateway_mod, "ChromiumOptions", None)
        mp.setattr(gateway_mod, "ChromiumPage", None)
        gw = BrowserGateway(default_config())
        with pytest.raises(ImportError):
            gw.open()
