from __future__ import annotations

import os
from pathlib import Path

import pytest

from app.core import paths


@pytest.fixture
def data_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "app-data"
    monkeypatch.setenv(paths.ENV_APP_DATA_ROOT, str(root))
    return root


def test_app_data_root_env_override(data_root: Path) -> None:
    assert paths.app_data_root() == data_root


def test_app_data_root_without_env_falls_back(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(paths.ENV_APP_DATA_ROOT, raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    # Force fallback path even if PySide6 is installed.
    import builtins

    real_import = builtins.__import__

    def fake_import(name, *args, **kwargs):
        if name == "PySide6" or name.startswith("PySide6."):
            raise ImportError("no PySide6")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    root = paths.app_data_root()
    assert root == tmp_path / paths.APP_NAME


def test_ensure_dirs_creates_subdirs(data_root: Path) -> None:
    paths.ensure_dirs()
    assert (data_root / "browser-profile").is_dir()
    assert (data_root / "logs").is_dir()
    assert (data_root / "screenshots").is_dir()


def test_path_helpers(data_root: Path) -> None:
    assert paths.config_path() == data_root / "config.local.json"
    assert paths.accounts_path() == data_root / "accounts.json"
    assert paths.logs_dir() == data_root / "logs"
    assert paths.screenshots_dir() == data_root / "screenshots"
    assert paths.browser_profile_dir() == data_root / "browser-profile"


def test_app_name_constant() -> None:
    assert paths.APP_NAME == "河南政务服务网-报名"
