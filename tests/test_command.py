from pathlib import Path

import pytest

from rightclickconvert.command import (
    ConversionError, build_plan, output_extension, resolve_output_path, size_bitrates,
)
from rightclickconvert.ffmpeg import Capabilities, MediaInfo, Tools, parse_probe
from rightclickconvert.options import (
    AUDIO_COPY, PRESETS, ConversionOptions, format_time, parse_time,
)
from rightclickconvert.runner import parse_out_time

TOOLS = Tools(Path("ffmpeg.exe"), Path("ffprobe.exe"))
CAPS = Capabilities()  # empty = assume every encoder is available
VIDEO = MediaInfo(duration=120.0, has_video=True, has_audio=True, width=1920, height=1080,
                  fps=30, video_codec="h264", audio_codec="aac")
AUDIO = MediaInfo(duration=200.0, has_video=False, has_audio=True, audio_codec="mp3")
IN, OUT = Path("C:/in/video.mkv"), Path("C:/out/video.mp4")


def plan(options, info=VIDEO, caps=CAPS):
    return build_plan(TOOLS, IN, OUT, options, info, caps, Path("C:/tmp"))


def args_of(options, **kw):
    p = plan(options, **kw)
    assert len(p.steps) == 1
    return p.steps[0].args


def test_every_preset_builds_for_video():
    for preset in PRESETS:
        p = plan(preset.options)
        assert p.steps, preset.id
        assert p.steps[-1].args[-1] == str(OUT)


def test_audio_presets_build_for_audio_files():
    for preset in PRESETS:
        if preset.for_audio:
            assert plan(preset.options, info=AUDIO).steps


def test_h264_default_quality_and_compat_flags():
    args = args_of(ConversionOptions("mp4", "h264", hw_accel=False))
    joined = " ".join(args)
    assert "-c:v libx264" in joined and "-crf 23" in joined
    assert "-pix_fmt yuv420p" in joined and "+faststart" in joined
    assert "-c:a aac" in joined and "-b:a 192k" in joined


def test_hardware_encoder_used_when_available():
    caps = Capabilities(hardware={"h264": "h264_nvenc"})
    args = args_of(ConversionOptions("mp4", "h264"), caps=caps)
    assert "h264_nvenc" in args and "-cq" in args
    args = args_of(ConversionOptions("mp4", "h264", hw_accel=False), caps=caps)
    assert "libx264" in args


def test_h265_mp4_gets_apple_tag():
    assert "hvc1" in args_of(ConversionOptions("mp4", "h265", hw_accel=False))


def test_missing_encoder_is_reported():
    caps = Capabilities(encoders={"aac"})
    with pytest.raises(ConversionError, match="libx264"):
        plan(ConversionOptions("mp4", "h264", hw_accel=False), caps=caps)


def test_scale_never_upscales():
    args = args_of(ConversionOptions("mp4", "h264", max_height=720, fps=24))
    assert "fps=24,scale=-2:720:flags=lanczos" in args
    small = MediaInfo(60.0, True, True, width=640, height=480)
    assert "-vf" not in args_of(ConversionOptions("mp4", "h264", max_height=720), info=small)


def test_trim_uses_fast_seek_and_duration():
    p = plan(ConversionOptions("mp4", "h264", trim_start=10, trim_end=40))
    args = p.steps[0].args
    assert args.index("-ss") < args.index("-i")
    assert args[args.index("-t") + 1] == "30.000"
    assert p.steps[0].duration == 30


def test_trim_validation():
    with pytest.raises(ConversionError):
        plan(ConversionOptions("mp4", "h264", trim_start=50, trim_end=40))
    with pytest.raises(ConversionError, match="süresinden"):
        plan(ConversionOptions("mp4", "h264", trim_start=500))


def test_target_size_two_pass():
    p = plan(ConversionOptions("mp4", "h264", target_size_mb=25))
    assert len(p.steps) == 2
    first, second = (s.args for s in p.steps)
    assert first[first.index("-pass") + 1] == "1" and first[-3:] == ["-f", "null", "-"]
    assert second[second.index("-pass") + 1] == "2" and second[-1] == str(OUT)
    v_k, a_k = size_bitrates(25, 120, True)
    assert f"{v_k}k" in second
    # stays under the limit (bitrate * time)
    assert (v_k + a_k) * 120 / 8000 < 25


