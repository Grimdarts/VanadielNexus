"""Read individual item icons from an installed retail FFXI client."""

import os
import struct
from functools import cache
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock

from . import paths

try:
    import winreg
except ImportError:
    winreg = None


# Record layout and ROM locations documented by Windower's EquipViewer.
# Each tuple holds the first record's ID, the last ID, and the ROM-relative file.
# The general items file has a reserved slot at index zero.
_ITEM_FILES = (
    (0x0000, 0x0FFF, "118/106.DAT"),
    (0x1000, 0x1FFF, "118/107.DAT"),
    (0x2000, 0x21FF, "118/110.DAT"),
    (0x2200, 0x27FF, "301/115.DAT"),
    (0x2800, 0x3FFF, "118/109.DAT"),
    (0x4000, 0x59FF, "118/108.DAT"),
    (0x5A00, 0x6FFF, "286/73.DAT"),
    (0x7000, 0x73FF, "217/21.DAT"),
    (0x7400, 0x77FF, "288/80.DAT"),
    (0xF000, 0xF1FF, "288/67.DAT"),
    (0xFFFF, 0xFFFF, "174/48.DAT"),
)
_RECORD_SIZE = 0x1400
_PALETTE_OFFSET = 0x2BD
_PALETTE_SIZE = 256 * 4
_ICON_SIDE = 32
_PIXEL_COUNT = _ICON_SIDE ** 2
_UNROTATE = bytes(((byte << 3) & 0xFF) | (byte >> 5) for byte in range(256))

# A bit per possible ID keeps session misses independent of the requested size
# and the EquipViewer LRU, using 8 KiB even when browsing thousands of items.
_missing = bytearray(65536 // 8)
_missing_textures = bytearray(65536 // 8)
_cache_lock = Lock()


def _install_candidates():
    if winreg is not None:
        for region in ("PlayOnlineUS", "PlayOnline", "PlayOnlineEU"):
            key_name = rf"SOFTWARE\{region}\InstallFolder"
            for view in (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY):
                try:
                    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_name, 0, winreg.KEY_READ | view) as key:
                        value, _ = winreg.QueryValueEx(key, "0001")
                except OSError:
                    continue
                if isinstance(value, str) and value:
                    yield Path(os.path.expandvars(value))

    for variable in ("ProgramFiles(x86)", "ProgramFiles", "ProgramW6432"):
        base = os.environ.get(variable)
        if base:
            yield Path(base) / "PlayOnline" / "SquareEnix" / "FINAL FANTASY XI"


@cache
def _find_install() -> Path | None:
    for candidate in _install_candidates():
        try:
            if candidate.is_absolute() and (candidate / "ROM").is_dir():
                return candidate
        except (OSError, ValueError):
            continue
    return None


@cache
def _cache_dir() -> Path:
    return Path(paths.data_dir()) / "item-icons"


def _read_icon(install: Path, item_id: int) -> bytes | None:
    for first, last, filename in _ITEM_FILES:
        if first <= item_id <= last:
            break
    else:
        return None

    with (install / "ROM" / filename).open("rb") as dat:
        dat.seek((item_id - first) * _RECORD_SIZE)
        record = dat.read(_RECORD_SIZE)
    if len(record) != _RECORD_SIZE or int.from_bytes(record[:2].translate(_UNROTATE), "little") != item_id:
        return None

    indices_start = _PALETTE_OFFSET + _PALETTE_SIZE
    palette = bytearray(record[_PALETTE_OFFSET:indices_start].translate(_UNROTATE))
    # FFXI stores alpha on a 0-128 scale. BMP uses 0-255.
    palette[3::4] = bytes(min(2 * alpha, 255) for alpha in palette[3::4])
    colors = [bytes(palette[offset:offset + 4]) for offset in range(0, _PALETTE_SIZE, 4)]
    indices = record[indices_start:indices_start + _PIXEL_COUNT].translate(_UNROTATE)
    pixels = b"".join(colors[index] for index in indices)
    if not any(pixels[3::4]):
        return None

    # BITMAPV4HEADER with explicit BGRA masks preserves the source alpha.
    dib_size = 108
    pixel_offset = 14 + dib_size
    file_header = struct.pack("<2sIHHI", b"BM", pixel_offset + len(pixels), 0, 0, pixel_offset)
    dib = struct.pack(
        "<IiiHHIIiiIIIIIII", dib_size, _ICON_SIDE, _ICON_SIDE, 1, 32, 3, len(pixels),
        0, 0, 0, 0, 0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000, 0x73524742,
    )
    return file_header + dib.ljust(dib_size, b"\0") + pixels


def _write_icon(path: Path, bitmap: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as temporary:
        staged = Path(temporary.name)
        try:
            temporary.write(bitmap)
            temporary.close()
            staged.replace(path)
        finally:
            staged.unlink(missing_ok=True)


def dat_icon_path(item_id: int, *, texture=False) -> Path | None:
    """Resolve a 32px BMP or transparent PNG for a validated item ID."""
    slot, shift = divmod(item_id, 8)
    bit = 1 << shift
    missing = _missing_textures if texture else _missing
    with _cache_lock:
        try:
            extension = "png" if texture else "bmp"
            path = _cache_dir() / f"{item_id}.{extension}"
            if path.is_file():
                return path
            if missing[slot] & bit:
                return None
            install = _find_install()
            if install is not None:
                bitmap = _read_icon(install, item_id)
                if bitmap is not None:
                    if texture:
                        from PIL import Image

                        with Image.open(BytesIO(bitmap)) as image:
                            encoded = BytesIO()
                            image.save(encoded, format="PNG")
                            bitmap = encoded.getvalue()
                    _write_icon(path, bitmap)
                    return path
        except OSError:
            pass
        missing[slot] |= bit
        return None
