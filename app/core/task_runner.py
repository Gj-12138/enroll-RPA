"""TaskRunner: run LoginFlow off the UI thread."""

from __future__ import annotations

from typing import Any, Optional

from PySide6.QtCore import QThread, Signal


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
        account = get_current()
        if not account:
            raise RuntimeError("未配置当前账号")
        return self._run(cfg, account.username, account.password)

    def run_login(self, username: str, password: str) -> Optional[str]:
        from app.core.config import load_config

        cfg = self.config or load_config()
        return self._run(cfg, username, password)

    def _run(self, cfg: Any, username: str, password: str) -> Optional[str]:
        from app.browser.gateway import BrowserGateway
        from app.browser.slider_captcha import SliderCaptchaSolver
        from app.flows.login_flow import LoginFlow
        from app.pages.login_page import LoginPage

        gateway = BrowserGateway(cfg)
        page = LoginPage(gateway)
        captcha = SliderCaptchaSolver(gateway, log=self.log_line.emit)
        flow = LoginFlow(gateway, page, captcha_solver=captcha)

        self.log_line.emit("打开浏览器")
        self.step_changed.emit(0, "进行中")
        result = flow.run(username, password)
        if result.success:
            self.step_changed.emit(6, "完成")
            self.finished_ok.emit(True, result.message)
            return result.message
        self.finished_ok.emit(False, result.message)
        raise RuntimeError(result.message)

    def run(self) -> None:  # QThread entry
        try:
            self.run_login_from_config()
        except Exception as exc:  # noqa: BLE001
            self.finished_ok.emit(False, str(exc))
