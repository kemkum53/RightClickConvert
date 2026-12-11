"""Linux file-manager integration (per user, nothing outside the home folder).

* Dolphin (KDE):            ~/.local/share/kio/servicemenus/*.desktop  -> "Convert" submenu
* Nautilus / Nemo / Caja:   scripts folder                              -> Scripts submenu
* Everything else (Thunar, PCManFM, …): an application entry registered for
  video/audio files, so the app appears under "Open With".
"""

from __future__ import annotations

import os
import shutil
import stat
import subprocess
from pathlib import Path

from rightclickconvert import APP_NAME, paths
from rightclickconvert.i18n import _
from rightclickconvert.shell.common import (
    MenuItem, menu_items, menu_title, safe_filename, sh_command,
)

APP_ID = "rightclickconvert"
MARKER = "# Created by RightClickConvert"

VIDEO_MIME = (
    "video/mp4", "video/x-matroska", "video/x-msvideo", "video/quicktime", "video/webm",
    "video/x-ms-wmv", "video/x-flv", "video/x-m4v", "video/mpeg", "video/mp2t",
    "video/3gpp", "video/ogg", "video/x-ogm+ogg", "video/dv", "image/gif",
)
AUDIO_MIME = (
    "audio/mpeg", "audio/x-wav", "audio/wav", "audio/flac", "audio/x-flac", "audio/mp4",
    "audio/x-m4a", "audio/aac", "audio/ogg", "audio/x-vorbis+ogg", "audio/x-opus+ogg",
    "audio/opus", "audio/x-ms-wma", "audio/x-aiff", "audio/ac3", "audio/amr",
    "audio/x-matroska",
)


# ------------------------------------------------------------------ locations

def _data() -> Path:
    return paths.xdg_data_home()


def _config() -> Path:
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


def desktop_file() -> Path:
    return _data() / "applications" / f"{APP_ID}.desktop"


def icon_file() -> Path:
    return _data() / "icons" / "hicolor" / "256x256" / "apps" / f"{APP_ID}.png"


def _old_icon_file() -> Path:  # used by the first macOS/Linux build
    return _data() / "icons" / "hicolor" / "32x32" / "apps" / f"{APP_ID}.png"


def dolphin_files() -> list[Path]:
    folder = _data() / "kio" / "servicemenus"
    return [folder / f"{APP_ID}-video.desktop", folder / f"{APP_ID}-audio.desktop"]


def script_dirs(only_present: bool) -> list[Path]:
    """Scripts folders of the GNOME-family file managers (installed ones only, if asked)."""
    candidates = [
        ("nautilus", _data() / "nautilus" / "scripts"),
        ("nemo", _data() / "nemo" / "scripts"),
        ("caja", _config() / "caja" / "scripts"),
    ]
    return [folder / APP_NAME for program, folder in candidates
            if not only_present or shutil.which(program) or folder.is_dir()]


# ------------------------------------------------------------------ file contents

def desktop_quote(arg: str) -> str:
    """Quote one argument for a desktop entry Exec= line (freedesktop spec)."""
    if arg and not any(c in arg for c in ' \t\n"\'\\><~|&;$*?#()`'):
        return arg.replace("%", "%%")
    escaped = "".join("\\" + c if c in '"`$\\' else c for c in arg)
    # The whole value is also a desktop-file string, where a backslash is escaped again.
    return '"' + escaped.replace("\\", "\\\\").replace("%", "%%") + '"'


def exec_line(*args: str) -> str:
    return " ".join(desktop_quote(a) for a in (*paths.launch_command(), *args))


def application_entry() -> str:
    return "\n".join([
        "[Desktop Entry]",
        "Type=Application",
        f"Name={APP_NAME}",
        f"Comment={_('ffmpeg tabanlı video/ses dönüştürücü.')}",
        f"Exec={exec_line()} %F",
        f"Icon={icon_file()}",
        "Terminal=false",
        "Categories=AudioVideo;Video;Audio;",
        "MimeType=" + ";".join(VIDEO_MIME + AUDIO_MIME) + ";",
        "StartupNotify=true",
        MARKER,
        "",
    ])


def dolphin_entry(audio: bool) -> str:
    items = [i for i in menu_items() if (i.audio if audio else i.video)]
    actions: list[str] = []
    for item in items:
        if item.separator_before and actions:
            actions.append("_SEPARATOR_")
        actions.append(_action_id(item))
    lines = [
        "[Desktop Entry]",
        "Type=Service",
        "MimeType=" + ";".join(AUDIO_MIME if audio else VIDEO_MIME) + ";",
        "Actions=" + ";".join(actions) + ";",
        f"X-KDE-Submenu={menu_title()}",
        f"Icon={icon_file()}",
        MARKER,
    ]
    for item in items:
        lines += ["", f"[Desktop Action {_action_id(item)}]", f"Name={item.label}",
                  f"Icon={icon_file()}", f"Exec={exec_line(*item.args)} %F"]
    return "\n".join(lines) + "\n"


def _action_id(item: MenuItem) -> str:
    return "rcc_" + item.key.replace("-", "_")


def script_body(item: MenuItem) -> str:
    # Nautilus/Nemo/Caja pass the selected files as arguments (cwd = their folder).
    return f"#!/bin/sh\n{MARKER}\nexec {sh_command(item)} \"$@\"\n"


def script_name(index: int, item: MenuItem) -> str:
    return safe_filename(f"{index:02d} {item.label}")


# ------------------------------------------------------------------ install

def _write(path: Path, text: str, executable: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    if executable:
        path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


def install() -> None:
    uninstall(refresh=False)  # labels may have changed language: start clean
    icon = icon_file()
    icon.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(paths.resource_path("icon.png"), icon)

    _write(desktop_file(), application_entry())
    video_file, audio_file = dolphin_files()
    # KDE 6 only runs service menus that are marked executable.
    _write(video_file, dolphin_entry(audio=False), executable=True)
    _write(audio_file, dolphin_entry(audio=True), executable=True)
    for folder in script_dirs(only_present=True):
        for index, item in enumerate(menu_items()):
            _write(folder / script_name(index, item), script_body(item), executable=True)
    _refresh()


def uninstall(refresh: bool = True) -> None:
    for path in (desktop_file(), icon_file(), _old_icon_file(), *dolphin_files()):
        path.unlink(missing_ok=True)
    for folder in script_dirs(only_present=False):
        if folder.is_dir():
            for child in folder.iterdir():
                if child.is_file() and MARKER in child.read_text(encoding="utf-8", errors="ignore"):
                    child.unlink()
            try:
                folder.rmdir()
            except OSError:
                pass  # the user put something else there
    if refresh:
        _refresh()


def is_installed() -> bool:
    try:
        text = desktop_file().read_text(encoding="utf-8")
    except OSError:
        return False
    # Treat an entry pointing at a different/moved executable as not installed.
    return f"Exec={exec_line()} %F" in text and dolphin_files()[0].is_file()


def _refresh() -> None:
    for command in (["update-desktop-database", str(desktop_file().parent)],
                    ["kbuildsycoca6"], ["kbuildsycoca5"]):
        if shutil.which(command[0]):
            try:
                subprocess.run(command, capture_output=True, timeout=30)
            except (OSError, subprocess.SubprocessError):
                pass


def location_hint() -> str:
    return _("Dolphin'de sağ tık menüsünde; Nautilus/Nemo/Caja'da “Betikler” alt menüsünde; "
             "diğer dosya yöneticilerinde “Birlikte aç” altında görünür.")
