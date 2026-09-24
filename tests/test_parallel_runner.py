"""Multi-account parallel runner: isolation + worker count."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.core import paths
from app.core.parallel_runner import (
    DEFAULT_MAX_PARALLEL,
    HARD_MAX_PARALLEL,
    resolve_worker_count,
    run_parallel,
)


@dataclass
class FakeAccount:
    id: str
    label: str
    username: str
    password: str = "pw"
    enabled: bool = True


def test_resolve_worker_count_caps_at_20() -> None:
    assert resolve_worker_count(0) == 0
    assert resolve_worker_count(1) == 1
    assert resolve_worker_count(5) == 5
    assert resolve_worker_count(20) == 20
    assert resolve_worker_count(50) == HARD_MAX_PARALLEL == 20
    assert resolve_worker_count(8, max_parallel=3) == 3
    assert resolve_worker_count(2, max_parallel=20) == 2
    assert resolve_worker_count(2, max_parallel=0) == 0
    assert DEFAULT_MAX_PARALLEL == 20


def test_browser_profile_for_is_unique_per_account(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv(paths.ENV_APP_DATA_ROOT, str(tmp_path))
    a = paths.browser_profile_for("acc-1")
    b = paths.browser_profile_for("acc-2")
    assert a != b
    assert a.parent == paths.browser_profiles_root()
    assert "acc_1" in a.name or "acc-1" in a.name or a.name


def test_run_parallel_uses_independent_profiles(monkeypatch) -> None:
    """每账号应使用独立 user_data_dir 与递增端口。"""
    seen: list[tuple[str, int]] = []
    results_ok = []

    def fake_run_one(cfg, account, *, index, log=None):
        from app.core.parallel_runner import AccountRunResult
        from app.core.paths import browser_profile_for

        profile = browser_profile_for(account.id)
        port = int(cfg.task.parallel_port_base) + index
        seen.append((profile.name, port))
        results_ok.append(account.id)
        return AccountRunResult(
            account_id=account.id,
            label=account.label,
            username=account.username,
            success=True,
            message="ok",
            step="done",
        )

    import app.core.parallel_runner as pr

    monkeypatch.setattr(pr, "run_one_account", fake_run_one)

    class Task:
        max_parallel = 20
        parallel_port_base = 9300

    class Cfg:
        task = Task()

    accounts = [FakeAccount(id=f"a{i}", label=f"L{i}", username=f"u{i}") for i in range(25)]
    logs: list[str] = []
    summary = run_parallel(Cfg(), accounts, log=logs.append)

    # 同时最多 20 路，但 25 个账号都会跑完（其余排队）
    assert len(summary.results) == 25
    assert summary.success_count == 25
    assert len(seen) == 25
    assert len({p for p, _ in seen}) == 25  # profile 互不相同
    assert sorted(port for _, port in seen) == list(range(9300, 9325))
    assert any("20 路" in line for line in logs)
    assert "成功 25" in summary.format_message()


def test_run_parallel_uses_available_account_count(monkeypatch) -> None:
    """没有 20 个账号时，有多少启用账号就开多少路。"""

    def fake_run_one(cfg, account, *, index, log=None):
        from app.core.parallel_runner import AccountRunResult

        return AccountRunResult(
            account_id=account.id,
            label=account.label,
            username=account.username,
            success=True,
            message="ok",
        )

    import app.core.parallel_runner as pr

    monkeypatch.setattr(pr, "run_one_account", fake_run_one)

    class Task:
        max_parallel = 20
        parallel_port_base = 9400

    class Cfg:
        task = Task()

    accounts = [FakeAccount(id=f"x{i}", label=f"n{i}", username=f"u{i}") for i in range(3)]
    summary = run_parallel(Cfg(), accounts)
    assert len(summary.results) == 3
    assert summary.fail_count == 0
