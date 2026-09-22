"""Explicit wait helpers for DrissionPage scopes (page or element)."""

from __future__ import annotations

import time
from typing import Any


def wait_css(
    scope_ele_or_page: Any,
    css: str,
    timeout: float = 15,
    retry: int = 5,
) -> Any | None:
    """Wait until a CSS selector matches under ``scope_ele_or_page``.

    Works with any scope exposing ``.ele(css, timeout=...)`` (DrissionPage
    ChromiumPage / ChromiumElement). Polls up to ``retry`` attempts within
    ``timeout`` seconds. Returns the element, or ``None`` on timeout.
    """
    selector = css if css.startswith("css:") else f"css:{css}"
    attempts = max(1, int(retry))
    deadline = time.monotonic() + max(0.0, float(timeout))

    for attempt in range(attempts):
        try:
            ele = scope_ele_or_page.ele(selector, timeout=0)
            if ele:
                return ele
        except Exception:
            pass
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        pause = min(0.2, remaining / max(1, attempts - attempt))
        if pause > 0:
            time.sleep(pause)

    return None
