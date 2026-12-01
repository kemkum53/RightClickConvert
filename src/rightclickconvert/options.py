"""Conversion options, supported formats and built-in presets."""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields, replace
from typing import Any

from rightclickconvert.i18n import N_, _

VIDEO_EXTENSIONS = (
    ".mp4", ".mkv", ".avi", ".mov", ".webm", ".wmv", ".flv", ".m4v",
    ".mpg", ".mpeg", ".ts", ".mts", ".m2ts", ".3gp", ".ogv", ".vob", ".gif",
)
AUDIO_EXTENSIONS = (
    ".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg", ".opus", ".wma",
    ".aiff", ".aif", ".alac", ".ac3", ".amr", ".mka",
)

# container -> (label, allowed video codecs; first one is the default)
VIDEO_CONTAINERS: dict[str, tuple[str, tuple[str, ...]]] = {
    "mp4": ("MP4", ("h264", "h265", "av1", "mpeg4", "copy")),
    "mkv": ("MKV", ("h264", "h265", "vp9", "av1", "copy")),
    "webm": ("WebM", ("vp9", "av1")),
    "mov": ("MOV", ("h264", "h265", "copy")),
    "avi": ("AVI", ("mpeg4", "h264", "copy")),
    "gif": (N_("GIF (animasyon)"), ()),
}
AUDIO_CONTAINERS: dict[str, str] = {
    "mp3": "MP3",
    "m4a": "M4A (AAC)",
    "wav": "WAV",
    "flac": N_("FLAC (kayıpsız)"),
    "ogg": "OGG (Vorbis)",
    "opus": "Opus",
}
# Pseudo container: keep the original audio stream and pick a matching extension.
AUDIO_COPY = "audio-copy"
# Pseudo container: keep the input's own container (used for stream-copy edits).
SAME_CONTAINER = "same"

VIDEO_CODEC_LABELS = {
    "h264": N_("H.264 (en uyumlu)"),
    "h265": N_("H.265 / HEVC (daha küçük)"),
    "vp9": "VP9",
    "av1": N_("AV1 (en küçük, yavaş)"),
    "mpeg4": N_("MPEG-4 Part 2 (eski cihazlar)"),
    "copy": N_("Kopyala (yeniden kodlama yok)"),
}
QUALITY_LABELS = {"high": N_("Yüksek"), "medium": N_("Dengeli"), "low": N_("Küçük dosya")}


def is_audio_container(container: str) -> bool:
    return container in AUDIO_CONTAINERS or container == AUDIO_COPY


@dataclass(frozen=True)
class ConversionOptions:
    container: str = "mp4"
    video_codec: str = "h264"
    quality: str = "medium"
    target_size_mb: float | None = None
    max_height: int | None = None
    fps: float | None = None
    trim_start: float | None = None
    trim_end: float | None = None
    remove_audio: bool = False
    normalize_audio: bool = False
    audio_bitrate_k: int | None = None
    hw_accel: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> "ConversionOptions":
        if not data:
            return cls()
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})

    def with_(self, **changes: Any) -> "ConversionOptions":
        return replace(self, **changes)

    def for_new_file(self) -> "ConversionOptions":
        """Defaults for another file: trim points belong to one specific file only."""
        return replace(self.normalized(), trim_start=None, trim_end=None)

    def normalized(self) -> "ConversionOptions":
        """Fix combinations that cannot work, e.g. a codec the container cannot hold."""
        if self.container in VIDEO_CONTAINERS and self.container != "gif":
            allowed = VIDEO_CONTAINERS[self.container][1]
            if self.video_codec not in allowed:
                return replace(self, video_codec=allowed[0])
        if self.container == SAME_CONTAINER and self.video_codec != "copy":
            return replace(self, video_codec="copy")
        return self

    def validate(self) -> None:
        """Raise ValueError with a user-facing message if options are inconsistent."""
        if self.container == SAME_CONTAINER:
            if self.video_codec != "copy":
                raise ValueError(_("Aynı biçimde kaydetmek yalnızca görüntü kopyalanırken desteklenir."))
            return
        if self.container not in VIDEO_CONTAINERS and not is_audio_container(self.container):
            raise ValueError(_("Bilinmeyen biçim: {name}").format(name=self.container))
        if self.container in VIDEO_CONTAINERS and self.container != "gif":
            allowed = VIDEO_CONTAINERS[self.container][1]
            if self.video_codec not in allowed:
                raise ValueError(_("{container} biçimi {codec} desteklemiyor.").format(
                    container=_(VIDEO_CONTAINERS[self.container][0]),
                    codec=_(VIDEO_CODEC_LABELS.get(self.video_codec, self.video_codec))))
            if self.video_codec == "copy" and (self.max_height or self.fps or self.target_size_mb):
                raise ValueError(
                    _("Görüntü kopyalanırken çözünürlük, FPS veya hedef boyut değiştirilemez."))
        if self.container == AUDIO_COPY and (self.normalize_audio or self.target_size_mb):
            raise ValueError(_("Ses kopyalanırken normalleştirme veya hedef boyut kullanılamaz."))
        if self.trim_start is not None and self.trim_end is not None:
            if self.trim_end <= self.trim_start:
                raise ValueError(_("Kırpma bitişi başlangıçtan sonra olmalı."))
        if self.target_size_mb is not None and self.target_size_mb <= 0:
            raise ValueError(_("Hedef boyut sıfırdan büyük olmalı."))


