"""Task page: browser toolbar + step progress table. No log widget here."""

from __future__ import annotations

from typing import Any, Callable, Optional

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QHeaderView, QHBoxLayout, QVBoxLayout
from qfluentwidgets import (
    BodyLabel,
    CardWidget,
    FluentIcon,
    PrimaryPushButton,
    PushButton,
    TableWidget,
)

STEPS: tuple[str, ...] = (
    "打开浏览器",
    "打开登录页",
    "等待登录页元素",
    "填写账号",
    "填写密码",
    "点击登录",
    "校验结果",
)


class _FnThread(QThread):
    """Run a blocking callable off the UI thread."""

    ok = Signal(str)
    err = Signal(str)

    def __init__(self, fn: Callable[[], Optional[str]], parent: Any = None) -> None:
        super().__init__(parent)
        self._fn = fn

    def run(self) -> None:
        try:
            msg = self._fn()
            self.ok.emit(str(msg) if msg else "完成")
        except Exception as exc:  # noqa: BLE001 - surface to InfoBar
            self.err.emit(str(exc))


class TaskPage(CardWidget):
    """任务执行页"""

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._gateway: Any = None
        self._runner: Any = None
        self._workers: list[QThread] = []
        self._step_started: dict[int, float] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        toolbar = QHBoxLayout()
        self.connect_btn = PrimaryPushButton(FluentIcon.LINK, "连接浏览器", self)
        self.open_login_btn = PrimaryPushButton(FluentIcon.GLOBE, "打开登录页", self)
        self.start_btn = PrimaryPushButton(FluentIcon.PLAY, "开始", self)
        self.stop_btn = PushButton(FluentIcon.CLOSE, "停止", self)
        self.stop_btn.setEnabled(False)
        for btn in (self.connect_btn, self.open_login_btn, self.start_btn, self.stop_btn):
            toolbar.addWidget(btn)
        toolbar.addStretch(1)
        root.addLayout(toolbar)

        self.status_label = BodyLabel("状态：就绪    浏览器：未连接", self)
        root.addWidget(self.status_label)

        self.step_table = TableWidget(self)
        self.step_table.setColumnCount(3)
        self.step_table.setHorizontalHeaderLabels(["步骤", "状态", "耗时"])
        self.step_table.setSelectionBehavior(
            TableWidget.SelectionBehavior.SelectRows
        )
        self.step_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        for name in STEPS:
            row = self.step_table.rowCount()
            self.step_table.insertRow(row)
            self.step_table.setItem(row, 0, _item(name))
            self.step_table.setItem(row, 1, _item("待执行"))
            self.step_table.setItem(row, 2, _item("-"))
        root.addWidget(self.step_table, 1)

        self.connect_btn.clicked.connect(self._on_connect)
        self.open_login_btn.clicked.connect(self._on_open_login)
        self.start_btn.clicked.connect(self._on_start)
        self.stop_btn.clicked.connect(self._on_stop)

    # --- public hooks (wired by main_window) ---
    def bind_gateway(self, gateway: Any) -> None:
        self._gateway = gateway

    def bind_runner_factory(self, factory: Callable[[], Any]) -> None:
        self._runner_factory = factory

    def set_status(self, text: str) -> None:
        self.status_label.setText(text)

    def mark_step(self, index: int, state: str, elapsed: str = "-") -> None:
        if 0 <= index < self.step_table.rowCount():
            self.step_table.setItem(index, 1, _item(state))
            self.step_table.setItem(index, 2, _item(elapsed))

    def reset_steps(self) -> None:
        for i in range(self.step_table.rowCount()):
            self.mark_step(i, "待执行", "-")

    # --- actions ---
    def _run_bg(self, fn: Callable[[], Optional[str]], on_ok=None, on_err=None) -> None:
        t = _FnThread(fn, self)

        def _ok(msg: str) -> None:
            self.set_status(f"状态：{msg}")
            if on_ok:
                on_ok(msg)

        def _err(msg: str) -> None:
            self.set_status(f"状态：失败 {msg}")
            if on_err:
                on_err(msg)

        t.ok.connect(_ok)
        t.err.connect(_err)
        t.finished.connect(lambda: self._workers.remove(t) if t in self._workers else None)
        self._workers.append(t)
        t.start()

    def _on_connect(self) -> None:
        if not self._gateway:
            self.set_status("状态：未绑定浏览器网关")
            return

        def job() -> str:
            self._gateway.open()
            return "浏览器已连接"

        self._run_bg(job)

    def _on_open_login(self) -> None:
        if not self._gateway:
            self.set_status("状态：未绑定浏览器网关")
            return
        try:
            from app.flows.login_flow import LOGIN_URL
        except Exception:
            LOGIN_URL = "https://login.hnzwfw.gov.cn/login/index"

        def job() -> str:
            self._gateway.goto(LOGIN_URL)
            return "已打开登录页"

        self._run_bg(job)

    def _on_start(self) -> None:
        self.reset_steps()
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        factory = getattr(self, "_runner_factory", None)
        if not factory:
            self.set_status("状态：未绑定任务 Runner")
            self.start_btn.setEnabled(True)
            self.stop_btn.setEnabled(False)
            return
        self._runner = factory()
        self._run_bg(self._runner.run_login_from_config)

    def _on_stop(self) -> None:
        runner = self._runner
        if runner is not None and hasattr(runner, "request_stop"):
            runner.request_stop()
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.set_status("状态：已请求停止")


def _item(text: str):
    from PySide6.QtWidgets import QTableWidgetItem

    return QTableWidgetItem(text)
