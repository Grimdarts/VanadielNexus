"""Inspect and disable Itemizer's saved AutoItems without toggling it in game."""
import os
import tempfile
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree as ET

from .addon_settings import SettingsFile


def _settings_path(windower_dir: str) -> Path:
    return Path(windower_dir) / "addons" / "itemizer" / "data" / "settings.xml"


def _auto_items_on(settings: SettingsFile) -> bool:
    # Itemizer inherits true from its Lua defaults if <global> omits AutoItems.
    global_value = settings.root.findtext("global/AutoItems", "true")
    return (global_value.strip().lower() == "true"
            or any((node.text or "").strip().lower() == "true"
                   for node in settings.root.findall("*/AutoItems")))


def auto_items_on(windower_dir: str) -> bool:
    if windower_dir:
        try:
            return _auto_items_on(SettingsFile(str(_settings_path(windower_dir))))
        except (OSError, ET.ParseError):
            pass
    return False


def disable_auto_items(windower_dir: str) -> Path | None:
    """Re-read immediately before the edit and return the backup, if a change was needed."""
    if not windower_dir:
        return None
    path = _settings_path(windower_dir)
    try:
        original = path.read_bytes()
    except FileNotFoundError:
        return None
    settings = SettingsFile(str(path))
    if not _auto_items_on(settings):
        return None
    root = settings.root
    global_section = root.find("global")
    if global_section is None:
        global_section = ET.SubElement(root, "global")
    if global_section.find("AutoItems") is None:
        ET.SubElement(global_section, "AutoItems").text = "false"
    for node in root.findall("*/AutoItems"):
        if (node.text or "").strip().lower() == "true":
            node.text = "false"
    updated = settings.render().encode("utf-8")

    # Players have no fixed backup folder: keep the copy beside the file, like every other Nexus settings edit.
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup = path.with_name(f"{path.name}.{stamp}.bak")
    n = 2
    while backup.exists():
        backup = path.with_name(f"{path.name}.{stamp}-{n}.bak")
        n += 1
    with backup.open("xb") as saved:
        saved.write(original)

    with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as staged:
        staged_path = Path(staged.name)
        try:
            staged.write(updated)
            staged.close()
            if path.read_bytes() != original:
                raise OSError("Itemizer settings changed. Open Settings and try again.")
            os.replace(staged_path, path)
        finally:
            staged.close()
            staged_path.unlink(missing_ok=True)
    return backup
