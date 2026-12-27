"""Resolve item icons from EquipViewer or the player's installed FFXI data."""

from functools import lru_cache
from pathlib import Path

from .item_icon_dat import dat_icon_path


_SIZES = (16, 32, 48, 64)


def icon_path(windower_dir: str | Path, item_id: int, size: int) -> Path | None:
    """Return a PNG or BMP path for the requested size, or None if unavailable.

    Pass the detected Windower root from AppContext.windower_dir. The caller
    loads the image and scales it to the desired size when necessary.
    """
    if type(item_id) is not int or not 1 <= item_id <= 65535:
        return None
    if type(size) is not int or size <= 0:
        return None

    folder_size = next((available for available in _SIZES if available >= size), None)
    if windower_dir:
        path = _find_icon(Path(windower_dir), item_id, folder_size)
        if path is not None:
            return path
    return dat_icon_path(item_id)


@lru_cache(maxsize=256)
def _find_icon(root: Path, item_id: int, folder_size: int | None) -> Path | None:
    icons = root / "addons" / "equipviewer" / "icons"
    filename = f"{item_id}.png"
    fallback = icons / filename
    candidates = (icons / str(folder_size) / filename, fallback) if folder_size else (fallback,)
    # EquipViewer pulls icons its pack lacks (newer gear) out of the game files as <id>.bmp (owner 2026-12-18).
    candidates += (icons / f"{item_id}.bmp",)
    for path in candidates:
        try:
            if path.is_file():
                return path
        except OSError:
            continue
    return None
