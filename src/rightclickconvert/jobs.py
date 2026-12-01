"""Job model and a Qt queue that runs conversions on worker threads."""

from __future__ import annotations

import itertools
import queue
import tempfile
import threading
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from PySide6.QtCore import QObject, QThread, Signal

from rightclickconvert import ffmpeg
from rightclickconvert.command import (
    ConversionError, build_plan, output_extension, resolve_output_path,
)
from rightclickconvert.i18n import N_, _
from rightclickconvert.options import ConversionOptions
from rightclickconvert.runner import Cancelled, FFmpegFailed, PlanRunner, Progress, cleanup_workdir
from rightclickconvert.settings import Settings


class Status(Enum):
    # Values are translation keys; show them with _(status.value).
    PENDING = N_("Bekliyor")          # added, waiting for the user to press "Dönüştür"
    QUEUED = N_("Sırada")
    RUNNING = N_("Dönüştürülüyor")
    DONE = N_("Tamamlandı")
    FAILED = N_("Hata")
    CANCELLED = N_("İptal edildi")

    @property
    def finished(self) -> bool:
        return self in (Status.DONE, Status.FAILED, Status.CANCELLED)


_ids = itertools.count(1)


@dataclass(eq=False)
class Job:
    input: Path
    options: ConversionOptions
    status: Status = Status.PENDING
    quick: bool = False
    progress: float | None = 0.0
    eta: float | None = None
    speed: float | None = None
    output: Path | None = None
    error: str | None = None
    info: ffmpeg.MediaInfo | None = None     # filled in the background by ffprobe
    probe_error: str | None = None

    def __post_init__(self) -> None:
        self.id = next(_ids)

    @property
    def editable(self) -> bool:
        """Options may still be changed (not started yet, or can be retried)."""
        return self.status in (Status.PENDING, Status.FAILED, Status.CANCELLED)


class _Prober(QThread):
    """Reads media info for newly added files so the UI can show source properties."""
    probed = Signal(object, object, str)

    def __init__(self, tools: ffmpeg.Tools) -> None:
        super().__init__()
        self.tools = tools
        self.inbox: queue.Queue = queue.Queue()

    def run(self) -> None:
        while (job := self.inbox.get()) is not None:
            try:
                self.probed.emit(job, ffmpeg.probe(self.tools, job.input), "")
            except Exception as exc:
                self.probed.emit(job, None, str(exc) or _("Dosya okunamadı."))

    def stop(self) -> None:
        self.inbox.put(None)
        self.wait(5000)


class _Worker(QThread):
    # Every signal carries the job; receivers are JobQueue methods, so Qt queues the
    # calls onto the GUI thread.
    progressed = Signal(object, object)
    output_chosen = Signal(object, object)
    failed = Signal(object, str)
    cancelled = Signal(object)

    def __init__(self, job: Job, tools: ffmpeg.Tools, settings: Settings, reserve) -> None:
        super().__init__()
        self.job, self.tools, self.settings, self.reserve = job, tools, settings, reserve
        self._runner: PlanRunner | None = None
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()
        if self._runner:
            self._runner.cancel()

    def run(self) -> None:
        workdir = Path(tempfile.mkdtemp(prefix="rcc-"))
        try:
            info = self.job.info or ffmpeg.probe(self.tools, self.job.input)
            caps = ffmpeg.capabilities(self.tools)
            ext = output_extension(self.job.options, info, self.job.input)
            output = self.reserve(self.job.input, ext)
            self.output_chosen.emit(self.job, output)
            plan = build_plan(self.tools, self.job.input, output, self.job.options,
                              info, caps, workdir)
            if self._cancel.is_set():
                raise Cancelled()
            self._runner = PlanRunner(plan, lambda p: self.progressed.emit(self.job, p))
            if self._cancel.is_set():
                raise Cancelled()
            self._runner.run()
        except Cancelled:
            self.cancelled.emit(self.job)
        except (ConversionError, FFmpegFailed, RuntimeError) as exc:
            self.failed.emit(self.job, str(exc))
        except Exception as exc:  # unexpected: still report instead of crashing the UI
            self.failed.emit(self.job, f"{type(exc).__name__}: {exc}")
        finally:
            cleanup_workdir(workdir)


