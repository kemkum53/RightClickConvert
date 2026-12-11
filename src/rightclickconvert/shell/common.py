"""Platform-neutral description of the context-menu entries."""

from __future__ import annotations

import shlex
from dataclasses import dataclass

from rightclickconvert import paths
from rightclickconvert.i18n import _
from rightclickconvert.options import AUDIO_MENU, PRESETS_BY_ID, VIDEO_MENU

ADVANCED = "advanced"


@dataclass(frozen=True)
class MenuItem:
    key: str                  # stable id ("mp4", "advanced"), safe for file names
    label: str                # translated label
    args: tuple[str, ...]     # CLI arguments placed before the file names
    video: bool               # offered for video files
    audio: bool               # offered for audio files
    separator_before: bool = False


def menu_title() -> str:
    return _("Dönüştür (RightClickConvert)")


def menu_items() -> list[MenuItem]:
    """Every quick action once (video menu order, then audio-only ones), then Advanced."""
    items: list[MenuItem] = []
    for preset_id in dict.fromkeys(VIDEO_MENU + AUDIO_MENU):
        preset = PRESETS_BY_ID[preset_id]
        items.append(MenuItem(preset_id, _(preset.label), ("--preset", preset_id),
                              video=preset_id in VIDEO_MENU, audio=preset_id in AUDIO_MENU,
                              separator_before=preset.separator_before))
    items.append(MenuItem(ADVANCED, _("Gelişmiş…"), ("--advanced",), True, True, True))
    return items


def sh_command(item: MenuItem) -> str:
    """Shell command line (without file arguments) that runs a menu item."""
    return " ".join(shlex.quote(a) for a in (*paths.launch_command(), *item.args))


def safe_filename(text: str) -> str:
    return text.replace("/", "∕").replace("\0", "").strip() or "_"
