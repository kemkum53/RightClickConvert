"""Make every file-manager launch feed files into one running window.

Explorer starts a separate process per selected file (other file managers may
too). The first process owns a named mutex (a lock file outside Windows) and a
QLocalServer; later ones forward their request and exit.
"""

from __future__ import annotations

import ctypes
import getpass
import json
import tempfile
import time
from pathlib import Path

from PySide6.QtCore import QLockFile, QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

ERROR_ALREADY_EXISTS = 183


def _name() -> str:
    user = "".join(c for c in getpass.getuser() if c.isalnum()) or "user"
    return f"RightClickConvert-{user}"


class InstanceGuard:
    def __init__(self) -> None:
        self._mutex = None
        self._lock: QLockFile | None = None
        self.is_primary = True
        if hasattr(ctypes, "windll"):
            kernel32 = ctypes.windll.kernel32
            self._mutex = kernel32.CreateMutexW(None, False, "Local\\" + _name())
            self.is_primary = kernel32.GetLastError() != ERROR_ALREADY_EXISTS
        else:
            # QLockFile notices locks left behind by a crashed process.
            self._lock = QLockFile(str(Path(tempfile.gettempdir()) / (_name() + ".lock")))
            self.is_primary = self._lock.tryLock(0)
            if not self.is_primary:
                self._lock = None

    def close(self) -> None:
        if self._mutex:
            ctypes.windll.kernel32.CloseHandle(self._mutex)
            self._mutex = None
        if self._lock:
            self._lock.unlock()
            self._lock = None


def send_to_primary(message: dict, timeout: float = 10.0) -> bool:
    """Forward a request to the primary instance, waiting for it to start listening."""
    payload = (json.dumps(message) + "\n").encode("utf-8")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        socket = QLocalSocket()
        socket.connectToServer(_name())
        if socket.waitForConnected(300):
            socket.write(payload)
            socket.waitForBytesWritten(2000)
            socket.disconnectFromServer()
            return True
        time.sleep(0.1)
    return False


class InstanceServer(QObject):
    message = Signal(dict)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._server = QLocalServer(self)
        QLocalServer.removeServer(_name())
        self._server.listen(_name())
        self._server.newConnection.connect(self._accept)
        self._buffers: dict[QLocalSocket, bytes] = {}

    def _accept(self) -> None:
        while self._server.hasPendingConnections():
            socket = self._server.nextPendingConnection()
            self._buffers[socket] = b""
            socket.readyRead.connect(lambda s=socket: self._read(s))
            socket.disconnected.connect(lambda s=socket: self._finish(s))

    def _read(self, socket: QLocalSocket) -> None:
        self._buffers[socket] = self._buffers.get(socket, b"") + bytes(socket.readAll())

    def _finish(self, socket: QLocalSocket) -> None:
        self._read(socket)
        data = self._buffers.pop(socket, b"")
        socket.deleteLater()
        for line in data.decode("utf-8", "replace").splitlines():
            try:
                self.message.emit(json.loads(line))
            except ValueError:
                continue