class JobQueue(QObject):
    added = Signal(object)
    changed = Signal(object)
    removed = Signal(object)
    idle = Signal()          # nothing queued or running anymore

    def __init__(self, settings: Settings, parent=None) -> None:
        super().__init__(parent)
        self.settings = settings
        self.tools: ffmpeg.Tools | None = None
        self.jobs: list[Job] = []
        self._workers: dict[int, _Worker] = {}
        self._reserved: set[Path] = set()
        self._reserve_lock = threading.Lock()
        self._prober: _Prober | None = None

    # ---------------------------------------------------------------- public
    def add(self, path: Path, options: ConversionOptions, quick: bool = False) -> Job:
        job = Job(path.resolve(), options, quick=quick)
        self.jobs.append(job)
        self.added.emit(job)
        if self._prober:
            self._prober.inbox.put(job)
        if quick:
            self.enqueue([job])
        return job

    def enqueue(self, jobs: list[Job], options: ConversionOptions | None = None) -> None:
        """Queue jobs with their own options (or override them with `options`)."""
        for job in jobs:
            if job.editable:
                if options is not None:
                    job.options = options
                job.status, job.progress, job.error, job.output = Status.QUEUED, 0.0, None, None
                self.changed.emit(job)
        self.schedule()

    def cancel(self, job: Job) -> None:
        if job.status == Status.QUEUED or job.status == Status.PENDING:
            job.status = Status.CANCELLED
            self.changed.emit(job)
            self._check_idle()
        elif job.id in self._workers:
            self._workers[job.id].cancel()

    def cancel_all(self) -> None:
        for job in list(self.jobs):
            if not job.status.finished:
                self.cancel(job)

    def remove(self, job: Job) -> None:
        if job.status in (Status.RUNNING,):
            return
        self.jobs.remove(job)
        self.removed.emit(job)
        self._check_idle()

    def clear_finished(self) -> None:
        for job in [j for j in self.jobs if j.status.finished]:
            self.remove(job)

    def pending(self) -> list[Job]:
        return [j for j in self.jobs if j.status in (Status.PENDING, Status.FAILED, Status.CANCELLED)]

    @property
    def busy(self) -> bool:
        return any(j.status in (Status.QUEUED, Status.RUNNING) for j in self.jobs)

    def set_tools(self, tools: ffmpeg.Tools | None) -> None:
        self.tools = tools
        if self._prober:
            self._prober.stop()
            self._prober = None
        if tools is not None:
            self._prober = _Prober(tools)
            self._prober.probed.connect(self._on_probed)
            self._prober.start()
            for job in self.jobs:
                if job.info is None:
                    self._prober.inbox.put(job)
        self.schedule()

    def shutdown(self) -> None:
        self.wait_all()
        if self._prober:
            self._prober.stop()

    def _on_probed(self, job: Job, info, error: str) -> None:
        job.info, job.probe_error = info, error or None
        self.changed.emit(job)

    def wait_all(self, timeout_ms: int = 3000) -> None:
        for worker in list(self._workers.values()):
            worker.cancel()
            worker.wait(timeout_ms)

    # --------------------------------------------------------------- internal
    def _reserve(self, input_path: Path, ext: str) -> Path:
        out_dir = Path(self.settings.output_dir) if self.settings.output_dir else None
        if out_dir:
            out_dir.mkdir(parents=True, exist_ok=True)
        with self._reserve_lock:
            path = resolve_output_path(input_path, ext, out_dir, self.settings.suffix,
                                       self._reserved)
            self._reserved.add(path)
            return path

    def schedule(self) -> None:
        if self.tools is None:
            return
        limit = max(1, int(self.settings.concurrency))
        for job in self.jobs:
            if len(self._workers) >= limit:
                break
            if job.status == Status.QUEUED:
                self._start(job)

    def _start(self, job: Job) -> None:
        worker = _Worker(job, self.tools, self.settings, self._reserve)
        job.status, job.progress = Status.RUNNING, 0.0
        worker.progressed.connect(self._on_progress)
        worker.output_chosen.connect(self._on_output)
        worker.failed.connect(self._on_failed)
        worker.cancelled.connect(self._on_cancelled)
        worker.finished.connect(self._on_thread_finished)
        self._workers[job.id] = worker
        self.changed.emit(job)
        worker.start()

    def _on_output(self, job: Job, path: Path) -> None:
        job.output = path
        self.changed.emit(job)

    def _on_progress(self, job: Job, progress: Progress) -> None:
        job.progress, job.eta, job.speed = progress.fraction, progress.eta, progress.speed
        self.changed.emit(job)

    def _on_failed(self, job: Job, error: str) -> None:
        job.status, job.error = Status.FAILED, error
        self.changed.emit(job)

    def _on_cancelled(self, job: Job) -> None:
        job.status = Status.CANCELLED
        self.changed.emit(job)

    def _on_thread_finished(self) -> None:
        worker = self.sender()
        job = worker.job
        self._workers.pop(job.id, None)
        if job.status == Status.RUNNING:  # finished without failure/cancel -> success
            job.status, job.progress, job.eta = Status.DONE, 1.0, None
            self.changed.emit(job)
        if job.output:
            with self._reserve_lock:
                self._reserved.discard(job.output)
        if worker:
            worker.deleteLater()
        self.schedule()
        self._check_idle()

    def _check_idle(self) -> None:
        if not self.busy:
            self.idle.emit()
