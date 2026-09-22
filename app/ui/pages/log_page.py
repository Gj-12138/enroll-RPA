"""Log page: the only place that shows logs."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QUrl
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout
from qfluentwidgets import (
    CardWidget,
    FluentIcon,
    ListWidget,
    PrimaryPushButton,
    PushButton,
    SubtitleLabel,
)


class LogPage(CardWidget):
    """日志页."""

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        header.addWidget(SubtitleLabel("运行日志", self))
        header.addStretch(1)
        self.refresh_btn = PushButton(FluentIcon.SYNC, "刷新", self)
        self.open_dir_btn = PrimaryPushButton(FluentIcon.FOLDER, "打开日志目录", self)
        header.addWidget(self.refresh_btn)
        header.addWidget(self.open_dir_btn)
        root.addLayout(header)

        self.list_widget = ListWidget(self)
        root.addWidget(self.list_widget, 1)

        self.refresh_btn.clicked.connect(self.refresh)
        self.open_dir_btn.clicked.connect(self.open_log_dir)
        self.refresh()

    def append_line(self, line: str) -> None:
        self.list_widget.addItem(line)
        self.list_widget.scrollToBottom()

    def refresh(self) -> None:
        from app.core import paths

        self.list_widget.clear()
        log_dir = paths.logs_dir()
        if not log_dir.exists():
            return
        files = sorted(log_dir.glob("app-*.log"))
        if not files:
            return
        try:
            text = files[-1].read_text(encoding="utf-8", errors="replace")
        except OSError:
            return
        for line in text.splitlines():
            if line.strip():
                self.list_widget.addItem(line)
        self.list_widget.scrollToBottom()

    def open_log_dir(self) -> None:
        from app.core import paths
        from app.ui.main_window import show_error

        log_dir = paths.logs_dir()
        log_dir.mkdir(parents=True, exist_ok=True)
        try:
            from PySide6.QtGui import QDesktopServices

            QDesktopServices.openUrl(QUrl.fromLocalFile(str(log_dir)))
        except Exception as exc:  # noqa: BLE001
            show_error(self, "无法打开目录", str(exc))
