"""Download a verified ffmpeg build into the app's data folder."""

from __future__ import annotations

import hashlib
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path
from typing import Callable

from rightclickconvert import ffmpeg
from rightclickconvert.i18n import _

ZIP_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
SHA_URL = ZIP_URL + ".sha256"
WANTED = ("ffmpeg.exe", "ffprobe.exe")


class DownloadCancelled(Exception):
    pass


def download_ffmpeg(on_progress: Callable[[int, int], bool]) -> ffmpeg.Tools:
    """on_progress(done, total) -> False to cancel. Returns the installed tools."""
    headers = {"User-Agent": "RightClickConvert"}
    with urllib.request.urlopen(urllib.request.Request(SHA_URL, headers=headers), timeout=30) as r:
        expected = r.read().decode().split()[0].lower()

    target = ffmpeg.managed_dir()
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "ffmpeg.zip"
        digest = hashlib.sha256()
        request = urllib.request.Request(ZIP_URL, headers=headers)
        with urllib.request.urlopen(request, timeout=60) as response, open(archive, "wb") as out:
            total = int(response.headers.get("Content-Length") or 0)
            done = 0
            while chunk := response.read(1 << 16):
                out.write(chunk)
                digest.update(chunk)
                done += len(chunk)
                if not on_progress(done, total):
                    raise DownloadCancelled()

        if digest.hexdigest().lower() != expected:
            raise RuntimeError(_("İndirilen dosyanın doğrulaması başarısız oldu (SHA-256 uyuşmuyor)."))

        staging = Path(tmp) / "bin"
        staging.mkdir()
        with zipfile.ZipFile(archive) as zf:
            for member in zf.namelist():
                name = member.rsplit("/", 1)[-1]
                if name in WANTED and "/bin/" in member:
                    with zf.open(member) as src, open(staging / name, "wb") as dst:
                        shutil.copyfileobj(src, dst)
        if not all((staging / n).is_file() for n in WANTED):
            raise RuntimeError(_("Arşivde ffmpeg.exe / ffprobe.exe bulunamadı."))

        target.mkdir(parents=True, exist_ok=True)
        for name in WANTED:
            shutil.copy2(staging / name, target / name)

    tools = ffmpeg.locate()
    if not tools:
        raise RuntimeError(_("ffmpeg kuruldu ancak bulunamadı."))
    return tools
