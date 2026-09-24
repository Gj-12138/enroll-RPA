"""FluentWindow shell + four navigation pages."""

from __future__ import annotations

from typing import Any, Optional

from qfluentwidgets import FluentIcon, FluentWindow, InfoBar, InfoBarPosition


def show_success(parent: Any, title: str, content: str = "") -> None:
    InfoBar.success(title, content, parent=parent, position=InfoBarPosition.TOP, duration=2500)


def show_error(parent: Any, title: str, content: str = "") -> None:
    InfoBar.error(title, content, parent=parent, position=InfoBarPosition.TOP, duration=4000)


def show_warning(parent: Any, title: str, content: str = "") -> None:
    InfoBar.warning(title, content, parent=parent, position=InfoBarPosition.TOP, duration=3000)


class MainWindow(FluentWindow):
    """Main window: NavigationInterface + 任务执行 / 账号管理 / 日志 / 设置."""

    def __init__(self, parent: Optional[Any] = None) -> None:
        super().__init__(parent)
        from app.core.paths import DISPLAY_NAME

        self.setWindowTitle(DISPLAY_NAME)

        from app.ui.pages.account_page import AccountPage
        from app.ui.pages.log_page import LogPage
        from app.ui.pages.settings_page import SettingsPage
        from app.ui.pages.task_page import TaskPage

        self.task_page = TaskPage(self)
        self.account_page = AccountPage(self)
        self.log_page = LogPage(self)
        self.settings_page = SettingsPage(self)
        self.task_page.setObjectName("taskPage")
        self.account_page.setObjectName("accountPage")
        self.log_page.setObjectName("logPage")
        self.settings_page.setObjectName("settingsPage")

        self.addSubInterface(self.task_page, FluentIcon.PLAY, "任务执行")
        self.addSubInterface(self.account_page, FluentIcon.PEOPLE, "账号管理")
        self.addSubInterface(self.log_page, FluentIcon.DOCUMENT, "日志")
        self.addSubInterface(self.settings_page, FluentIcon.SETTING, "设置")

        self.navigationInterface.setExpandWidth(200)
        self.resize(960, 640)
        self.setMinimumSize(800, 520)

        self._wire_task_page()
        self._setup_logger()

    def _wire_task_page(self) -> None:
        """Bind BrowserGateway + shared LoginFlow + TaskRunner factory."""
        try:
            from app.browser.gateway import BrowserGateway
            from app.browser.slider_captcha import SliderCaptchaSolver
            from app.core.config import load_config
            from app.core.task_runner import TaskRunner
            from app.flows.login_flow import LoginFlow
            from app.pages.apply_page import ApplyPage
            from app.pages.login_page import LoginPage
        except ImportError:
            return

        cfg = load_config()
        gateway = BrowserGateway(cfg)
        page = LoginPage(gateway)
        apply_page = ApplyPage(gateway)
        captcha = SliderCaptchaSolver(gateway, log=self._log_to_page)
        flow = LoginFlow(
            gateway, page, captcha_solver=captcha, apply_page=apply_page
        )
        self.task_page.bind_gateway(gateway)
        self.task_page.bind_flow(flow)
        self.task_page.bind_runner_factory(lambda: TaskRunner(cfg))

    def _log_to_page(self, message: str) -> None:
        try:
            self.log_page.append_line(message)
        except Exception:  # noqa: BLE001
            pass

    def _setup_logger(self) -> None:
        """Mirror app logs onto the log page (only log surface in the UI)."""
        try:
            from app.core.logger import setup_logger
        except ImportError:
            return

        def _on_log(message: str) -> None:
            self.log_page.append_line(message)

        try:
            setup_logger(callback=_on_log)
        except Exception:  # noqa: BLE001
            pass

    def closeEvent(self, event: Any) -> None:  # noqa: N802
        runner = getattr(self.task_page, "_runner", None)
        if runner is not None:
            try:
                if runner.isRunning():
                    runner.requestInterruption()
                    runner.wait(1500)
            except Exception:  # noqa: BLE001
                pass
        gateway = getattr(self.task_page, "_gateway", None)
        if gateway is not None:
            try:
                gateway.close()
            except Exception:  # noqa: BLE001
                pass
        super().closeEvent(event)
