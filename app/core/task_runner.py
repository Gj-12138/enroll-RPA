"""TaskRunner: run LoginFlow off the UI thread."""

from __future__ import annotations

from typing import Any, Optional

from PySide6.QtCore import QThread, Signal

from app.flows.login_flow import STEP_UI_INDEX


class TaskRunner(QThread):
    """Drive one login attempt on a worker thread."""

    step_changed = Signal(int, str)
    log_line = Signal(str)
    finished_ok = Signal(bool, str)
    need_manual = Signal(str)

    def __init__(self, config: Any, parent: Any = None) -> None:
        super().__init__(parent)
        self.config = config
        self._stop = False

    def request_stop(self) -> None:
        self._stop = True

    def run_login_from_config(self) -> Optional[str]:
        """Load current account and run login. Called from UI worker."""
        from app.core.accounts import get_current
        from app.core.config import load_config

        cfg = self.config or load_config()
        from app.core.accounts import ensure_current

        account = ensure_current() or get_current()
        if not account:
            raise RuntimeError("未配置当前账号（请在「账号管理」添加并启用账号）")
        return self._run(cfg, account.username, account.password)

    def run_login(self, username: str, password: str) -> Optional[str]:
        from app.core.config import load_config

        cfg = self.config or load_config()
        return self._run(cfg, username, password)

    def _on_flow_step(self, step: str, status: str) -> None:
        idx = STEP_UI_INDEX.get(step, -1)
        if idx >= 0:
            self.step_changed.emit(idx, status)
        label = step
        try:
            from app.flows.login_flow import STEP_LABELS

            label = STEP_LABELS.get(step, step)
        except Exception:  # noqa: BLE001
            pass
        self.log_line.emit(f"{label}: {status}")

    def run_parallel_from_config(self) -> Optional[str]:
        """并行跑账号管理页全部启用账号（每账号独立 user-data）。"""
        from app.core.config import load_config
        from app.core.parallel_runner import run_enabled_accounts

        cfg = self.config or load_config()

        def log(msg: str) -> None:
            self.log_line.emit(msg)

        def on_result(item) -> None:
            state = "完成" if item.success else "失败"
            self.log_line.emit(f"[{item.label}] {state}: {item.message}")

        summary = run_enabled_accounts(cfg, log=log, on_result=on_result)
        message = summary.format_message()
        self.finished_ok.emit(summary.fail_count == 0, message)
        return message

    def _run(self, cfg: Any, username: str, password: str) -> Optional[str]:
        from app.browser.gateway import BrowserGateway
        from app.browser.slider_captcha import SliderCaptchaSolver
        from app.flows.login_flow import LoginFlow
        from app.pages.apply_page import ApplyPage
        from app.pages.login_page import LoginPage

        gateway = BrowserGateway(cfg)
        page = LoginPage(gateway)
        apply_page = ApplyPage(gateway)
        captcha = SliderCaptchaSolver(gateway, log=self.log_line.emit)
        flow = LoginFlow(
            gateway,
            page,
            captcha_solver=captcha,
            on_step=self._on_flow_step,
            apply_page=apply_page,
        )

        self.log_line.emit("打开浏览器")
        result = flow.run(username, password)
        if result.success:
            self.finished_ok.emit(True, result.message)
            return result.message
        self.finished_ok.emit(False, result.message)
        raise RuntimeError(result.message)

    def run(self) -> None:  # QThread entry
        try:
            self.run_login_from_config()
        except Exception as exc:  # noqa: BLE001
            self.finished_ok.emit(False, str(exc))
