"""Build RightClickConvert for Windows.

    python scripts/build.py              # dist/RightClickConvert.exe (single portable file)
    python scripts/build.py --onedir     # dist/RightClickConvert/ (folder, starts faster)
    python scripts/build.py --installer  # folder build + dist/RightClickConvert-Setup-<ver>.exe
"""

import os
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


def pyinstaller(onefile: bool) -> None:
    args = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed",
        "--onefile" if onefile else "--onedir",
        "--name", "RightClickConvert",
        "--icon", str(PKG / "resources" / "icon.ico"),
        "--add-data", f"{PKG / 'resources'};rightclickconvert/resources",
        "--paths", str(ROOT / "src"),
        *[f"--exclude-module={m}" for m in EXCLUDED],
        str(ROOT / "scripts" / "entry.py"),
    ]
    subprocess.check_call(args, cwd=ROOT)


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
    if "--installer" in sys.argv:
        pyinstaller(onefile=False)
        subprocess.check_call([find_iscc(), f"/DAppVersion={version()}",
                               str(ROOT / "installer" / "RightClickConvert.iss")])
    else:
        pyinstaller(onefile="--onedir" not in sys.argv)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
