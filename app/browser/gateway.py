"""BrowserGateway: local Chrome + independent user-data-dir.

支持多开：每个账号传入独立 ``user_data_dir`` / ``debug_port``。
默认附加省内存启动参数（20 路并行时可明显压低单实例占用）。
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any, Optional

# 多开时压 Chrome 固定开销（勿用 --single-process，易崩）
MEMORY_SAVER_ARGS: tuple[str, ...] = (
    "--disable-gpu",
    "--disable-extensions",
    "--disable-background-networking",
    "--disable-component-update",
    "--disable-domain-reliability",
    "--disable-sync",
    "--disable-features=TranslateUI,AudioServiceOutOfProcess",
    "--disk-cache-size=1",
    "--media-cache-size=1",
    "--no-first-run",
    "--no-default-browser-check",
    "--renderer-process-limit=2",
)


class BrowserGateway:
    """Launch/attach local Chromium via DrissionPage."""

    def __init__(
        self,
        config: Any = None,
        *,
        user_data_dir: Optional[str | Path] = None,
        debug_port: Optional[int] = None,
    ) -> None:
        self.config = config
        self._user_data_dir_override = user_data_dir
        self._debug_port_override = debug_port
        self._page: Any = None

    @property
    def tab(self) -> Any:
        return self._page

    def _resolve_user_data(self) -> str:
        if self._user_data_dir_override:
            return str(self._user_data_dir_override)
        user_data = getattr(self.config, "user_data_dir", None) or getattr(
            self.config, "browser_user_data_dir", None
        )
        if not user_data:
            browser = getattr(self.config, "browser", None)
            if browser is not None:
                user_data = getattr(browser, "user_data_dir", None)
        if not user_data:
            from app.core.paths import browser_profile_dir

            user_data = str(browser_profile_dir())
        return str(user_data)

    def _resolve_port(self) -> Optional[int]:
        if self._debug_port_override is not None:
            return int(self._debug_port_override)
        port = getattr(self.config, "debug_port", None)
        if port is None:
            browser = getattr(self.config, "browser", None)
            if browser is not None:
                port = getattr(browser, "debug_port", 9222)
        return int(port) if port else None

    def _resolve_show(self) -> bool:
        show = getattr(self.config, "show_window", None)
        if show is None:
            browser = getattr(self.config, "browser", None)
            if browser is not None:
                show = getattr(browser, "show_window", True)
        if show is None:
            show = True
        return bool(show)

    def _build_options(self) -> Any:
        from DrissionPage import ChromiumOptions

        co = ChromiumOptions()
        user_data = self._resolve_user_data()
        Path(user_data).mkdir(parents=True, exist_ok=True)
        # DrissionPage API is set_user_data_path (not set_user_data_dir)
        co.set_user_data_path(str(user_data))

        exe = getattr(self.config, "executable_path", None) or getattr(
            self.config, "browser_executable_path", None
        )
        if not exe:
            browser = getattr(self.config, "browser", None)
            if browser is not None:
                exe = getattr(browser, "executable_path", None) or getattr(
                    browser, "browser_executable_path", None
                )
        if exe:
            co.set_browser_path(str(exe))

        port = self._resolve_port()
        if port:
            co.set_local_port(int(port))

        if self._resolve_show() is False:
            co.headless(True)

        # 省内存参数（多开时尤为重要）
        set_arg = getattr(co, "set_argument", None)
        if callable(set_arg):
            for arg in MEMORY_SAVER_ARGS:
                try:
                    set_arg(arg)
                except Exception:  # noqa: BLE001
                    pass
            try:
                set_arg("--start-maximized")
            except Exception:  # noqa: BLE001
                pass

        return co

    def open(self) -> Any:
        from DrissionPage import ChromiumPage

        self._page = ChromiumPage(self._build_options())
        self._maximize_window()
        return self._page

    def _maximize_window(self) -> None:
        """打开后最大化窗口。"""
        page = self._page
        if page is None:
            return
        # DrissionPage: page.set.window.max()
        try:
            setter = getattr(page, "set", None)
            window = getattr(setter, "window", None) if setter is not None else None
            max_fn = getattr(window, "max", None) if window is not None else None
            if callable(max_fn):
                max_fn()
                return
        except Exception:  # noqa: BLE001
            pass
        try:
            if callable(getattr(page, "maximize", None)):
                page.maximize()
        except Exception:  # noqa: BLE001
            pass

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
