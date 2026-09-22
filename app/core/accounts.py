"""Account store: load/save ``accounts.json`` and CRUD helpers."""

from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

from app.core import paths
from app.core.config import load_config, save_config


@dataclass
class Account:
    id: str = ""
    label: str = ""
    username: str = ""
    password: str = ""
    remark: str = ""
    enabled: bool = True


@dataclass
class AccountStore:
    accounts: list[Account] = field(default_factory=list)


def load_accounts(path: Path | None = None) -> list[Account]:
    file_path = path if path is not None else paths.accounts_path()
    if not file_path.exists():
        return []
    try:
        raw = json.loads(file_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    items = raw.get("accounts", []) if isinstance(raw, dict) else raw
    result: list[Account] = []
    if not isinstance(items, list):
        return result
    for item in items:
        if not isinstance(item, dict):
            continue
        result.append(
            Account(
                id=str(item.get("id", "")),
                label=str(item.get("label", "")),
                username=str(item.get("username", "")),
                password=str(item.get("password", "")),
                remark=str(item.get("remark", "")),
                enabled=bool(item.get("enabled", True)),
            )
        )
    return result


def save_accounts(accounts: list[Account], path: Path | None = None) -> None:
    file_path = path if path is not None else paths.accounts_path()
    file_path.parent.mkdir(parents=True, exist_ok=True)
    data = {"accounts": [asdict(a) for a in accounts]}
    file_path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )


def add_account(
    label: str,
    username: str,
    password: str,
    remark: str = "",
    enabled: bool = True,
    path: Path | None = None,
) -> Account:
    account = Account(
        id=uuid.uuid4().hex,
        label=label,
        username=username,
        password=password,
        remark=remark,
        enabled=enabled,
    )
    accounts = load_accounts(path)
    accounts.append(account)
    save_accounts(accounts, path)
    return account


def update_account(account: Account, path: Path | None = None) -> Account:
    accounts = load_accounts(path)
    for i, existing in enumerate(accounts):
        if existing.id == account.id:
            accounts[i] = account
            save_accounts(accounts, path)
            return account
    raise KeyError(f"account not found: {account.id}")


def delete_account(account_id: str, path: Path | None = None) -> bool:
    accounts = load_accounts(path)
    remaining = [a for a in accounts if a.id != account_id]
    if len(remaining) == len(accounts):
        return False
    save_accounts(remaining, path)
    return True


def get_current(path: Path | None = None) -> Account | None:
    """Return the account matching ``account.current_id`` from config."""
    cfg = load_config()
    current_id = cfg.account.current_id
    if not current_id:
        return None
    for account in load_accounts(path):
        if account.id == current_id:
            return account
    return None


def set_current(account_id: str) -> None:
    """Persist ``account.current_id`` into config.local.json."""
    cfg = load_config()
    cfg.account.current_id = account_id
    save_config(cfg)
