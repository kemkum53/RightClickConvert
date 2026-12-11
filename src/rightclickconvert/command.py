"""Turn ConversionOptions + MediaInfo into concrete ffmpeg invocations."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from rightclickconvert.ffmpeg import Capabilities, MediaInfo, Tools
from rightclickconvert.i18n import _
from rightclickconvert.options import (
    AUDIO_CONTAINERS, AUDIO_COPY, SAME_CONTAINER, ConversionOptions, is_audio_container,
)


class ConversionError(ValueError):
    """Raised for user-facing problems detected before ffmpeg runs."""


@dataclass
class Step:
    args: list[str]
    duration: float | None      # expected output duration, used for progress
    weight: float = 1.0         # share of the job's total progress
    cwd: Path | None = None


@dataclass
class Plan:
    output: Path
    steps: list[Step] = field(default_factory=list)


# ------------------------------------------------------------------ naming

_AUDIO_COPY_EXT = {
    "aac": ".m4a", "alac": ".m4a", "mp3": ".mp3", "opus": ".opus", "vorbis": ".ogg",
    "flac": ".flac", "ac3": ".ac3", "eac3": ".eac3", "wmav2": ".wma",
}


def output_extension(options: ConversionOptions, info: MediaInfo, input_path: Path) -> str:
    if options.container == AUDIO_COPY:
        codec = info.audio_codec or ""
        if codec.startswith("pcm_"):
            return ".wav"
        return _AUDIO_COPY_EXT.get(codec, ".mka")
    if options.container == SAME_CONTAINER:
        return input_path.suffix.lower() or ".mkv"
    return "." + options.container


def resolve_output_path(input_path: Path, extension: str, out_dir: Path | None = None,
                        suffix: str = "_converted", reserved: set[Path] | frozenset = frozenset()
                        ) -> Path:
    """Pick a free output file name; never overwrite the input or an existing file."""
    folder = out_dir or input_path.parent
    stem = input_path.stem + suffix
    candidate = folder / f"{stem}{extension}"
    n = 2
    while (candidate.exists() or candidate in reserved
           or candidate.resolve() == input_path.resolve()):
        candidate = folder / f"{stem} ({n}){extension}"
        n += 1
    return candidate


# ------------------------------------------------------------------ codecs

_SOFTWARE_VIDEO = {
    "h264": ("libx264",), "h265": ("libx265",), "vp9": ("libvpx-vp9",),
    "av1": ("libsvtav1", "libaom-av1"), "mpeg4": ("mpeg4",),
}
_AUDIO_ENCODER = {
    "mp4": "aac", "mov": "aac", "mkv": "aac", "m4a": "aac", "webm": "libopus",
    "avi": "libmp3lame", "mp3": "libmp3lame", "wav": "pcm_s16le", "flac": "flac",
    "ogg": "libvorbis", "opus": "libopus",
}
_LOSSLESS_AUDIO = {"pcm_s16le", "flac"}
_QUALITY_INDEX = {"high": 0, "medium": 1, "low": 2}

_QUALITY_ARGS = {
    "libx264": lambda q: ["-preset", "medium", "-crf", ("18", "23", "28")[q]],
    "libx265": lambda q: ["-preset", "medium", "-crf", ("20", "26", "30")[q]],
    "libvpx-vp9": lambda q: ["-crf", ("28", "33", "40")[q], "-b:v", "0",
                             "-deadline", "good", "-cpu-used", "4", "-row-mt", "1"],
    "libsvtav1": lambda q: ["-preset", "8", "-crf", ("26", "34", "42")[q]],
    "libaom-av1": lambda q: ["-crf", ("26", "34", "42")[q], "-b:v", "0",
                             "-cpu-used", "6", "-row-mt", "1"],
    "mpeg4": lambda q: ["-q:v", ("2", "4", "8")[q]],
}
_HW_QUALITY = {
    "nvenc": lambda q: ["-preset", "p5", "-rc", "vbr", "-cq", ("19", "25", "31")[q], "-b:v", "0"],
    "qsv": lambda q: ["-global_quality", ("20", "25", "31")[q]],
    "amf": lambda q: ["-rc", "cqp", "-qp_i", ("20", "25", "31")[q], "-qp_p", ("20", "25", "31")[q]],
    "videotoolbox": lambda q: ["-q:v", ("70", "55", "40")[q]],
}
_TWO_PASS = {"libx264", "libx265", "libvpx-vp9"}


def _require(caps: Capabilities, encoder: str) -> str:
    if caps.encoders and not caps.has(encoder):
        raise ConversionError(_("Kullanılan ffmpeg sürümünde '{encoder}' kodlayıcısı yok.").format(
            encoder=encoder))
    return encoder


def pick_video_encoder(codec: str, options: ConversionOptions, caps: Capabilities) -> str:
    # Target-size encodes use software two-pass: slower, but reliably stays under the limit.
    if options.hw_accel and not options.target_size_mb and codec in caps.hardware:
        return caps.hardware[codec]
    candidates = _SOFTWARE_VIDEO[codec]
    for encoder in candidates:
        if not caps.encoders or caps.has(encoder):
            return encoder
    return _require(caps, candidates[0])


def audio_bitrate(options: ConversionOptions, encoder: str) -> int:
    if options.audio_bitrate_k:
        return options.audio_bitrate_k
    q = _QUALITY_INDEX.get(options.quality, 1)
    if encoder == "libopus":
        return (160, 128, 96)[q]
    return (256, 192, 128)[q]


def size_bitrates(size_mb: float, duration: float, has_audio: bool) -> tuple[int, int]:
    """(video_kbps, audio_kbps) that keep the output below size_mb (1 MB = 1000 kB)."""
    total = size_mb * 8000 * 0.95 / duration  # 5% safety margin for container overhead
    audio = 0
    if has_audio:
        audio = 128 if total > 900 else 96 if total > 400 else 64
    video = int(total - audio)
    if video < 80:
        minimum = (80 + audio) * duration / (8000 * 0.95)
        raise ConversionError(
            _("{size} MB bu uzunluktaki bir video için çok küçük (en az ~{minimum} MB gerekli). "
              "Kırpmayı veya daha büyük bir hedef deneyin.").format(
                size=f"{size_mb:g}", minimum=f"{minimum:.0f}"))
    return video, audio


# Codecs that can be stream-copied into each container without re-encoding.
COPY_COMPATIBLE = {
    "mp4": {"h264", "hevc", "av1", "vp9", "mpeg4", "mpeg2video", "mpeg1video", "mjpeg"},
    "mov": {"h264", "hevc", "mpeg4", "mpeg2video", "mjpeg", "prores", "dnxhd"},
}
# (minimum video kbps, height cap): with less bitrate than this a resolution looks bad.
_SIZE_LADDER = ((10000, None), (6000, 1440), (2500, 1080), (1200, 720), (600, 480), (300, 360))


def auto_height(video_k: int, source_height: int | None) -> int | None:
    """Height cap that suits a bitrate, or None if the source can stay as it is."""
    cap = 240
    for min_k, height in _SIZE_LADDER:
        if video_k >= min_k:
            cap = height
            break
    if cap is None or (source_height and source_height <= cap):
        return None
    return cap


# ------------------------------------------------------------------ build

def _base(tools: Tools) -> list[str]:
    return [str(tools.ffmpeg), "-hide_banner", "-nostdin", "-y", "-v", "error",
            "-progress", "pipe:1", "-nostats"]


def _trim(options: ConversionOptions, info: MediaInfo) -> tuple[list[str], list[str], float | None]:
    """Return (input args, output args, effective duration)."""
    start = options.trim_start or 0.0
    end = options.trim_end
    total = info.duration
    if total is not None and start >= total:
        raise ConversionError(_("Kırpma başlangıcı dosyanın süresinden sonra."))
    if total is not None and end is not None:
        end = min(end, total)
    before = ["-ss", f"{start:.3f}"] if start > 0 else []
    after = ["-t", f"{end - start:.3f}"] if end is not None else []
    if end is not None:
        duration = end - start
    elif total is not None:
        duration = total - start
    else:
        duration = None
    return before, after, duration


def _audio_args(options: ConversionOptions, encoder: str, bitrate_k: int | None = None) -> list[str]:
    args = ["-c:a", encoder]
    if encoder not in _LOSSLESS_AUDIO:
        args += ["-b:a", f"{bitrate_k or audio_bitrate(options, encoder)}k"]
    if options.normalize_audio:
        args += ["-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000"]
    return args


def build_plan(tools: Tools, input_path: Path, output: Path, options: ConversionOptions,
               info: MediaInfo, caps: Capabilities, workdir: Path) -> Plan:
    try:
        options.validate()
    except ValueError as exc:
        raise ConversionError(str(exc)) from exc

    pre, post, duration = _trim(options, info)
    head = _base(tools) + pre + ["-i", str(input_path)]
    plan = Plan(output)
    container = options.container

    # ---- audio output (also used to extract audio from a video)
    if is_audio_container(container):
        if not info.has_audio:
            raise ConversionError(_("Bu dosyada ses yok."))
        args = head + ["-map", "0:a:0", "-vn", "-sn", "-dn"] + post
        if container == AUDIO_COPY:
            args += ["-c:a", "copy"]
        else:
            encoder = _require(caps, _AUDIO_ENCODER[container])
            bitrate = None
            if options.target_size_mb:
                if not duration:
                    raise ConversionError(_("Süresi bilinmeyen dosyada hedef boyut kullanılamaz."))
                bitrate = max(32, min(320, int(options.target_size_mb * 8000 * 0.97 / duration)))
            args += _audio_args(options, encoder, bitrate)
        plan.steps.append(Step(args + [str(output)], duration))
        return plan

    if not info.has_video:
        raise ConversionError(_("Bu dosyada görüntü yok; bir ses biçimi seçin ({formats}).").format(
            formats=", ".join(_(v) for v in AUDIO_CONTAINERS.values())))

    # ---- stream copy (remux / mute)
    if options.video_codec == "copy":
        allowed = COPY_COMPATIBLE.get(container)
        if allowed and info.video_codec and info.video_codec not in allowed:
            raise ConversionError(
                _("Kaynaktaki görüntü kodeği ({codec}) {container} içine kopyalanamaz. "
                  "Yeniden kodlayan bir seçenek (ör. H.264) kullanın.").format(
                    codec=info.video_codec, container=container.upper()))
        args = head + ["-map", "0:v:0"]
        if not options.remove_audio and info.has_audio:
            args += ["-map", "0:a?"]
        if container == SAME_CONTAINER:
            args = head + ["-map", "0"] + (["-map", "-0:a"] if options.remove_audio else [])
            args += ["-c", "copy"]
        else:
            args += ["-c:v", "copy", "-sn", "-dn"]
            if not options.remove_audio and info.has_audio:
                args += _audio_args(options, _require(caps, _AUDIO_ENCODER[container]))
        if container in {"mp4", "mov"}:
            args += ["-movflags", "+faststart"]
        plan.steps.append(Step(args + post + [str(output)], duration))
        return plan

    # ---- GIF
    target_height = options.max_height
    if target_height and info.height:
        target_height = min(target_height, info.height)
    if container == "gif":
        fps = options.fps or 12
        height = target_height or min(info.height or 360, 360)
        graph = (f"fps={fps:g},scale=-2:{height}:flags=lanczos,split[a][b];"
                 "[a]palettegen=stats_mode=diff[p];"
                 "[b][p]paletteuse=dither=bayer:bayer_scale=5:diff_mode=rectangle")
        args = head + ["-map", "0:v:0", "-an", "-sn", "-dn", "-vf", graph, "-loop", "0"]
        plan.steps.append(Step(args + post + [str(output)], duration))
        return plan

    # ---- re-encode video
    encoder = pick_video_encoder(options.video_codec, options, caps)
    q = _QUALITY_INDEX.get(options.quality, 1)
    keep_audio = info.has_audio and not options.remove_audio
    bitrates = None
    if options.target_size_mb:
        if not duration:
            raise ConversionError(_("Süresi bilinmeyen dosyada hedef boyut kullanılamaz."))
        bitrates = size_bitrates(options.target_size_mb, duration, keep_audio)
        if not options.max_height:  # small budgets look far better at a lower resolution
            target_height = auto_height(bitrates[0], info.height)

    filters = []
    if options.fps:
        filters.append(f"fps={options.fps:g}")
    if target_height and (info.height is None or target_height < info.height):
        filters.append(f"scale=-2:{target_height}:flags=lanczos")
    elif (info.width or 0) % 2 or (info.height or 0) % 2:
        filters.append("scale=trunc(iw/2)*2:trunc(ih/2)*2")  # yuv420p needs even sizes
    video = ["-map", "0:v:0", "-sn", "-dn"]
    if filters:
        video += ["-vf", ",".join(filters)]
    video += ["-c:v", encoder, "-pix_fmt", "nv12" if encoder.endswith("_qsv") else "yuv420p"]
    if container in {"mp4", "mov"}:
        if options.video_codec == "h265":
            video += ["-tag:v", "hvc1"]
        video += ["-movflags", "+faststart"]

    audio_encoder = _require(caps, _AUDIO_ENCODER[container]) if keep_audio else None

    if bitrates:
        v_k, a_k = bitrates
        rate = ["-b:v", f"{v_k}k"]
        if encoder == "libvpx-vp9":
            rate += ["-deadline", "good", "-cpu-used", "4", "-row-mt", "1"]
        elif encoder in {"libx264", "libx265"}:
            rate += ["-preset", "medium"]
        audio = ["-map", "0:a:0"] + _audio_args(options, audio_encoder, a_k) if keep_audio else ["-an"]
        if encoder in _TWO_PASS:
            plan.steps += _two_pass(head, video + rate, audio, post, output, encoder,
                                    duration, workdir)
        else:
            rate += ["-maxrate", f"{int(v_k * 1.1)}k", "-bufsize", f"{v_k * 2}k"]
            plan.steps.append(Step(head + video + rate + audio + post + [str(output)], duration))
        return plan

    if encoder in _QUALITY_ARGS:
        quality = _QUALITY_ARGS[encoder](q)
    else:
        quality = _HW_QUALITY[encoder.rsplit("_", 1)[1]](q)
    audio = ["-map", "0:a?"] + _audio_args(options, audio_encoder) if keep_audio else ["-an"]
    plan.steps.append(Step(head + video + quality + audio + post + [str(output)], duration))
    return plan


def _two_pass(head: list[str], video: list[str], audio: list[str], post: list[str],
              output: Path, encoder: str, duration: float, workdir: Path) -> list[Step]:
    # Relative log names + cwd: x265-params splits on ':' so absolute Windows paths break.
    if encoder == "libx265":
        pass1 = ["-x265-params", "pass=1:stats=x265_2pass.log"]
        pass2 = ["-x265-params", "pass=2:stats=x265_2pass.log"]
    else:
        pass1 = ["-pass", "1", "-passlogfile", "ffmpeg2pass"]
        pass2 = ["-pass", "2", "-passlogfile", "ffmpeg2pass"]
    first = head + video + pass1 + ["-an"] + post + ["-f", "null", "-"]
    second = head + video + pass2 + audio + post + [str(output)]
    return [Step(first, duration, 0.4, workdir), Step(second, duration, 0.6, workdir)]
