"""Main window: job list, per-file options and controls.

Every job carries its own options. The options panel edits:
  * the selected rows, if any are selected;
  * otherwise every file that has not been started yet;
  * otherwise the defaults used for files added next.
Only the fields the user actually touches are copied to the jobs, so selecting
several different files and changing e.g. the resolution keeps their formats.
"""

from __future__ import annotations

import subprocess
from dataclasses import fields
from pathlib import Path

from PySide6.QtCore import QProcess, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QCloseEvent, QDesktopServices, QDragEnterEvent, QDropEvent, QIcon
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QFileDialog, QHBoxLayout, QHeaderView, QLabel,
    QMainWindow, QMenu, QMessageBox, QPushButton, QSplitter, QStackedWidget, QTableWidget,
    QTableWidgetItem, QToolButton, QVBoxLayout, QWidget,
)

from rightclickconvert import APP_NAME, __version__, ffmpeg, paths, shell
from rightclickconvert.advice import Analysis, analyze, describe, merge, source_facts
from rightclickconvert.i18n import _
from rightclickconvert.jobs import Job, JobQueue, Status
from rightclickconvert.options import (
    AUDIO_CONTAINERS, AUDIO_EXTENSIONS, PRESETS_BY_ID, VIDEO_EXTENSIONS, ConversionOptions,
    format_time, is_audio_container,
)
from rightclickconvert.settings import Settings
from rightclickconvert.ui.delegates import PROGRESS_ROLE, STATE_ROLE, ProgressDelegate, StatusDelegate
from rightclickconvert.ui.ffmpeg_setup import FFmpegSetup
from rightclickconvert.ui.options_panel import OptionsPanel
from rightclickconvert.ui.settings_dialog import SettingsDialog

COL_FILE, COL_OUTPUT, COL_STATUS, COL_PROGRESS = range(4)
MEDIA_PATTERN = " ".join("*" + e for e in VIDEO_EXTENSIONS + AUDIO_EXTENSIONS)
_STATE_NAMES = {Status.DONE: "done", Status.FAILED: "failed", Status.CANCELLED: "cancelled",
                Status.RUNNING: "running"}


class _CapabilityProbe(QThread):
    done = Signal(object)

    def __init__(self, tools: ffmpeg.Tools) -> None:
        super().__init__()
        self.tools = tools

    def run(self) -> None:
        try:
            self.done.emit(ffmpeg.capabilities(self.tools))
        except Exception:
            self.done.emit(ffmpeg.Capabilities())


