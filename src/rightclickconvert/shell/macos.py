"""macOS Finder integration via Quick Actions (Automator services).

Each menu item becomes ~/Library/Services/<title>.workflow, a "Run Shell Script"
service limited to movie/audio files. Finder lists them under right-click →
Quick Actions (and in the Services menu). Nothing needs signing or admin rights.
"""

from __future__ import annotations

import plistlib
import shutil
import subprocess
import uuid
from pathlib import Path

from rightclickconvert.i18n import _
from rightclickconvert.shell.common import ADVANCED, MenuItem, menu_items, safe_filename, sh_command

MARKER_KEY = "RightClickConvertItem"

# Finder's Quick Actions submenu gets long fast: offer the most useful actions only.
QUICK_ACTIONS = ("mp4", "compress-25", "compress-10", "mp3", "m4a", "audio-copy", ADVANCED)


def services_dir() -> Path:
    return Path.home() / "Library" / "Services"


def _items() -> list[MenuItem]:
    return [i for i in menu_items() if i.key in QUICK_ACTIONS]


def title(item: MenuItem) -> str:
    return _("Dönüştür: {label}").format(label=item.label.rstrip("…"))


def workflow_dir(item: MenuItem) -> Path:
    return services_dir() / (safe_filename(title(item)).replace(":", " -") + ".workflow")


def shell_script(item: MenuItem) -> str:
    # Return at once so Finder doesn't show a spinning gear for the whole conversion.
    return f'{sh_command(item)} "$@" >/dev/null 2>&1 &\n'


def _file_types(item: MenuItem) -> list[str]:
    return ["public.movie"] * item.video + ["public.audio"] * item.audio


def info_plist(item: MenuItem) -> dict:
    return {
        "NSServices": [{
            "NSMenuItem": {"default": title(item)},
            "NSMessage": "runWorkflowAsService",
            "NSRequiredContext": {"NSApplicationIdentifier": "com.apple.finder"},
            "NSSendFileTypes": _file_types(item),
        }],
        MARKER_KEY: item.key,
    }


def document(item: MenuItem) -> dict:
    """document.wflow: one 'Run Shell Script' action receiving files as arguments."""
    string_list = {"Container": "List", "Optional": True, "Types": ["com.apple.cocoa.string"]}
    action = {
        "AMAccepts": string_list,
        "AMActionVersion": "2.0.3",
        "AMApplication": ["Automator"],
        "AMParameterProperties": {k: {} for k in (
            "COMMAND_STRING", "CheckedForUserDefaultShell", "inputMethod", "shell", "source")},
        "AMProvides": {"Container": "List", "Types": ["com.apple.cocoa.string"]},
        "ActionBundlePath": "/System/Library/Automator/Run Shell Script.action",
        "ActionName": "Run Shell Script",
        "ActionParameters": {
            "COMMAND_STRING": shell_script(item),
            "CheckedForUserDefaultShell": True,
            "inputMethod": 1,            # pass input as arguments
            "shell": "/bin/sh",
            "source": "",
        },
        "BundleIdentifier": "com.apple.RunShellScript",
        "CFBundleVersion": "2.0.3",
        "CanShowSelectedItemsWhenRun": False,
        "CanShowWhenRun": True,
        "Category": ["AMCategoryUtilities"],
        "Class Name": "RunShellScriptAction",
        "InputUUID": str(uuid.uuid4()).upper(),
        "Keywords": ["Shell", "Script", "Command", "Run", "Unix"],
        "OutputUUID": str(uuid.uuid4()).upper(),
        "UUID": str(uuid.uuid4()).upper(),
        "UnlocalizedApplications": ["Automator"],
        "isViewVisible": 1,
    }
    files = "com.apple.Automator.fileSystemObject"
    return {
        "AMApplicationBuild": "523",
        "AMApplicationVersion": "2.10",
        "AMDocumentVersion": "2",
        "actions": [{"action": action, "isViewVisible": 1}],
        "connectors": {},
        "workflowMetaData": {
            "applicationBundleIDsByPath": {},
            "applicationPaths": [],
            "inputTypeIdentifier": files,
            "outputTypeIdentifier": "com.apple.Automator.nothing",
            "presentationMode": 15,
            "processesInput": 0,
            "serviceInputTypeIdentifier": files,
            "serviceOutputTypeIdentifier": "com.apple.Automator.nothing",
            "serviceProcessesInput": 0,
            "systemImageName": "NSActionTemplate",
            "useAutomaticInputType": 0,
            "workflowTypeIdentifier": "com.apple.Automator.servicesMenu",
        },
    }


def _ours() -> list[Path]:
    found = []
    folder = services_dir()
    if not folder.is_dir():
        return found
    for bundle in folder.glob("*.workflow"):
        try:
            with open(bundle / "Contents" / "Info.plist", "rb") as f:
                if MARKER_KEY in plistlib.load(f):
                    found.append(bundle)
        except (OSError, ValueError, plistlib.InvalidFileException):
            continue
    return found


def install() -> None:
    uninstall(refresh=False)  # titles depend on the language: start clean
    for item in _items():
        contents = workflow_dir(item) / "Contents"
        contents.mkdir(parents=True, exist_ok=True)
        with open(contents / "Info.plist", "wb") as f:
            plistlib.dump(info_plist(item), f)
        with open(contents / "document.wflow", "wb") as f:
            plistlib.dump(document(item), f)
    _refresh()


def uninstall(refresh: bool = True) -> None:
    for bundle in _ours():
        shutil.rmtree(bundle, ignore_errors=True)
    if refresh:
        _refresh()


def is_installed() -> bool:
    expected = shell_script(next(i for i in _items() if i.key == ADVANCED))
    for bundle in _ours():
        try:
            with open(bundle / "Contents" / "document.wflow", "rb") as f:
                actions = plistlib.load(f)["actions"]
            if actions[0]["action"]["ActionParameters"]["COMMAND_STRING"] == expected:
                return True
        except (OSError, KeyError, IndexError, ValueError, plistlib.InvalidFileException):
            continue
    return False


def _refresh() -> None:
    """Ask the pasteboard server to re-scan services so Finder sees the change."""
    try:
        subprocess.run(["/System/Library/CoreServices/pbs", "-flush"],
                       capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        pass


def location_hint() -> str:
    return _("Finder'da dosyaya sağ tıklayıp “Hızlı Eylemler” altında bulunur. Görünmüyorsa "
             "Sistem Ayarları → Klavye → Klavye Kısayolları → Servisler'den açın.")
