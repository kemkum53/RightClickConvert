"""End-to-end conversions with a real ffmpeg (skipped when ffmpeg is unavailable)."""

import subprocess
from pathlib import Path

import pytest

from rightclickconvert import ffmpeg
from rightclickconvert.command import ConversionError, build_plan, output_extension
from rightclickconvert.options import PRESETS_BY_ID, ConversionOptions
from rightclickconvert.runner import Cancelled, PlanRunner

TOOLS = ffmpeg.locate()
pytestmark = pytest.mark.skipif(TOOLS is None, reason="ffmpeg not installed")


@pytest.fixture(scope="module")
def sample(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("media") / "sample.mkv"
    subprocess.run([str(TOOLS.ffmpeg), "-v", "error", "-f", "lavfi", "-i",
                    "testsrc2=s=640x360:r=25:d=6", "-f", "lavfi", "-i",
                    "sine=frequency=440:d=6", "-c:v", "libx264", "-preset", "ultrafast",
                    "-c:a", "aac", "-shortest", str(path)], check=True)
    return path


@pytest.fixture(scope="module")
def caps():
    return ffmpeg.capabilities(TOOLS)


def convert(src: Path, options: ConversionOptions, caps, tmp_path: Path):
    info = ffmpeg.probe(TOOLS, src)
    out = tmp_path / ("out" + output_extension(options, info, src))
    plan = build_plan(TOOLS, src, out, options, info, caps, tmp_path)
    seen = []
    PlanRunner(plan, seen.append).run()
    assert out.is_file() and out.stat().st_size > 0
    assert seen[-1].fraction == 1.0
    return out, ffmpeg.probe(TOOLS, out), seen


@pytest.mark.parametrize("preset_id", [
    "mp4", "webm", "gif", "mp3", "flac", "opus", "audio-copy", "mute", "remux-mp4",
])
def test_presets(preset_id, sample, caps, tmp_path):
    options = PRESETS_BY_ID[preset_id].options.with_(hw_accel=False)
    out, info, _ = convert(sample, options, caps, tmp_path)
    if preset_id in ("mp3", "flac", "opus", "audio-copy"):
        assert not info.has_video and info.has_audio
    if preset_id == "mute":
        assert info.has_video and not info.has_audio and out.suffix == ".mkv"
    if preset_id == "gif":
        assert info.height == 360


def test_trim_resize_and_progress(sample, caps, tmp_path):
    options = ConversionOptions("mp4", "h264", max_height=240, trim_start=1, trim_end=4,
                                hw_accel=False)
    _, info, seen = convert(sample, options, caps, tmp_path)
    assert info.height == 240
    assert info.duration == pytest.approx(3, abs=0.2)
    fractions = [p.fraction for p in seen if p.fraction is not None]
    assert fractions == sorted(fractions)


def test_target_size_two_pass(sample, caps, tmp_path):
    options = ConversionOptions("mp4", "h264", target_size_mb=0.4, hw_accel=False)
    out, _, _ = convert(sample, options, caps, tmp_path)
    assert out.stat().st_size <= 0.4 * 1_000_000


def test_hardware_encoder_if_present(sample, caps, tmp_path):
    if "h264" not in caps.hardware:
        pytest.skip("no working hardware H.264 encoder")
    convert(sample, ConversionOptions("mp4", "h264"), caps, tmp_path)


def test_cancel_removes_partial_output(sample, caps, tmp_path):
    info = ffmpeg.probe(TOOLS, sample)
    out = tmp_path / "cancel.webm"
    plan = build_plan(TOOLS, sample, out, ConversionOptions("webm", "vp9"), info, caps, tmp_path)
    runner = PlanRunner(plan, lambda p: runner.cancel())
    with pytest.raises(Cancelled):
        runner.run()
    assert not out.exists()


def test_broken_input_reports_error(tmp_path, caps):
    bad = tmp_path / "bad.mp4"
    bad.write_bytes(b"not a video")
    with pytest.raises(RuntimeError):
        ffmpeg.probe(TOOLS, bad)


def test_audio_only_to_video_is_rejected(sample, caps, tmp_path):
    out, _, _ = convert(sample, ConversionOptions("mp3"), caps, tmp_path)
    info = ffmpeg.probe(TOOLS, out)
    with pytest.raises(ConversionError):
        build_plan(TOOLS, out, tmp_path / "x.mp4", ConversionOptions("mp4"), info, caps, tmp_path)
