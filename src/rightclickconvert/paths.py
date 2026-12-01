"""Well-known locations used by the application."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from rightclickconvert import APP_NAME


def _env_dir(var: str, fallback: Path) -> Path:
    value = os.environ.get(var)
    return Path(value) if value else fallback


def config_dir() -> Path:
    """Roaming folder for settings (%APPDATA%\\RightClickConvert)."""
    path = _env_dir("APPDATA", Path.home() / "AppData" / "Roaming") / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def data_dir() -> Path:
    """Local folder for large machine-specific data such as ffmpeg binaries."""
    path = _env_dir("LOCALAPPDATA", Path.home() / "AppData" / "Local") / APP_NAME
    path.mkdir(parents=True, exist_ok=True)
    return path


def resource_path(name: str) -> Path:
    """Path to a bundled resource, both from source and from a PyInstaller build."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base) / "rightclickconvert" / "resources" / name
    return Path(__file__).resolve().parent / "resources" / name


def is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def launch_command() -> list[str]:
    """Command that starts this application without a console window."""
    if is_frozen():
        return [sys.executable]
    exe = Path(sys.executable)
    pythonw = exe.with_name("pythonw.exe")
    return [str(pythonw if pythonw.exists() else exe), "-m", "rightclickconvert"]
