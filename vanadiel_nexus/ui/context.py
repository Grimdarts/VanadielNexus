"""Shared app state handed to every page: database, settings, game bridge, Windower folder."""
import os
import re
import subprocess
import time

from PySide6.QtCore import QObject, Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices

from ..bridge.udp import GameBridge
from ..core import overlay_look, paths, small_addons, windower
from ..core.inventory_servers import ServerSnapshots, server_id
from ..core.database import Database
from ..core.jsonfile import read_json, write_json
from ..core.planned_moves import PlannedMoves
from ..core import addon_characters
from ..core.settings import Settings
from .widgets import DataTable


class AppContext(QObject):
    db_changed = Signal()
    windower_changed = Signal(str)
    job_changed = Signal(str)
    zone_changed = Signal(str)
    inventory_changed = Signal()
    app_theme_changed = Signal(str)
    overlay_theme_changed = Signal(str)

    def __init__(self, version: str):
        super().__init__()
        self.version = version
        self.data_dir = paths.data_dir()
        self.settings = Settings(self.data_dir)
        DataTable.store = self.settings  # tables remember the column widths you drag
        self.db = Database(self.data_dir)
        self.addon_chars = addon_characters.Store(self.settings)  # per-character addon choices (P24)
        self.bridge = GameBridge(self)
        self.sync_field_items_settings()
        self.sync_overlay_look()
        self.sync_small_addons()
        self.bridge.inventory_find_requested.connect(self._inventory_find)
        self.windower_dir = windower.find_windower_dir(self.settings.get("windower_dir"), paths.app_dir())
        self.job = self.settings.get("job_filter") or ""
        self.zone_name = ""
        self._snapshot_path = os.path.join(self.data_dir, "inventory_snapshot.json")
        self.inventory_snapshot = read_json(self._snapshot_path) or {}
        # Complete live scans per (character, server); edits require one of these (plan A3).
        self.server_snapshots = ServerSnapshots(os.path.join(self.data_dir, "inventory_servers.json"))
        if not self.inventory_snapshot:
            self._seed_inventory_from_addon_files()
        self.bridge.state_received.connect(self._on_state)
        background = getattr(self.bridge, "background_state", None)
        if background is not None:
            background.connect(self._on_background_state)
        self.planned_moves = PlannedMoves(self.bridge, self.data_dir, self)

    def _seed_inventory_from_addon_files(self) -> None:
        """Older addon versions saved addons/VanadielNexus/data/inventory_<name>.json; reuse them once."""
        folder = os.path.join(self.windower_dir, "addons", windower.ADDON_NAME, "data") if self.windower_dir else ""
        if not os.path.isdir(folder):
            return
        for fn in os.listdir(folder):
            if fn.startswith("inventory_") and fn.endswith(".json"):
                items = read_json(os.path.join(folder, fn))
                if isinstance(items, list) and items:
                    self.inventory_snapshot[fn[len("inventory_"):-len(".json")]] = items
        if self.inventory_snapshot:
            write_json(self._snapshot_path, self.inventory_snapshot)

    # --- persistence ------------------------------------------------------
    def save_db(self) -> None:
        self.db.save()
        self.db_changed.emit()

    def set_windower_dir(self, path: str) -> None:
        self.windower_dir = path
        self.settings.set("windower_dir", path)
        self.windower_changed.emit(path)

    def sync_field_items_settings(self) -> None:
        self.bridge.configure_field_items(self.settings.get("field_items_enabled") is not False,
                                          self.settings.get("field_items_put_back") is not False)

    def sync_overlay_look(self) -> None:
        self.bridge.configure_overlay_look(overlay_look.wire_values(self.settings))
        self.bridge.configure_burst_look(overlay_look.burst_wire_values(self.settings))
        self.sync_small_addons()

    def app_theme_sync_enabled(self) -> bool:
        """Missing app_theme_sync means off (don't add defaults to core/settings.py)."""
        return self.settings.get("app_theme_sync") is True

    def set_app_theme(self, name: str, *, sync_overlay: bool = True) -> str:
        """Switch the desktop theme live, save app_theme, and optionally sync overlay_theme."""
        from PySide6.QtWidgets import QApplication
        from . import theme

        app = QApplication.instance()
        if app is None:
            resolved = name if isinstance(name, str) and name in theme.THEMES else theme.DEFAULT_THEME
        else:
            app.setOverrideCursor(Qt.WaitCursor)   # a few seconds once every page has been opened
            try:
                resolved = theme.switch(app, name)
            finally:
                app.restoreOverrideCursor()
        self.settings.set("app_theme", resolved)
        self.app_theme_changed.emit(resolved)
        if (sync_overlay and self.app_theme_sync_enabled()
                and resolved in overlay_look.themes()
                and overlay_look.read(self.settings)["overlay_theme"] != resolved):
            self.set_overlay_theme(resolved, sync_app=False)
        return resolved

    def set_overlay_theme(self, name: str, *, sync_app: bool = True) -> str:
        """Save overlay_theme through the normal game-sync path and optionally sync app_theme."""
        resolved = name if isinstance(name, str) and name in overlay_look.themes() else "nexus"
        self.settings.set("overlay_theme", resolved)
        self.sync_overlay_look()
        self.overlay_theme_changed.emit(resolved)
        if sync_app and self.app_theme_sync_enabled():
            from . import theme
            if theme.active_name() != resolved or self.settings.get("app_theme") != resolved:
                self.set_app_theme(resolved, sync_overlay=False)
        return resolved

    def set_app_theme_sync(self, enabled: bool) -> None:
        """Toggle sync; ticking makes the app follow overlays' current theme without touching the game."""
        on = bool(enabled)
        self.settings.set("app_theme_sync", on)
        if on:
            current_overlay = overlay_look.read(self.settings)["overlay_theme"]
            self.set_app_theme(current_overlay, sync_overlay=False)

    def sync_small_addons(self) -> None:
        self.bridge.configure_small_addons(small_addons.wire_values(self.settings, overlay_look.themes()))
        if hasattr(self.bridge, "configure_overlay_fonts"):
            self.bridge.configure_overlay_fonts(overlay_look.font_wire_values(self.settings))

    def _inventory_find(self, session, request_id, query) -> None:
        if self.settings.get("find_in_chat") is True:
            addon_lines = 21 if session.state.get("find_max_lines") == 21 else 9
            limit = small_addons.find_result_count(self.settings.get("find_result_count"), addon_lines)
            lines = small_addons.search(self.inventory_snapshot, self.settings.get("inventory_updated") or {},
                                        query, time.time(), limit=limit)
            self.bridge.inventory_find_reply(session, request_id, lines)

    def set_job(self, job: str) -> None:
        if job != self.job:
            self.job = job
            self.settings.set("job_filter", job)
            self.job_changed.emit(job)

    # --- game state -------------------------------------------------------
    def _on_state(self, state: dict) -> None:
        if state.get("main_job"):
            self.set_job(state["main_job"])
        zone = str(state.get("zone_name") or "").strip()
        if zone and zone.casefold() != "unknown" and zone != getattr(self, "zone_name", ""):
            self.zone_name = zone
            self.zone_changed.emit(zone)
        self._record_inventory(state)

    def _on_background_state(self, state: dict) -> None:
        """Another online box (multibox): keep its inventory current without switching the app to it."""
        self._record_inventory(state)

    # A finished scan that suddenly holds less than half of a large saved inventory is most likely the game still
    # loading its bags (2026-12-05: a scan during a game freeze saved 53 of 1234 items). Keep the saved copy until the
    # same smaller count comes back on a later scan, which is what a real big clear-out looks like.
    SHRINK_GUARD_MIN = 100

    def _suspicious_shrink(self, name: str, items: list) -> bool:
        previous = self.inventory_snapshot.get(name)
        suspects = self.__dict__.setdefault("_shrink_suspects", {})
        if not isinstance(previous, list) or len(previous) < self.SHRINK_GUARD_MIN or len(items) * 2 >= len(previous):
            suspects.pop(name, None)
            return False
        if suspects.get(name) == len(items):
            suspects.pop(name, None)
            return False
        suspects[name] = len(items)
        return True

    def _record_inventory(self, state: dict) -> None:
        if (state.get("snapshot_complete") is True
                and isinstance(state.get("inventory"), list) and state.get("player_name")):
            name = state["player_name"]
            if self._suspicious_shrink(name, state["inventory"]):
                return
            # Character names are case-insensitive; keep one authoritative live key.
            for key in list(self.inventory_snapshot):
                if not key.startswith("Imported: ") and key.casefold() == name.casefold() and key != name:
                    del self.inventory_snapshot[key]
            self.inventory_snapshot[name] = state["inventory"]
            write_json(self._snapshot_path, self.inventory_snapshot)
            now = time.time()
            server = server_id(state.get("server"))
            servers = getattr(self, "server_snapshots", None)
            if servers is not None:
                if server is not None:
                    servers.record(name, server, state["inventory"], now)
                servers.set_display(name, server)
            updated = dict(self.settings.get("inventory_updated") or {})
            updated[name] = now
            self.settings.set("inventory_updated", updated)
            self.inventory_changed.emit()

    def snapshot_server(self, character: str):
        """Server ID of the displayed live snapshot for this character, or None ("server unknown")."""
        servers = getattr(self, "server_snapshots", None)
        return servers.display_server(character) if servers is not None else None

    def tracked_names(self) -> dict:
        """{lowercase item name: 'Wishlist' | 'JSE & PREMA'} for everything you're tracking."""
        names = {}
        for w in self.db.data["wishlist"]:
            names[str(w.get("name", "")).lower()] = "Wishlist"
        for items in self.db.data["jse_by_job"].values():
            for it in items:
                names.setdefault(str(it.get("name", "")).lower(), "JSE & PREMA")
        for r in self.db.data["rema_weapons"]:
            names.setdefault(str(r.get("name", "")).lower(), "JSE & PREMA")
        names.pop("", None)
        return names

    def character_inventory(self, character: str) -> list:
        """The last complete game snapshot for this character."""
        if not character:
            return []
        return next((rows for name, rows in self.inventory_snapshot.items()
                     if name.casefold() == character.casefold()), [])

    def all_inventory(self) -> list:
        # A full live snapshot wins over CSV for that character (including empty
        # snapshots). Keep source rows intact so other/unknown characters survive.
        live = {key.casefold() for key in self.inventory_snapshot if not key.startswith("Imported: ")}
        imports = {}
        for source, items in self.inventory_snapshot.items():
            if source.startswith("Imported: "):
                for item in items:
                    char = str(item.get("character") or "").strip().casefold()
                    if char and char != "imported":
                        imports[char] = source
        rows = []
        for source, items in self.inventory_snapshot.items():
            imported = source.startswith("Imported: ")
            for it in items:
                char = str(it.get("character") or source).strip()
                normalized = char.casefold()
                if imported and normalized != "imported" and (
                        normalized in live or imports.get(normalized, source) != source):
                    continue
                rows.append({**it, "character": char})
        return rows

    # --- helpers ----------------------------------------------------------
    @staticmethod
    def open_url(url: str) -> None:
        if url:
            QDesktopServices.openUrl(QUrl(url))

    @staticmethod
    def open_path(path: str) -> None:
        if path and os.path.exists(path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    @staticmethod
    def edit_file(path: str) -> None:
        """Open a script for editing. If the file type's default action is a Lua interpreter (e.g. Lua for
        Windows), 'open' would *run* the player's GearSwap file, so use the 'edit' verb or Notepad instead.
        Raises OSError if nothing could open it."""
        if not path or not os.path.exists(path):
            return
        if os.name == "nt" and _opens_with_interpreter(path):
            try:
                os.startfile(path, "edit")
            except OSError:
                subprocess.Popen(["notepad.exe", path])
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))


_INTERPRETER = re.compile(r"^w?lua(jit)?[\d.]*\.exe$", re.IGNORECASE)


def _opens_with_interpreter(path: str) -> bool:
    """True when Windows' default 'open' program for this file's extension is a Lua interpreter."""
    import ctypes
    ext = os.path.splitext(path)[1]
    if not ext:
        return False
    size = ctypes.c_ulong(1024)
    buf = ctypes.create_unicode_buffer(size.value)
    ASSOCSTR_EXECUTABLE = 2
    try:
        result = ctypes.windll.shlwapi.AssocQueryStringW(0, ASSOCSTR_EXECUTABLE, ext, "open", buf, ctypes.byref(size))
    except (AttributeError, OSError):
        return False
    return result == 0 and bool(_INTERPRETER.match(os.path.basename(buf.value)))
