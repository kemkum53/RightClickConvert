"""Drive the real main window off-screen (skipped when ffmpeg is unavailable)."""

import os
import subprocess

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from rightclickconvert import ffmpeg  # noqa: E402
from rightclickconvert.jobs import Status  # noqa: E402
from rightclickconvert.settings import Settings  # noqa: E402

TOOLS = ffmpeg.locate()
pytestmark = pytest.mark.skipif(TOOLS is None, reason="ffmpeg not installed")


@pytest.fixture
def window(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path / "appdata"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "localappdata"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    QApplication.instance() or QApplication([])
    from rightclickconvert.ui.main_window import MainWindow
    win = MainWindow(Settings())
    win._set_tools(TOOLS)
    yield win
    win.queue.shutdown()
    if win._probe:
        win._probe.wait(20000)
    win.deleteLater()


def wait_idle(win, timeout_ms=60000):
    loop = QEventLoop()
    win.queue.idle.connect(loop.quit)
    QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()


def make_clip(path):
    subprocess.run([str(TOOLS.ffmpeg), "-v", "error", "-f", "lavfi", "-i",
                    "testsrc2=s=320x240:r=25:d=3", "-f", "lavfi", "-i", "sine=d=3",
                    "-c:v", "libx264", "-preset", "ultrafast", "-shortest", str(path)], check=True)
    return path


def test_quick_request_converts_all_files(window, tmp_path):
    files = [make_clip(tmp_path / f"clip{i}.mkv") for i in range(2)]
    window.handle_request({"files": [str(f) for f in files], "preset": "mp3"})
    assert not window.options_panel.isVisibleTo(window)  # compact quick mode
    wait_idle(window)
    assert [j.status for j in window.queue.jobs] == [Status.DONE, Status.DONE]
    assert {j.output.name for j in window.queue.jobs} == {"clip0_converted.mp3",
                                                          "clip1_converted.mp3"}
    assert "2 tamamlandı" in window.status.text()


def test_advanced_flow_uses_panel_options(window, tmp_path):
    clip = make_clip(tmp_path / "clip.mkv")
    window.handle_request({"files": [str(clip)], "advanced": True})
    assert window.queue.jobs[0].status == Status.PENDING
    panel = window.options_panel
    panel.container.setCurrentIndex(panel.container.findData("webm"))
    panel.height_.setCurrentIndex(panel.height_.findData(240))
    panel.trim_end.setText("1")
    assert panel.preset.currentData() is None  # switched to "Özel"
    window.start_pending()
    wait_idle(window)
    job = window.queue.jobs[0]
    assert job.status == Status.DONE, job.error
    info = ffmpeg.probe(TOOLS, job.output)
    assert job.output.suffix == ".webm" and info.height == 240
    assert info.duration == pytest.approx(1, abs=0.2)


def test_invalid_options_are_not_started(window, tmp_path, monkeypatch):
    from PySide6.QtWidgets import QMessageBox
    shown = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: shown.append(a))
    clip = make_clip(tmp_path / "clip.mkv")
    window.handle_request({"files": [str(clip)], "advanced": True})
    window.options_panel.trim_start.setText("abc")
    window.start_pending()
    assert shown and window.queue.jobs[0].status == Status.PENDING


def test_failed_job_shows_error(window, tmp_path):
    bad = tmp_path / "bad.mp4"
    bad.write_bytes(b"garbage")
    window.handle_request({"files": [str(bad)], "preset": "mp4"})
    wait_idle(window)
    job = window.queue.jobs[0]
    assert job.status == Status.FAILED and job.error
    assert "1 başarısız" in window.status.text()


def test_panel_follows_selection_and_edits_only_that_file(window, tmp_path):
    a = make_clip(tmp_path / "a.mkv")
    b = make_clip(tmp_path / "b.mkv")
    window.handle_request({"files": [str(a), str(b)], "advanced": True})
    wait_probed(window)
    job_a, job_b = window.queue.jobs
    panel = window.options_panel

    window.table.selectRow(0)
    assert "a.mkv" in panel.title()
    assert panel._sources["resolution"].text() == "320×240 · 25 FPS"
    panel.container.setCurrentIndex(panel.container.findData("webm"))
    assert job_a.options.container == "webm" and job_a.options.video_codec == "vp9"
    assert job_b.options.container != "webm"

    window.table.selectRow(1)
    assert panel.container.currentData() == job_b.options.container

    # Both selected: only the touched field (fps) changes, formats stay different.
    window.table.selectAll()
    panel.fps.setCurrentIndex(panel.fps.findData(15))
    assert job_a.options.fps == job_b.options.fps == 15
    assert job_a.options.container == "webm" and job_b.options.container != "webm"


def test_audio_file_gets_audio_format(window, tmp_path):
    song = tmp_path / "song.mp3"
    subprocess.run([str(TOOLS.ffmpeg), "-v", "error", "-f", "lavfi", "-i", "sine=d=2",
                    str(song)], check=True)
    window.handle_request({"files": [str(song)], "advanced": True})
    job = window.queue.jobs[0]
    assert job.options.container == "mp3"
    wait_probed(window)
    window.table.selectRow(0)
    model = window.options_panel.container.model()
    mp4_row = window.options_panel.container.findData("mp4")
    assert not model.item(mp4_row).isEnabled()  # video formats greyed out


def wait_probed(win, timeout_ms=10000):
    loop = QEventLoop()
    timer = QTimer()
    timer.timeout.connect(lambda: all(j.info for j in win.queue.jobs) and loop.quit())
    timer.start(50)
    QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()
    timer.stop()


def test_trim_is_not_inherited_by_new_files(window, tmp_path):
    a = make_clip(tmp_path / "a.mkv")
    window.handle_request({"files": [str(a)], "advanced": True})
    window.options_panel.trim_start.setText("1")
    window.options_panel.trim_end.setText("2")
    assert window.queue.jobs[0].options.trim_end == 2
    b = make_clip(tmp_path / "b.mkv")
    window.handle_request({"files": [str(b)], "advanced": True})
    assert window.queue.jobs[1].options.trim_start is None
    assert window.queue.jobs[1].options.trim_end is None
    window.table.selectRow(1)
    assert window.options_panel.trim_end.text() == ""
