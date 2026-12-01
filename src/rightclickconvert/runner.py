"""Run a conversion Plan with ffmpeg, reporting progress (no Qt dependency)."""

from __future__ import annotations

import subprocess
import threading
import time
from collections import deque
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from rightclickconvert.command import Plan, Step
from rightclickconvert.ffmpeg import NO_WINDOW
from rightclickconvert.i18n import _


class Cancelled(Exception):
    pass


class FFmpegFailed(RuntimeError):
    pass


@dataclass
class Progress:
    fraction: float | None      # 0..1, None when the duration is unknown
    speed: float | None         # realtime multiplier reported by ffmpeg
    eta: float | None           # seconds remaining


def parse_out_time(key: str, value: str) -> float | None:
    """Seconds encoded so far from an ffmpeg -progress key/value pair."""
    if key in ("out_time_us", "out_time_ms"):  # both are microseconds in ffmpeg
        try:
            return max(0.0, int(value) / 1_000_000)
        except ValueError:
            return None
    if key == "out_time":
        try:
            h, m, s = value.split(":")
            return max(0.0, int(h) * 3600 + int(m) * 60 + float(s))
        except ValueError:
            return None
    return None


def parse_speed(value: str) -> float | None:
    try:
        return float(value.rstrip("x"))
    except ValueError:
        return None


def friendly_error(lines: list[str]) -> str:
    """Condense ffmpeg's stderr into a short message for the user."""
    text = "\n".join(lines).strip()
    lowered = text.lower()
    hints = (
        ("no space left", _("Diskte yeterli alan yok.")),
        ("permission denied", _("Dosyaya yazma izni yok (dosya başka bir programda açık olabilir).")),
        ("invalid data found", _("Dosya bozuk ya da desteklenmeyen bir biçimde.")),
        ("could not find tag for codec", _("Seçilen biçim bu kodek ile uyumlu değil.")),
        ("cannot load nvcuda", _("NVIDIA donanım kodlaması kullanılamıyor.")),
    )
    for needle, hint in hints:
        if needle in lowered:
            return f"{hint}\n\n{text}" if text else hint
    return text or _("ffmpeg bilinmeyen bir hatayla durdu.")


class PlanRunner:
    """Executes the steps of a plan sequentially. Thread-safe cancel()."""

    def __init__(self, plan: Plan, on_progress: Callable[[Progress], None]):
        self.plan = plan
        self.on_progress = on_progress
        self._cancel = threading.Event()
        self._proc: subprocess.Popen | None = None
        self._lock = threading.Lock()

    def cancel(self) -> None:
        self._cancel.set()
        with self._lock:
            if self._proc and self._proc.poll() is None:
                self._proc.kill()

    def run(self) -> None:
        total_weight = sum(s.weight for s in self.plan.steps) or 1.0
        done_weight = 0.0
        started = time.monotonic()
        try:
            for step in self.plan.steps:
                self._run_step(step, done_weight / total_weight,
                               step.weight / total_weight, started)
                done_weight += step.weight
        except BaseException:
            self._remove_partial()
            raise
        self.on_progress(Progress(1.0, None, 0.0))

    def _remove_partial(self) -> None:
        try:
            self.plan.output.unlink(missing_ok=True)
        except OSError:
            pass

    def _run_step(self, step: Step, base: float, share: float, started: float) -> None:
        if self._cancel.is_set():
            raise Cancelled()
        stderr_tail: deque[str] = deque(maxlen=30)
        with self._lock:
            self._proc = subprocess.Popen(
                step.args, cwd=str(step.cwd) if step.cwd else None,
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW,
            )
        proc = self._proc

        def drain() -> None:
            for line in proc.stderr:
                if line.strip():
                    stderr_tail.append(line.rstrip())

        reader = threading.Thread(target=drain, daemon=True)
        reader.start()

        speed = None
        for line in proc.stdout:
            key, _, value = line.strip().partition("=")
            if key == "speed":
                speed = parse_speed(value)
                continue
            seconds = parse_out_time(key, value)
            if seconds is None:
                continue
            if step.duration:
                fraction = base + share * min(1.0, seconds / step.duration)
                elapsed = time.monotonic() - started
                eta = elapsed * (1 - fraction) / fraction if fraction > 0.01 else None
                self.on_progress(Progress(fraction, speed, eta))
            else:
                self.on_progress(Progress(None, speed, None))

        proc.wait()
        reader.join(timeout=2)
        if self._cancel.is_set():
            raise Cancelled()
        if proc.returncode != 0:
            raise FFmpegFailed(friendly_error(list(stderr_tail)))


def cleanup_workdir(workdir: Path) -> None:
    for item in workdir.glob("*"):
        try:
            item.unlink()
        except OSError:
            pass
    try:
        workdir.rmdir()
    except OSError:
        pass
