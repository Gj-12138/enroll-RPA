"""Runtime path resolution for app data (config / accounts / logs / browser profile)."""

from __future__ import annotations

import os
from pathlib import Path

# 产品显示名（窗口标题等）
DISPLAY_NAME = "河南省安全生产资格考试报名系统"
# 数据目录仍用旧名，避免已有 %LOCALAPPDATA% 下账号/配置/浏览器 profile 失效
APP_NAME = "河南政务服务网-报名"
ENV_APP_DATA_ROOT = "HNZWFW_APP_DATA_ROOT"


def app_data_root() -> Path:
    """Resolve APP_DATA_ROOT.

    Priority:
    1. env ``HNZWFW_APP_DATA_ROOT``
    2. ``QStandardPaths.AppLocalDataLocation`` (when PySide6 is importable)
    3. ``%LOCALAPPDATA%\\河南政务服务网-报名``
    """
    override = os.environ.get(ENV_APP_DATA_ROOT, "").strip()
    if override:
        return Path(override)

    try:
        from PySide6.QtCore import QCoreApplication, QStandardPaths

        QCoreApplication.setApplicationName(APP_NAME)
        location = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppLocalDataLocation
        )
        if location:
            return Path(location)
    except Exception:
        pass

    return Path(os.environ["LOCALAPPDATA"]) / APP_NAME


def config_path() -> Path:
    return app_data_root() / "config.local.json"


def accounts_path() -> Path:
    return app_data_root() / "accounts.json"


def logs_dir() -> Path:
    return app_data_root() / "logs"


def screenshots_dir() -> Path:
    return app_data_root() / "screenshots"


def browser_profile_dir() -> Path:
    return app_data_root() / "browser-profile"


def browser_profiles_root() -> Path:
    """多账号并行时，每账号独立 user-data 根目录。"""
    return app_data_root() / "browser-profiles"


def browser_profile_for(account_key: str) -> Path:
    """单账号独立 profile：``browser-profiles/<account_key>``。"""
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in (account_key or "default"))
    return browser_profiles_root() / safe


def ensure_dirs() -> None:
    """Create runtime directories under APP_DATA_ROOT."""
    for path in (
        app_data_root(),
        browser_profile_dir(),
        browser_profiles_root(),
        logs_dir(),
        screenshots_dir(),
    ):
        path.mkdir(parents=True, exist_ok=True)
