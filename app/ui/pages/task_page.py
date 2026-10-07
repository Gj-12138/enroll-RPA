"""Task page: full-run toolbar + per-step test buttons + progress table."""

from __future__ import annotations

from typing import Any, Callable, Optional

from PySide6.QtCore import QThread, Signal
from PySide6.QtWidgets import QHeaderView, QHBoxLayout, QVBoxLayout
from qfluentwidgets import (
    BodyLabel,
    CardWidget,
    CaptionLabel,
    FluentIcon,
    PrimaryPushButton,
    PushButton,
    StrongBodyLabel,
    TableWidget,
)

from app.flows.login_flow import (
    STEP_AGREE_NEXT,
    STEP_BUTTON_ORDER,
    STEP_CLICK_LOGIN,
    STEP_ENTER_APPLY,
    STEP_FILL_EXAM,
    STEP_GOTO,
    STEP_LABELS,
    STEP_OPEN_BROWSER,
    STEP_SAVE_NEXT,
    STEP_SELECT_ROW_NEXT,
    STEP_SOLVE_SLIDER,
    STEP_TYPE_ACCOUNT,
    STEP_TYPE_PASSWORD,
    STEP_UI_INDEX,
    STEP_VERIFY,
    STEP_WAIT_FORM,
)

STEPS: tuple[str, ...] = (
    "打开浏览器",
    "打开登录页",
    "等待登录页元素",
    "填写账号",
    "填写密码",
    "点击登录",
    "滑块验证",
    "校验结果",
    "点击报名",
    "保存并下一步",
    "勾选协议并下一步",
    "选中首行并下一步",
    "选择考试信息",
)

