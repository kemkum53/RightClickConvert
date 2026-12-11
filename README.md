# RightClickConvert

Right-click a video or audio file to convert, compress, extract the audio or trim it in one
click. Works on **Windows, macOS and Linux**. Powered by [ffmpeg](https://ffmpeg.org).

![RightClickConvert](docs/screenshot-en.png)

## Installation

### Windows

1. Download `RightClickConvert-Setup-<version>.exe` from the
   [Releases](https://github.com/kemkum53/RightClickConvert/releases/latest) page and run it.
   No administrator rights are needed; the app is installed for your user only.
2. Keep **“Add Convert to the right-click menu”** checked during setup (it is on by default).
3. If ffmpeg is not found on first start, the app offers to download the official Windows build
   (gyan.dev) and verifies it with SHA-256. An ffmpeg already on your PATH is used as is.

Prefer not to install? Use `RightClickConvert-<version>-portable.exe` from the same page and add
the right-click menu from **Settings**.

To uninstall, use *Settings → Apps* in Windows; the right-click menu and the downloaded ffmpeg
are removed too.

> If the old 1.x version is installed (the “Convert with RightClickConvert” menu entry),
> the app detects it and offers to remove it.

### macOS

1. Download `RightClickConvert-<version>-macos-arm64.dmg` (Apple Silicon) or `…-macos-x86_64.dmg`
   (Intel), open it and drag `RightClickConvert` onto *Applications*. The app is not notarized,
   so macOS blocks the first start (“Apple could not verify…”). Click **Done**, then
   *System Settings → Privacy & Security* → **Open Anyway**, or run
   `xattr -dr com.apple.quarantine /Applications/RightClickConvert.app` once.
2. On first start, accept the offer to add the right-click menu. It installs **Quick Actions**
   (`~/Library/Services`), shown in Finder under right-click → *Quick Actions*. If they don't
   appear, enable them in *System Settings → Keyboard → Keyboard Shortcuts → Services*.
3. ffmpeg from Homebrew or MacPorts is used if installed. Otherwise the app offers to download a signed static build
   from [ffmpeg.martin-riedl.de](https://ffmpeg.martin-riedl.de) and verifies it with SHA-256.

To update, quit the app, open the new `.dmg` and drag it onto *Applications* again (choose
*Replace*). Settings, the downloaded ffmpeg and the right-click menu are kept.

The app is also offered under *Open With* for video and audio files. Hardware encoding uses
VideoToolbox.

### Linux

1. Download `RightClickConvert-<version>-linux-x86_64`, make it executable (`chmod +x`) and keep it somewhere
   permanent (e.g. `~/.local/bin`), or run from source (see *Development*).
2. Accept the right-click menu offer on first start (or run `RightClickConvert --install-shell`).
   Everything is written to your home folder only:
   - **Dolphin (KDE):** a “Convert (RightClickConvert)” submenu (`~/.local/share/kio/servicemenus`).
   - **Nautilus, Nemo, Caja:** under *Scripts → RightClickConvert*.
   - **Other file managers** (Thunar, PCManFM, …): under *Open With*.
3. ffmpeg from your distribution is used if installed (`sudo apt install ffmpeg`); otherwise the
   app offers to download a static build from
   [BtbN/FFmpeg-Builds](https://github.com/BtbN/FFmpeg-Builds) and verifies it with SHA-256.

If you move the binary, open **Settings** and reinstall the menu.

## Usage

### Quick: the right-click menu
Right-click a file → **Convert (RightClickConvert)** → pick a preset. The conversion starts
right away. When several files are selected, they are all queued in the same window.

> On Windows 11 the menu is under *Show more options* (Shift+F10). On macOS the presets are
> Quick Actions (a shorter list: MP4, compress, MP3, M4A, lossless audio, Advanced…).

| On video files | On audio files |
|---|---|
| MP4 (H.264), MP4 (H.265), WebM, MKV, GIF | MP3, M4A, WAV, FLAC, OGG, Opus |
| Compress ≤ 25 MB, ≤ 10 MB, 720p | Advanced… |
| MP3, WAV, extract audio losslessly, remove audio | |
| Advanced… | |

### Detailed: “Advanced…” or drag and drop
Drag files (or whole folders) into the window. Each row of the options panel shows the file's
**current** value on the left and the **output** value on the right. Rows that will change
something have a highlighted arrow.

- **Select a file in the list** to edit only that file; every file keeps its own settings.
- **Select several files** to apply only the fields you change to all of them.
- **Select nothing** to edit all waiting files.
- **Trim points** always belong to one file and are never carried over to new files.

Before converting, the panel shows the estimated size and any problems. For example:
- An audio file cannot become a video (those formats are greyed out).
- The target size is too small for this length.
- Quality will drop noticeably, or the resolution will be lowered automatically.
- A GIF is very long.
- Converting MP3 to FLAC won't improve quality.

## Features

- **Video:** MP4, MKV, WebM, MOV, AVI and GIF with H.264, H.265, VP9, AV1 or MPEG-4, or remux
  without re-encoding.
- **Audio:** MP3, M4A (AAC), WAV, FLAC, OGG and Opus. You can also extract the audio from a
  video, extract it losslessly or remove it.
- **Compression:** To a target size (two-pass encoding that stays under the limit and lowers the
  resolution itself when needed) or by quality level.
- **Editing:** Trim, resolution, frame rate, audio bitrate and loudness normalization (EBU R128).
- **Hardware encoding:** NVIDIA NVENC, Intel QSV, AMD AMF and Apple VideoToolbox are detected
  automatically.
- **Progress:** Real progress bar, speed and time left; cancel; readable error messages.
- **Safe output names:** Existing files are never overwritten (`video_converted.mp4`,
  `video_converted (2).mp4`, …).
- **Language:** Turkish and English UI (*Settings → Language*). The right-click menu follows the
  chosen language.
- **Platforms:** Windows 10/11, macOS (Apple Silicon and Intel) and Linux.

## Command line

```
RightClickConvert.exe --preset compress-25 video.mp4
RightClickConvert.exe --advanced a.mov b.mkv
RightClickConvert.exe --install-shell | --uninstall-shell
RightClickConvert.exe --set-language tr | en | auto
```

On macOS and Linux the same options apply to `RightClickConvert` (or
`python -m rightclickconvert` from source).

Presets: `mp4`, `mp4-h265`, `webm`, `mkv`, `mov`, `avi`, `remux-mp4`, `gif`, `compress-25`,
`compress-10`, `compress-720p`, `mp3`, `m4a`, `wav`, `flac`, `ogg`, `opus`, `audio-copy`, `mute`.

## Development

Requirements: Python 3.10+, and on Windows [Inno Setup 6](https://jrsoftware.org/isdl.php) to
build the installer (`winget install JRSoftware.InnoSetup`). Builds are made on the target OS.

```
python -m venv .venv
.venv\Scripts\pip install -e .[dev]
.venv\Scripts\python -m rightclickconvert          # run from source
.venv\Scripts\python -m pytest                     # tests (end-to-end ones run when ffmpeg is available)
.venv\Scripts\python scripts\build.py              # dist\RightClickConvert.exe (portable single file)
.venv\Scripts\python scripts\build.py --installer  # dist\RightClickConvert-Setup-<version>.exe
```

macOS / Linux:

```
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/python -m rightclickconvert          # run from source
.venv/bin/python -m pytest
.venv/bin/python scripts/build.py              # macOS: dist/RightClickConvert.app + .dmg
                                               # Linux: dist/RightClickConvert (single file)
```

When running from source, the right-click menu calls the Python of `.venv` (`pythonw.exe` on
Windows).

### Releases
`.github/workflows/release.yml` tests and builds every pull request and push on Windows, macOS
(Apple Silicon and Intel) and Linux. On a push to `master`:

- if `__version__` in `src/rightclickconvert/__init__.py` has no `v<version>` tag yet, the
  release `v<version>` is published with all installers. Its notes come from
  `docs/releases/v<version>.md` when that file exists (SHA-256 sums are appended), otherwise
  they are generated from the merged pull requests;
- otherwise the rolling **dev** pre-release is replaced with the new builds.

To publish a release, bump `__version__` (and add a changelog entry) and push.

### Icons
`scripts/make_icons.py` draws the icon and writes `icon.ico`, `icon.png` and `icon-1024.png` into
`src/rightclickconvert/resources`. Edit the script and re-run it to change the icon. The macOS `.dmg` window background is drawn by
`scripts/dmg_background.py` during the build (`dmgbuild` lays out the window).

### Translations
Source strings are Turkish and are marked with `_("…")`; the English texts live in
`src/rightclickconvert/i18n_en.py`. `tests/test_i18n.py` checks that every marked string has a
translation and that `{placeholders}` match, so a new string without a translation fails the tests.

### Project layout

| Module | Purpose |
|---|---|
| `options.py` | Formats, `ConversionOptions` and presets |
| `command.py` | Builds ffmpeg commands from the options and media info (pure Python) |
| `advice.py` | Source facts, size estimates, warnings and errors |
| `ffmpeg.py` | Locating ffmpeg, probing with ffprobe, encoder and hardware detection |
| `runner.py` | Running ffmpeg, progress, cancellation |
| `jobs.py` | Qt job queue with background probing and conversion |
| `shell/` | Right-click menu: `windows.py` (HKCU, old 1.x removal), `macos.py` (Quick Actions), `linux.py` (Dolphin, Nautilus/Nemo/Caja scripts, Open With) |
| `single_instance.py` | Gathers multi-selected files into one window |
| `i18n.py`, `i18n_en.py` | Language support |
| `ui/` | PySide6 user interface |
| `paths.py` | Per-platform settings/data folders and launch command |
| `download.py` | Verified ffmpeg download for each platform |
| `installer/` | Inno Setup script (Windows) |

The old C# (WinForms) version and its v1.1 setup script are kept in `legacy/`.

## Changelog

### v2.1.0 (2026-12-11)
- macOS and Linux support: Finder Quick Actions, Dolphin service menu, Nautilus/Nemo/Caja
  scripts and *Open With*, per-platform ffmpeg download, VideoToolbox hardware encoding.
- macOS `.dmg` with a drag-to-install window; Homebrew/MacPorts ffmpeg is found when the app is
  started from Finder.
- New high-resolution icon.
- Releases are built and published automatically by GitHub Actions.

### v2.0.0 (2026-12-01)
- Complete rewrite in Python + PySide6.
- Per-user right-click submenu with presets; multi-selected files open in one window.
- Video/audio conversion, target-size compression, trimming, resolution/FPS, loudness normalization.
- Per-file “current → new” options with warnings and size estimates.
- Hardware encoding, ffmpeg auto-download, Turkish/English UI, new installer and a portable exe.

### v1.1 (2026-01-12)
- Refactored C# code, progress bar, warning on close, Inno Setup installer, .mp4 association fix.

### 2024-04-23
- Added .avi to .mp4 convert settings.

## Links
[![linkedin](https://img.shields.io/badge/linkedin-0A66C2?style=for-the-badge&logo=linkedin&logoColor=white)](https://www.linkedin.com/in/kemal-kondak%C3%A7%C4%B1-b62173157/)
