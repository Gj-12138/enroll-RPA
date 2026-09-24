"""Multi-account parallel runner: up to N isolated browsers, one per account.

并发数 = ``min(task.max_parallel, 启用账号数)``，上限约定 20。
每账号独立 user-data（``browser-profiles/<account_id>``）与调试端口。
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

DEFAULT_MAX_PARALLEL = 20
HARD_MAX_PARALLEL = 20

LogFn = Callable[[str], None]


@dataclass
class AccountRunResult:
    account_id: str
    label: str
    username: str
    success: bool
    message: str
    step: str = ""


@dataclass
class ParallelSummary:
    results: list[AccountRunResult] = field(default_factory=list)

    @property
    def success_count(self) -> int:
        return sum(1 for r in self.results if r.success)

    @property
    def fail_count(self) -> int:
        return sum(1 for r in self.results if not r.success)

    def format_message(self) -> str:
        return f"并行完成：成功 {self.success_count} / 失败 {self.fail_count} / 共 {len(self.results)}"


def resolve_worker_count(account_count: int, max_parallel: Optional[int] = None) -> int:
    """同时开几路：min(max_parallel, 账号数)，硬上限 20。"""
    limit = DEFAULT_MAX_PARALLEL if max_parallel is None else int(max_parallel)
    limit = max(0, min(limit, HARD_MAX_PARALLEL))
    return max(0, min(limit, max(0, int(account_count))))


def run_one_account(
    cfg: Any,
    account: Any,
    *,
    index: int,
    log: Optional[LogFn] = None,
) -> AccountRunResult:
    """单账号完整 LoginFlow（独立 profile + 独立端口）。"""
    from app.browser.gateway import BrowserGateway
    from app.browser.slider_captcha import SliderCaptchaSolver
    from app.core.paths import browser_profile_for
    from app.flows.login_flow import LoginFlow
    from app.pages.apply_page import ApplyPage
    from app.pages.login_page import LoginPage

    _log = log or (lambda _m: None)
    account_id = getattr(account, "id", "") or f"idx{index}"
    label = getattr(account, "label", "") or getattr(account, "username", "") or account_id
    username = getattr(account, "username", "")
    password = getattr(account, "password", "")

    profile = browser_profile_for(account_id)
    port_base = int(getattr(getattr(cfg, "task", None), "parallel_port_base", 9300) or 9300)
    debug_port = port_base + index

    prefix = f"[{label}]"
    gateway = BrowserGateway(cfg, user_data_dir=profile, debug_port=debug_port)
    try:
        _log(f"{prefix} 启动浏览器 profile={profile.name} port={debug_port}")
        page = LoginPage(gateway)
        apply_page = ApplyPage(gateway)
        captcha = SliderCaptchaSolver(gateway, log=lambda m: _log(f"{prefix} {m}"))

        def on_step(step: str, status: str) -> None:
            try:
                from app.flows.login_flow import STEP_LABELS

                name = STEP_LABELS.get(step, step)
            except Exception:  # noqa: BLE001
                name = step
            _log(f"{prefix} {name}: {status}")

        flow = LoginFlow(
            gateway,
            page,
            captcha_solver=captcha,
            on_step=on_step,
            apply_page=apply_page,
        )
        result = flow.run(username, password)
        return AccountRunResult(
            account_id=account_id,
            label=label,
            username=username,
            success=result.success,
            message=result.message,
            step=result.step,
        )
    except Exception as exc:  # noqa: BLE001
        msg = str(exc) or type(exc).__name__
        _log(f"{prefix} 失败: {msg}")
        return AccountRunResult(
            account_id=account_id,
            label=label,
            username=username,
            success=False,
            message=msg,
        )
    finally:
        try:
            gateway.close()
        except Exception:  # noqa: BLE001
            pass
        _log(f"{prefix} 浏览器已关闭")


def run_parallel(
    cfg: Any,
    accounts: list[Any],
    *,
    max_parallel: Optional[int] = None,
    log: Optional[LogFn] = None,
    on_result: Optional[Callable[[AccountRunResult], None]] = None,
) -> ParallelSummary:
    """并行跑多个账号；每个账号独立 user-data。"""
    _log = log or (lambda _m: None)
    workers = resolve_worker_count(len(accounts), max_parallel)
    summary = ParallelSummary()
    if workers <= 0:
        _log("没有可跑的启用账号")
        return summary

    cfg_max = getattr(getattr(cfg, "task", None), "max_parallel", DEFAULT_MAX_PARALLEL)
    _log(f"多账号并行：{workers} 路（账号 {len(accounts)}，上限 {cfg_max}）")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        future_map = {
            pool.submit(run_one_account, cfg, account, index=i, log=log): account
            for i, account in enumerate(accounts)
        }
        for fut in as_completed(future_map):
            try:
                item = fut.result()
            except Exception as exc:  # noqa: BLE001
                account = future_map[fut]
                item = AccountRunResult(
                    account_id=getattr(account, "id", ""),
                    label=getattr(account, "label", ""),
                    username=getattr(account, "username", ""),
                    success=False,
                    message=str(exc) or type(exc).__name__,
                )
            summary.results.append(item)
            if on_result is not None:
                on_result(item)

    _log(summary.format_message())
    return summary


def enabled_accounts() -> list[Any]:
    from app.core.accounts import load_accounts

    return [a for a in load_accounts() if getattr(a, "enabled", True)]


def run_enabled_accounts(
    cfg: Any,
    *,
    max_parallel: Optional[int] = None,
    log: Optional[LogFn] = None,
    on_result: Optional[Callable[[AccountRunResult], None]] = None,
) -> ParallelSummary:
    """按账号管理页「启用」账号并行执行。"""
    accounts = enabled_accounts()
    limit = max_parallel
    if limit is None:
        limit = getattr(getattr(cfg, "task", None), "max_parallel", DEFAULT_MAX_PARALLEL)
    return run_parallel(
        cfg, accounts, max_parallel=limit, log=log, on_result=on_result
    )