@dataclass(frozen=True)
class Preset:
    id: str
    label: str
    options: ConversionOptions
    for_video: bool = True
    for_audio: bool = False
    separator_before: bool = False


_O = ConversionOptions
PRESETS: tuple[Preset, ...] = (
    Preset("mp4", "MP4 (H.264)", _O("mp4", "h264")),
    Preset("mp4-h265", N_("MP4 (H.265, daha küçük)"), _O("mp4", "h265")),
    Preset("webm", "WebM (VP9)", _O("webm", "vp9")),
    Preset("mkv", "MKV (H.264)", _O("mkv", "h264")),
    Preset("mov", "MOV (H.264)", _O("mov", "h264")),
    Preset("avi", "AVI (MPEG-4)", _O("avi", "mpeg4")),
    Preset("remux-mp4", N_("MP4'e aktar (hızlı, görüntü korunur)"), _O("mp4", "copy")),
    Preset("gif", "GIF", _O("gif", "h264", fps=12, max_height=360)),
    Preset("compress-25", N_("Sıkıştır (≤ 25 MB)"), _O("mp4", "h264", target_size_mb=25),
           separator_before=True),
    Preset("compress-10", N_("Sıkıştır (≤ 10 MB)"), _O("mp4", "h264", target_size_mb=10)),
    Preset("compress-720p", N_("Sıkıştır (720p, küçük)"), _O("mp4", "h264", quality="low", max_height=720)),
    Preset("mp3", "MP3", _O("mp3"), for_audio=True, separator_before=True),
    Preset("m4a", "M4A (AAC)", _O("m4a"), for_audio=True),
    Preset("wav", "WAV", _O("wav"), for_audio=True),
    Preset("flac", "FLAC", _O("flac"), for_audio=True),
    Preset("ogg", "OGG (Vorbis)", _O("ogg"), for_audio=True),
    Preset("opus", "Opus", _O("opus"), for_audio=True),
    Preset("audio-copy", N_("Sesi kayıpsız çıkar"), _O(AUDIO_COPY)),
    Preset("mute", N_("Sesi kaldır"), _O(SAME_CONTAINER, "copy", remove_audio=True)),
)
PRESETS_BY_ID = {p.id: p for p in PRESETS}

# Presets shown in the Explorer context menu (Windows shows at most ~16 per submenu).
VIDEO_MENU = ("mp4", "mp4-h265", "webm", "mkv", "gif",
              "compress-25", "compress-10", "compress-720p",
              "mp3", "wav", "audio-copy", "mute")
AUDIO_MENU = ("mp3", "m4a", "wav", "flac", "ogg", "opus")


# ------------------------------------------------------------------ time helpers

def parse_time(text: str) -> float | None:
    """'90', '1:30', '00:01:30.5' -> seconds. Empty -> None. Raises ValueError."""
    text = text.strip().replace(",", ".")
    if not text:
        return None
    parts = text.split(":")
    if len(parts) > 3:
        raise ValueError(_("Geçersiz zaman: {text}").format(text=text))
    try:
        values = [float(p) for p in parts]
    except ValueError:
        raise ValueError(_("Geçersiz zaman: {text}").format(text=text)) from None
    if any(v < 0 for v in values) or any(v >= 60 for v in values[1:]):
        raise ValueError(_("Geçersiz zaman: {text}").format(text=text))
    seconds = 0.0
    for value in values:
        seconds = seconds * 60 + value
    return seconds


def format_time(seconds: float | None) -> str:
    if seconds is None:
        return ""
    seconds = max(0, int(round(seconds)))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"
