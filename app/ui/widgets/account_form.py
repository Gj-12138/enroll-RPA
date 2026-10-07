"""Account edit form card: label / username / password / remark / set-current."""

from __future__ import annotations

from typing import Any, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout
from qfluentwidgets import (
    BodyLabel,
    CardWidget,
    LineEdit,
    PasswordLineEdit,
    PrimaryPushButton,
    PushButton,
    SwitchButton,
)


class AccountForm(CardWidget):
    """Card form used by account page for create / edit."""

    saved = Signal()
    cancelled = Signal()

    def __init__(self, parent: Any = None) -> None:
        super().__init__(parent)
        self._account_id: str = ""

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(10)

        self.label_edit = LineEdit(self)
        self.label_edit.setPlaceholderText("昵称")
        self.username_edit = LineEdit(self)
        self.username_edit.setPlaceholderText("账号 / 证件号 / 手机号")
        self.password_edit = PasswordLineEdit(self)
        self.password_edit.setPlaceholderText("密码")
        self.remark_edit = LineEdit(self)
        self.remark_edit.setPlaceholderText("备注")

        self.current_switch = SwitchButton(self)
        self.current_switch.setChecked(False)

        grid.addWidget(BodyLabel("昵称", self), 0, 0, Qt.AlignmentFlag.AlignLeft)
        grid.addWidget(self.label_edit, 0, 1)
        grid.addWidget(BodyLabel("账号", self), 1, 0, Qt.AlignmentFlag.AlignLeft)
        grid.addWidget(self.username_edit, 1, 1)
        grid.addWidget(BodyLabel("密码", self), 2, 0, Qt.AlignmentFlag.AlignLeft)
        grid.addWidget(self.password_edit, 2, 1)
        grid.addWidget(BodyLabel("备注", self), 3, 0, Qt.AlignmentFlag.AlignLeft)
        grid.addWidget(self.remark_edit, 3, 1)
        grid.addWidget(BodyLabel("设为当前", self), 4, 0, Qt.AlignmentFlag.AlignLeft)
        grid.addWidget(self.current_switch, 4, 1, Qt.AlignmentFlag.AlignLeft)

        root.addLayout(grid)

        actions = QHBoxLayout()
        actions.addStretch(1)
        self.save_btn = PrimaryPushButton("保存", self)
        self.cancel_btn = PushButton("取消", self)
        actions.addWidget(self.save_btn)
        actions.addWidget(self.cancel_btn)
        root.addLayout(actions)

        self.save_btn.clicked.connect(self.saved.emit)
        self.cancel_btn.clicked.connect(self._on_cancel)

    def _on_cancel(self) -> None:
        self.reset()
        self.cancelled.emit()

    def reset(self) -> None:
        self._account_id = ""
        self.label_edit.clear()
        self.username_edit.clear()
        self.password_edit.clear()
        self.remark_edit.clear()
        self.current_switch.setChecked(False)

    def set_current_default(self, on: bool) -> None:
        """新增表单时设置「设为当前」默认值。"""
        self.current_switch.setChecked(bool(on))

    def load_account(self, account: Optional[Any], *, is_current: bool = False) -> None:
        if account is None:
            self.reset()
            return
        self._account_id = str(getattr(account, "id", "") or "")
        self.label_edit.setText(getattr(account, "label", "") or "")
        self.username_edit.setText(getattr(account, "username", "") or "")
        self.password_edit.setText(getattr(account, "password", "") or "")
        self.remark_edit.setText(getattr(account, "remark", "") or "")
        self.current_switch.setChecked(bool(is_current))

    @property
    def account_id(self) -> str:
        return self._account_id

    def values(self) -> dict[str, Any]:
        return {
            "label": self.label_edit.text().strip(),
            "username": self.username_edit.text().strip(),
            "password": self.password_edit.text(),
            "remark": self.remark_edit.text().strip(),
            "set_current": self.current_switch.isChecked(),
        }
