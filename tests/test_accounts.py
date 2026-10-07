from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core import paths
from app.core.accounts import (
    Account,
    add_account,
    delete_account,
    get_current,
    load_accounts,
    save_accounts,
    set_current,
    update_account,
)
from app.core.config import load_config, save_config


@pytest.fixture
def data_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "app-data"
    monkeypatch.setenv(paths.ENV_APP_DATA_ROOT, str(root))
    root.mkdir(parents=True, exist_ok=True)
    return root


def test_load_accounts_missing_file(data_root: Path) -> None:
    assert load_accounts() == []


def test_save_load_roundtrip(data_root: Path) -> None:
    accounts = [
        Account(
            id="a1",
            label="张三",
            username="13800000000",
            password="pw1",
            remark="主号",
            enabled=True,
        ),
        Account(
            id="a2",
            label="李四",
            username="410101199001011234",
            password="pw2",
            remark="备用",
            enabled=False,
        ),
    ]
    save_accounts(accounts)
    path = paths.accounts_path()
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert raw["accounts"][0]["username"] == "13800000000"
    assert raw["accounts"][1]["enabled"] is False

    loaded = load_accounts()
    assert len(loaded) == 2
    assert loaded[0].label == "张三"
    assert loaded[1].password == "pw2"
    assert loaded[1].enabled is False


def test_add_account(data_root: Path) -> None:
    acc = add_account("主号", "user1", "secret", remark="r1")
    assert acc.id
    accounts = load_accounts()
    assert len(accounts) == 1
    assert accounts[0].username == "user1"
    assert accounts[0].password == "secret"
    assert accounts[0].remark == "r1"
    assert accounts[0].enabled is True


def test_update_account(data_root: Path) -> None:
    acc = add_account("old", "u", "p")
    acc.label = "new"
    acc.password = "p2"
    acc.enabled = False
    update_account(acc)
    loaded = load_accounts()
    assert loaded[0].label == "new"
    assert loaded[0].password == "p2"
    assert loaded[0].enabled is False


def test_update_account_missing_raises(data_root: Path) -> None:
    with pytest.raises(KeyError):
        update_account(Account(id="nope", label="x", username="u", password="p"))


def test_delete_account(data_root: Path) -> None:
    acc = add_account("a", "u", "p")
    assert delete_account(acc.id) is True
    assert load_accounts() == []
    assert delete_account(acc.id) is False


def test_get_current_uses_account_current_id(data_root: Path) -> None:
    assert get_current() is None

    acc1 = add_account("a", "u1", "p1")
    acc2 = add_account("b", "u2", "p2")

    cfg = load_config()
    cfg.account.current_id = acc2.id
    save_config(cfg)

    current = get_current()
    assert current is not None
    assert current.id == acc2.id
    assert current.username == "u2"

    set_current(acc1.id)
    assert load_config().account.current_id == acc1.id
    assert get_current().id == acc1.id


def test_get_current_falls_back_when_not_set(data_root: Path) -> None:
    """未设「当前账号」时回退到第一个启用账号，任务页不再误报未配置。"""
    assert get_current() is None
    acc1 = add_account("a", "u1", "p1")
    add_account("b", "u2", "p2")
    set_current("")
    # 回退到第一个启用账号
    assert get_current() is not None
    assert get_current().id == acc1.id

    from app.core.accounts import ensure_current

    ensured = ensure_current()
    assert ensured is not None
    assert load_config().account.current_id == acc1.id


def test_delete_current_account_repoints(data_root: Path) -> None:
    acc1 = add_account("a", "u1", "p1")
    acc2 = add_account("b", "u2", "p2")
    set_current(acc1.id)
    assert delete_account(acc1.id) is True
    assert load_config().account.current_id == acc2.id
    assert get_current().id == acc2.id
