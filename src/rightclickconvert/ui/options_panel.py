"""Options editor laid out as rows of  property | current (source) → new (target)."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDoubleSpinBox, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QSizePolicy, QWidget,
)

from rightclickconvert.advice import Analysis, SourceFacts
from rightclickconvert.i18n import _
from rightclickconvert.options import (
    AUDIO_CONTAINERS, AUDIO_COPY, PRESETS, PRESETS_BY_ID, QUALITY_LABELS, SAME_CONTAINER,
    VIDEO_CODEC_LABELS, VIDEO_CONTAINERS, ConversionOptions, format_time, is_audio_container,
    parse_time,
)

HEIGHTS = (None, 2160, 1440, 1080, 720, 480, 360, 240)
FRAME_RATES = (None, 60, 30, 25, 24, 15, 12, 10)
AUDIO_RATES = (None, 320, 256, 192, 160, 128, 96, 64)
VIDEO_ONLY_CONTAINERS = set(VIDEO_CONTAINERS) | {SAME_CONTAINER}
AUDIO_ONLY_CONTAINERS = set(AUDIO_CONTAINERS) | {AUDIO_COPY}

ACCENT = "palette(highlight)"
DIM = "palette(placeholder-text)"


def _combo(items) -> QComboBox:
    combo = QComboBox()
    for data, label in items:
        combo.addItem(label, data)
    combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    return combo


def _select(combo: QComboBox, value) -> None:
    for i in range(combo.count()):
        if combo.itemData(i) == value:
            combo.setCurrentIndex(i)
            return
    combo.setCurrentIndex(0)


def _merge(values: list[str | None]) -> str:
    if not values:
        return "—"
    if any(v is None for v in values):
        return _("okunuyor…")
    return values[0] if len(set(values)) == 1 else _("karışık")


class OptionsPanel(QGroupBox):
    changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._updating = False
        self._editable = True

        # ---------------------------------------------------------- widgets
        self.scope = QLabel()
        self.scope.setWordWrap(True)
        self.scope.setStyleSheet(f"color: {DIM};")

        self.preset = _combo([(None, _("Özel"))] + [(p.id, _(p.label)) for p in PRESETS])
        self.preset.setToolTip(_("Hazır ayar seçmek aşağıdaki tüm alanları doldurur."))

        containers = [(k, _(v[0])) for k, v in VIDEO_CONTAINERS.items()]
        containers += [(k, _("{name} — yalnızca ses").format(name=_(v))) for k, v in AUDIO_CONTAINERS.items()]
        containers += [(AUDIO_COPY, _("Sesi kayıpsız çıkar (orijinal kodek)")),
                       (SAME_CONTAINER, _("Kaynakla aynı biçim (kopyala)"))]
        self.container = _combo(containers)
        self.container.insertSeparator(len(VIDEO_CONTAINERS))
        self.container.insertSeparator(len(VIDEO_CONTAINERS) + len(AUDIO_CONTAINERS) + 1)

        self.codec = _combo([])
        self.quality = _combo((k, _("Kalite: {level}").format(level=_(v))) for k, v in QUALITY_LABELS.items())
        self.height_ = _combo([(h, _("En fazla {height}p").format(height=h) if h else _("Çözünürlük aynı")) for h in HEIGHTS])
        self.fps = _combo([(f, f"{f} FPS" if f else _("FPS aynı")) for f in FRAME_RATES])
        self.audio_rate = _combo([(r, f"{r} kbps" if r else _("Bit hızı: otomatik")) for r in AUDIO_RATES])
        self.remove_audio = QCheckBox(_("Kaldır"))
        self.normalize = QCheckBox(_("Seviyeyi dengele"))
        self.normalize.setToolTip(_("EBU R128 (loudnorm) ile ses yüksekliğini standart seviyeye getirir."))

        self.trim_start = QLineEdit()
        self.trim_end = QLineEdit()
        self.trim_start.setPlaceholderText(_("baştan"))
        self.trim_end.setPlaceholderText(_("sona kadar"))
        for edit in (self.trim_start, self.trim_end):
            edit.setToolTip(_("Saniye (90), dk:sn (1:30) veya sa:dk:sn (0:01:30) biçiminde."))

        self.size_enabled = QCheckBox(_("Sınırla:"))
        self.size = QDoubleSpinBox()
        self.size.setRange(0.5, 100_000)
        self.size.setDecimals(1)
        self.size.setValue(25)
        self.size.setSuffix(" MB")
        self.size_enabled.setToolTip(
            _("Çıktı bu boyutun altında kalacak şekilde bit hızı hesaplanır (iki geçişli kodlama)."))
        self.estimate = QLabel()
        self.estimate.setStyleSheet(f"color: {DIM};")

        self.hw = QCheckBox("GPU")
        self.hw.setChecked(True)
        self.hw.setToolTip(_("Destekleniyorsa ekran kartıyla (NVENC/QSV/AMF/VideoToolbox) kodlar. Algılanıyor…"))

        self.messages = QLabel()
        self.messages.setWordWrap(True)
        self.messages.setTextFormat(Qt.TextFormat.RichText)
        self.messages.hide()

        # ---------------------------------------------------------- layout
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(3, 1)
        grid.setColumnMinimumWidth(1, 120)
        self._sources: dict[str, QLabel] = {}
        self._arrows: dict[str, QLabel] = {}

        # Header: column titles, with the preset picker on the "new" side.
        for text, col in ((_("Şu an (kaynak)"), 1), (_("Yeni (çıktı)"), 3)):
            label = QLabel(text)
            label.setStyleSheet(f"color: {DIM}; font-weight: 600;")
            if col == 1:
                grid.addWidget(label, 0, col)
                continue
            header = QHBoxLayout()
            header.addWidget(label)
            header.addSpacing(12)
            header.addWidget(QLabel(_("Hazır ayar:")))
            header.addWidget(self.preset, 1)
            grid.addLayout(header, 0, col)

        def row(r: int, key: str, label: str, *widgets: QWidget) -> None:
            grid.addWidget(QLabel(label), r, 0)
            source = QLabel("—")
            source.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            arrow = QLabel("→")
            arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self._sources[key], self._arrows[key] = source, arrow
            grid.addWidget(source, r, 1)
            grid.addWidget(arrow, r, 2)
            box = QHBoxLayout()
            for w in widgets:
                stretch = 1 if isinstance(w, (QComboBox, QLineEdit, QDoubleSpinBox)) else 0
                box.addWidget(w, stretch)
            grid.addLayout(box, r, 3)

        row(1, "container", _("Biçim:"), self.container)
        row(2, "codec", _("Video:"), self.codec, self.quality, self.hw)
        row(3, "resolution", _("Görüntü:"), self.height_, self.fps)
        row(4, "audio", _("Ses:"), self.audio_rate, self.remove_audio, self.normalize)
        row(5, "duration", _("Süre / kırp:"), self.trim_start, QLabel("→"), self.trim_end)
        row(6, "size", _("Boyut:"), self.size_enabled, self.size, self.estimate)

        outer = QGridLayout(self)
        outer.addWidget(self.scope, 0, 0)
        outer.addLayout(grid, 1, 0)
        outer.addWidget(self.messages, 2, 0)
        outer.setRowStretch(3, 1)  # spare height goes below, not between rows

        # ---------------------------------------------------------- signals
        self.preset.currentIndexChanged.connect(self._preset_selected)
        self.container.currentIndexChanged.connect(self._container_changed)
        for widget in (self.codec, self.quality, self.height_, self.fps, self.audio_rate):
            widget.currentIndexChanged.connect(self._user_changed)
        for box in (self.size_enabled, self.remove_audio, self.normalize, self.hw):
            box.toggled.connect(self._user_changed)
        self.size.valueChanged.connect(self._user_changed)
        for edit in (self.trim_start, self.trim_end):
            edit.textChanged.connect(self._user_changed)

        self._fill_codecs()
        self.set_context(_("Seçenekler"), "", [])

    # ================================================================ API
    def set_context(self, title: str, scope: str, facts: list[SourceFacts | None],
                    editable: bool = True, has_video: bool | None = None,
                    has_audio: bool | None = None) -> None:
        """Describe what is being edited and fill the source column."""
        self.setTitle(title)
        self.scope.setText(scope)
        self.scope.setVisible(bool(scope))
        def picture(f: SourceFacts) -> str:
            return f.resolution if f.fps == "—" else f"{f.resolution} · {f.fps}"

        for key, get in (("container", lambda f: f.container), ("codec", lambda f: f.video_codec),
                         ("resolution", picture), ("audio", lambda f: f.audio),
                         ("duration", lambda f: f.duration), ("size", lambda f: f.size)):
            values = [get(f) if f else None for f in facts]
            self._sources[key].setText(_merge(values) if facts else "—")
        self._editable = editable
        self._limit_containers(has_video, has_audio)
        self._refresh_enabled()

    def set_analysis(self, analysis: Analysis | None) -> None:
        if analysis is None:
            self.messages.clear()
            self.messages.hide()
            self.estimate.setText("")
            return
        self.estimate.setText(_("Tahmini: {estimate}").format(estimate=analysis.estimate) if analysis.estimate else "")
        lines = [f"<span style='color:#e8585a'>✖ {m}</span>" for m in analysis.errors]
        lines += [f"<span style='color:#d99a1e'>⚠ {m}</span>" for m in analysis.warnings]
        lines += [f"ℹ {m}" for m in analysis.notes]
        self.messages.setText("<br>".join(lines))
        self.messages.setVisible(bool(lines))

    def set_hw_info(self, encoders: dict[str, str]) -> None:
        if encoders:
            names = ", ".join(sorted(set(encoders.values())))
            self.hw.setToolTip(_("Algılanan donanım kodlayıcıları: {names}.\nHedef boyut seçildiğinde "
                                 "doğruluk için yazılım kodlayıcı kullanılır.").format(names=names))
        else:
            self.hw.setToolTip(_("Bu bilgisayarda kullanılabilir donanım kodlayıcı bulunamadı; "
                                 "yazılım kodlayıcı kullanılacak."))

    def options(self, validate: bool = True) -> ConversionOptions:
        """Current options. Raises ValueError (user-facing message) on bad input."""
        options = ConversionOptions(
            container=self.container.currentData(),
            video_codec=self.codec.currentData() or "h264",
            quality=self.quality.currentData(),
            target_size_mb=self.size.value() if self.size_enabled.isChecked() else None,
            max_height=self.height_.currentData(),
            fps=self.fps.currentData(),
            trim_start=parse_time(self.trim_start.text()),
            trim_end=parse_time(self.trim_end.text()),
            remove_audio=self.remove_audio.isChecked(),
            normalize_audio=self.normalize.isChecked(),
            audio_bitrate_k=self.audio_rate.currentData(),
            hw_accel=self.hw.isChecked(),
        )
        if validate:
            options.validate()
        return options

    def set_options(self, options: ConversionOptions) -> None:
        """Show options without emitting `changed`."""
        preset_id = next((p.id for p in PRESETS if p.options == options), None)
        self._updating = True
        try:
            _select(self.preset, preset_id)
            _select(self.container, options.container)
            self._fill_codecs()
            _select(self.codec, options.video_codec)
            _select(self.quality, options.quality)
            _select(self.height_, options.max_height)
            _select(self.fps, options.fps)
            _select(self.audio_rate, options.audio_bitrate_k)
            self.size_enabled.setChecked(options.target_size_mb is not None)
            if options.target_size_mb:
                self.size.setValue(options.target_size_mb)
            self.trim_start.setText(format_time(options.trim_start) if options.trim_start else "")
            self.trim_end.setText(format_time(options.trim_end) if options.trim_end else "")
            self.remove_audio.setChecked(options.remove_audio)
            self.normalize.setChecked(options.normalize_audio)
            self.hw.setChecked(options.hw_accel)
        finally:
            self._updating = False
        self._refresh_enabled()

    # =========================================================== internal
    def _preset_selected(self) -> None:
        if self._updating:
            return
        preset_id = self.preset.currentData()
        if preset_id:
            self.set_options(PRESETS_BY_ID[preset_id].options)
            self.changed.emit()

    def _container_changed(self) -> None:
        if self._updating:
            return
        self._fill_codecs()
        self._user_changed()

    def _user_changed(self) -> None:
        if self._updating:
            return
        try:
            options = self.options(validate=False)
        except ValueError:
            options = None
        preset_id = next((p.id for p in PRESETS if p.options == options), None)
        self._updating = True
        _select(self.preset, preset_id)
        self._updating = False
        self._refresh_enabled()
        self.changed.emit()

    def _fill_codecs(self) -> None:
        container = self.container.currentData()
        current = self.codec.currentData()
        if container in VIDEO_CONTAINERS:
            codecs = VIDEO_CONTAINERS[container][1]
        elif container == SAME_CONTAINER:
            codecs = ("copy",)
        else:
            codecs = ()
        was = self._updating
        self._updating = True
        self.codec.clear()
        for codec in codecs:
            self.codec.addItem(_(VIDEO_CODEC_LABELS[codec]), codec)
        if not codecs:
            self.codec.addItem("GIF" if container == "gif" else _("— (görüntü yok)"), None)
        _select(self.codec, current)
        self._updating = was

    def _limit_containers(self, has_video: bool | None, has_audio: bool | None) -> None:
        """Grey out formats the source cannot produce (e.g. MP4 from an MP3)."""
        model = self.container.model()
        for i in range(self.container.count()):
            data = self.container.itemData(i)
            item = model.item(i)
            if data is None or item is None:
                continue
            enabled = not ((has_video is False and data in VIDEO_ONLY_CONTAINERS)
                           or (has_audio is False and data in AUDIO_ONLY_CONTAINERS))
            item.setEnabled(enabled)
            item.setToolTip("" if enabled else _("Kaynak dosyada bu biçim için gereken akış yok."))

    def _refresh_enabled(self) -> None:
        container = self.container.currentData()
        codec = self.codec.currentData()
        audio_only = is_audio_container(container)
        gif = container == "gif"
        copy_video = codec == "copy" and not audio_only and not gif
        audio_copy = container == AUDIO_COPY
        target = self.size_enabled.isChecked()
        remove_audio = self.remove_audio.isChecked() and not audio_only and not gif
        reencodes_audio = not gif and not audio_copy and container != SAME_CONTAINER
        lossless = container in {"wav", "flac"}

        state = {
            self.preset: True,
            self.container: True,
            self.codec: not audio_only and not gif,
            self.quality: not gif and not audio_copy and not copy_video and not target and not lossless,
            self.height_: not audio_only and not copy_video,
            self.fps: not audio_only and not copy_video,
            self.audio_rate: reencodes_audio and not remove_audio and not target and not lossless,
            self.remove_audio: not audio_only and not gif,
            self.normalize: reencodes_audio and not remove_audio,
            self.trim_start: True,
            self.trim_end: True,
            self.size_enabled: not gif and not copy_video and not audio_copy,
            self.size: not gif and not copy_video and not audio_copy and target,
            self.hw: not audio_only and not gif and not copy_video and not target,
        }
        for widget, enabled in state.items():
            widget.setEnabled(self._editable and enabled)

        # Highlight the arrow of every row that will actually change something.
        try:
            o = self.options(validate=False)
        except ValueError:
            o = None
        source_ext = self._sources["container"].text().lower()
        changes = {}
        if o is not None:
            changes = {
                "container": container != SAME_CONTAINER and container != source_ext,
                "codec": state[self.codec] and codec != "copy",
                "resolution": state[self.height_] and (o.max_height is not None
                                                       or o.fps is not None or gif),
                "audio": remove_audio or audio_only or o.normalize_audio
                         or bool(o.audio_bitrate_k and state[self.audio_rate]),
                "duration": bool(o.trim_start or o.trim_end),
                "size": bool(o.target_size_mb and state[self.size]),
            }
        for key, arrow in self._arrows.items():
            on = changes.get(key, False)
            arrow.setStyleSheet(f"color: {ACCENT}; font-weight: 700;" if on else f"color: {DIM};")
            self._sources[key].setStyleSheet("" if on else f"color: {DIM};")
