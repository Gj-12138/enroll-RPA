"""BrowserGateway: local Chrome + independent user-data-dir."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Optional


class BrowserGateway:
    """Launch/attach local Chromium via DrissionPage."""

    def __init__(self, config: Any = None) -> None:
        self.config = config
        self._page: Any = None

    @property
    def tab(self) -> Any:
        return self._page

    def _build_options(self) -> Any:
        from DrissionPage import ChromiumOptions

        co = ChromiumOptions()
        user_data = getattr(self.config, "user_data_dir", None) or getattr(
            self.config, "browser_user_data_dir", None
        )
        if not user_data:
            from app.core.paths import browser_profile_dir

            user_data = str(browser_profile_dir())
        Path(user_data).mkdir(parents=True, exist_ok=True)
        # DrissionPage API is set_user_data_path (not set_user_data_dir)
        co.set_user_data_path(str(user_data))

        exe = getattr(self.config, "executable_path", None) or getattr(
            self.config, "browser_executable_path", None
        )
        if exe:
            co.set_browser_path(str(exe))

        port = getattr(self.config, "debug_port", 9222)
        if port:
            co.set_local_port(int(port))

        show = getattr(self.config, "show_window", True)
        if show is False:
            co.headless(True)

        return co

    def open(self) -> Any:
        from DrissionPage import ChromiumPage

        self._page = ChromiumPage(self._build_options())
        return self._page

    def goto(self, url: str) -> None:
        if self._page is None:
            self.open()
        self._page.get(url)

    def sleep_s(self, seconds: float) -> None:
        time.sleep(seconds)

    def screenshot(self, name: str) -> Optional[Path]:
        try:
            from app.core.paths import screenshots_dir

            out = screenshots_dir() / f"{name}.png"
            if self._page is not None:
                self._page.get_screenshot(path=str(out))
                return out
        except Exception:
            return None
        return None

    def close(self) -> None:
        try:
            if self._page is not None:
                self._page.quit()
        except Exception:
            pass
        self._page = None
