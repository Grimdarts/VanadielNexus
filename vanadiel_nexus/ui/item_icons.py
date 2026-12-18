"""GUI-thread QPixmap/QIcon loader backed by core.item_icons (EquipViewer icons)."""

from collections import OrderedDict

from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon, QPixmap

from ..core.item_icons import icon_path

_MAX_CACHE = 256
_PIXMAP_CACHE: OrderedDict[tuple[str, int, int], QPixmap | None] = OrderedDict()


def clear_cache() -> None:
    """Clear the in-memory QPixmap cache (e.g. in tests or when Windower root changes)."""
    _PIXMAP_CACHE.clear()


def item_pixmap(windower_dir: str, item_id: int | None, size: int = 32) -> QPixmap | None:
    """Load an EquipViewer PNG as a QPixmap on the GUI thread, scaling only when needed.

    Returns None when no icon file exists, inputs are invalid, or Qt cannot decode the file.
    """
    if not windower_dir or type(item_id) is not int or type(size) is not int or size <= 0:
        return None
    root_key = str(windower_dir)
    key = (root_key, item_id, size)
    if key in _PIXMAP_CACHE:
        _PIXMAP_CACHE.move_to_end(key)
        return _PIXMAP_CACHE[key]

    path = icon_path(root_key, item_id, size=size)
    pm: QPixmap | None = None
    if path is not None:
        loaded = QPixmap(str(path))
        if not loaded.isNull():
            if loaded.width() != size or loaded.height() != size:
                loaded = loaded.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation)
            pm = loaded

    _PIXMAP_CACHE[key] = pm
    if len(_PIXMAP_CACHE) > _MAX_CACHE:
        _PIXMAP_CACHE.popitem(last=False)
    return pm


def item_icon(windower_dir: str, item_id: int | None, size: int = 24) -> QIcon | None:
    """Return a QIcon for item_id at `size` px, or None when no EquipViewer icon is available."""
    pm = item_pixmap(windower_dir, item_id, size=size)
    return QIcon(pm) if pm is not None else None
