"""Smoke tests: import UI modules and construct widgets without app.exec()."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    yield app


@pytest.fixture
def data_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    from app.core import paths

    root = tmp_path / "app-data"
    monkeypatch.setenv(paths.ENV_APP_DATA_ROOT, str(root))
    return root


def test_import_entry_and_ui_modules() -> None:
    import app.main
    import app.ui
    import app.ui.main_window
    import app.ui.pages.account_page
    import app.ui.pages.log_page
    import app.ui.pages.settings_page
    import app.ui.pages.task_page
    import app.ui.widgets.account_form

    assert app.ui.MainWindow is app.ui.main_window.MainWindow


def test_main_window_constructs(qapp, data_root: Path) -> None:
    from qfluentwidgets import FluentWindow

    from app.ui.main_window import MainWindow

    window = MainWindow()
    assert isinstance(window, FluentWindow)
    try:
        assert window.windowTitle() == "河南政务服务网-报名"
        assert hasattr(window, "task_page")
        assert hasattr(window, "account_page")
        assert hasattr(window, "log_page")
        assert hasattr(window, "settings_page")
        # 任务页不得内嵌日志控件
        assert not hasattr(window.task_page, "log_list")
        assert not hasattr(window.task_page, "log_widget")
    finally:
        window.close()
        window.deleteLater()


def test_task_page_has_toolbar_and_progress(qapp, data_root: Path) -> None:
    from app.ui.pages.task_page import TaskPage

    page = TaskPage()
    try:
        assert page.connect_btn.text() == "连接浏览器"
        assert page.open_login_btn.text() == "打开登录页"
        assert page.start_btn.text() == "开始"
        assert page.stop_btn.text() == "停止"
        assert page.step_table.columnCount() == 3
        assert page.step_table.rowCount() >= 1
    finally:
        page.deleteLater()


def test_account_crud_persists_to_accounts_json(qapp, data_root: Path) -> None:
    from app.core import accounts as accounts_mod
    from app.core import paths
    from app.ui.pages.account_page import AccountPage

    page = AccountPage()
    try:
        page.form.label_edit.setText("测试号")
        page.form.username_edit.setText("13800000000")
        page.form.password_edit.setText("secret")
        page.form.remark_edit.setText("smoke")
        page.form.current_switch.setChecked(True)
        page._on_save()

        file_path = paths.accounts_path()
        assert file_path.exists()
        assert file_path == data_root / "accounts.json"
        saved = accounts_mod.load_accounts()
        assert len(saved) == 1
        assert saved[0].label == "测试号"
        assert saved[0].username == "13800000000"
        current = accounts_mod.get_current()
        assert current is not None and current.id == saved[0].id

        page.refresh()
        assert page.table.rowCount() == 1
    finally:
        page.deleteLater()


def test_log_and_settings_pages_construct(qapp, data_root: Path) -> None:
    from app.ui.pages.log_page import LogPage
    from app.ui.pages.settings_page import SettingsPage

    log_page = LogPage()
    settings = SettingsPage()
    try:
        assert log_page.list_widget is not None
        assert settings.show_window_switch.isChecked() is True
        assert settings.browser_combo.count() == 2
    finally:
        log_page.deleteLater()
        settings.deleteLater()
