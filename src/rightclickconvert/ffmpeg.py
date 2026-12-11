"""Locating ffmpeg/ffprobe, probing media files and detecting encoder support."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import threading
from dataclasses import dataclass, field
from pathlib import Path

from rightclickconvert import paths
from rightclickconvert.i18n import _

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


class FFmpegNotFound(RuntimeError):
    pass


@dataclass(frozen=True)
class Tools:
    ffmpeg: Path
    ffprobe: Path


def managed_dir() -> Path:
    """Folder where the auto-downloaded ffmpeg lives."""
    return paths.data_dir() / "ffmpeg"


def _pair_in(folder: Path) -> Tools | None:
    ffmpeg = folder / ("ffmpeg" + paths.EXE_SUFFIX)
    ffprobe = folder / ("ffprobe" + paths.EXE_SUFFIX)
    if ffmpeg.is_file() and ffprobe.is_file():
        return Tools(ffmpeg, ffprobe)
    return None


def common_dirs() -> list[Path]:
    """Usual install folders that may be missing from PATH.

    Apps started from Finder (or a desktop launcher) get a minimal PATH such as
    /usr/bin:/bin, so e.g. Homebrew's /opt/homebrew/bin is not searched.
    """
    if paths.IS_WINDOWS:
        return []
    if paths.IS_MACOS:
        return [Path("/opt/homebrew/bin"), Path("/usr/local/bin"), Path("/opt/local/bin")]
    return [Path.home() / ".local" / "bin", Path("/usr/local/bin"), Path("/usr/bin"),
            Path("/snap/bin"), Path("/var/lib/flatpak/exports/bin")]


def locate(custom_dir: str | None = None) -> Tools | None:
    """Find ffmpeg: user-chosen folder, the managed copy, PATH, then usual install folders."""
    candidates = []
    if custom_dir:
        candidates.append(Path(custom_dir))
    candidates.append(managed_dir())
    for folder in candidates:
        tools = _pair_in(folder)
        if tools:
            return tools
    ffmpeg, ffprobe = shutil.which("ffmpeg"), shutil.which("ffprobe")
    if ffmpeg and ffprobe:
        return Tools(Path(ffmpeg), Path(ffprobe))
    for folder in common_dirs():
        tools = _pair_in(folder)
        if tools:
            return tools
    return None


def run(args: list[str], timeout: float | None = 60) -> subprocess.CompletedProcess:
    return subprocess.run(
        args, capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout, creationflags=NO_WINDOW,
    )


# --------------------------------------------------------------------------- probe

@dataclass(frozen=True)
class MediaInfo:
    duration: float | None
    has_video: bool
    has_audio: bool
    width: int | None = None
    height: int | None = None
    fps: float | None = None
    video_codec: str | None = None
    audio_codec: str | None = None
    audio_bitrate_k: int | None = None
    format_name: str = ""
    size_bytes: int | None = None
    bitrate_k: int | None = None      # overall bitrate of the file

    @property
    def is_still_image(self) -> bool:
        return self.has_video and not self.has_audio and self.video_codec in {
            "png", "mjpeg", "bmp", "webp", "tiff"} and (self.duration or 0) < 0.1


def _rate(value: str | None) -> float | None:
    if not value or value in {"0/0", "N/A"}:
        return None
    try:
        num, _, den = value.partition("/")
        return float(num) / float(den or 1)
    except (ValueError, ZeroDivisionError):
        return None


def parse_probe(data: dict) -> MediaInfo:
    streams = data.get("streams", [])
    fmt = data.get("format", {})
    video = next((s for s in streams if s.get("codec_type") == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), None)

    duration = None
    for source in (fmt, video or {}, audio or {}):
        try:
            duration = float(source["duration"])
            break
        except (KeyError, TypeError, ValueError):
            continue

    audio_bitrate = None
    if audio and str(audio.get("bit_rate", "")).isdigit():
        audio_bitrate = int(audio["bit_rate"]) // 1000

    return MediaInfo(
        duration=duration,
        has_video=video is not None,
        has_audio=audio is not None,
        width=video.get("width") if video else None,
        height=video.get("height") if video else None,
        fps=_rate(video.get("avg_frame_rate") or video.get("r_frame_rate")) if video else None,
        video_codec=video.get("codec_name") if video else None,
        audio_codec=audio.get("codec_name") if audio else None,
        audio_bitrate_k=audio_bitrate,
        format_name=fmt.get("format_name", ""),
        size_bytes=int(fmt["size"]) if str(fmt.get("size", "")).isdigit() else None,
        bitrate_k=int(fmt["bit_rate"]) // 1000 if str(fmt.get("bit_rate", "")).isdigit() else None,
    )


def probe(tools: Tools, file: Path) -> MediaInfo:
    result = run([str(tools.ffprobe), "-v", "error", "-print_format", "json",
                  "-show_format", "-show_streams", str(file)])
    if result.returncode != 0:
        message = result.stderr.strip().splitlines()
        raise RuntimeError(message[-1] if message else _("Dosya okunamadı."))
    info = parse_probe(json.loads(result.stdout or "{}"))
    if not info.has_video and not info.has_audio:
        raise RuntimeError(_("Dosyada görüntü veya ses bulunamadı."))
    return info


# ---------------------------------------------------------------- capabilities

HW_ENCODERS = {
    "h264": ("h264_videotoolbox", "h264_nvenc", "h264_qsv", "h264_amf"),
    "h265": ("hevc_videotoolbox", "hevc_nvenc", "hevc_qsv", "hevc_amf"),
}
# Extra options the real encode uses that some hardware rejects (VideoToolbox's
# constant-quality mode exists only on Apple Silicon), so the probe tries them too.
_PROBE_ARGS = {"videotoolbox": ["-q:v", "55"]}


@dataclass
class Capabilities:
    encoders: set[str] = field(default_factory=set)
    hardware: dict[str, str] = field(default_factory=dict)  # codec -> working hw encoder

    def has(self, encoder: str) -> bool:
        return encoder in self.encoders


def _list_encoders(tools: Tools) -> set[str]:
    result = run([str(tools.ffmpeg), "-hide_banner", "-encoders"])
    names = set()
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) >= 2 and len(parts[0]) == 6 and parts[0][0] in "VAS":
            names.add(parts[1])
    return names


def _hw_encoder_works(tools: Tools, encoder: str) -> bool:
    """An encoder may be compiled in without matching hardware; try a tiny encode."""
    try:
        result = run([str(tools.ffmpeg), "-hide_banner", "-v", "error",
                      "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.2",
                      "-pix_fmt", "yuv420p", "-c:v", encoder,
                      *_PROBE_ARGS.get(encoder.rsplit("_", 1)[1], []),
                      "-f", "null", "-"], timeout=15)
        return result.returncode == 0
    except subprocess.TimeoutExpired:
        return False


_caps_lock = threading.Lock()
_caps_cache: dict[Path, Capabilities] = {}


def capabilities(tools: Tools) -> Capabilities:
    """Detect (once per ffmpeg binary) which encoders are usable."""
    with _caps_lock:
        cached = _caps_cache.get(tools.ffmpeg)
        if cached:
            return cached
        caps = Capabilities(encoders=_list_encoders(tools))
        if os.environ.get("RCC_DISABLE_HW") != "1":
            for codec, candidates in HW_ENCODERS.items():
                for encoder in candidates:
                    if caps.has(encoder) and _hw_encoder_works(tools, encoder):
                        caps.hardware[codec] = encoder
                        break
        _caps_cache[tools.ffmpeg] = caps
        return caps