def open_path(path: Path) -> None:
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def reveal_in_explorer(path: Path) -> None:
    """Show the file selected in the system file manager (or at least its folder)."""
    if not path.exists():
        if path.parent.exists():
            open_path(path.parent)
        return
    if paths.IS_WINDOWS:
        subprocess.Popen(["explorer", "/select,", str(path)])
        return
    if paths.IS_MACOS:
        subprocess.Popen(["open", "-R", str(path)])
        return
    try:  # freedesktop file-manager D-Bus interface (Nautilus, Dolphin, Nemo, Thunar, …)
        subprocess.run(
            ["dbus-send", "--session", "--print-reply", "--dest=org.freedesktop.FileManager1",
             "--type=method_call", "/org/freedesktop/FileManager1",
             "org.freedesktop.FileManager1.ShowItems",
             "array:string:" + QUrl.fromLocalFile(str(path)).toString(), "string:"],
            check=True, capture_output=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        open_path(path.parent)


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.queue = JobQueue(settings, self)
        self._quick_session = False
        self._probe: _CapabilityProbe | None = None
        self._caps: ffmpeg.Capabilities | None = None
        self._targets: list[Job] = []          # jobs the options panel is editing
        self._shown: ConversionOptions | None = None  # what the panel showed last

        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(QIcon(str(paths.app_icon())))
        self.setAcceptDrops(True)
        self.resize(860, 620)

        # ---- toolbar row
        add_btn = QPushButton(_("Dosya ekle…"))
        add_btn.clicked.connect(self.browse_files)
        self.clear_btn = QPushButton(_("Bitenleri temizle"))
        self.clear_btn.clicked.connect(self.queue.clear_finished)
        settings_btn = QPushButton(_("Ayarlar"))
        settings_btn.clicked.connect(self.open_settings)
        self.options_toggle = QToolButton()
        self.options_toggle.setText(_("Seçenekler"))
        self.options_toggle.setCheckable(True)
        self.options_toggle.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.options_toggle.toggled.connect(self._toggle_options)
        top = QHBoxLayout()
        top.addWidget(add_btn)
        top.addWidget(self.clear_btn)
        top.addStretch()
        top.addWidget(self.options_toggle)
        top.addWidget(settings_btn)

        # ---- job table / empty state
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([_("Dosya"), _("Hedef / çıktı"), _("Durum"), _("İlerleme")])
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(COL_FILE, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(COL_OUTPUT, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(COL_STATUS, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(COL_PROGRESS, QHeaderView.ResizeMode.Fixed)
        self.table.setColumnWidth(COL_STATUS, 130)
        self.table.setColumnWidth(COL_PROGRESS, 250)
        self.table.setItemDelegateForColumn(COL_STATUS, StatusDelegate(self.table))
        self.table.setItemDelegateForColumn(COL_PROGRESS, ProgressDelegate(self.table))
        self.table.verticalHeader().hide()
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._context_menu)
        self.table.cellDoubleClicked.connect(self._double_clicked)
        self.table.itemSelectionChanged.connect(self._selection_changed)
        self.table.setAlternatingRowColors(True)

        empty = QLabel(_("Dönüştürmek istediğiniz dosyaları buraya sürükleyin\n"
                         "ya da dosya yöneticisinde dosyaya sağ tıklayıp\n"
                         "“Dönüştür” menüsünü kullanın."))
        empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty.setStyleSheet("color: palette(placeholder-text); font-size: 11pt;"
                            "border: 2px dashed palette(mid); border-radius: 8px;")
        self.stack = QStackedWidget()
        self.stack.addWidget(empty)
        self.stack.addWidget(self.table)

        # ---- options
        self.options_panel = OptionsPanel()
        self.options_panel.changed.connect(self._panel_changed)

        self.splitter = QSplitter(Qt.Orientation.Vertical)
        self.splitter.addWidget(self.stack)
        self.splitter.addWidget(self.options_panel)
        self.splitter.setChildrenCollapsible(False)
        self.splitter.setStretchFactor(0, 1)

        # ---- bottom
        self.status = QLabel()
        self.cancel_btn = QPushButton(_("Tümünü iptal et"))
        self.cancel_btn.clicked.connect(self.queue.cancel_all)
        self.start_btn = QPushButton(_("Dönüştür"))
        self.start_btn.setDefault(True)
        self.start_btn.setMinimumWidth(150)
        self.start_btn.clicked.connect(self.start_pending)
        bottom = QHBoxLayout()
        bottom.addWidget(self.status, 1)
        bottom.addWidget(self.cancel_btn)
        bottom.addWidget(self.start_btn)

        layout = QVBoxLayout()
        layout.addLayout(top)
        layout.addWidget(self.splitter, 1)
        layout.addLayout(bottom)
        central = QWidget()
        central.setLayout(layout)
        self.setCentralWidget(central)

        self.queue.added.connect(self._job_added)
        self.queue.changed.connect(self._job_changed)
        self.queue.removed.connect(self._job_removed)
        self.queue.idle.connect(self._queue_idle)
        self.options_toggle.setChecked(True)
        self._sync_panel()
        self._update_buttons()

    # ================================================================ requests
    def default_options(self) -> ConversionOptions:
        return ConversionOptions.from_dict(self.settings.last_options).for_new_file()

    def handle_request(self, message: dict) -> None:
        """A launch request from the command line or another instance."""
        files = [Path(f) for f in message.get("files", []) if Path(f).is_file()]
        preset_id = message.get("preset")
        preset = PRESETS_BY_ID.get(preset_id) if preset_id else None
        if preset:
            if not self.queue.jobs:
                self._quick_session = True
                self.options_toggle.setChecked(False)
            for path in files:
                self.queue.add(path, preset.options, quick=True)
        else:
            self.add_files(files)
            if files or message.get("advanced"):
                self._quick_session = False
                self.options_toggle.setChecked(True)
        self.bring_to_front()

    def add_files(self, files: list[Path]) -> None:
        options = self.default_options()
        for path in files:
            self.queue.add(path, self._fit_to_source(options, path.suffix.lower() in AUDIO_EXTENSIONS))

    def _fit_to_source(self, options: ConversionOptions, audio_only: bool) -> ConversionOptions:
        """An audio file can't become a video: fall back to the last used audio format."""
        if audio_only and not is_audio_container(options.container):
            last = self.settings.last_audio_container
            return ConversionOptions(last if last in AUDIO_CONTAINERS else "mp3")
        return options

    def bring_to_front(self) -> None:
        if self.isMinimized():
            self.showNormal()
        self.show()
        self.raise_()
        self.activateWindow()

    # ================================================================== ffmpeg
    def ensure_ffmpeg(self) -> None:
        tools = ffmpeg.locate(self.settings.ffmpeg_dir)
        if tools is None:
            tools = FFmpegSetup(self, self.settings).run()
        self._set_tools(tools)

    def _set_tools(self, tools: ffmpeg.Tools | None) -> None:
        self.queue.set_tools(tools)
        if tools is not None:
            self._probe = _CapabilityProbe(tools)
            self._probe.done.connect(self._capabilities_ready)
            self._probe.start()
        self._update_buttons()

    def _capabilities_ready(self, caps: ffmpeg.Capabilities) -> None:
        self._caps = caps
        self.options_panel.set_hw_info(caps.hardware)
        self._refresh_panel_context()

    # ================================================================= actions
    def browse_files(self) -> None:
        files, _filter = QFileDialog.getOpenFileNames(
            self, _("Dosya seç"), "",
            _("Medya dosyaları ({patterns});;Tüm dosyalar (*.*)").format(patterns=MEDIA_PATTERN))
        self.add_files([Path(f) for f in files])

    def start_pending(self) -> None:
        try:
            self.options_panel.options(validate=False)
        except ValueError as exc:  # e.g. half-typed trim time: don't start with stale values
            QMessageBox.warning(self, _("Geçersiz seçenek"), str(exc))
            return
        selected = [j for j in self._selected_jobs() if j.editable]
        jobs = selected or [j for j in self.queue.jobs if j.status == Status.PENDING]
        if not jobs:
            return
        ready, problems = [], []
        for job in jobs:
            analysis = self._analyze(job)
            if analysis and not analysis.ok:
                problems.append(f"• {job.input.name}: {analysis.errors[0]}")
            else:
                ready.append(job)
        if problems:
            QMessageBox.warning(
                self, _("Bazı dosyalar başlatılamadı"),
                _("Aşağıdaki dosyaların ayarlarını düzeltin:") + "\n\n" + "\n".join(problems))
        if ready:
            self._quick_session = False
            self.queue.enqueue(ready)

    def open_settings(self) -> None:
        dialog = SettingsDialog(self, self.settings)
        dialog.exec()
        if dialog.tools_changed:
            self._set_tools(ffmpeg.locate(self.settings.ffmpeg_dir))
        self.queue.schedule()
        if dialog.restart_requested:
            self.restart()

    def restart(self) -> None:
        """Start a fresh instance (e.g. in the new language) and close this one."""
        if self.queue.busy:
            QMessageBox.information(self, _("Ayarlar"),
                                    _("Devam eden dönüştürmeler bitince uygulamayı yeniden açın."))
            return
        command = paths.launch_command()
        files = [str(j.input) for j in self.queue.jobs if j.editable]
        QProcess.startDetached(command[0], command[1:] + ["--restarted", "--advanced", *files])
        self.close()

    def offer_legacy_removal(self) -> None:
        """RightClickConvert 1.x put its own 'Convert' entry in the menu; offer to uninstall it."""
        if self.settings.legacy_prompted or not shell.legacy_uninstaller():
            return
        self.settings.legacy_prompted = True
        self.settings.save()
        answer = QMessageBox.question(
            self, _("Eski sürüm bulundu"),
            _("Bilgisayarda RightClickConvert 1.x kurulu; sağ tık menüsünde eski "
              "“Convert with RightClickConvert” girdisi görünüyor.\n\n"
              "Eski sürüm kaldırılsın mı? (Yönetici izni istenecek.)"))
        if answer == QMessageBox.StandardButton.Yes:
            shell.remove_legacy()

    def offer_shell_integration(self) -> None:
        if self.settings.shell_prompted or shell.is_installed():
            return
        self.settings.shell_prompted = True
        self.settings.save()
        answer = QMessageBox.question(
            self, _("Sağ tık menüsü"),
            _("Video ve ses dosyalarına sağ tıklayınca “Dönüştür” menüsü eklensin mi?\n\n"
              "Yönetici izni gerekmez; Ayarlar'dan istediğiniz zaman kaldırabilirsiniz."))
        if answer == QMessageBox.StandardButton.Yes:
            try:
                shell.install()
            except OSError as exc:
                QMessageBox.warning(self, _("Sağ tık menüsü"), _("Menü eklenemedi:") + f"\n{exc}")

    # =========================================================== options panel
    def _analyze(self, job: Job) -> Analysis | None:
        if job.probe_error:
            return Analysis(errors=[_("Dosya okunamadı: {error}").format(error=job.probe_error)])
        if job.info is None:
            return None
        return analyze(job.options, job.input, job.info, self._caps)

    def _selection_changed(self) -> None:
        self._sync_panel()
        self._update_buttons()

    def _sync_panel(self) -> None:
        """Point the panel at the right jobs and load their options."""
        selected = self._selected_jobs()
        editable = [j for j in self.queue.jobs if j.editable and j.status == Status.PENDING]
        if selected:
            self._targets = selected
        else:
            self._targets = editable
        lead = next((j for j in self._targets if j.editable), None) or \
            (self._targets[0] if self._targets else None)
        options = lead.options if lead else self.default_options()
        self._shown = options
        self.options_panel.set_options(options)
        self._refresh_panel_context()

    def _refresh_panel_context(self) -> None:
        """Update title, source column and messages without touching the inputs."""
        targets = [j for j in self._targets if j in self.queue.jobs]
        self._targets = targets
        selected = bool(self._selected_jobs())
        if not targets:
            title = _("Seçenekler — yeni eklenecek dosyalar için varsayılan")
            scope = _("Buradaki ayarlar bundan sonra eklediğiniz dosyalara uygulanır.")
        elif len(targets) == 1:
            title = _("Seçenekler — {name}").format(name=targets[0].input.name)
            scope = ""
        else:
            title = (_("Seçenekler — {count} seçili dosya") if selected
                     else _("Seçenekler — bekleyen {count} dosyanın tümü")).format(count=len(targets))
            scope = _("Yalnızca değiştirdiğiniz alanlar hepsine uygulanır.")
            if not selected:
                scope += " " + _("Tek dosya için listeden seçin.")
        editable = not targets or any(j.editable for j in targets)
        if targets and not editable:
            scope = _("Bu dosya işleme alındı; ayarları salt okunur. Değiştirmek için iptal edip "
                      "sağ tık → “Yeniden dene” kullanın.")
        known = [j.info for j in targets if j.info]
        complete = len(known) == len(targets) and targets
        self.options_panel.set_context(
            title, scope,
            [source_facts(j.input, j.info) if j.info else None for j in targets],
            editable=editable,
            has_video=any(i.has_video for i in known) if complete else None,
            has_audio=any(i.has_audio for i in known) if complete else None,
        )
        analyses = [a for a in (self._analyze(j) for j in targets if j.editable) if a]
        self.options_panel.set_analysis(merge(analyses) if analyses else None)

    def _panel_changed(self) -> None:
        try:
            new = self.options_panel.options(validate=False)
        except ValueError as exc:
            self.options_panel.set_analysis(Analysis(errors=[str(exc)]))
            return
        old = self._shown or new
        diff = {f.name: getattr(new, f.name) for f in fields(new)
                if getattr(new, f.name) != getattr(old, f.name)}
        self._shown = new
        if not diff:
            return
        if is_audio_container(new.container) and new.container in AUDIO_CONTAINERS:
            self.settings.last_audio_container = new.container
        for job in [j for j in self._targets if j.editable]:
            job.options = job.options.with_(**diff).normalized()
            self._job_changed(job)
        if not self._selected_jobs():
            # Editing "all pending files" also becomes the default for new files.
            self.settings.last_options = new.for_new_file().to_dict()
            self.settings.save()
        self._refresh_panel_context()

    # =================================================================== table
    def _row_of(self, job: Job) -> int:
        for row in range(self.table.rowCount()):
            if self.table.item(row, COL_FILE).data(Qt.ItemDataRole.UserRole) is job:
                return row
        return -1

    def _job_at(self, row: int) -> Job | None:
        item = self.table.item(row, COL_FILE)
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _selected_jobs(self) -> list[Job]:
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        return [j for j in (self._job_at(r) for r in rows) if j]

    def _job_added(self, job: Job) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        item = QTableWidgetItem(job.input.name)
        item.setData(Qt.ItemDataRole.UserRole, job)
        item.setToolTip(str(job.input))
        self.table.setItem(row, COL_FILE, item)
        for col in (COL_OUTPUT, COL_STATUS, COL_PROGRESS):
            self.table.setItem(row, col, QTableWidgetItem(""))
        self.stack.setCurrentWidget(self.table)
        self._job_changed(job)
        if not self._selected_jobs():
            self._sync_panel()

    def _job_removed(self, job: Job) -> None:
        row = self._row_of(job)
        if row >= 0:
            self.table.removeRow(row)
        if not self.table.rowCount():
            self.stack.setCurrentIndex(0)
        self._sync_panel()
        self._update_buttons()

    def _job_changed(self, job: Job) -> None:
        row = self._row_of(job)
        if row < 0:
            return
        if job.editable and job.info and not job.info.has_video:  # e.g. audio in a .mp4
            fitted = self._fit_to_source(job.options, True)
            if fitted is not job.options:
                job.options = fitted
                if job in self._targets and len(self._targets) == 1:
                    self._shown = fitted
                    self.options_panel.set_options(fitted)
        output = self.table.item(row, COL_OUTPUT)
        if job.output:
            output.setText(job.output.name)
            output.setToolTip(f"{job.output}\n{describe(job.options)}")
        else:
            output.setText("→ " + describe(job.options))
            output.setToolTip(_("Seçenekleri değiştirmek için satırı seçin."))

        status = self.table.item(row, COL_STATUS)
        unreadable = job.status == Status.PENDING and bool(job.probe_error)
        status.setText(_("Okunamadı") if unreadable else _(job.status.value))
        hint = "\n\n" + _("Ayrıntı için çift tıklayın.") if job.error else ""
        status.setToolTip((job.error or job.probe_error or "") + hint)
        status.setData(STATE_ROLE, "failed" if unreadable else _STATE_NAMES.get(job.status))

        progress = self.table.item(row, COL_PROGRESS)
        progress.setData(STATE_ROLE, _STATE_NAMES.get(job.status))
        if job.status == Status.RUNNING:
            if job.progress is None:
                label = _("çalışıyor…")
            else:
                label = f"{job.progress * 100:.0f}%"
                if job.speed:
                    label += f" · {job.speed:.1f}x"
                if job.eta is not None:
                    label += f" · ~{format_time(job.eta)}"
            progress.setToolTip(_("İlerleme · hız (gerçek zamanın katı) · tahmini kalan süre"))
        elif job.status == Status.DONE:
            label = "100%"
        elif job.status == Status.FAILED:
            label = _("çift tıklayın")
        else:
            label = ""
        progress.setText(label)
        progress.setData(PROGRESS_ROLE, 1.0 if job.status == Status.DONE else job.progress)

        if job in self._targets:
            self._refresh_panel_context()
        self._update_buttons()

    def _double_clicked(self, row: int, _column: int) -> None:
        job = self._job_at(row)
        if not job:
            return
        if job.status == Status.FAILED:
            self._show_error(job)
        elif job.status == Status.DONE and job.output:
            reveal_in_explorer(job.output)

    def _show_error(self, job: Job) -> None:
        box = QMessageBox(QMessageBox.Icon.Warning, _("Dönüştürme başarısız"),
                          _("{name} dönüştürülemedi.").format(name=job.input.name), parent=self)
        box.setInformativeText((job.error or "").split("\n\n")[0])
        box.setDetailedText(job.error or "")
        box.exec()

    def _context_menu(self, pos) -> None:
        jobs = self._selected_jobs()
        if not jobs:
            return
        menu = QMenu(self)
        job = jobs[0]
        if len(jobs) == 1 and job.status == Status.DONE and job.output:
            menu.addAction(_("Klasörde göster"), lambda: reveal_in_explorer(job.output))
            menu.addAction(_("Dosyayı aç"), lambda: open_path(job.output))
        if len(jobs) == 1 and job.status == Status.FAILED:
            menu.addAction(_("Hata ayrıntısı"), lambda: self._show_error(job))
        retry = [j for j in jobs if j.status in (Status.FAILED, Status.CANCELLED)]
        if retry:
            menu.addAction(_("Yeniden dene"), lambda: self.queue.enqueue(retry))
        active = [j for j in jobs if j.status in (Status.QUEUED, Status.RUNNING)]
        if active:
            menu.addAction(_("İptal et"), lambda: [self.queue.cancel(j) for j in active])
        removable = [j for j in jobs if j.status != Status.RUNNING]
        if removable:
            menu.addSeparator()
            menu.addAction(_("Listeden kaldır"), lambda: [self.queue.remove(j) for j in removable])
        menu.exec(self.table.viewport().mapToGlobal(pos))

    # ================================================================== status
    def _update_buttons(self) -> None:
        jobs = self.queue.jobs
        pending = [j for j in jobs if j.status == Status.PENDING]
        running = [j for j in jobs if j.status == Status.RUNNING]
        queued = [j for j in jobs if j.status == Status.QUEUED]
        done = sum(j.status == Status.DONE for j in jobs)
        failed = sum(j.status == Status.FAILED for j in jobs)
        selected = [j for j in self._selected_jobs() if j.editable]

        startable = selected or pending
        self.start_btn.setEnabled(bool(startable))
        if selected:
            self.start_btn.setText(_("Seçileni dönüştür") if len(selected) == 1
                                   else _("Seçilenleri dönüştür ({count})").format(count=len(selected)))
        else:
            self.start_btn.setText(_("Dönüştür ({count})").format(count=len(pending))
                                   if len(pending) > 1 else _("Dönüştür"))
        self.cancel_btn.setVisible(bool(running or queued))
        self.clear_btn.setEnabled(any(j.status.finished for j in jobs))

        if self.queue.tools is None:
            text = _("ffmpeg bulunamadı. Ayarlar'dan indirebilir veya konumunu seçebilirsiniz.")
        elif running or queued:
            text = _("{running} dönüştürülüyor, {queued} sırada").format(running=len(running), queued=len(queued))
        elif jobs:
            parts = []
            if done:
                parts.append(_("{count} tamamlandı").format(count=done))
            if failed:
                parts.append(_("{count} başarısız").format(count=failed))
            if pending:
                parts.append(_("{count} bekliyor").format(count=len(pending)))
            text = ", ".join(parts)
        else:
            text = f"v{__version__}"
        self.status.setText(text)

    def _queue_idle(self) -> None:
        self._update_buttons()
        if not self.isActiveWindow():
            QApplication.alert(self)
        finished = [j for j in self.queue.jobs if j.status.finished]
        ok = finished and all(j.status == Status.DONE for j in finished)
        if self._quick_session and self.settings.close_when_done and ok:
            QTimer.singleShot(1500, self.close)

    def _toggle_options(self, visible: bool) -> None:
        self.options_panel.setVisible(visible)
        self.options_toggle.setArrowType(Qt.ArrowType.UpArrow if visible else Qt.ArrowType.DownArrow)

    # ============================================================= drag & drop
    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent) -> None:
        files = []
        for url in event.mimeData().urls():
            path = Path(url.toLocalFile())
            if path.is_dir():
                files += [c for c in sorted(path.rglob("*"))
                          if c.suffix.lower() in VIDEO_EXTENSIONS + AUDIO_EXTENSIONS]
            elif path.is_file():
                files.append(path)
        self.add_files(files)
        self.options_toggle.setChecked(True)

    # =================================================================== close
    def closeEvent(self, event: QCloseEvent) -> None:
        if self.queue.busy:
            answer = QMessageBox.question(
                self, _("Dönüştürme sürüyor"),
                _("Devam eden dönüştürmeler iptal edilecek. Çıkılsın mı?"))
            if answer != QMessageBox.StandardButton.Yes:
                event.ignore()
                return
            self.queue.cancel_all()
        self.queue.shutdown()
        if self._probe:
            self._probe.wait(5000)
        event.accept()
