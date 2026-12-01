"""Command-line entry point (also what the Explorer context menu runs)."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from rightclickconvert import APP_NAME, __version__
from rightclickconvert.i18n import _, set_language
from rightclickconvert.options import PRESETS


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="rightclickconvert",
        description=_("ffmpeg tabanlı video/ses dönüştürücü."),
        epilog=_("Hazır ayarlar: ") + ", ".join(p.id for p in PRESETS),
    )
    parser.add_argument("files", nargs="*", help=_("Dönüştürülecek dosyalar"))
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preset", choices=[p.id for p in PRESETS],
                      help=_("Dosyaları bu hazır ayarla hemen dönüştür"))
    mode.add_argument("--advanced", action="store_true",
                      help=_("Dosyaları ekle ve seçenekleri göster"))
    mode.add_argument("--install-shell", action="store_true", help=_("Sağ tık menüsünü kur"))
    mode.add_argument("--uninstall-shell", action="store_true", help=_("Sağ tık menüsünü kaldır"))
    parser.add_argument("--set-language", choices=["auto", "tr", "en"], help="tr | en | auto")
    parser.add_argument("--restarted", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {__version__}")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    # pythonw.exe / windowed builds have no console streams; argparse would crash on --help.
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, open(os.devnull, "w", encoding="utf-8"))
    from rightclickconvert.settings import Settings
    settings = Settings.load()
    set_language(settings.language)
    args = parse_args(sys.argv[1:] if argv is None else argv)

    if args.set_language:  # used by the installer to carry over the chosen language
        settings.language = args.set_language
        settings.save()
        set_language(args.set_language)
        if not (args.install_shell or args.uninstall_shell or args.files):
            return 0

    if args.install_shell or args.uninstall_shell:
        from rightclickconvert import shell
        (shell.install if args.install_shell else shell.uninstall)()
        return 0

    request = {
        "files": [str(Path(f).resolve()) for f in args.files],
        "preset": args.preset,
        "advanced": args.advanced,
        "restarted": args.restarted,
    }
    from rightclickconvert.app import run_gui
    return run_gui(request)
