"""Use tiny synthetic DATs and a temporary icon cache for all extraction tests."""

from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace

import pytest
from PySide6.QtGui import QImage

from vanadiel_nexus.core import item_icon_dat
from vanadiel_nexus.core.item_icons import _find_icon, icon_path


_RETAIL_CANDIDATES = item_icon_dat._install_candidates


def _record(item_id):
    record = bytearray(5120)
    record[:2] = item_id.to_bytes(2, "little")
    record[0x2C1:0x2C5] = bytes((0x12, 0x34, 0x56, 0x80))  # BGRA palette entry 1
    record[0x6BD:0xABD] = bytes([1]) * (32 * 32)
    record[0x6BD] = 0  # transparent bottom-left pixel
    return bytes((value >> 3) | ((value & 7) << 5) for value in record)


@pytest.fixture
def fake_install(tmp_path, monkeypatch):
    install = tmp_path / "FINAL FANTASY XI"
    rom = install / "ROM"
    rom.mkdir(parents=True)
    monkeypatch.setattr(item_icon_dat, "_install_candidates", lambda: (install,))
    return rom


def _write_dat(rom, file, data):
    dat = rom / file
    dat.parent.mkdir(parents=True, exist_ok=True)
    dat.write_bytes(data)
    return dat


def test_reads_one_retail_record_and_writes_a_bmp(fake_install, tmp_path, monkeypatch):
    dat = _write_dat(fake_install, "286/73.DAT", _record(0x5A00) + _record(0x5A01))
    open_path = Path.open
    operations = []

    class RecordRead:
        def __enter__(self):
            self.file = open_path(dat, "rb")
            return self

        def __exit__(self, *args):
            self.file.close()

        def seek(self, offset):
            operations.append(("seek", offset))
            self.file.seek(offset)

        def read(self, count):
            operations.append(("read", count))
            return self.file.read(count)

    def watch_dat(path, *args, **kwargs):
        if path == dat:
            return RecordRead()
        return open_path(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", watch_dat)
    path = icon_path(tmp_path / "Windower", 0x5A01, 48)
    assert path == item_icon_dat._cache_dir() / "23041.bmp"
    assert operations == [("seek", 5120), ("read", 5120)]
    image = QImage(str(path))
    assert (image.width(), image.height()) == (32, 32)
    assert image.pixelColor(1, 31).getRgb() == (0x56, 0x34, 0x12, 255)
    assert path.read_bytes()[122:130] == bytes((0, 0, 0, 0, 0x12, 0x34, 0x56, 255))


def test_disk_cache_survives_a_new_session_without_an_install(fake_install, tmp_path, monkeypatch):
    _write_dat(fake_install, "118/106.DAT", bytes(5120) + _record(1))
    initial = icon_path(tmp_path / "Windower", 1, 16)
    assert initial is not None and initial.is_file()

    item_icon_dat._find_install.cache_clear()
    item_icon_dat._cache_dir.cache_clear()
    monkeypatch.setattr(item_icon_dat, "_install_candidates", lambda: pytest.fail("unexpected discovery"))
    assert icon_path("", 1, 64) == initial


def test_png_texture_keeps_transparent_pixels_and_reuses_disk_cache(fake_install, monkeypatch):
    from PIL import Image

    _write_dat(fake_install, "118/106.DAT", bytes(5120) + _record(1))
    path = item_icon_dat.dat_icon_path(1, texture=True)
    assert path.name == "1.png"
    with Image.open(path) as image:
        assert image.size == (32, 32)
        assert image.getpixel((0, 31)) == (0, 0, 0, 0)
        assert image.getpixel((1, 31)) == (0x56, 0x34, 0x12, 255)
    monkeypatch.setattr(item_icon_dat, "_read_icon", lambda *_: pytest.fail("unexpected second DAT read"))
    assert item_icon_dat.dat_icon_path(1, texture=True) == path


@pytest.mark.parametrize("record", [_record(0x2801), _record(0x2800)[:-1], b""])
def test_invalid_record_is_remembered_across_sizes_and_equipviewer_lru(
    fake_install, tmp_path, monkeypatch, record
):
    _write_dat(fake_install, "118/109.DAT", record)
    root = tmp_path / "Windower"
    assert icon_path(root, 0x2800, 16) is None
    assert not (item_icon_dat._cache_dir() / "10240.bmp").exists()

    _find_icon.cache_clear()
    monkeypatch.setattr(item_icon_dat, "_read_icon", lambda *_: pytest.fail("unexpected second DAT read"))
    assert icon_path(root, 0x2800, 64) is None


def test_equipviewer_png_and_bmp_win_over_disk_cache(fake_install, tmp_path):
    root = tmp_path / "Windower"
    _write_dat(fake_install, "118/109.DAT", _record(0x2800))
    cached = icon_path(root, 0x2800, 32)
    assert cached is not None and cached.is_file()
    icons = root / "addons" / "equipviewer" / "icons"
    bmp = icons / "10240.bmp"
    png = icons / "32" / "10240.png"
    png.parent.mkdir(parents=True)

    bmp.touch()
    _find_icon.cache_clear()
    assert icon_path(root, 0x2800, 32) == bmp

    png.touch()
    _find_icon.cache_clear()
    assert icon_path(root, 0x2800, 32) == png


@pytest.mark.parametrize("region", ["PlayOnlineUS", "PlayOnline", "PlayOnlineEU"])
@pytest.mark.parametrize("view", [0x100, 0x200])
def test_detects_read_only_registry_install_in_either_view(fake_install, monkeypatch, region, view):
    def open_key(hive, key, reserved, access):
        assert hive == "HKLM" and reserved == 0
        assert access in (0x20119, 0x20219)
        if key != rf"SOFTWARE\{region}\InstallFolder" or access != (0x20019 | view):
            raise FileNotFoundError
        return nullcontext(str(fake_install.parent))

    def query_value(key, value):
        assert value == "0001"
        return key, 1

    registry = SimpleNamespace(
        HKEY_LOCAL_MACHINE="HKLM", KEY_READ=0x20019, KEY_WOW64_64KEY=0x100, KEY_WOW64_32KEY=0x200,
        OpenKey=open_key, QueryValueEx=query_value,
    )
    monkeypatch.setattr(item_icon_dat, "winreg", registry)
    monkeypatch.setattr(item_icon_dat, "_install_candidates", _RETAIL_CANDIDATES)
    assert item_icon_dat._find_install() == fake_install.parent


def test_missing_install_and_program_files_fallback(tmp_path, monkeypatch):
    for variable in ("ProgramFiles(x86)", "ProgramFiles", "ProgramW6432"):
        monkeypatch.setenv(variable, str(tmp_path / variable))
    monkeypatch.setattr(item_icon_dat, "winreg", None)
    monkeypatch.setattr(item_icon_dat, "_install_candidates", _RETAIL_CANDIDATES)
    assert icon_path("", 0x2800, 32) is None
    assert not item_icon_dat._cache_dir().exists()

    install = tmp_path / "ProgramFiles(x86)" / "PlayOnline" / "SquareEnix" / "FINAL FANTASY XI"
    (install / "ROM").mkdir(parents=True)
    item_icon_dat._find_install.cache_clear()
    assert item_icon_dat._find_install() == install


@pytest.mark.parametrize("item_id", [True, 0, -1, 65536, 5.5, "10240"])
def test_invalid_ids_do_not_access_dat_or_cache(monkeypatch, item_id):
    monkeypatch.setattr(item_icon_dat, "_cache_dir", lambda: pytest.fail("unexpected cache lookup"))
    assert icon_path("", item_id, 32) is None
