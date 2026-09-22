"""TaskRunner: QThread worker that runs the login flow off the UI thread."""

from __future__ import annotations

from typing import Any

try:
    from PySide6.QtCore import QThread, Signal
except ImportError:  # pragma: no cover - unit tests without PySide6
    QThread = object  # type: ignore[misc, assignment]

    class Signal:  # type: ignore[no-redef]
        def __init__(self, *args: Any) -> None:
            self._args = args

        def __get__(self, obj: Any, objtype: Any = None) -> Any:
            return self

        def emit(self, *args: Any) -> None:
            pass

        def connect(self, *args: Any, **kwargs: Any) -> None:
            pass


class TaskRunner(QThread):
    """Background login task with UI-facing signals.

    Signals:
        step_changed(int, str): (step_index, step_name)
        log_line(str): one log line for the UI log page
        finished(bool, str): (success, message) when the task ends
        need_manual(str): human verification required (slider / SMS)
    """

    step_changed = Signal(int, str)
    log_line = Signal(str)
    finished = Signal(bool, str)
    need_manual = Signal(str)

    def __init__(self, config: Any = None, parent: Any = None) -> None:
        super().__init__(parent)
        self.config = config
        self._username = ""
        self._password = ""

    def set_credentials(self, username: str, password: str) -> None:
        self._username = username
        self._password = password

    def run_login(self, username: str, password: str) -> None:
        """Run LoginFlow. Import is lazy so tests can mock ``app.flows.login_flow``.

        Import failure is tolerated until T5 lands.
        """
        self._username = username
        self._password = password
        try:
            from app.flows.login_flow import LoginFlow
        except ImportError as exc:
            self.log_line.emit(f"LoginFlow unavailable: {exc}")
            self.finished.emit(False, f"LoginFlow unavailable: {exc}")
            return

        try:
            flow = LoginFlow(self.config)
            result = flow.run(username, password)
        except Exception as exc:  # noqa: BLE001 - surface any flow error to UI
            self.log_line.emit(f"login failed: {exc}")
            self.finished.emit(False, str(exc))
            return

        success = bool(getattr(result, "success", result is not None))
        message = str(getattr(result, "message", "done"))
        self.finished.emit(success, message)

    def run(self) -> None:
        self.run_login(self._username, self._password)
