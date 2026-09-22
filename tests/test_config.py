from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core import paths
from app.core.config import (
    LOGIN_URL,
    AppConfig,
    default_config,
    load_config,
    save_config,
)


@pytest.fixture
def data_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "app-data"
    monkeypatch.setenv(paths.ENV_APP_DATA_ROOT, str(root))
    root.mkdir(parents=True, exist_ok=True)
    return root


def test_default_config_values(data_root: Path) -> None:
    cfg = default_config()
    assert cfg.browser.executable_path == ""
    assert cfg.browser.user_data_dir == str(paths.browser_profile_dir())
    assert cfg.browser.debug_port == 9222
    assert cfg.browser.show_window is True
    assert cfg.site.login_url == LOGIN_URL
    assert (
        cfg.site.login_url
        == "https://login.hnzwfw.gov.cn/login/index"
        "?backUrl=https://pxks.hnsajj.com:8443/prod-api/examinee/stuLogin/receiveTicket"
    )
    assert cfg.ui.theme == "auto"
    assert cfg.task.headless is False
    assert cfg.task.timeout_s == 15
    assert cfg.task.retry == 5
    assert cfg.account.current_id == ""


def test_load_config_missing_file_returns_defaults(data_root: Path) -> None:
    cfg = load_config()
    assert isinstance(cfg, AppConfig)
    assert cfg.browser.debug_port == 9222
    assert cfg.browser.user_data_dir == str(paths.browser_profile_dir())


def test_save_load_roundtrip(data_root: Path) -> None:
    cfg = default_config()
    cfg.browser.executable_path = r"C:\Chrome\chrome.exe"
    cfg.browser.debug_port = 9333
    cfg.browser.show_window = False
    cfg.ui.theme = "dark"
    cfg.task.headless = True
    cfg.task.timeout_s = 30
    cfg.task.retry = 9
    cfg.account.current_id = "acc-1"
    save_config(cfg)

    path = paths.config_path()
    assert path.exists()
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["browser"]["debug_port"] == 9333
    assert raw["site"]["login_url"] == LOGIN_URL
    assert raw["account"]["current_id"] == "acc-1"

    loaded = load_config()
    assert loaded.browser.executable_path == r"C:\Chrome\chrome.exe"
    assert loaded.browser.debug_port == 9333
    assert loaded.browser.show_window is False
    assert loaded.browser.user_data_dir == str(paths.browser_profile_dir())
    assert loaded.site.login_url == LOGIN_URL
    assert loaded.ui.theme == "dark"
    assert loaded.task.headless is True
    assert loaded.task.timeout_s == 30
    assert loaded.task.retry == 9
    assert loaded.account.current_id == "acc-1"


def test_load_config_partial_merges_defaults(data_root: Path) -> None:
    path = paths.config_path()
    path.write_text(
        json.dumps({"task": {"timeout_s": 60}, "account": {"current_id": "x"}}),
        encoding="utf-8",
    )
    cfg = load_config()
    assert cfg.task.timeout_s == 60
    assert cfg.task.retry == 5
    assert cfg.account.current_id == "x"
    assert cfg.browser.show_window is True
    assert cfg.site.login_url == LOGIN_URL


def test_load_config_empty_user_data_dir_refilled(data_root: Path) -> None:
    path = paths.config_path()
    path.write_text(
        json.dumps({"browser": {"user_data_dir": ""}}),
        encoding="utf-8",
    )
    cfg = load_config()
    assert cfg.browser.user_data_dir == str(paths.browser_profile_dir())
