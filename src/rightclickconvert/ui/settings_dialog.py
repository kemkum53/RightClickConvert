"""Settings dialog: language, shell integration, ffmpeg, output behaviour."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QMessageBox, QPushButton, QRadioButton, QSpinBox,
    QVBoxLayout, QWidget,
)

from rightclickconvert import ffmpeg, i18n, shell
from rightclickconvert.i18n import _
from rightclickconvert.settings import Settings
from rightclickconvert.ui.ffmpeg_setup import FFmpegSetup


class SettingsDialog(QDialog):
    def __init__(self, parent: QWidget, settings: Settings) -> None:
        super().__init__(parent)
        self.settings = settings
        self.tools_changed = False
        self.restart_requested = False
        self.setWindowTitle(_("Ayarlar"))
        self.setMinimumWidth(540)

        # ---- language
        self.language = QComboBox()
        for code, label in i18n.LANGUAGES.items():
            self.language.addItem(_(label) if code == "auto" else label, code)
        self.language.setCurrentIndex(max(0, self.language.findData(settings.language)))
        language_box = QGroupBox(_("Dil / Language"))
        language_row = QHBoxLayout(language_box)
        language_row.addWidget(self.language, 1)

        # ---- context menu
        self.shell_label = QLabel()
        self.shell_label.setWordWrap(True)
        self.shell_btn = QPushButton()
        self.shell_btn.clicked.connect(self._toggle_shell)
        shell_box = QGroupBox(_("Sağ tık menüsü"))
        shell_col = QVBoxLayout(shell_box)
        row = QHBoxLayout()
        row.addWidget(self.shell_label, 1)
        row.addWidget(self.shell_btn)
        shell_col.addLayout(row)
        self.legacy_label = QLabel(_("Eski RightClickConvert 1.x kurulu; menüde ayrıca "
                                     "“Convert with RightClickConvert” görünür."))
        self.legacy_label.setWordWrap(True)
        self.legacy_btn = QPushButton(_("Eski sürümü kaldır"))
        self.legacy_btn.clicked.connect(self._remove_legacy)
        legacy_row = QHBoxLayout()
        legacy_row.addWidget(self.legacy_label, 1)
        legacy_row.addWidget(self.legacy_btn)
        shell_col.addLayout(legacy_row)

        # ---- ffmpeg
        self.ffmpeg_label = QLabel()
        self.ffmpeg_label.setWordWrap(True)
        download_btn = QPushButton(_("İndir / güncelle"))
        download_btn.clicked.connect(self._download)
        browse_btn = QPushButton(_("Klasör seç…"))
        browse_btn.clicked.connect(self._browse_ffmpeg)
        ffmpeg_box = QGroupBox("ffmpeg")
        col = QVBoxLayout(ffmpeg_box)
        col.addWidget(self.ffmpeg_label)
        buttons = QHBoxLayout()
        buttons.addStretch()
        buttons.addWidget(browse_btn)
        buttons.addWidget(download_btn)
        col.addLayout(buttons)

        # ---- output
        self.same_dir = QRadioButton(_("Kaynak dosyanın yanına"))
        self.custom_dir = QRadioButton(_("Şu klasöre:"))
        group = QButtonGroup(self)
        group.addButton(self.same_dir)
        group.addButton(self.custom_dir)
        self.dir_edit = QLineEdit(settings.output_dir or "")
        self.dir_edit.setPlaceholderText(_("Çıktı klasörü"))
        dir_btn = QPushButton("…")
        dir_btn.setFixedWidth(32)
        dir_btn.clicked.connect(self._browse_output)
        (self.custom_dir if settings.output_dir else self.same_dir).setChecked(True)
        self.suffix = QLineEdit(settings.suffix)
        self.suffix.setToolTip(_("Çıktı dosya adının sonuna eklenir: video.mp4 → video_converted.mp4"))
        self.concurrency = QSpinBox()
        self.concurrency.setRange(1, 8)
        self.concurrency.setValue(settings.concurrency)
        self.concurrency.setToolTip(_("Aynı anda kaç dosyanın dönüştürüleceği. "
                                      "ffmpeg zaten tüm çekirdekleri kullandığı için 1-2 önerilir."))
        self.close_when_done = QCheckBox(
            _("Sağ tık menüsünden başlatılan dönüştürme bitince pencereyi kapat"))
        self.close_when_done.setChecked(settings.close_when_done)

        output_box = QGroupBox(_("Çıktı"))
        form = QFormLayout(output_box)
        form.addRow(self.same_dir)
        dir_row = QHBoxLayout()
        dir_row.addWidget(self.custom_dir)
        dir_row.addWidget(self.dir_edit, 1)
        dir_row.addWidget(dir_btn)
        form.addRow(dir_row)
        form.addRow(_("Dosya adı eki:"), self.suffix)
        form.addRow(_("Eşzamanlı iş:"), self.concurrency)
        form.addRow(self.close_when_done)

        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Save
                               | QDialogButtonBox.StandardButton.Cancel)
        box.button(QDialogButtonBox.StandardButton.Save).setText(_("Kaydet"))
        box.button(QDialogButtonBox.StandardButton.Cancel).setText(_("İptal"))
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        for widget in (language_box, shell_box, ffmpeg_box, output_box):
            layout.addWidget(widget)
        layout.addWidget(box)
        self._refresh()

    def _refresh(self) -> None:
        legacy = bool(shell.legacy_uninstaller())
        self.legacy_label.setVisible(legacy)
        self.legacy_btn.setVisible(legacy)
        installed = shell.is_installed()
        self.shell_label.setText(_("Menü kurulu: medya dosyalarına sağ tıklayıp "
                                   "“Dönüştür” menüsünü kullanabilirsiniz.")
                                 + "\n" + shell.location_hint()
                                 if installed else _("Menü kurulu değil."))
        self.shell_btn.setText(_("Kaldır") if installed else _("Kur"))
        tools = ffmpeg.locate(self.settings.ffmpeg_dir)
        self.ffmpeg_label.setText(_("Kullanılan: {path}").format(path=tools.ffmpeg)
                                  if tools else _("ffmpeg bulunamadı."))

    def _toggle_shell(self) -> None:
        try:
            if shell.is_installed():
                shell.uninstall()
            else:
                shell.install()
        except OSError as exc:
            QMessageBox.warning(self, _("Sağ tık menüsü"), str(exc))
        self._refresh()

    def _remove_legacy(self) -> None:
        if not shell.remove_legacy():
            QMessageBox.information(self, _("Eski sürüm"),
                                    _("Kaldırma başlatılamadı veya iptal edildi."))
        self._refresh()

    def _download(self) -> None:
        if FFmpegSetup(self, self.settings).download():
            self.tools_changed = True
        self._refresh()

    def _browse_ffmpeg(self) -> None:
        if FFmpegSetup(self, self.settings).browse():
            self.tools_changed = True
        self._refresh()

    def _browse_output(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, _("Çıktı klasörü"), self.dir_edit.text())
        if folder:
            self.dir_edit.setText(folder)
            self.custom_dir.setChecked(True)

    def accept(self) -> None:
        if self.custom_dir.isChecked() and not self.dir_edit.text().strip():
            QMessageBox.warning(self, _("Ayarlar"), _("Lütfen bir çıktı klasörü seçin."))
            return
        self.settings.output_dir = self.dir_edit.text().strip() if self.custom_dir.isChecked() else None
        self.settings.suffix = self.suffix.text()
        self.settings.concurrency = self.concurrency.value()
        self.settings.close_when_done = self.close_when_done.isChecked()

        language = self.language.currentData()
        if language != self.settings.language:
            self.settings.language = language
            self._apply_language(language)
        self.settings.save()
        super().accept()

    def _apply_language(self, language: str) -> None:
        """Rewrite the context-menu labels now; the window itself needs a restart."""
        old = i18n.current()
        new = i18n.set_language(language)
        try:
            if shell.is_installed():
                shell.install()
        except OSError:
            pass
        answer = QMessageBox.question(
            self, _("Dil / Language"),
            _("Dil değişikliği uygulama yeniden başlatılınca geçerli olur. Şimdi yeniden "
              "başlatılsın mı?"))
        i18n.set_language(old)
        self.restart_requested = answer == QMessageBox.StandardButton.Yes and new != old
