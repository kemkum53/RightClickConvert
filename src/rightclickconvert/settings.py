"""Persistent user settings stored as JSON in %APPDATA%\\RightClickConvert."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from rightclickconvert import paths


@dataclass
class Settings:
    ffmpeg_dir: str | None = None
    output_dir: str | None = None        # None -> next to the source file
    suffix: str = "_converted"
    concurrency: int = 1
    close_when_done: bool = False        # quick (right-click) jobs only
    shell_prompted: bool = False
    legacy_prompted: bool = False
    language: str = "auto"               # auto | tr | en
    last_options: dict = field(default_factory=dict)
    last_audio_container: str = "mp3"

    @staticmethod
    def file() -> Path:
        return paths.config_dir() / "settings.json"

    @classmethod
    def load(cls) -> "Settings":
        try:
            data = json.loads(cls.file().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return cls()
        known = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in data.items() if k in known})

    def save(self) -> None:
        self.file().write_text(json.dumps(asdict(self), indent=2, ensure_ascii=False),
                               encoding="utf-8")
