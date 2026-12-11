"""Build RightClickConvert with PyInstaller (run it on the target OS).

Windows:
    python scripts/build.py              # dist/RightClickConvert.exe (single portable file)
    python scripts/build.py --onedir     # dist/RightClickConvert/ (folder, starts faster)
    python scripts/build.py --installer  # folder build + dist/RightClickConvert-Setup-<ver>.exe
macOS:
    python scripts/build.py              # dist/RightClickConvert.app + RightClickConvert-<ver>-macos-<arch>.dmg
Linux:
    python scripts/build.py              # dist/RightClickConvert (single file)
    python scripts/build.py --onedir     # dist/RightClickConvert/
"""

import os
import platform
import plistlib
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "src" / "rightclickconvert"
EXCLUDED = (
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtQml",
    "PySide6.QtQuick", "PySide6.Qt3DCore", "PySide6.QtMultimedia", "PySide6.QtPdf",
    "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtOpenGL", "tkinter",
)


def version() -> str:
    sys.path.insert(0, str(ROOT / "src"))
    from rightclickconvert import __version__
    return __version__


IS_WINDOWS = sys.platform == "win32"
IS_MACOS = sys.platform == "darwin"
BUNDLE_ID = "io.github.kemkum53.rightclickconvert"


def pyinstaller(onefile: bool) -> None:
    args = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
        "--onefile" if onefile else "--onedir",
        "--name", "RightClickConvert",
        "--add-data", f"{PKG / 'resources'}{os.pathsep}rightclickconvert/resources",
        "--paths", str(ROOT / "src"),
        *[f"--exclude-module={m}" for m in EXCLUDED],
        str(ROOT / "scripts" / "entry.py"),
    ]
    if IS_WINDOWS:
        args += ["--icon", str(PKG / "resources" / "icon.ico")]
    elif IS_MACOS:
        # PyInstaller turns the PNG into .icns when Pillow is installed.
        args += ["--icon", str(PKG / "resources" / "icon-1024.png"), "--osx-bundle-identifier", BUNDLE_ID]
    subprocess.check_call(args, cwd=ROOT)


def finish_macos_app() -> None:
    """Let Finder offer the app under "Open With" for media files, then re-sign and pack a .dmg."""
    app = ROOT / "dist" / "RightClickConvert.app"
    info_file = app / "Contents" / "Info.plist"
    with open(info_file, "rb") as f:
        info = plistlib.load(f)
    info["CFBundleShortVersionString"] = info["CFBundleVersion"] = version()
    info["CFBundleDocumentTypes"] = [{
        "CFBundleTypeName": "Media",
        "CFBundleTypeRole": "Viewer",
        "LSHandlerRank": "Alternate",
        "LSItemContentTypes": ["public.movie", "public.audio"],
    }]
    with open(info_file, "wb") as f:
        plistlib.dump(info, f)
    # Editing Info.plist breaks PyInstaller's ad-hoc signature.
    subprocess.check_call(["codesign", "--force", "--deep", "--sign", "-", str(app)])
    arch = "arm64" if platform.machine() == "arm64" else "x86_64"
    image = ROOT / "dist" / f"RightClickConvert-{version()}-macos-{arch}.dmg"
    image.unlink(missing_ok=True)
    build_dmg(app, image)


def build_dmg(app: Path, image: Path) -> None:
    """Drag-to-install window: background picture, the app, an arrow and /Applications.

    dmgbuild writes the Finder layout (.DS_Store) itself, so no Finder/AppleScript is needed.
    """
    import dmgbuild

    sys.path.insert(0, str(ROOT / "scripts"))
    import dmg_background as bg

    work = ROOT / "build" / "dmg"
    shutil.rmtree(work, ignore_errors=True)
    one, two = bg.write(work)
    background = work / "background.tiff"  # 1x + 2x in one file for Retina screens
    subprocess.check_call(["tiffutil", "-cathidpicheck", str(one), str(two), "-out", str(background)])
    icons = sorted((app / "Contents" / "Resources").glob("*.icns"))
    dmgbuild.build_dmg(str(image), "RightClickConvert", settings={
        "format": "UDZO",
        "files": [str(app)],
        "symlinks": {"Applications": "/Applications"},
        "icon": str(icons[0]) if icons else None,
        "background": str(background),
        "window_rect": ((200, 140), (bg.WIDTH, bg.HEIGHT)),
        "icon_size": bg.ICON_SIZE,
        "text_size": 13,
        "icon_locations": {app.name: bg.APP_POS, "Applications": bg.APPS_POS},
        "default_view": "icon-view",
        "show_status_bar": False,
        "show_tab_view": False,
        "show_toolbar": False,
        "show_pathbar": False,
        "show_sidebar": False,
        "show_icon_preview": False,
        "arrange_by": None,
    })


def find_iscc() -> str:
    candidates = [
        shutil.which("iscc"),
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"),
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        r"C:\Program Files\Inno Setup 6\ISCC.exe",
    ]
    for path in candidates:
        if path and Path(path).is_file():
            return path
    raise SystemExit("Inno Setup 6 (ISCC.exe) bulunamadı: https://jrsoftware.org/isdl.php "
                     "veya  winget install JRSoftware.InnoSetup")


def main() -> int:
    if IS_MACOS:  # a windowed one-file build is not supported on macOS; the .app is the unit
        pyinstaller(onefile=False)
        finish_macos_app()
    elif "--installer" in sys.argv:
        if not IS_WINDOWS:
            raise SystemExit("--installer is only available on Windows.")
        pyinstaller(onefile=False)
        subprocess.check_call([find_iscc(), f"/DAppVersion={version()}",
                               str(ROOT / "installer" / "RightClickConvert.iss")])
    else:
        pyinstaller(onefile="--onedir" not in sys.argv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
