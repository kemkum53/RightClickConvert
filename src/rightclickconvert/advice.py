"""User-facing analysis of a conversion: source facts, size estimate, warnings, errors.

Pure functions, so the UI can show *before* converting what will happen and why.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from rightclickconvert.command import (
    _AUDIO_ENCODER, ConversionError, audio_bitrate, auto_height, build_plan, size_bitrates,
)
from rightclickconvert.ffmpeg import Capabilities, MediaInfo, Tools
from rightclickconvert.i18n import _
from rightclickconvert.options import (
    AUDIO_CONTAINERS, AUDIO_COPY, SAME_CONTAINER, VIDEO_CONTAINERS,
    ConversionOptions, format_time, is_audio_container,
)

_DUMMY_TOOLS = Tools(Path("ffmpeg"), Path("ffprobe"))
_CODEC_NAMES = {
    "h264": "H.264", "hevc": "H.265", "vp9": "VP9", "vp8": "VP8", "av1": "AV1",
    "mpeg4": "MPEG-4", "mpeg2video": "MPEG-2", "wmv3": "WMV", "vc1": "VC-1", "prores": "ProRes",
    "aac": "AAC", "mp3": "MP3", "opus": "Opus", "vorbis": "Vorbis", "flac": "FLAC",
    "ac3": "AC-3", "eac3": "E-AC-3", "alac": "ALAC", "wmav2": "WMA",
}
_TARGET_CODEC = {"h264": "H.264", "h265": "H.265", "vp9": "VP9", "av1": "AV1",
                 "mpeg4": "MPEG-4", "copy": None}
_LOSSLESS = {"wav", "flac"}
_LOSSY_AUDIO_CODECS = {"mp3", "aac", "opus", "vorbis", "ac3", "eac3", "wmav2"}


def codec_name(codec: str | None) -> str:
    if not codec:
        return "—"
    if codec.startswith("pcm_"):
        return _("PCM (sıkıştırmasız)")
    return _CODEC_NAMES.get(codec, codec.upper())


def format_size(size: float | None) -> str:
    if size is None:
        return "—"
    if size >= 1_000_000_000:
        return f"{size / 1_000_000_000:.2f} GB"
    if size >= 1_000_000:
        return f"{size / 1_000_000:.1f} MB"
    return f"{size / 1000:.0f} kB"


# ------------------------------------------------------------------ source facts

@dataclass(frozen=True)
class SourceFacts:
    container: str
    video_codec: str
    resolution: str
    fps: str
    audio: str
    duration: str
    size: str


def source_facts(path: Path, info: MediaInfo) -> SourceFacts:
    audio = _("Yok")
    if info.has_audio:
        audio = codec_name(info.audio_codec)
        if info.audio_bitrate_k:
            audio += f" · {info.audio_bitrate_k} kbps"
    return SourceFacts(
        container=path.suffix.lstrip(".").upper() or "?",
        video_codec=codec_name(info.video_codec) if info.has_video else _("Görüntü yok"),
        resolution=f"{info.width}×{info.height}" if info.width and info.height else "—",
        fps=f"{info.fps:.3g} FPS" if info.fps else "—",
        audio=audio,
        duration=format_time(info.duration) if info.duration else "—",
        size=format_size(info.size_bytes),
    )


def describe(options: ConversionOptions) -> str:
    """Short summary of the target, e.g. 'MP4 · H.264 · 720p · ≤25 MB'."""
    c = options.container
    if c == AUDIO_COPY:
        return _("Ses (orijinal)")
    if c == SAME_CONTAINER:
        parts = [_("Aynı biçim")]
    elif c in AUDIO_CONTAINERS:
        parts = [AUDIO_CONTAINERS[c].split(" ")[0]]
        if options.audio_bitrate_k and c not in _LOSSLESS:
            parts.append(f"{options.audio_bitrate_k} kbps")
    elif c == "gif":
        parts = ["GIF"]
    else:
        parts = [VIDEO_CONTAINERS[c][0], _TARGET_CODEC.get(options.video_codec) or _("kopyala")]
    if c not in AUDIO_CONTAINERS:
        if options.max_height:
            parts.append(f"{options.max_height}p")
        if options.fps:
            parts.append(f"{options.fps:g} FPS")
    if options.target_size_mb:
        parts.append(f"≤{options.target_size_mb:g} MB")
    if options.trim_start or options.trim_end:
        parts.append(_("kırpılmış"))
    if options.remove_audio and c not in AUDIO_CONTAINERS:
        parts.append(_("sessiz"))
    return " · ".join(p for p in parts if p)


# ------------------------------------------------------------------ analysis

@dataclass
class Analysis:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    estimate: str = ""

    @property
    def ok(self) -> bool:
        return not self.errors


def _duration(options: ConversionOptions, info: MediaInfo) -> float | None:
    if info.duration is None:
        return None
    start = options.trim_start or 0
    end = min(options.trim_end, info.duration) if options.trim_end else info.duration
    return max(0.0, end - start)


def analyze(options: ConversionOptions, path: Path, info: MediaInfo,
            caps: Capabilities | None = None) -> Analysis:
    result = Analysis()
    caps = caps or Capabilities()
    try:
        build_plan(_DUMMY_TOOLS, path, path.with_name("out"), options, info, caps, path.parent)
    except ConversionError as exc:
        result.errors.append(str(exc))
        return result

    c = options.container
    duration = _duration(options, info)
    target = options.target_size_mb

    # ---- size estimate
    if target:
        result.estimate = _("en fazla {size} MB").format(size=f"{target:g}")
    elif c == AUDIO_COPY or (options.video_codec == "copy" and c not in AUDIO_CONTAINERS
                             and c != "gif"):
        if info.size_bytes and info.duration and duration:
            share = duration / info.duration
            if c == AUDIO_COPY and info.audio_bitrate_k:
                result.estimate = "~" + format_size(info.audio_bitrate_k * 125 * duration)
            elif c != AUDIO_COPY:
                result.estimate = "~" + format_size(info.size_bytes * share) + _(" (kaynağa yakın)")
    elif c in AUDIO_CONTAINERS and duration:
        if c == "wav":
            result.estimate = "~" + format_size(1411 * 125 * duration)
        elif c == "flac":
            result.estimate = "~" + format_size(800 * 125 * duration) + _(" (içeriğe bağlı)")
        else:
            kbps = audio_bitrate(options, _AUDIO_ENCODER[c])
            result.estimate = "~" + format_size(kbps * 125 * duration)
    else:
        result.estimate = ""  # depends on content and quality; no honest number to show

    # ---- warnings and notes
    if c == "gif" and duration:
        if duration > 30:
            result.warnings.append(
                _("GIF için {duration} çok uzun: dosya onlarca MB olabilir ve dönüştürme "
                  "yavaşlar. 5-15 saniyeye kırpmanız önerilir.").format(duration=format_time(duration)))
        elif duration > 15:
            result.notes.append(_("GIF'ler uzadıkça hızla büyür; kısa tutmak iyi olur."))
        if options.max_height and options.max_height > 480:
            result.warnings.append(_("480p üstü GIF'ler çok büyük olur."))

    if target and duration and c not in AUDIO_CONTAINERS:
        keep_audio = info.has_audio and not options.remove_audio
        v_k, _audio_k = size_bitrates(target, duration, keep_audio)
        if info.size_bytes and info.size_bytes <= target * 1_000_000:
            result.notes.append(
                _("Kaynak zaten {size}, hedeften küçük. Yine de yeniden kodlanır; "
                  "dosya büyüyebilir.").format(size=format_size(info.size_bytes)))
        if not options.max_height:
            height = auto_height(v_k, info.height)
            if height:
                result.notes.append(
                    _("Bu boyuta sığdırmak için çözünürlük otomatik olarak {height}p'ye "
                      "düşürülecek.").format(height=height))
        if v_k < 400:
            result.warnings.append(
                _("Görüntü için yalnızca ~{kbps} kbps kalıyor; kalite belirgin şekilde düşecek. "
                  "Videoyu kırpmak veya hedefi büyütmek daha iyi sonuç verir.").format(kbps=v_k))
        result.notes.append(_("Hedef boyut iki geçişli kodlanır (yaklaşık iki kat süre)."))

    if c in _LOSSLESS and info.audio_codec in _LOSSY_AUDIO_CODECS:
        result.notes.append(
            _("Kaynak ses zaten kayıplı ({codec}); {format} kaliteyi artırmaz, sadece dosyayı "
              "büyütür.").format(codec=codec_name(info.audio_codec), format=c.upper()))
    if (c in AUDIO_CONTAINERS and c not in _LOSSLESS and info.audio_bitrate_k
            and options.audio_bitrate_k and options.audio_bitrate_k > info.audio_bitrate_k + 16):
        result.notes.append(
            _("Kaynak ses {kbps} kbps; daha yüksek bit hızı kaliteyi artırmaz.").format(
                kbps=info.audio_bitrate_k))
    if options.video_codec == "av1" and c not in AUDIO_CONTAINERS and c != "gif":
        result.notes.append(_("AV1 en küçük dosyayı verir ama kodlaması yavaştır."))
    if (options.max_height and info.height and options.max_height >= info.height
            and c not in AUDIO_CONTAINERS):
        result.notes.append(_("Kaynak zaten bu çözünürlükte veya daha küçük; büyütme yapılmaz."))
    if is_audio_container(c) and info.has_video:
        result.notes.append(_("Yalnızca ses kaydedilir, görüntü atılır."))
    return result


def merge(analyses: list[Analysis]) -> Analysis:
    """Combine analyses of several files; identical messages are shown once."""
    out = Analysis()
    for a in analyses:
        for src, dst in ((a.errors, out.errors), (a.warnings, out.warnings), (a.notes, out.notes)):
            for message in src:
                if message not in dst:
                    dst.append(message)
    estimates = {a.estimate for a in analyses}
    if len(estimates) == 1:
        out.estimate = estimates.pop()
    elif any(estimates):
        out.estimate = _("dosyaya göre değişir")
    return out