_STEP_ICONS = {
    STEP_OPEN_BROWSER: FluentIcon.PLAY,
    STEP_GOTO: FluentIcon.GLOBE,
    STEP_WAIT_FORM: FluentIcon.SEARCH,
    STEP_TYPE_ACCOUNT: FluentIcon.EDIT,
    STEP_TYPE_PASSWORD: FluentIcon.PIN,
    STEP_CLICK_LOGIN: FluentIcon.UP,
    STEP_SOLVE_SLIDER: FluentIcon.VIDEO,
    STEP_VERIFY: FluentIcon.CHECKBOX,
    STEP_ENTER_APPLY: FluentIcon.ADD,
    STEP_SAVE_NEXT: FluentIcon.SEND,
    STEP_AGREE_NEXT: FluentIcon.ACCEPT,
    STEP_SELECT_ROW_NEXT: FluentIcon.CHECKBOX,
    STEP_FILL_EXAM: FluentIcon.EDIT,
}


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
    """任务执行页：完整流程 + 分步测试"""

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._gateway: Any = None
        self._flow: Any = None
        self._runner: Any = None
        self._workers: list[QThread] = []
        self._step_btns: dict[str, PushButton] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # --- 完整流程 ---
        root.addWidget(StrongBodyLabel("完整流程", self))
        toolbar = QHBoxLayout()
        self.start_btn = PrimaryPushButton(FluentIcon.PLAY, "开始", self)
        self.parallel_btn = PrimaryPushButton(FluentIcon.PEOPLE, "多账号并行", self)
        self.stop_btn = PushButton(FluentIcon.CLOSE, "停止", self)
        self.stop_btn.setEnabled(False)
        toolbar.addWidget(self.start_btn)
        toolbar.addWidget(self.parallel_btn)
        toolbar.addWidget(self.stop_btn)
        toolbar.addStretch(1)
        root.addLayout(toolbar)

        self.status_label = BodyLabel("状态：就绪    浏览器：未连接", self)
        root.addWidget(self.status_label)

        # --- 分步测试（每个步骤单独按钮）---
        root.addWidget(StrongBodyLabel("分步测试", self))
        root.addWidget(
            CaptionLabel("按顺序点：打开浏览器 → 打开登录页 → 等待表单 → 填写账号/密码 → 点击登录 → 滑块验证 → 校验结果", self)
        )
        row1 = QHBoxLayout()
        row2 = QHBoxLayout()
        for i, step in enumerate(STEP_BUTTON_ORDER):
            icon = _STEP_ICONS.get(step, FluentIcon.PLAY)
            btn = PushButton(icon, STEP_LABELS[step], self)
            btn.clicked.connect(lambda _=False, s=step: self._on_step_button(s))
            self._step_btns[step] = btn
            (row1 if i < 6 else row2).addWidget(btn)
        row1.addStretch(1)
        row2.addStretch(1)
        root.addLayout(row1)
        root.addLayout(row2)

        # --- 步骤进度 ---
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

        self.start_btn.clicked.connect(self._on_start)
        self.parallel_btn.clicked.connect(self._on_start_parallel)
        self.stop_btn.clicked.connect(self._on_stop)

    # --- public hooks (wired by main_window) ---
    def bind_gateway(self, gateway: Any) -> None:
        self._gateway = gateway

    def bind_flow(self, flow: Any) -> None:
        """Shared LoginFlow so 分步按钮 and 完整流程 use the same browser session."""
        self._flow = flow
        if flow is not None and getattr(flow, "on_step", None) is None:
            flow.on_step = self._on_flow_step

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

    def _require_flow(self) -> Any:
        if self._flow is None:
            self.set_status("状态：未绑定登录流程")
            return None
        return self._flow

    def _credentials(self) -> tuple[str, str]:
        from app.core.accounts import ensure_current, get_current

        account = ensure_current() or get_current()
        if not account:
            raise RuntimeError("未配置当前账号（请先在「账号管理」添加并启用账号）")
        return account.username, account.password

    def _on_flow_step(self, step: str, status: str) -> None:
        idx = STEP_UI_INDEX.get(step, -1)
        if idx >= 0:
            self.mark_step(idx, status)

    def _on_step_button(self, step: str) -> None:
        """单独执行一个登录步骤（分步测试）。"""
        flow = self._require_flow()
        if flow is None:
            return

        label = STEP_LABELS.get(step, step)
        self.set_status(f"状态：执行 {label}…")

        def job() -> str:
            if step == STEP_OPEN_BROWSER:
                flow.step_open_browser()
                return f"{label}完成"
            if step == STEP_GOTO:
                flow.step_goto()
                return f"{label}完成"
            if step == STEP_WAIT_FORM:
                flow.step_wait_form()
                return f"{label}完成"
            if step == STEP_TYPE_ACCOUNT:
                username, _pwd = self._credentials()
                flow.step_type_account(username)
                return f"{label}完成"
            if step == STEP_TYPE_PASSWORD:
                _user, password = self._credentials()
                flow.step_type_password(password)
                return f"{label}完成"
            if step == STEP_CLICK_LOGIN:
                flow.step_click_login()
                return f"{label}完成"
            if step == STEP_SOLVE_SLIDER:
                flow.step_solve_slider()
                return f"{label}完成"
            if step == STEP_VERIFY:
                return flow.step_verify()
            if step == STEP_ENTER_APPLY:
                flow.step_enter_apply()
                return f"{label}完成"
            if step == STEP_SAVE_NEXT:
                flow.step_save_next()
                return f"{label}完成"
            if step == STEP_AGREE_NEXT:
                flow.step_agree_next()
                return f"{label}完成"
            if step == STEP_SELECT_ROW_NEXT:
                flow.step_select_row_next()
                return f"{label}完成"
            if step == STEP_FILL_EXAM:
                picked = flow.step_fill_exam()
                return f"{label}完成 " + " ".join(f"{k}={v}" for k, v in picked.items())
            return f"未知步骤 {step}"

        self._run_bg(job)

    def _on_start(self) -> None:
        self.reset_steps()
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        factory = getattr(self, "_runner_factory", None)
        if not factory:
            self.set_status("状态：未绑定任务 Runner")
            self.start_btn.setEnabled(True)
            self.parallel_btn.setEnabled(True)
            self.stop_btn.setEnabled(False)
            return
        self._runner = factory()
        # Prefer TaskRunner QThread signals (step progress + captcha logs).
        if hasattr(self._runner, "step_changed"):
            runner = self._runner
            runner.step_changed.connect(self._on_runner_step)
            if hasattr(runner, "log_line"):
                runner.log_line.connect(lambda line: self.set_status(f"状态：{line}"))
            if hasattr(runner, "finished_ok"):
                runner.finished_ok.connect(self._on_runner_finished)
            if hasattr(runner, "start"):
                runner.start()
                return
        self._run_bg(
            self._runner.run_login_from_config,
            on_ok=lambda _m: self._on_runner_finished(True, ""),
            on_err=lambda m: self._on_runner_finished(False, m),
        )

    def _on_runner_step(self, index: int, status: str) -> None:
        self.mark_step(index, status)

    def _on_runner_finished(self, ok: bool, message: str) -> None:
        self.start_btn.setEnabled(True)
        self.parallel_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        if ok:
            self.set_status(f"状态：{message or '完成'}")
        else:
            self.set_status(f"状态：失败 {message}")

    def _on_start_parallel(self) -> None:
        """按账号管理启用账号，最多 20 路并行（每账号独立 user-data）。"""
        self.reset_steps()
        self.start_btn.setEnabled(False)
        self.parallel_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        factory = getattr(self, "_runner_factory", None)
        if not factory:
            self.set_status("状态：未绑定任务 Runner")
            self.start_btn.setEnabled(True)
            self.parallel_btn.setEnabled(True)
            self.stop_btn.setEnabled(False)
            return
        self._runner = factory()
        runner = self._runner
        if hasattr(runner, "log_line"):
            runner.log_line.connect(lambda line: self.set_status(f"状态：{line}"))
        if hasattr(runner, "finished_ok"):
            runner.finished_ok.connect(self._on_parallel_finished)
        if hasattr(runner, "run_parallel_from_config"):
            self._run_bg(
                runner.run_parallel_from_config,
                on_ok=lambda m: self._on_parallel_finished(True, m),
                on_err=lambda m: self._on_parallel_finished(False, m),
            )
            return
        self._on_parallel_finished(False, "Runner 不支持多账号并行")

    def _on_parallel_finished(self, ok: bool, message: str) -> None:
        self.start_btn.setEnabled(True)
        self.parallel_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        if ok:
            self.set_status(f"状态：{message or '并行完成'}")
        else:
            self.set_status(f"状态：{message or '并行失败'}")

    def _on_stop(self) -> None:
        runner = self._runner
        if runner is not None and hasattr(runner, "request_stop"):
            runner.request_stop()
        self.start_btn.setEnabled(True)
        self.parallel_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.set_status("状态：已请求停止")


def _item(text: str):
    from PySide6.QtWidgets import QTableWidgetItem

    return QTableWidgetItem(text)
