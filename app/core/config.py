"""Application config: load/save ``config.local.json`` under APP_DATA_ROOT."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path
from typing import Any

from app.core import paths

LOGIN_URL = (
    "https://login.hnzwfw.gov.cn/login/index"
    "?backUrl=https://pxks.hnsajj.com:8443/prod-api/examinee/stuLogin/receiveTicket"
)


@dataclass
class BrowserConfig:
    executable_path: str = ""
    user_data_dir: str = ""
    debug_port: int = 9222
    show_window: bool = True


@dataclass
class SiteConfig:
    login_url: str = LOGIN_URL


@dataclass
class UIConfig:
    theme: str = "auto"


@dataclass
class TaskConfig:
    headless: bool = False
    timeout_s: int = 15
    retry: int = 5
    # 多账号并行上限（用户约定最多 20；实际并发 = min(max_parallel, 启用账号数)）
    max_parallel: int = 20
    # 并行时调试端口起点：base, base+1, …（避开单开默认 9222）
    parallel_port_base: int = 9300


@dataclass
class AccountRef:
    current_id: str = ""


@dataclass
class AppConfig:
    browser: BrowserConfig = field(default_factory=BrowserConfig)
    site: SiteConfig = field(default_factory=SiteConfig)
    ui: UIConfig = field(default_factory=UIConfig)
    task: TaskConfig = field(default_factory=TaskConfig)
    account: AccountRef = field(default_factory=AccountRef)


def default_config() -> AppConfig:
    cfg = AppConfig()
    cfg.browser.user_data_dir = str(paths.browser_profile_dir())
    return cfg


def _merge_dataclass(instance: Any, data: dict[str, Any]) -> Any:
    if not isinstance(data, dict):
        return instance
    for f in fields(instance):
        if f.name not in data:
            continue
        value = data[f.name]
        current = getattr(instance, f.name)
        if hasattr(current, "__dataclass_fields__") and isinstance(value, dict):
            _merge_dataclass(current, value)
        else:
            setattr(instance, f.name, value)
    return instance


def load_config(path: Path | None = None) -> AppConfig:
    cfg = default_config()
    file_path = path if path is not None else paths.config_path()
    if not file_path.exists():
        return cfg
    try:
        raw = json.loads(file_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return cfg
    if isinstance(raw, dict):
        _merge_dataclass(cfg, raw)
    if not cfg.browser.user_data_dir:
        cfg.browser.user_data_dir = str(paths.browser_profile_dir())
    return cfg


def save_config(config: AppConfig, path: Path | None = None) -> None:
    file_path = path if path is not None else paths.config_path()
    file_path.parent.mkdir(parents=True, exist_ok=True)
    data = asdict(config)
    file_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
