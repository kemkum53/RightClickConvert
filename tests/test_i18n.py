"""Every string marked with _() / N_() must have an English translation."""

import ast
import string
from pathlib import Path

import pytest

from rightclickconvert import i18n
from rightclickconvert.i18n_en import EN

SRC = Path(__file__).resolve().parents[1] / "src" / "rightclickconvert"


def marked_strings() -> dict[str, str]:
    found = {}
    for file in SRC.rglob("*.py"):
        if file.name == "i18n_en.py":
            continue
        for node in ast.walk(ast.parse(file.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id in ("_", "N_") and node.args
                    and isinstance(node.args[0], ast.Constant)
                    and isinstance(node.args[0].value, str)):
                found.setdefault(node.args[0].value, file.name)
    return found


def fields(text: str) -> set[str]:
    return {name for _lit, name, _spec, _conv in string.Formatter().parse(text) if name}


def test_every_marked_string_is_translated():
    missing = {k: f for k, f in marked_strings().items() if k not in EN}
    assert not missing, "Missing English translations:\n" + "\n".join(
        f"  {f}: {k!r}" for k, f in missing.items())


def test_no_stale_translations():
    stale = set(EN) - set(marked_strings())
    assert not stale, f"Translations no longer used in code: {sorted(stale)}"


@pytest.mark.parametrize("key", sorted(EN))
def test_placeholders_match(key):
    assert fields(key) == fields(EN[key])


def test_switching_language():
    try:
        assert i18n.set_language("en") == "en"
        assert i18n._("Dönüştür") == "Convert"
        assert i18n._("unknown text") == "unknown text"
        assert i18n.set_language("tr") == "tr"
        assert i18n._("Dönüştür") == "Dönüştür"
        assert i18n.set_language("auto") in ("tr", "en")
    finally:
        i18n.set_language("tr")


def test_errors_follow_language():
    from rightclickconvert.options import ConversionOptions
    try:
        i18n.set_language("en")
        with pytest.raises(ValueError, match="trim end"):
            ConversionOptions(trim_start=5, trim_end=1).validate()
    finally:
        i18n.set_language("tr")


def test_ui_builds_in_english(tmp_path, monkeypatch):
    import os
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from rightclickconvert.settings import Settings
    from rightclickconvert.ui.main_window import MainWindow
    from rightclickconvert.ui.settings_dialog import SettingsDialog
    try:
        i18n.set_language("en")
        win = MainWindow(Settings())
        assert win.start_btn.text() == "Convert"
        assert win.options_panel.preset.itemText(0) == "Custom"
        dialog = SettingsDialog(win, win.settings)
        assert dialog.windowTitle() == "Settings"
        dialog.deleteLater()
        win.deleteLater()
    finally:
        i18n.set_language("tr")


def test_cli_set_language(tmp_path, monkeypatch):
    monkeypatch.setenv("APPDATA", str(tmp_path))
    from rightclickconvert.cli import main
    from rightclickconvert.settings import Settings
    try:
        assert main(["--set-language", "en"]) == 0
        assert Settings.load().language == "en"
    finally:
        i18n.set_language("tr")
