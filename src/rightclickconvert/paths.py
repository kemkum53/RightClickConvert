"""Well-known locations used by the application."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from rightclickconvert import APP_NAME

IS_WINDOWS = sys.platform == "win32"
IS_MACOS = sys.platform == "darwin"
IS_LINUX = not (IS_WINDOWS or IS_MACOS)

EXE_SUFFIX = ".exe" if IS_WINDOWS else ""


def _env_dir(var: str, fallback: Path) -> Path:
    value = os.environ.get(var)
    return Path(value) if value else fallback


def _ensure(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def config_dir() -> Path:
    """Folder for settings.

    Windows: %APPDATA%\\RightClickConvert, macOS: ~/Library/Application Support/...,
    Linux: $XDG_CONFIG_HOME/RightClickConvert.
    """
    if IS_WINDOWS:
        base = _env_dir("APPDATA", Path.home() / "AppData" / "Roaming")
    elif IS_MACOS:
        base = Path.home() / "Library" / "Application Support"
    else:
        base = _env_dir("XDG_CONFIG_HOME", Path.home() / ".config")
    return _ensure(base / APP_NAME)


def data_dir() -> Path:
    """Folder for large machine-specific data such as ffmpeg binaries."""
    if IS_WINDOWS:
        base = _env_dir("LOCALAPPDATA", Path.home() / "AppData" / "Local")
    elif IS_MACOS:
        base = Path.home() / "Library" / "Application Support"
    else:
        base = xdg_data_home()
    return _ensure(base / APP_NAME)


def xdg_data_home() -> Path:
    return _env_dir("XDG_DATA_HOME", Path.home() / ".local" / "share")


def resource_path(name: str) -> Path:
    """Path to a bundled resource, both from source and from a PyInstaller build."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / "rightclickconvert" / "resources" / name
    return Path(__file__).resolve().parent / "resources" / name


def app_icon() -> Path:
    return resource_path("icon.ico" if IS_WINDOWS else "icon.png")


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def launch_command() -> list[str]:
    """Command that starts this application (without a console window on Windows)."""
    if is_frozen():
        # Linux AppImage: sys.executable points into the temporary mount.
        appimage = os.environ.get("APPIMAGE")
        return [appimage] if IS_LINUX and appimage else [sys.executable]
    exe = Path(sys.executable)
    if IS_WINDOWS:
        pythonw = exe.with_name("pythonw.exe")
        if pythonw.exists():
            exe = pythonw
    return [str(exe), "-m", "rightclickconvert"]
