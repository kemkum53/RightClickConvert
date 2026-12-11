"""Windows Explorer context-menu integration (per-user, no administrator rights needed).

Entries live under HKCU\\Software\\Classes\\SystemFileAssociations\\<ext>\\shell, so
they only show up for media files and are removed cleanly on uninstall.
"""

from __future__ import annotations

import subprocess
import sys

from rightclickconvert import paths
from rightclickconvert.i18n import _
from rightclickconvert.options import (
    AUDIO_EXTENSIONS, AUDIO_MENU, PRESETS_BY_ID, VIDEO_EXTENSIONS, VIDEO_MENU,
)

VERB = "RightClickConvert"
ROOT = r"Software\Classes\SystemFileAssociations"
ECF_SEPARATORBEFORE = 0x20

if sys.platform == "win32":
    import winreg
else:  # pragma: no cover - keep the module importable for tests on other platforms
    winreg = None


def _quote(arg: str) -> str:
    return subprocess.list2cmdline([arg])


def command_line(*extra: str) -> str:
    return " ".join(_quote(a) for a in paths.launch_command()) + " " + " ".join(extra)


def menu_entries(extension: str) -> list[tuple[str, str, str, bool]]:
    """(key name, label, command, separator_before) for one file extension."""
    is_audio = extension in AUDIO_EXTENSIONS
    ids = AUDIO_MENU if is_audio else VIDEO_MENU
    entries = []
    for index, preset_id in enumerate(ids):
        preset = PRESETS_BY_ID[preset_id]
        # Converting a file into its own format is pointless for audio quick actions.
        if is_audio and "." + preset.options.container == extension:
            continue
        entries.append((f"{index:02d}_{preset_id}", _(preset.label),
                        command_line("--preset", preset_id, '"%1"'), preset.separator_before))
    entries.append(("99_advanced", _("Gelişmiş…"), command_line("--advanced", '"%1"'), True))
    return entries


def _icon() -> str:
    if paths.is_frozen():
        return f"{sys.executable},0"
    return str(paths.resource_path("icon.ico"))


def _set(key, name: str, value, kind=None) -> None:
    winreg.SetValueEx(key, name, 0, kind or winreg.REG_SZ, value)


def install() -> None:
    icon = _icon()
    for ext in VIDEO_EXTENSIONS + AUDIO_EXTENSIONS:
        base = rf"{ROOT}\{ext}\shell\{VERB}"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, base) as key:
            _set(key, "MUIVerb", _("Dönüştür (RightClickConvert)"))
            _set(key, "Icon", icon)
            _set(key, "SubCommands", "")
            _set(key, "MultiSelectModel", "Player")
        for name, label, command, separator in menu_entries(ext):
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER, rf"{base}\shell\{name}") as key:
                _set(key, "MUIVerb", label)
                _set(key, "MultiSelectModel", "Player")
                if separator:
                    _set(key, "CommandFlags", ECF_SEPARATORBEFORE, winreg.REG_DWORD)
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER,
                                  rf"{base}\shell\{name}\command") as key:
                _set(key, "", command)
    _notify_shell()


def _delete_tree(root, path: str) -> None:
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_READ | winreg.KEY_WRITE) as key:
            while True:
                try:
                    child = winreg.EnumKey(key, 0)
                except OSError:
                    break
                _delete_tree(root, rf"{path}\{child}")
        winreg.DeleteKey(root, path)
    except FileNotFoundError:
        pass


def uninstall() -> None:
    for ext in VIDEO_EXTENSIONS + AUDIO_EXTENSIONS:
        _delete_tree(winreg.HKEY_CURRENT_USER, rf"{ROOT}\{ext}\shell\{VERB}")
    _notify_shell()


def is_installed() -> bool:
    if winreg is None:
        return False
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            rf"{ROOT}\.mp4\shell\{VERB}\shell\99_advanced\command") as key:
            value, _kind = winreg.QueryValueEx(key, "")
    except OSError:
        return False
    # Treat an entry pointing at a different/moved executable as not installed.
    return value.startswith(command_line().strip())


def location_hint() -> str:
    return _("Windows 11'de menü “Diğer seçenekleri göster” altındadır (Shift+F10).")


def _notify_shell() -> None:
    try:
        import ctypes
        SHCNE_ASSOCCHANGED, SHCNF_IDLIST = 0x08000000, 0
        ctypes.windll.shell32.SHChangeNotify(SHCNE_ASSOCCHANGED, SHCNF_IDLIST, None, None)
    except Exception:
        pass


# ------------------------------------------------------------------ legacy 1.x cleanup

_UNINSTALL_ROOTS = (
    r"SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall",
    r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall",
)
_LEGACY_MENU = r"Software\Classes\SystemFileAssociations\{}\shell\Convert\command"


def legacy_uninstaller() -> str | None:
    """Uninstall command of the old C# RightClickConvert 1.x (Inno Setup), if present."""
    if winreg is None:
        return None
    for root in _UNINSTALL_ROOTS:
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, root) as parent:
                index = 0
                while True:
                    try:
                        name = winreg.EnumKey(parent, index)
                    except OSError:
                        break
                    index += 1
                    try:
                        with winreg.OpenKey(parent, name) as key:
                            title, _kind = winreg.QueryValueEx(key, "DisplayName")
                            command, _kind = winreg.QueryValueEx(key, "UninstallString")
                    except OSError:
                        continue
                    if str(title).startswith("RightClickConvert version 1"):
                        return command
        except OSError:
            continue
    return None


def legacy_menu_present() -> bool:
    """The old app registered 'Convert with RightClickConvert' machine-wide."""
    if winreg is None:
        return False
    for ext in (".mp4", ".avi"):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, _LEGACY_MENU.format(ext)) as key:
                value, _kind = winreg.QueryValueEx(key, "")
            if "RightClickConvertApp.exe" in value:
                return True
        except OSError:
            continue
    return False


def remove_legacy() -> bool:
    """Run the old uninstaller elevated (shows a UAC prompt). Returns True if it ran."""
    import ctypes
    import shlex
    command = legacy_uninstaller()
    if not command:
        return False
    exe = shlex.split(command, posix=False)[0].strip('"')
    SEE_MASK_NOCLOSEPROCESS = 0x40

    class SHELLEXECUTEINFO(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_ulong), ("fMask", ctypes.c_ulong),
                    ("hwnd", ctypes.c_void_p), ("lpVerb", ctypes.c_wchar_p),
                    ("lpFile", ctypes.c_wchar_p), ("lpParameters", ctypes.c_wchar_p),
                    ("lpDirectory", ctypes.c_wchar_p), ("nShow", ctypes.c_int),
                    ("hInstApp", ctypes.c_void_p), ("lpIDList", ctypes.c_void_p),
                    ("lpClass", ctypes.c_wchar_p), ("hkeyClass", ctypes.c_void_p),
                    ("dwHotKey", ctypes.c_ulong), ("hIcon", ctypes.c_void_p),
                    ("hProcess", ctypes.c_void_p)]

    info = SHELLEXECUTEINFO(cbSize=ctypes.sizeof(SHELLEXECUTEINFO), fMask=SEE_MASK_NOCLOSEPROCESS,
                            lpVerb="runas", lpFile=exe, lpParameters="/SILENT /NORESTART", nShow=1)
    if not ctypes.windll.shell32.ShellExecuteExW(ctypes.byref(info)):
        return False  # user declined the UAC prompt
    ctypes.windll.kernel32.WaitForSingleObject(ctypes.c_void_p(info.hProcess), 120_000)
    ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(info.hProcess))
    _notify_shell()
    return True
