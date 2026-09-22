"""BrowserGateway: DrissionPage wrapper for local Chrome with isolated profile."""

from __future__ import annotations

import time
from typing import Any

try:
    from DrissionPage import ChromiumOptions, ChromiumPage
except ImportError:  # pragma: no cover - unit tests without DrissionPage
    ChromiumOptions = None  # type: ignore[assignment, misc]
    ChromiumPage = None  # type: ignore[assignment, misc]


class BrowserGateway:
    """Launch/attach local Chrome using an isolated user-data-dir.

    Uses DrissionPage ``ChromiumOptions`` / ``ChromiumPage``. Import is
    optional at module level so unit tests can monkeypatch the classes.
    """

    def __init__(self, config: Any) -> None:
        self.config = config
        self._page: Any = None

    def _build_options(self) -> Any:
        if ChromiumOptions is None:
            raise ImportError(
                "DrissionPage is not installed; install requirements.txt first"
            )
        co = ChromiumOptions()
        browser = getattr(self.config, "browser", None)
        user_data_dir = getattr(browser, "user_data_dir", "") or ""
        if user_data_dir:
            co.set_user_data_dir(str(user_data_dir))
        debug_port = getattr(browser, "debug_port", 9222)
        if debug_port:
            co.set_local_port(int(debug_port))
        executable_path = getattr(browser, "executable_path", "") or ""
        if executable_path:
            co.set_browser_path(str(executable_path))

        # Default: visible window (show_window=True). Only headless when asked.
        show_window = bool(getattr(browser, "show_window", True))
        task = getattr(self.config, "task", None)
        task_headless = bool(getattr(task, "headless", False))
        if (not show_window) or task_headless:
            co.headless(True)
        return co

    def open(self) -> Any:
        """Attach to an existing debug-port Chrome or launch a new one."""
        if ChromiumPage is None:
            raise ImportError(
                "DrissionPage is not installed; install requirements.txt first"
            )
        co = self._build_options()
        # ChromiumPage(co) attaches when a matching local-port instance exists.
        self._page = ChromiumPage(co)
        return self._page

    @property
    def tab(self) -> Any:
        if self._page is None:
            raise RuntimeError("Browser is not open; call open() first")
        return self._page

    def goto(self, url: str) -> None:
        self.tab.get(url)

    def sleep_s(self, seconds: float) -> None:
        time.sleep(seconds)

    def close(self) -> None:
        if self._page is None:
            return
        quit_fn = getattr(self._page, "quit", None)
        if callable(quit_fn):
            quit_fn()
        self._page = None