def test_target_size_x265_uses_relative_stats_file():
    p = plan(ConversionOptions("mkv", "h265", target_size_mb=50))
    assert "pass=1:stats=x265_2pass.log" in p.steps[0].args
    assert p.steps[0].cwd == Path("C:/tmp")


def test_target_size_too_small():
    with pytest.raises(ConversionError, match="çok küçük"):
        plan(ConversionOptions("mp4", "h264", target_size_mb=0.5))


def test_extract_audio_from_video():
    args = args_of(ConversionOptions("mp3"))
    assert "-vn" in args and "libmp3lame" in args


def test_audio_copy_extension_follows_codec():
    assert output_extension(ConversionOptions(AUDIO_COPY), VIDEO, IN) == ".m4a"
    opus = MediaInfo(10.0, True, True, audio_codec="opus")
    assert output_extension(ConversionOptions(AUDIO_COPY), opus, IN) == ".opus"
    pcm = MediaInfo(10.0, True, True, audio_codec="pcm_s24le")
    assert output_extension(ConversionOptions(AUDIO_COPY), pcm, IN) == ".wav"


def test_video_target_needs_video():
    with pytest.raises(ConversionError, match="görüntü yok"):
        plan(ConversionOptions("mp4"), info=AUDIO)


def test_copy_rejects_filters():
    with pytest.raises(ConversionError):
        plan(ConversionOptions("mp4", "copy", max_height=720))


def test_mute_keeps_container_and_drops_audio():
    from rightclickconvert.options import PRESETS_BY_ID
    options = PRESETS_BY_ID["mute"].options
    assert output_extension(options, VIDEO, IN) == ".mkv"
    args = args_of(options)
    assert ["-map", "0", "-map", "-0:a", "-c", "copy"] == args[args.index("-map"):][:6]


def test_gif_palette():
    args = args_of(ConversionOptions("gif", fps=10, max_height=240))
    graph = args[args.index("-vf") + 1]
    assert graph.startswith("fps=10,scale=-2:240") and "palettegen" in graph


def test_output_path_never_overwrites(tmp_path):
    src = tmp_path / "clip.mp4"
    src.write_bytes(b"x")
    first = resolve_output_path(src, ".mp4", suffix="")
    assert first == tmp_path / "clip (2).mp4"  # would be the input itself
    (tmp_path / "clip_converted.mp4").write_bytes(b"x")
    second = resolve_output_path(src, ".mp4")
    assert second.name == "clip_converted (2).mp4"
    third = resolve_output_path(src, ".mp4", reserved={second})
    assert third.name == "clip_converted (3).mp4"


def test_options_roundtrip():
    options = ConversionOptions("webm", "vp9", target_size_mb=8, trim_start=1.5)
    assert ConversionOptions.from_dict(options.to_dict()) == options
    assert ConversionOptions.from_dict({"container": "mp3", "unknown": 1}).container == "mp3"


@pytest.mark.parametrize("text,expected", [
    ("", None), ("90", 90), ("1:30", 90), ("01:02:03.5", 3723.5), ("2,5", 2.5),
])
def test_parse_time(text, expected):
    assert parse_time(text) == expected


@pytest.mark.parametrize("text", ["abc", "1:75", "-3", "1:2:3:4"])
def test_parse_time_invalid(text):
    with pytest.raises(ValueError):
        parse_time(text)


def test_format_time():
    assert format_time(65) == "1:05" and format_time(3725) == "1:02:05"


def test_progress_parsing():
    assert parse_out_time("out_time_us", "2500000") == 2.5
    assert parse_out_time("out_time", "00:01:02.500000") == 62.5
    assert parse_out_time("out_time_us", "N/A") is None
    assert parse_out_time("frame", "10") is None


