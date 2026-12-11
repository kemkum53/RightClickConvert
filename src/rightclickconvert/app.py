"""Qt application bootstrap with single-instance handling."""

from __future__ import annotations

import ctypes
import sys
import time

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from rightclickconvert import APP_NAME, paths
from rightclickconvert.settings import Settings
from rightclickconvert.single_instance import InstanceGuard, InstanceServer, send_to_primary


def _allow_foreground() -> None:
    """Let the primary instance bring its window to the front for us."""
    try:
        ctypes.windll.user32.AllowSetForegroundWindow(-1)  # ASFW_ANY
    except AttributeError:
        pass


class _FileOpenFilter(QObject):
    """macOS delivers "Open With" / Dock drops as FileOpen events, not as argv."""

    def __init__(self, handler) -> None:
        super().__init__()
        self._handler = handler

    def eventFilter(self, obj, event) -> bool:
        if event.type() == QEvent.Type.FileOpen and event.file():
            self._handler({"files": [event.file()], "preset": None, "advanced": True})
            return True
        return False


def run_gui(request: dict) -> int:
    try:  # own taskbar icon/group instead of python.exe's
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_NAME)
    except AttributeError:
        pass

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(QIcon(str(paths.app_icon())))

    guard = InstanceGuard()
    if request.get("restarted"):
        # Restart after a language change: wait for the old window to let go.
        deadline = time.monotonic() + 8
        while not guard.is_primary and time.monotonic() < deadline:
            guard.close()
            time.sleep(0.2)
            guard = InstanceGuard()
    if not guard.is_primary:
        _allow_foreground()
        if send_to_primary(request):
            return 0
        # Primary did not answer (hung or exiting): fall back to our own window.

    from rightclickconvert.ui.main_window import MainWindow

    settings = Settings.load()
    window = MainWindow(settings)
    server = InstanceServer(window)
    server.message.connect(window.handle_request)
    file_open = _FileOpenFilter(window.handle_request)
    app.installEventFilter(file_open)
    window.show()
    window.handle_request(request)

    def startup() -> None:
        window.ensure_ffmpeg()
        if not request["files"]:
            window.offer_legacy_removal()
            window.offer_shell_integration()

    QTimer.singleShot(0, startup)
    code = app.exec()
    del guard
    return code
