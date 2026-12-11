"""Tiny translation layer.

Source strings are Turkish and double as keys. `_()` returns the English text
from `i18n_en.EN` when English is active. `N_()` only marks a string for the
key-coverage test (used for module-level labels that are translated later,
at display time, with `_()`).
"""

from __future__ import annotations

import locale

_current = "tr"


def system_language() -> str:
    try:
        import ctypes
        lang_id = ctypes.windll.kernel32.GetUserDefaultUILanguage()
        return "tr" if lang_id & 0x3FF == 0x1F else "en"  # LANG_TURKISH
    except (AttributeError, OSError):
        pass
    try:  # macOS/Linux: the preferred UI languages (macOS GUI apps get no LANG)
        from PySide6.QtCore import QLocale
        languages = QLocale.system().uiLanguages()
        if languages:
            return "tr" if languages[0].lower().startswith("tr") else "en"
    except ImportError:
        pass
    code = (locale.getlocale()[0] or "").lower()
    return "tr" if code.startswith(("tr", "turkish")) else "en"


def set_language(lang: str | None) -> str:
    global _current
    _current = lang if lang in ("tr", "en") else system_language()
    return _current


def current() -> str:
    return _current


def _(text: str) -> str:
    if _current == "en":
        from rightclickconvert.i18n_en import EN
        return EN.get(text, text)
    return text


def N_(text: str) -> str:
    return text


LANGUAGES = {"auto": N_("Otomatik (sistem dili)"), "tr": "Türkçe", "en": "English"}
