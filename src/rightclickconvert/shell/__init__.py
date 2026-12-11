"""File-manager context-menu integration, per user, without administrator rights.

* Windows: Explorer submenu in HKCU\\Software\\Classes\\SystemFileAssociations.
* macOS:   Finder Quick Actions (~/Library/Services/*.workflow).
* Linux:   Dolphin service menu, Nautilus/Nemo/Caja scripts and an "Open With" entry.
"""

from __future__ import annotations

from rightclickconvert import paths

if paths.IS_WINDOWS:
    from rightclickconvert.shell import windows as _impl
elif paths.IS_MACOS:
    from rightclickconvert.shell import macos as _impl
else:
    from rightclickconvert.shell import linux as _impl


def install() -> None:
    _impl.install()


def uninstall() -> None:
    _impl.uninstall()


def is_installed() -> bool:
    return _impl.is_installed()


def location_hint() -> str:
    """Where the user finds the menu on this platform (translated)."""
    return _impl.location_hint()


# The old C# 1.x version only ever existed on Windows.
def legacy_uninstaller() -> str | None:
    return _impl.legacy_uninstaller() if paths.IS_WINDOWS else None


def remove_legacy() -> bool:
    return _impl.remove_legacy() if paths.IS_WINDOWS else False
