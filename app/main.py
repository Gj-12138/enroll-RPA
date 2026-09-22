"""App entry: python -m app.main  or  python app/main.py."""

from __future__ import annotations

import sys
from pathlib import Path


def main() -> int:
    # allow `python app/main.py` from anywhere
    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from PySide6.QtWidgets import QApplication

    from app.ui.main_window import MainWindow

    app = QApplication(sys.argv)
    app.setApplicationName("河南政务服务网-报名")
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
