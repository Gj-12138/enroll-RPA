"""Account management page: list + CRUD form. Persists to accounts.json."""

from __future__ import annotations

from typing import Any, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QHeaderView, QVBoxLayout, QWidget
from qfluentwidgets import (
    CardWidget,
    FluentIcon,
    PrimaryPushButton,
    PushButton,
    SubtitleLabel,
    SwitchButton,
    TableWidget,
    TransparentToolButton,
)

from app.ui.widgets.account_form import AccountForm


def _accounts_mod() -> Any:
    from app.core import accounts as accounts_mod

    return accounts_mod


def _paths_mod() -> Any:
    from app.core import paths

    return paths


class ConfirmDialog:
    """Thin wrapper so pages can lazily build MessageBoxBase confirms."""

    @staticmethod
    def ask(parent: Any, title: str, content: str) -> bool:
        from qfluentwidgets import BodyLabel, MessageBoxBase, SubtitleLabel

        class _Confirm(MessageBoxBase):
            def __init__(self) -> None:
                super().__init__(parent)
                self.titleLabel = SubtitleLabel(title, self)
                self.bodyLabel = BodyLabel(content, self)
                self.viewLayout.addWidget(self.titleLabel)
                self.viewLayout.addWidget(self.bodyLabel)
                self.yesButton.setText("确定")
                self.cancelButton.setText("取消")

        dialog = _Confirm()
        return bool(dialog.exec())


class AccountPage(CardWidget):
    """账号管理页."""

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        header = QHBoxLayout()
        header.addWidget(SubtitleLabel("账号列表", self))
        header.addStretch(1)
        self.add_btn = PrimaryPushButton(FluentIcon.ADD, "新增账号", self)
        header.addWidget(self.add_btn)
        root.addLayout(header)

        self.table = TableWidget(self)
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["昵称", "账号", "备注", "启用", "操作"])
        self.table.setSelectionBehavior(TableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(TableWidget.EditTrigger.NoEditTriggers)
        h = self.table.horizontalHeader()
        h.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        h.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        h.setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        h.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        h.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        root.addWidget(self.table, 1)

        self.form = AccountForm(self)
        root.addWidget(self.form)

        self.add_btn.clicked.connect(self._on_add)
        self.form.saved.connect(self._on_save)
        self.form.cancelled.connect(self._on_cancel)

        self._rows: list[Any] = []
        self.refresh()

    # ----- data ----------------------------------------------------------

    def refresh(self) -> None:
        mod = _accounts_mod()
        accounts = mod.load_accounts()
        self._rows = list(accounts)
        current_id = ""
        try:
            current = mod.get_current()
            current_id = str(getattr(current, "id", "") or "") if current else ""
        except Exception:  # noqa: BLE001
            current_id = ""

        from PySide6.QtWidgets import QHBoxLayout, QTableWidgetItem, QWidget

        self.table.setRowCount(len(self._rows))
        for row, acc in enumerate(self._rows):
            self.table.setItem(row, 0, QTableWidgetItem(acc.label))
            self.table.setItem(row, 1, QTableWidgetItem(acc.username))
            self.table.setItem(row, 2, QTableWidgetItem(acc.remark))

            enabled = SwitchButton(self.table)
            enabled.setChecked(bool(acc.enabled))
            acc_id = acc.id

            def _toggle(checked: bool, account_id: str = acc_id) -> None:
                self._set_enabled(account_id, checked)

            enabled.checkedChanged.connect(_toggle)
            self.table.setCellWidget(row, 3, enabled)

            ops = QWidget(self.table)
            ops_layout = QHBoxLayout(ops)
            ops_layout.setContentsMargins(4, 2, 4, 2)
            ops_layout.setSpacing(4)
            edit_btn = TransparentToolButton(FluentIcon.EDIT, ops)
            del_btn = TransparentToolButton(FluentIcon.DELETE, ops)
            edit_btn.setToolTip("编辑")
            del_btn.setToolTip("删除")
            edit_btn.clicked.connect(lambda _=False, account_id=acc_id: self._on_edit(account_id))
            del_btn.clicked.connect(lambda _=False, account_id=acc_id: self._on_delete(account_id))
            ops_layout.addWidget(edit_btn)
            ops_layout.addWidget(del_btn)
            self.table.setCellWidget(row, 4, ops)

            if acc_id and acc_id == current_id:
                self.table.item(row, 0).setToolTip("当前账号")

    def _find(self, account_id: str) -> Optional[Any]:
        for acc in self._rows:
            if acc.id == account_id:
                return acc
        return None

    # ----- actions -------------------------------------------------------

    def _on_add(self) -> None:
        self.form.reset()
        # 尚无当前账号时，默认勾选「设为当前」
        try:
            has_current = bool(_accounts_mod().get_current())
        except Exception:  # noqa: BLE001
            has_current = False
        self.form.set_current_default(not has_current)
        self.form.show()

    def _on_edit(self, account_id: str) -> None:
        acc = self._find(account_id)
        if acc is None:
            return
        mod = _accounts_mod()
        is_current = False
        try:
            current = mod.get_current()
            is_current = bool(current and current.id == account_id)
        except Exception:  # noqa: BLE001
            is_current = False
        self.form.load_account(acc, is_current=is_current)
        self.form.show()

    def _on_cancel(self) -> None:
        self.form.reset()

    def _on_save(self) -> None:
        from app.ui.main_window import show_error, show_success

        values = self.form.values()
        if not values["label"] or not values["username"]:
            show_error(self, "保存失败", "昵称与账号必填")
            return
        mod = _accounts_mod()
        try:
            if self.form.account_id:
                acc = self._find(self.form.account_id)
                if acc is None:
                    show_error(self, "保存失败", "账号不存在")
                    return
                acc.label = values["label"]
                acc.username = values["username"]
                acc.password = values["password"]
                acc.remark = values["remark"]
                mod.update_account(acc)
                account_id = acc.id
            else:
                acc = mod.add_account(
                    label=values["label"],
                    username=values["username"],
                    password=values["password"],
                    remark=values["remark"],
                )
                account_id = acc.id
            if values["set_current"] and account_id:
                mod.set_current(account_id)
            else:
                # 新增后若还没有「当前账号」，自动设为当前，避免任务页提示未配置
                try:
                    mod.ensure_current()
                except Exception:  # noqa: BLE001
                    pass
        except Exception as exc:  # noqa: BLE001
            show_error(self, "保存失败", str(exc))
            return
        self.form.reset()
        self.refresh()
        show_success(self, "已保存", "账号已写入 accounts.json")

    def _on_delete(self, account_id: str) -> None:
        from app.ui.main_window import show_error, show_success

        acc = self._find(account_id)
        if acc is None:
            return
        if not ConfirmDialog.ask(self, "删除账号", f"确认删除账号「{acc.label}」？此操作不可恢复。"):
            return
        mod = _accounts_mod()
        try:
            mod.delete_account(account_id)
        except Exception as exc:  # noqa: BLE001
            show_error(self, "删除失败", str(exc))
            return
        if self.form.account_id == account_id:
            self.form.reset()
        self.refresh()
        show_success(self, "已删除", f"账号「{acc.label}」已删除")

    def _set_enabled(self, account_id: str, enabled: bool) -> None:
        from app.ui.main_window import show_error

        acc = self._find(account_id)
        if acc is None:
            return
        acc.enabled = bool(enabled)
        mod = _accounts_mod()
        try:
            mod.update_account(acc)
        except Exception as exc:  # noqa: BLE001
            show_error(self, "更新失败", str(exc))
            self.refresh()
