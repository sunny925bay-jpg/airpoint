from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from airpoint.app import Application


def main() -> None:
    qt = QApplication(sys.argv)
    qt.setApplicationName("AirPoint")
    qt.setOrganizationName("AirPoint")
    qt.setQuitOnLastWindowClosed(False)
    app = Application(qt)
    sys.exit(app.run())


if __name__ == "__main__":
    main()
