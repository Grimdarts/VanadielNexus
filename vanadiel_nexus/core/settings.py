"""App settings (data/settings.json): Windower folder, window placement, text size, last page."""
import os

from . import overlay_sizes
from .jsonfile import read_json, write_json

DEFAULTS = {
    "windower_dir": "",
    "window_geometry": "",   # Qt saveGeometry() as hex
    "text_scale": 1.0,       # 0.9 - 1.3
    "last_page": "gear",
    "job_filter": "",
    "setup_dismissed": False,
    "my_addons_dir": "",
    "inventory_updated": {},
    "addon_sources": {},       # addon name (lowercase) -> GitHub source for third-party addons  # character -> unix time of the last bag scan from the game
    "wiki_site": "bgwiki",     # site double-click and "Open wiki" use: a key from wiki.SITES
    "guide_picks": {},         # job -> {"purpose", "target", "set" (guide set id)} last chosen on Guide upgrades
}


class Settings:
    def __init__(self, data_dir: str):
        self.path = os.path.join(data_dir, "settings.json")
        stored = read_json(self.path)
        self._values = dict(DEFAULTS)
        if isinstance(stored, dict):
            self._values.update(stored)
            converted = overlay_sizes.convert(stored)
            if converted:
                self._values.update(converted)
                try:
                    write_json(self.path, self._values)
                except OSError:
                    pass  # The converted settings still apply for this run.
        else:
            self._values[overlay_sizes.UNITS_KEY] = overlay_sizes.UNITS

    def get(self, key: str):
        return self._values.get(key, DEFAULTS.get(key))

    def set(self, key: str, value) -> None:
        if self._values.get(key) == value:
            return
        self._values[key] = value
        write_json(self.path, self._values)
