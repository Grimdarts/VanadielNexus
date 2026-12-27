"""Applies overlay layouts: on Save, when the job changes, and from in-game layout mode (//vn layout).

Moving an addon's window means: unload it, write its settings, load it again. A plain reload isn't
enough because some addons save their old position while unloading. Without the game connected the
files are just written, and the addons pick them up the next time they load.
"""
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from ..core import addon_replacements, overlay_sizes, overlays, small_addons, windower

UNLOAD_SETTLE_MS = 1200
DEFAULT_UI = (1920, 1080)
NEVER_TOGGLED = {"gearswap", "vanadielnexus"}  # Hiding a window must not stop gear swaps or the bridge.


class LayoutManager(QObject):
    changed = Signal()
    message = Signal(str)

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.store = overlays.LayoutStore(ctx.data_dir)
        self._overlays = None
        self._seen = None          # (character, job) the game last reported
        self._applied_shown = {}   # character -> shown map the game is in now
        ctx.bridge.state_received.connect(self._on_state)
        ctx.bridge.layout_message.connect(self._on_layout_message)
        ctx.windower_changed.connect(lambda _p: self.refresh())

    # --- facts ------------------------------------------------------------------------------
    def overlays(self) -> list:
        if self._overlays is None:
            self._overlays = overlays.find_overlays(self.ctx.windower_dir, self.character()) \
                if self.ctx.windower_dir else []
        if small_addons.party_bars_settings(self.ctx.settings)["snap"]:
            return [ov for ov in self._overlays if ov.id != "nexus.party"]
        return list(self._overlays)

    def refresh(self) -> None:
        self._overlays = None
        self.changed.emit()

    def character(self) -> str:
        name = self.ctx.bridge.state.get("player_name")
        if name:
            return name
        saved = self.ctx.settings.get("layout_character")
        if saved:
            return saved
        live = [k for k in self.ctx.inventory_snapshot if not k.startswith("Imported: ")]
        return live[0] if live else ""

    def game_job(self) -> str:
        """The job in game now, or the last one seen (what the addon files were set up for)."""
        if self.ctx.bridge.connected and self.ctx.bridge.state.get("main_job"):
            return self.ctx.bridge.state["main_job"]
        return self.ctx.settings.get("layout_last_job") or ""

    def screen_size(self) -> tuple:
        s = self.ctx.bridge.state
        if s.get("ui_x_res") and s.get("ui_y_res"):
            return int(s["ui_x_res"]), int(s["ui_y_res"])
        saved = self.ctx.settings.get("game_ui_size")
        return tuple(saved) if isinstance(saved, list) and len(saved) == 2 else DEFAULT_UI

    def screen(self) -> overlays.Screen:
        w, h = self.screen_size()
        screen = overlays.Screen(self.overlays(), self.character(), w, h)
        settings = self.ctx.settings

        def scale_for(kind: str) -> float:
            return overlay_sizes.drawn(settings, kind) / 100.0

        if "nexus.target" in screen.sizes:
            s = scale_for("target")
            screen.sizes["nexus.target"] = (int(390 * s), int(151 * s))
        if "nexus.skillchain" in screen.sizes:
            s = scale_for("skillchain")
            screen.sizes["nexus.skillchain"] = (int(460 * s), int(227 * s))
        if "nexus.info" in screen.sizes:
            s = scale_for("info")
            readings = [settings.get(key) is True for key in small_addons.INFO_READINGS]
            width, height = small_addons.info_size(settings.get("info_look"), readings if any(readings) else (True,) * 3)
            screen.sizes["nexus.info"] = (int(width * s), int(height * s))
        if "nexus.player" in screen.sizes:
            s = scale_for("player")
            screen.sizes["nexus.player"] = (int(472 * s), int(50 * s))
        if "nexus.party" in screen.sizes:
            design = small_addons.party_bars_settings(settings)
            if not design["snap"] and design["layout"] != "numbers":
                s = scale_for("party")
                wide = design["layout"] == "wide"
                base_w = (253 if design["style"] == "tactician" else 247) if wide else 148
                screen.sizes["nexus.party"] = (int(base_w * s), int(137 * s))
        if "nexus.g13" in screen.sizes:
            _, size = self._g13_layout(self.character())
            flat = settings.get("g13_overlay_look") == "flat"
            g13_scale = scale_for("g13") * size / 7
            screen.sizes["nexus.g13"] = (
                int((526 if flat else 568) * g13_scale),
                int((208 if flat else 240) * g13_scale),
            )
        return screen

    def _g13_layout(self, char):
        if self.ctx.windower_dir and char.isascii() and char.isalpha():
            profiles = Path(self.ctx.windower_dir) / "addons/GearSwap/data/PlayerProfiles"
            try:
                matches = list(profiles.glob(f"*/.live/g13-overlay-*-{char.lower()}.layout"))
                if len(matches) == 1:
                    x, y, size = map(int, matches[0].read_text(encoding="ascii").split())
                    if abs(x) <= 32767 and abs(y) <= 32767 and 7 <= size <= 14:
                        return [x, y], size
            except (OSError, ValueError):
                pass
        return [20, 220], 7

    def toggleable(self, addon: str) -> bool:
        return addon.lower() not in NEVER_TOGGLED

    def replaced(self, addon: str) -> bool:
        """A switched-on Nexus feature does this addon's job, so no layout loads it."""
        return addon_replacements.replacement(self.ctx.settings, addon) is not None

    def stop_showing(self, addon: str) -> int:
        """The addon no longer starts with the game: hide it in every saved layout too (I41)."""
        changed = self.store.stop_showing(addon)
        for shown in self._applied_shown.values():
            for key in [k for k in shown if k.lower() == addon.lower()]:
                shown[key] = False
        if changed:
            self.changed.emit()
        return changed

    def current_positions(self) -> dict:
        boxes = self.overlays()
        positions = overlays.read_all(boxes, self.character())
        if "nexus.party" not in positions and any(box.id == "nexus.party" for box in boxes):
            width, height = self.screen_size()
            design = small_addons.party_bars_settings(self.ctx.settings)
            positions["nexus.party"] = ([24, 115] if design["layout"] != "numbers"
                                        else [max(0, width - 136), max(0, height - 390)])
        if "nexus.g13" not in positions and any(box.id == "nexus.g13" for box in boxes):
            positions["nexus.g13"], _ = self._g13_layout(self.character())
        return positions

    # --- layouts ----------------------------------------------------------------------------
    def ensure_default(self, char: str) -> None:
        """First use: Default is what's on screen now, shown = what starts with the game."""
        if not char or self.store.has(char, overlays.DEFAULT):
            return
        startup = windower.autoloads(self.ctx.windower_dir)["addons"] if self.ctx.windower_dir else set()
        shown = {ov.addon: ov.addon.lower() in startup for ov in self.overlays() if self.toggleable(ov.addon)}
        self.store.put(char, overlays.DEFAULT, {"positions": self.current_positions(), "shown": shown})

    def layout_for(self, job: str) -> dict:
        char = self.character()
        self.ensure_default(char)
        layout = self.store.get(char, job or overlays.DEFAULT)
        # Windows the layout has never seen (a new addon) stay where they are.
        for oid, pos in self.current_positions().items():
            layout["positions"].setdefault(oid, pos)
        return layout

    def save_layout(self, job: str, layout: dict) -> None:
        """Save a job's layout; if that's the layout the game is using now, move the windows."""
        char = self.character()
        before = self._applied_shown.get(char) or self.layout_for(self.game_job())["shown"]
        self.store.put(char, job or overlays.DEFAULT, layout)
        self.changed.emit()
        active = self.game_job()
        if not active or job == active or (job == overlays.DEFAULT and not self.store.has(char, active)):
            self.apply(self.layout_for(active), before, backup=True)

    # --- applying ---------------------------------------------------------------------------
    def apply(self, layout: dict, before_shown: dict, backup: bool = False) -> dict:
        char = self.character()
        plan = overlays.plan_switch(self.current_positions(), layout["positions"],
                                    before_shown, layout["shown"], self.overlays())
        # Older or hand-edited layouts must never cycle the bridge or GearSwap.
        for action in ("load", "unload", "reload"):
            plan[action] = [addon for addon in plan[action] if self.toggleable(addon)]
        # A layout saved before a Nexus feature took over must not load the old addon back in (I41).
        replaced = [a for a in plan["load"] + plan["reload"] if self.replaced(a)]
        for action in ("load", "reload"):
            plan[action] = [addon for addon in plan[action] if addon not in replaced]
        self._applied_shown[char] = dict(layout["shown"])
        if not (plan["write"] or plan["load"] or plan["unload"]):
            return plan
        commands = {ov.addon: ov.reload for ov in self.overlays() if ov.reload}
        # Addons layouts never show or hide (GearSwap) have no 'shown' entry, so plan_switch can't tell
        # they're loaded. They always are; one with its own reload command still needs it after a move.
        addon_of = {ov.id: ov.addon for ov in self.overlays()}
        for addon in sorted({addon_of[oid] for oid in plan["write"]}):
            if addon in commands and not self.toggleable(addon) and addon not in plan["reload"]:
                plan["reload"].append(addon)
        bridge = self.ctx.bridge
        if not bridge.connected:
            overlays.write_positions(self.overlays(), char, plan["write"], backup=backup)
            self.message.emit("Layout saved. Addons pick it up the next time they load.")
            return plan
        cycle = [a for a in plan["reload"] if a not in commands]
        for addon in plan["unload"] + cycle:
            bridge.addon("unload", addon)

        def finish():
            overlays.write_positions(self.overlays(), char, plan["write"], backup=backup)
            for addon in plan["load"] + cycle:
                bridge.addon("load", addon)
            for addon in plan["reload"]:
                if addon in commands:
                    bridge.send(f"CMD|{commands[addon]}")
            moved = len(plan["write"])
            self.message.emit(f"Layout applied: {moved} window{'s' if moved != 1 else ''} moved.")
        if plan["unload"] or cycle:
            QTimer.singleShot(UNLOAD_SETTLE_MS, finish)
        else:
            finish()
        return plan

    def _on_state(self, state: dict) -> None:
        char, job = state.get("player_name", ""), state.get("main_job", "")
        if state.get("ui_x_res") and state.get("ui_y_res"):
            self.ctx.settings.set("game_ui_size", [int(state["ui_x_res"]), int(state["ui_y_res"])])
        if not char or not job:
            return
        self.ctx.settings.set("layout_character", char)
        self.ctx.settings.set("layout_last_job", job)
        previous, self._seen = self._seen, (char, job)
        if previous is None or previous == (char, job):
            return  # first word from the game: leave windows where they are
        if previous[0] != char:
            self.refresh()
            return
        if self.ctx.settings.get("layout_switch_with_job") is False:
            return
        before = self._applied_shown.get(char) or self.layout_for(previous[1])["shown"]
        self.apply(self.layout_for(job), before)
        self.changed.emit()

    # --- in-game layout mode ----------------------------------------------------------------
    def _on_layout_message(self, payload: dict) -> None:
        if payload.get("type") == "LAYOUT_REQUEST":
            self.send_frames()
        elif payload.get("type") == "LAYOUT_RESULT" and isinstance(payload.get("positions"), dict):
            self.take_screen_positions(payload["positions"])
        elif payload.get("type") == "LAYOUT_DRAGGED" and isinstance(payload.get("positions"), dict):
            self.remember_drag(payload["positions"])

    def remember_drag(self, screen_positions: dict) -> None:
        """A Nexus box was dragged in game. The addon already moved it, so only the saved layout changes:
        this job's own layout if it has one, otherwise Default. No other window moves."""
        char = self.character()
        if not char:
            return
        self.ensure_default(char)
        job = self.game_job()
        name = job if job and self.store.has(char, job) else overlays.DEFAULT
        layout = self.store.get(char, name)
        scr = self.screen()
        for oid, xy in screen_positions.items():
            if oid in scr.by_id and oid.startswith("nexus.") and isinstance(xy, list) and len(xy) == 2 \
                    and all(type(v) in (int, float) for v in xy):
                layout["positions"][oid] = scr.from_screen(oid, xy, layout["positions"])
        self.store.put(char, name, layout)
        self.changed.emit()

    def send_frames(self) -> None:
        job = self.game_job()
        layout = self.layout_for(job)
        scr = self.screen()
        frames = []
        for ov in self.overlays():
            raw = layout["positions"].get(ov.id)
            if raw is None or layout["shown"].get(ov.addon) is False:
                continue
            x, y = scr.to_screen(ov.id, raw, layout["positions"])
            w, h = scr.sizes[ov.id]
            frames.append((ov.id, x, y, w, h, ov.label))
        self.ctx.bridge.show_layout(frames)

    def take_screen_positions(self, screen_positions: dict) -> None:
        job = self.game_job()
        layout = self.layout_for(job)
        scr = self.screen()
        positions = dict(layout["positions"])
        # Leaders first, so windows that follow another (pet bar under xivbar) convert against its new spot.
        order = sorted(screen_positions, key=lambda oid: bool(getattr(scr.by_id.get(oid), "follows", "")))
        for oid in order:
            xy = screen_positions[oid]
            if oid in scr.by_id and isinstance(xy, list) and len(xy) == 2 \
                    and all(isinstance(v, (int, float)) for v in xy):
                positions[oid] = scr.from_screen(oid, xy, positions)
        layout["positions"] = positions
        self.save_layout(job or overlays.DEFAULT, layout)
