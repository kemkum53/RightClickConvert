"""macOS/Linux integration files and the ffmpeg download picker (run on any OS)."""

import configparser
import plistlib
import shlex

import pytest

from rightclickconvert import download, paths
from rightclickconvert.shell import common, linux, macos


@pytest.fixture
def fake_home(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "share"))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setattr(paths.Path, "home", classmethod(lambda cls: tmp_path))
    monkeypatch.setattr(paths, "launch_command", lambda: ["/opt/My App/rcc"])
    monkeypatch.setattr(linux, "_refresh", lambda: None)
    monkeypatch.setattr(macos, "_refresh", lambda: None)
    return tmp_path


def test_menu_items_cover_every_quick_action_once():
    keys = [i.key for i in common.menu_items()]
    assert len(keys) == len(set(keys))
    assert keys[-1] == common.ADVANCED
    assert {"mp4", "compress-25", "m4a", "flac"} <= set(keys)
    flac = next(i for i in common.menu_items() if i.key == "flac")
    assert flac.audio and not flac.video


def test_sh_command_round_trips(monkeypatch):
    monkeypatch.setattr(paths, "launch_command", lambda: ["/opt/it's here/rcc"])
    item = common.menu_items()[0]
    assert shlex.split(common.sh_command(item)) == ["/opt/it's here/rcc", *item.args]


@pytest.mark.parametrize("arg, expected", [
    ("plain", "plain"),
    ("/opt/My App/rcc", '"/opt/My App/rcc"'),
    ('a"b$c', '"a\\\\"b\\\\$c"'),
    ("100%", "100%%"),
])
def test_desktop_quote(arg, expected):
    assert linux.desktop_quote(arg) == expected


def test_linux_install_and_uninstall(fake_home, monkeypatch):
    monkeypatch.setattr(linux.shutil, "which", lambda name: "/usr/bin/x" if name == "nautilus" else None)
    linux.install()
    assert linux.is_installed()

    app = configparser.ConfigParser(interpolation=None)
    app.read(linux.desktop_file(), encoding="utf-8")
    assert app["Desktop Entry"]["Exec"] == '"/opt/My App/rcc" %F'
    assert "video/mp4" in app["Desktop Entry"]["MimeType"]

    video, audio = linux.dolphin_files()
    menu = configparser.ConfigParser(interpolation=None)
    menu.read(video, encoding="utf-8")
    actions = [a for a in menu["Desktop Entry"]["Actions"].split(";") if a]
    assert "_SEPARATOR_" in actions and "rcc_flac" not in actions
    assert menu["Desktop Action rcc_compress_25"]["Exec"] == \
        '"/opt/My App/rcc" --preset compress-25 %F'
    if paths.IS_LINUX or paths.IS_MACOS:
        assert video.stat().st_mode & 0o100  # KDE 6 requires executable service menus
    assert "audio/flac" in audio.read_text(encoding="utf-8")

    scripts = fake_home / "share" / "nautilus" / "scripts" / "RightClickConvert"
    assert len(list(scripts.iterdir())) == len(common.menu_items())
    assert not (fake_home / "share" / "nemo").exists()  # not installed -> not touched

    keep = scripts / "my own script"
    keep.write_text("#!/bin/sh\n", encoding="utf-8")
    linux.uninstall()
    assert not linux.is_installed()
    assert not linux.desktop_file().exists() and not video.exists()
    assert list(scripts.iterdir()) == [keep]


def test_macos_install_and_uninstall(fake_home):
    other = fake_home / "Library" / "Services" / "Someone else.workflow" / "Contents"
    other.mkdir(parents=True)
    (other / "Info.plist").write_bytes(plistlib.dumps({"NSServices": []}))

    macos.install()
    assert macos.is_installed()
    bundles = macos._ours()
    assert len(bundles) == len(macos.QUICK_ACTIONS)
    for bundle in bundles:
        assert ":" not in bundle.name
        info = plistlib.loads((bundle / "Contents" / "Info.plist").read_bytes())
        service = info["NSServices"][0]
        assert service["NSMessage"] == "runWorkflowAsService"
        assert set(service["NSSendFileTypes"]) <= {"public.movie", "public.audio"}
        wflow = plistlib.loads((bundle / "Contents" / "document.wflow").read_bytes())
        script = wflow["actions"][0]["action"]["ActionParameters"]["COMMAND_STRING"]
        assert script.startswith("'/opt/My App/rcc' --") and '"$@"' in script

    macos.uninstall()
    assert not macos.is_installed()
    assert [p.name for p in (fake_home / "Library" / "Services").iterdir()] == ["Someone else.workflow"]


CHECKSUMS = """\
aa{0}  ffmpeg-master-latest-linux64-gpl.tar.xz
bb{0}  ffmpeg-n7.1-latest-linux64-gpl-7.1.tar.xz
cc{0}  ffmpeg-n8.1-latest-linux64-gpl-8.1.tar.xz
dd{0}  ffmpeg-n8.1-latest-linux64-lgpl-8.1.tar.xz
ee{0}  ffmpeg-n8.1-latest-linuxarm64-gpl-8.1.tar.xz
ff{0}  ffmpeg-n8.1-latest-win64-gpl-8.1.zip
""".format("0" * 62)


def test_pick_btbn_takes_newest_gpl_release():
    picked = download.pick_btbn(CHECKSUMS, "amd64")
    assert picked.url.endswith("ffmpeg-n8.1-latest-linux64-gpl-8.1.tar.xz")
    assert picked.sha256.startswith("cc")
    assert download.pick_btbn(CHECKSUMS, "arm64").sha256.startswith("ee")
    with pytest.raises(RuntimeError):
        download.pick_btbn("", "amd64")


def test_extract_tools_from_tar(tmp_path, monkeypatch):
    import io
    import tarfile
    monkeypatch.setattr(download, "WANTED", ("ffmpeg", "ffprobe"))
    archive = tmp_path / "a.tar.xz"
    with tarfile.open(archive, "w:xz") as tf:
        for name in ("x/bin/ffmpeg", "x/bin/ffprobe", "x/doc/ffmpeg"):
            data = name.encode()
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tf.addfile(info, io.BytesIO(data))
    staging = tmp_path / "out"
    staging.mkdir()
    download.extract_tools(archive, staging)
    assert (staging / "ffmpeg").read_text() == "x/bin/ffmpeg"
    assert (staging / "ffprobe").exists()


def test_locate_finds_ffmpeg_outside_path(tmp_path, monkeypatch):
    """Finder-launched apps don't see Homebrew's folder in PATH."""
    from rightclickconvert import ffmpeg
    brew = tmp_path / "brew"
    brew.mkdir()
    for name in ("ffmpeg", "ffprobe"):
        (brew / (name + paths.EXE_SUFFIX)).write_text("")
    monkeypatch.setattr(ffmpeg, "managed_dir", lambda: tmp_path / "none")
    monkeypatch.setattr(ffmpeg.shutil, "which", lambda name: None)
    monkeypatch.setattr(ffmpeg, "common_dirs", lambda: [tmp_path / "missing", brew])
    tools = ffmpeg.locate()
    assert tools and tools.ffmpeg.parent == brew
