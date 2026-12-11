"""First-run flow: find or download ffmpeg."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QEventLoop, QThread, Signal
from PySide6.QtWidgets import QFileDialog, QMessageBox, QProgressDialog, QWidget

from rightclickconvert import download, ffmpeg
from rightclickconvert.i18n import _
from rightclickconvert.settings import Settings


class _DownloadThread(QThread):
    progress = Signal(int, int)
    result = Signal(object, str)  # (tools or None, error message)

    def __init__(self) -> None:
        super().__init__()
        self.cancelled = False

    def run(self) -> None:
        def report(done: int, total: int) -> bool:
            self.progress.emit(done, total)
            return not self.cancelled
        try:
            self.result.emit(download.download_ffmpeg(report), "")
        except download.DownloadCancelled:
            self.result.emit(None, "")
        except Exception as exc:
            self.result.emit(None, str(exc))


class FFmpegSetup:
    def __init__(self, parent: QWidget, settings: Settings) -> None:
        self.parent = parent
        self.settings = settings

    def run(self) -> ffmpeg.Tools | None:
        box = QMessageBox(self.parent)
        box.setIcon(QMessageBox.Icon.Information)
        box.setWindowTitle(_("ffmpeg gerekli"))
        box.setText(_("Dönüştürme için ffmpeg gerekiyor ancak bilgisayarınızda bulunamadı."))
        box.setInformativeText(_("Hazır bir ffmpeg derlemesi ({source}) indirilip "
                                 "doğrulanarak yalnızca bu uygulama için kurulabilir.")
                               .format(source=download.SOURCE))
        download_btn = box.addButton(_("İndir ve kur"), QMessageBox.ButtonRole.AcceptRole)
        browse_btn = box.addButton(_("Klasör seç…"), QMessageBox.ButtonRole.ActionRole)
        box.addButton(_("Şimdi değil"), QMessageBox.ButtonRole.RejectRole)
        box.exec()
        if box.clickedButton() is download_btn:
            return self.download()
        if box.clickedButton() is browse_btn:
            return self.browse()
        return None

    def browse(self) -> ffmpeg.Tools | None:
        folder = QFileDialog.getExistingDirectory(
            self.parent, _("ffmpeg ve ffprobe'un bulunduğu klasörü seçin"))
        if not folder:
            return None
        tools = ffmpeg.locate(folder)
        if tools is None or tools.ffmpeg.parent.resolve() != Path(folder).resolve():
            QMessageBox.warning(self.parent, "ffmpeg",
                                _("Seçilen klasörde ffmpeg ve ffprobe bulunamadı."))
            return None
        self.settings.ffmpeg_dir = folder
        self.settings.save()
        return tools

    def download(self) -> ffmpeg.Tools | None:
        dialog = QProgressDialog(_("ffmpeg indiriliyor…"), _("İptal"), 0, 100, self.parent)
        dialog.setWindowTitle("ffmpeg")
        dialog.setMinimumDuration(0)
        dialog.setAutoClose(False)
        dialog.setAutoReset(False)

        thread = _DownloadThread()
        loop = QEventLoop()
        outcome: dict = {}

        def on_progress(done: int, total: int) -> None:
            mb = done / 1_000_000
            if total:
                dialog.setMaximum(100)
                dialog.setValue(int(done * 100 / total))
                dialog.setLabelText(_("ffmpeg indiriliyor…") + f" {mb:.0f} / {total / 1_000_000:.0f} MB")
            else:
                dialog.setMaximum(0)
                dialog.setLabelText(_("ffmpeg indiriliyor…") + f" {mb:.0f} MB")

        def on_result(tools, error: str) -> None:
            outcome["tools"], outcome["error"] = tools, error

        def on_cancel() -> None:
            thread.cancelled = True
            dialog.setLabelText(_("İptal ediliyor…"))

        thread.progress.connect(on_progress)
        thread.result.connect(on_result)
        thread.finished.connect(loop.quit)
        dialog.canceled.connect(on_cancel)
        thread.start()
        dialog.show()
        loop.exec()
        thread.wait()
        dialog.close()

        if outcome.get("error"):
            QMessageBox.critical(self.parent, _("ffmpeg indirilemedi"),
                                 f"{outcome['error']}\n\n" + _(
                                     "İnternet bağlantınızı kontrol edin veya ffmpeg'i elle "
                                     "kurup Ayarlar'dan konumunu seçin."))
        tools = outcome.get("tools")
        if tools:
            # Prefer the freshly installed copy over any previously chosen folder.
            self.settings.ffmpeg_dir = None
            self.settings.save()
        return tools
