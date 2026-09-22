"""Settings page: browser card + theme / timeout / retry."""

from __future__ import annotations

import shutil
from typing import Any

from PySide6.QtCore import QUrl, Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout
from qfluentwidgets import (
    BodyLabel,
    CardWidget,
    ComboBox,
    FluentIcon,
    LineEdit,
    PrimaryPushButton,
    PushButton,
    SpinBox,
    SubtitleLabel,
    SwitchButton,
    setTheme,
    Theme,
)

from app.ui.pages.account_page import ConfirmDialog


class SettingsPage(CardWidget):
    """设置页（含浏览器卡片；无独立浏览器页）."""

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # ----- browser card -----
        browser_card = CardWidget(self)
        b_layout = QVBoxLayout(browser_card)
        b_layout.setContentsMargins(16, 16, 16, 16)
        b_layout.setSpacing(10)
        b_layout.addWidget(SubtitleLabel("浏览器", browser_card))

        b_grid = QGridLayout()
        b_grid.setHorizontalSpacing(12)
        b_grid.setVerticalSpacing(10)

        self.browser_combo = ComboBox(browser_card)
        self.browser_combo.addItems(["Chrome", "Edge"])
        self.show_window_switch = SwitchButton(browser_card)
        self.show_window_switch.setChecked(True)  # default ON
        self.user_data_edit = LineEdit(browser_card)
        self.user_data_edit.setReadOnly(True)

        b_grid.addWidget(BodyLabel("浏览器类型", browser_card), 0, 0)
        b_grid.addWidget(self.browser_combo, 0, 1)
        b_grid.addWidget(BodyLabel("显示窗口", browser_card), 1, 0)
        b_grid.addWidget(self.show_window_switch, 1, 1, Qt.AlignmentFlag.AlignLeft)
        b_grid.addWidget(BodyLabel("用户数据目录", browser_card), 2, 0)
        b_grid.addWidget(self.user_data_edit, 2, 1)
        b_layout.addLayout(b_grid)

        b_actions = QHBoxLayout()
        b_actions.addStretch(1)
        self.clear_session_btn = PushButton(FluentIcon.DELETE, "清理会话", browser_card)
        b_actions.addWidget(self.clear_session_btn)
        b_layout.addLayout(b_actions)
        root.addWidget(browser_card)

        # ----- general card -----
        general_card = CardWidget(self)
        g_layout = QVBoxLayout(general_card)
        g_layout.setContentsMargins(16, 16, 16, 16)
        g_layout.setSpacing(10)
        g_layout.addWidget(SubtitleLabel("常规", general_card))

        g_grid = QGridLayout()
        g_grid.setHorizontalSpacing(12)
        g_grid.setVerticalSpacing(10)

        self.theme_combo = ComboBox(general_card)
        self.theme_combo.addItems(["跟随系统", "浅色", "深色"])
        self.timeout_spin = SpinBox(general_card)
        self.timeout_spin.setRange(3, 300)
        self.timeout_spin.setValue(15)
        self.retry_spin = SpinBox(general_card)
        self.retry_spin.setRange(0, 20)
        self.retry_spin.setValue(5)

        g_grid.addWidget(BodyLabel("主题", general_card), 0, 0)
        g_grid.addWidget(self.theme_combo, 0, 1)
        g_grid.addWidget(BodyLabel("超时（秒）", general_card), 1, 0)
        g_grid.addWidget(self.timeout_spin, 1, 1)
        g_grid.addWidget(BodyLabel("重试次数", general_card), 2, 0)
        g_grid.addWidget(self.retry_spin, 2, 1)
        g_layout.addLayout(g_grid)

        g_actions = QHBoxLayout()
        g_actions.addStretch(1)
        self.save_btn = PrimaryPushButton(FluentIcon.SAVE, "保存设置", general_card)
        self.open_data_btn = PushButton(FluentIcon.FOLDER, "打开数据目录", general_card)
        g_actions.addWidget(self.open_data_btn)
        g_actions.addWidget(self.save_btn)
        g_layout.addLayout(g_actions)
        root.addWidget(general_card)
        root.addStretch(1)

        self.theme_combo.currentIndexChanged.connect(self._on_theme_changed)
        self.save_btn.clicked.connect(self._on_save)
        self.clear_session_btn.clicked.connect(self._on_clear_session)
        self.open_data_btn.clicked.connect(self._on_open_data)

        self.show_window_switch.checkedChanged.connect(self._on_save_silent)
        self.browser_combo.currentIndexChanged.connect(self._on_save_silent)
        self.timeout_spin.valueChanged.connect(self._on_save_silent)
        self.retry_spin.valueChanged.connect(self._on_save_silent)

        self.load()

    # ----- config --------------------------------------------------------

    def load(self) -> None:
        from app.core.config import load_config

        cfg = load_config()
        self.user_data_edit.setText(cfg.browser.user_data_dir or "")
        self.show_window_switch.setChecked(bool(cfg.browser.show_window))
        self.timeout_spin.setValue(int(cfg.task.timeout_s or 15))
        self.retry_spin.setValue(int(cfg.task.retry or 5))
        theme = (cfg.ui.theme or "auto").lower()
        mapping = {"auto": 0, "light": 1, "dark": 2}
        self.theme_combo.setCurrentIndex(mapping.get(theme, 0))
        # Chrome / Edge: infer from executable_path if present
        exe = (cfg.browser.executable_path or "").lower()
        self.browser_combo.setCurrentIndex(1 if "edge" in exe else 0)

    def _collect(self) -> Any:
        from app.core.config import load_config

        cfg = load_config()
        cfg.browser.show_window = self.show_window_switch.isChecked()
        cfg.browser.user_data_dir = self.user_data_edit.text().strip() or cfg.browser.user_data_dir
        if self.browser_combo.currentIndex() == 1:
            if not cfg.browser.executable_path or "edge" not in cfg.browser.executable_path.lower():
                pass  # keep empty path; user may set later
        cfg.task.timeout_s = int(self.timeout_spin.value())
        cfg.task.retry = int(self.retry_spin.value())
        theme_map = {0: "auto", 1: "light", 2: "dark"}
        cfg.ui.theme = theme_map.get(self.theme_combo.currentIndex(), "auto")
        return cfg

    def _on_save_silent(self, *_args: Any) -> None:
        try:
            from app.core.config import save_config

            save_config(self._collect())
        except Exception:  # noqa: BLE001
            pass

    def _on_save(self) -> None:
        from app.core.config import save_config
        from app.ui.main_window import show_error, show_success

        try:
            save_config(self._collect())
        except Exception as exc:  # noqa: BLE001
            show_error(self, "保存失败", str(exc))
            return
        show_success(self, "已保存", "设置已写入 config.local.json")

    def _on_theme_changed(self, index: int) -> None:
        theme = {0: Theme.AUTO, 1: Theme.LIGHT, 2: Theme.DARK}.get(index, Theme.AUTO)
        try:
            setTheme(theme)
        except Exception:  # noqa: BLE001
            pass
        self._on_save_silent()

    # ----- actions -------------------------------------------------------

    def _on_clear_session(self) -> None:
        from app.core import paths
        from app.ui.main_window import show_error, show_success

        if not ConfirmDialog.ask(
            self,
            "清理会话",
            "将删除浏览器独立用户数据目录中的会话与登录状态，确认继续？",
        ):
            return
        profile = paths.browser_profile_dir()
        try:
            if profile.exists():
                shutil.rmtree(profile, ignore_errors=True)
            profile.mkdir(parents=True, exist_ok=True)
        except Exception as exc:  # noqa: BLE001
            show_error(self, "清理失败", str(exc))
            return
        show_success(self, "已清理", "浏览器会话已清除")

    def _on_open_data(self) -> None:
        from app.core import paths
        from app.ui.main_window import show_error

        root = paths.app_data_root()
        root.mkdir(parents=True, exist_ok=True)
        try:
            from PySide6.QtGui import QDesktopServices

            QDesktopServices.openUrl(QUrl.fromLocalFile(str(root)))
        except Exception as exc:  # noqa: BLE001
            show_error(self, "无法打开目录", str(exc))
