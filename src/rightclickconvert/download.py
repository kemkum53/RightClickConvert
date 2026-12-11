"""Download a verified static ffmpeg build into the app's data folder.

* Windows: gyan.dev "essentials" zip (ffmpeg.exe + ffprobe.exe), checked with its .sha256.
* macOS:   ffmpeg.martin-riedl.de signed builds (one zip per tool), each with a .sha256.
* Linux:   BtbN/FFmpeg-Builds latest release tar.xz, checked against checksums.sha256.
"""

from __future__ import annotations

import hashlib
import os
import platform
import re
import shutil
import stat
import tarfile
import tempfile
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from rightclickconvert import ffmpeg, paths
from rightclickconvert.i18n import _

HEADERS = {"User-Agent": "RightClickConvert"}
WANTED = ("ffmpeg" + paths.EXE_SUFFIX, "ffprobe" + paths.EXE_SUFFIX)

GYAN_ZIP = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
RIEDL = "https://ffmpeg.martin-riedl.de/redirect/latest/macos/{arch}/release/{tool}.zip"
BTBN = "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/"


if paths.IS_WINDOWS:
    SOURCE = "gyan.dev, ~120 MB"
elif paths.IS_MACOS:
    SOURCE = "ffmpeg.martin-riedl.de, ~60 MB"
else:
    SOURCE = "BtbN/FFmpeg-Builds, ~100 MB"


class DownloadCancelled(Exception):
    pass


@dataclass(frozen=True)
class Archive:
    url: str
    sha256: str


def _machine() -> str:
    machine = platform.machine().lower()
    return "arm64" if machine in ("arm64", "aarch64") else "amd64"


def _get_text(url: str) -> str:
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def _resolve(url: str) -> str:
    """Follow a 'latest' redirect so the checksum is taken from the same build."""
    request = urllib.request.Request(url, headers=HEADERS, method="HEAD")
    with urllib.request.urlopen(request, timeout=30) as r:
        return r.geturl()


def pick_btbn(checksums: str, arch: str) -> Archive:
    """Newest numbered GPL release build for this architecture from checksums.sha256."""
    tag = "linux64" if arch == "amd64" else "linuxarm64"
    pattern = re.compile(rf"^([0-9a-f]{{64}})\s+\*?(ffmpeg-n(\d+)\.(\d+)-latest-{tag}-gpl-\3\.\4\.tar\.xz)$")
    best = None
    for line in checksums.splitlines():
        match = pattern.match(line.strip())
        if match:
            version = (int(match[3]), int(match[4]))
            if best is None or version > best[0]:
                best = (version, Archive(BTBN + match[2], match[1].lower()))
    if best is None:
        raise RuntimeError(_("Bu sistem için uygun ffmpeg derlemesi bulunamadı."))
    return best[1]


def archives() -> list[Archive]:
    """What to download for this platform."""
    if paths.IS_WINDOWS:
        return [Archive(GYAN_ZIP, _get_text(GYAN_ZIP + ".sha256").split()[0].lower())]
    if paths.IS_MACOS:
        result = []
        for tool in ("ffmpeg", "ffprobe"):
            url = _resolve(RIEDL.format(arch=_machine(), tool=tool))
            result.append(Archive(url, _get_text(url + ".sha256").split()[0].lower()))
        return result
    return [pick_btbn(_get_text(BTBN + "checksums.sha256"), _machine())]


def _fetch(archive: Archive, target: Path, progress: Callable[[int, int], bool]) -> None:
    """progress(bytes_in_chunk, content_length) -> False to cancel."""
    digest = hashlib.sha256()
    request = urllib.request.Request(archive.url, headers=HEADERS)
    with urllib.request.urlopen(request, timeout=60) as response, open(target, "wb") as out:
        length = int(response.headers.get("Content-Length") or 0)
        while chunk := response.read(1 << 16):
            out.write(chunk)
            digest.update(chunk)
            if not progress(len(chunk), length):
                raise DownloadCancelled()
    if digest.hexdigest().lower() != archive.sha256:
        raise RuntimeError(_("İndirilen dosyanın doğrulaması başarısız oldu (SHA-256 uyuşmuyor)."))


def extract_tools(archive: Path, staging: Path) -> None:
    """Copy ffmpeg/ffprobe from a zip or tar.xz into staging (flat)."""
    if zipfile.is_zipfile(archive):
        with zipfile.ZipFile(archive) as zf:
            for member in zf.namelist():
                name = member.rsplit("/", 1)[-1]
                if name in WANTED and ("/bin/" in member or "/" not in member):
                    with zf.open(member) as src, open(staging / name, "wb") as dst:
                        shutil.copyfileobj(src, dst)
    else:
        with tarfile.open(archive) as tf:
            for member in tf.getmembers():
                name = member.name.rsplit("/", 1)[-1]
                if member.isfile() and name in WANTED and "/bin/" in member.name:
                    with tf.extractfile(member) as src, open(staging / name, "wb") as dst:
                        shutil.copyfileobj(src, dst)


def download_ffmpeg(on_progress: Callable[[int, int], bool]) -> ffmpeg.Tools:
    """on_progress(done, total) -> False to cancel. Returns the installed tools."""
    sources = archives()
    target = ffmpeg.managed_dir()
    with tempfile.TemporaryDirectory() as tmp:
        staging = Path(tmp) / "bin"
        staging.mkdir()
        done = 0
        for index, source in enumerate(sources):
            def progress(chunk: int, length: int) -> bool:
                nonlocal done
                done += chunk
                # With several archives the overall size is unknown: report 0 (indeterminate).
                return on_progress(done, length if len(sources) == 1 else 0)

            archive = Path(tmp) / f"archive{index}"
            _fetch(source, archive, progress)
            extract_tools(archive, staging)
            archive.unlink()

        if not all((staging / n).is_file() for n in WANTED):
            raise RuntimeError(_("Arşivde ffmpeg / ffprobe bulunamadı."))

        target.mkdir(parents=True, exist_ok=True)
        for name in WANTED:
            shutil.copy2(staging / name, target / name)
            if not paths.IS_WINDOWS:
                mode = os.stat(target / name).st_mode
                os.chmod(target / name, mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    tools = ffmpeg.locate()
    if not tools:
        raise RuntimeError(_("ffmpeg kuruldu ancak bulunamadı."))
    return tools