def test_parse_probe_skips_cover_art():
    data = {
        "format": {"duration": "12.5", "format_name": "mp3"},
        "streams": [
            {"codec_type": "audio", "codec_name": "mp3", "bit_rate": "320000"},
            {"codec_type": "video", "codec_name": "mjpeg", "disposition": {"attached_pic": 1}},
        ],
    }
    info = parse_probe(data)
    assert info.duration == 12.5 and info.has_audio and not info.has_video
    assert info.audio_bitrate_k == 320


# ------------------------------------------------------------ constraints / advice
from rightclickconvert.advice import analyze, describe, merge  # noqa: E402
from rightclickconvert.command import auto_height  # noqa: E402

LONG = MediaInfo(duration=600.0, has_video=True, has_audio=True, width=1920, height=1080,
                 fps=30, video_codec="h264", audio_codec="aac", size_bytes=900_000_000)


def test_target_size_auto_downscales():
    args = plan(ConversionOptions("mp4", "h264", target_size_mb=25), info=LONG).steps[1].args
    v_k, _ = size_bitrates(25, 600, True)
    height = auto_height(v_k, 1080)
    assert height and f"scale=-2:{height}:flags=lanczos" in args[args.index("-vf") + 1]
    # an explicit resolution wins over the automatic one
    args = plan(ConversionOptions("mp4", "h264", target_size_mb=25, max_height=1080),
                info=LONG).steps[1].args
    assert "-vf" not in args


def test_auto_height_ladder():
    assert auto_height(20000, 2160) is None
    assert auto_height(3000, 2160) == 1080
    assert auto_height(3000, 720) is None   # never upscales
    assert auto_height(100, 1080) == 240


def test_odd_dimensions_are_made_even():
    odd = MediaInfo(10.0, True, True, width=641, height=361)
    args = args_of(ConversionOptions("mp4", "h264", hw_accel=False), info=odd)
    assert "scale=trunc(iw/2)*2:trunc(ih/2)*2" in args


def test_remux_rejects_incompatible_codec():
    wmv = MediaInfo(10.0, True, True, video_codec="wmv3")
    with pytest.raises(ConversionError, match="kopyalanamaz"):
        plan(ConversionOptions("mp4", "copy"), info=wmv)
    assert plan(ConversionOptions("mkv", "copy"), info=wmv).steps  # MKV holds anything


def test_normalized_fixes_codec():
    assert ConversionOptions("webm", "h264").normalized().video_codec == "vp9"
    assert ConversionOptions("mp4", "h265").normalized().video_codec == "h265"


def test_analysis_errors_and_estimates():
    assert analyze(ConversionOptions("mp4"), IN, AUDIO).errors
    a = analyze(ConversionOptions("mp3", audio_bitrate_k=192), IN, AUDIO)
    assert a.ok and a.estimate == "~4.8 MB"
    assert analyze(ConversionOptions("mp4", target_size_mb=8), IN, VIDEO).estimate == "en fazla 8 MB"


def test_analysis_warnings():
    gif = analyze(ConversionOptions("gif"), IN, LONG)
    assert any("GIF" in w for w in gif.warnings)
    tiny = analyze(ConversionOptions("mp4", target_size_mb=20), IN, LONG)
    assert any("kbps" in w for w in tiny.warnings)
    assert any("otomatik" in n for n in tiny.notes)
    lossless = analyze(ConversionOptions("flac"), IN, AUDIO)
    assert any("kayıplı" in n for n in lossless.notes)


def test_merge_and_describe():
    a = analyze(ConversionOptions("mp3"), IN, AUDIO)
    b = analyze(ConversionOptions("mp3"), IN, LONG)
    merged = merge([a, a, b])
    assert len(merged.notes) == len(set(merged.notes))
    assert merged.estimate == "dosyaya göre değişir"
    assert describe(ConversionOptions("mp4", "h265", max_height=720, target_size_mb=25)) == \
        "MP4 · H.265 · 720p · ≤25 MB"


def test_merge_does_not_claim_one_estimate_for_mixed_files():
    audio = analyze(ConversionOptions("mp3"), IN, AUDIO)
    video = analyze(ConversionOptions("mp4"), IN, VIDEO)   # no estimate for CRF encodes
    assert merge([audio, video]).estimate == "dosyaya göre değişir"
    assert merge([video, video]).estimate == ""
