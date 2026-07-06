from __future__ import annotations

import ctypes
import os
import sys

from clickpilot import APP_ID, APP_NAME
from clickpilot.windows import configure_desktop_coordinates, is_admin, relaunch_as_admin

# CRITICAL: must run before any PySide6 widgets are imported, so Qt and
# PyAutoGUI agree on physical pixel coordinates under display scaling.
configure_desktop_coordinates()

from PySide6.QtWidgets import QApplication, QMessageBox

from clickpilot.app import create_main_window
from clickpilot.theme import apply_theme


def _set_windows_app_id() -> None:
    """Give the process its own taskbar identity so Windows shows our icon
    (instead of grouping under python.exe) in the taskbar and tray."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_ID)
    except Exception:
        pass


def main() -> int:
    skip_admin = os.environ.get("CLICKPILOT_NO_ADMIN") == "1"
    if sys.platform == "win32" and not skip_admin and not is_admin():
        if relaunch_as_admin():
            return 0
    _set_windows_app_id()
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    apply_theme(app)
    if sys.platform == "win32" and not skip_admin and not is_admin():
        QMessageBox.warning(
            None,
            "Administrator access",
            f"{APP_NAME} could not restart as Administrator. Some apps may reject automation.",
        )
    window = create_main_window()
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
