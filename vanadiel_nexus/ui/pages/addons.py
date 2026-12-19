"""Addons & Plugins: Nexus Addons (with live previews & per-character loading) and Windower Addons."""
import os
from types import SimpleNamespace

from PySide6.QtCore import QObject, QRunnable, Qt, QThreadPool, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QHBoxLayout, QInputDialog, QLineEdit, QMenu, QScrollArea,
    QSlider, QStackedWidget, QTabBar, QVBoxLayout, QWidget,
)

from ...core import addon_info, addon_replacements, addon_updates, overlay_look, small_addons, windower
from .. import theme, widgets
from ..addon_bar import (
    OVERLAY_FONTS, AddonBar, BurstGlowPreview, InfoLinePreview, LiveOverlayStage,
    PartyBarsPreview, PerCharacterRow, PlayerBarsPreview, SettingRow, SharedOverlayDefaultsStrip,
    SkillchainPreview, TargetPreview,
)
from ..addon_settings_dialog import AddonSettingsDialog, AddonSettingsEditorWidget
from ..widgets import Column, DataTable
from .base import Page


UPDATE_LABELS = {"up_to_date": "Up to date", "update_available": "Update available",
                 "no_source": "—", "error": "Check failed"}


class _ScanSignals(QObject):
    done = Signal(dict)


class _Scan(QRunnable):
    def __init__(self, addons, sources):
        super().__init__()
        self.addons, self.sources = addons, sources
        self.signals = _ScanSignals()

    def run(self):
        self.signals.done.emit(addon_updates.scan(self.addons, self.sources))


class AddonsPage(Page):
    title = "Addons & Plugins"
    key = "addons"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.updates = {}
        self._nexus_bars: dict[str, AddonBar] = {}
        self._nexus_char_rows: list[PerCharacterRow] = []
        self._windower_bars: dict[str, tuple[dict, AddonBar, PerCharacterRow]] = {}
        self._last_burst_style = "veil"

        # Top tab bar: Nexus Addons | Windower Addons (My Addons removed per P19)
        self.tabs = QTabBar()
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        self.tabs.addTab("Nexus Addons")
        self.tabs.addTab("Windower Addons")
        self.bar_hint = widgets.label("Click any addon bar to open or close its settings. All closed by default.", "Caption")
        self.layout_.addLayout(widgets.hbox(self.tabs, None, self.bar_hint))

        self.views = QStackedWidget()
        self.nexus_view = self._build_nexus_view()
        self.windower_view = self._build_windower_view()
        self.views.addWidget(self.nexus_view)
        self.views.addWidget(self.windower_view)
        self.tabs.currentChanged.connect(self._switch_view)
        self.layout_.addWidget(self.views, 1)

        ctx.windower_changed.connect(lambda _p: self.refresh())
        ctx.bridge.connection_changed.connect(lambda _c: self._on_connection_changed())
        self.refresh()

    # --- Helpers for Nexus overlay controls ---------------------------------

    def _effective_theme(self, override_key: str) -> dict:
        values = overlay_look.read(self.ctx.settings)
        themes = overlay_look.themes()
        selected = self.ctx.settings.get(override_key) or "global"
        if selected == "global" or selected not in themes:
            selected = values["overlay_theme"]
        return themes.get(selected, themes["nexus"])

    def _effective_font(self, override_key: str) -> str:
        selected = self.ctx.settings.get(override_key) or "global"
        if selected == "global":
            return self.ctx.settings.get("overlay_font") or OVERLAY_FONTS[0]
        return selected

    def _theme_combo(self, key: str, label: str, save_fn, *, include_materials: bool = False) -> QComboBox:
        combo = QComboBox()
        combo.setAccessibleName(label)
        combo.addItem("Follow app default", "global")
        for tkey, look in overlay_look.themes().items():
            combo.addItem(look["name"], tkey)
        if include_materials:
            for mkey, mlabel in small_addons.BAR_MATERIALS.items():
                combo.addItem(mlabel, mkey)
        current = self.ctx.settings.get(key) or "global"
        combo.setCurrentIndex(max(0, combo.findData(current)))
        combo.currentIndexChanged.connect(lambda _i: save_fn(key, combo.currentData()))
        return combo

    def _font_combo(self, key: str, label: str, save_fn) -> QComboBox:
        combo = QComboBox()
        combo.setAccessibleName(label)
        combo.addItem("Follow app default", "global")
        for font_name in OVERLAY_FONTS:
            combo.addItem(font_name, font_name)
        current = self.ctx.settings.get(key) or "global"
        combo.setCurrentIndex(max(0, combo.findData(current)))
        combo.currentIndexChanged.connect(lambda _i: save_fn(key, combo.currentData()))
        return combo

    def _size_slider(self, key: str, lo: int, hi: int, default: int, save_fn) -> tuple[QSlider, QWidget]:
        raw = self.ctx.settings.get(key)
        val = int(raw) if isinstance(raw, (int, float)) else default
        val = max(lo, min(hi, val))
        host = QWidget()
        host.setStyleSheet("background: transparent;")
        slider = QSlider(Qt.Horizontal)
        slider.setRange(lo, hi)
        slider.setValue(val)
        slider.setMinimumWidth(140)
        readout = widgets.label(f"{val}%", "Caption")
        readout.setFixedWidth(42)
        readout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        def on_change(v: int):
            readout.setText(f"{v}%")
            save_fn(key, v)

        slider.valueChanged.connect(on_change)
        slider.readout = readout   # kept in step when another control moves the same setting (F21)
        lay = QHBoxLayout(host)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(slider, 1)
        lay.addWidget(readout)
        return slider, host

    def _choice_combo(self, key: str, label: str, choices: dict, current: str, save_fn) -> QComboBox:
        combo = QComboBox()
        combo.setAccessibleName(label)
        for val, name in choices.items():
            combo.addItem(name, val)
        combo.setCurrentIndex(max(0, combo.findData(current)))
        combo.currentIndexChanged.connect(lambda _i: save_fn(key, combo.currentData()))
        return combo

    def _save_overlay(self, key: str, value) -> None:
        self.ctx.settings.set(key, value)
        if key == "enemy_overlay_look":
            self._refresh_enemy_theme_combo()
        if hasattr(self.ctx, "sync_overlay_look"):
            self.ctx.sync_overlay_look()
        self._refresh_all_previews()

    def _save_small(self, key: str, value) -> None:
        self.ctx.settings.set(key, value)
        if key == "player_bars_look":
            self._refresh_player_theme_combo()
            self._refresh_enemy_theme_combo()
        if hasattr(self.ctx, "sync_small_addons"):
            self.ctx.sync_small_addons()
        self._refresh_all_previews()

    def _reload_nexus(self) -> None:
        self.ctx.bridge.addon("reload", windower.ADDON_NAME)
        self.status("Reloading VanadielNexus in game.")

    def _open_layout(self) -> None:
        win = self.window()
        if hasattr(win, "show_page"):
            win.show_page("layout")

    def _open_g13_overlay(self) -> None:
        win = self.window()
        if hasattr(win, "show_page"):
            win.show_page("g13")
            g13_page = next((p for p in getattr(win, "pages", ()) if getattr(p, "key", "") == "g13"), None)
            if g13_page is not None and hasattr(g13_page, "show_overlay_tab"):
                g13_page.show_overlay_tab()

    # --- Tab 0: Nexus Addons ------------------------------------------------

    def _build_nexus_view(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")

        container = QWidget()
        lay = QVBoxLayout(container)
        lay.setContentsMargins(0, 4, 4, 16)
        lay.setSpacing(10)

        # Look B folded Shared Overlay Defaults strip (closed by default)
        self.defaults_strip = SharedOverlayDefaultsStrip(self.ctx)
        self.defaults_strip.changed.connect(self._refresh_all_previews)
        lay.addWidget(self.defaults_strip)

        values = overlay_look.read(self.ctx.settings)
        burst = overlay_look.burst_options(self.ctx.settings)
        if burst["burst_glow"] != "off":
            self._last_burst_style = burst["burst_glow"]

        # 1. Enemy Target Bar
        target_bar = AddonBar(
            "Enemy Target Bar",
            "Shows target HP, level, and claim status in a clean, movable bar.",
            kind_label="Overlay", kind_tone="accent",
            checked=values["enemy_target_bar"],
            on_check=lambda on: (self._save_overlay("enemy_target_bar", on), target_bar.set_running_state(on)),
            on_reload=self._reload_nexus,
        )
        t_left = QWidget()
        t_left.setStyleSheet("background: transparent;")
        tl = QVBoxLayout(t_left)
        tl.setContentsMargins(0, 0, 0, 0)
        tl.setSpacing(0)
        self._target_size_slider, t_size_box = self._size_slider(
            "overlay_text_size", 80, 150, values["overlay_text_size"], self._save_overlay)
        tl.addWidget(SettingRow("Overlay size", "Scales the target bar width, height, and text in game.", t_size_box))
        self._target_look = self._choice_combo(
            "enemy_overlay_look", "Target bar style", overlay_look.ENEMY_LOOKS,
            values["enemy_overlay_look"], self._save_overlay,
        )
        tl.addWidget(SettingRow("Bar style", "Visual family for the enemy bar (or follow your Player bar). "
                                 "The Aether Crystal, Forged Brass and Carved Runestone materials need Framed.",
                                 self._target_look))
        self._target_theme = QComboBox()
        self._target_theme.setAccessibleName("Target bar theme")
        self._refresh_enemy_theme_combo()
        self._target_theme.currentIndexChanged.connect(
            lambda _i: self._save_overlay("enemy_overlay_theme", self._target_theme.currentData()))
        tl.addWidget(SettingRow("Theme", "Follow the app default, pick a theme, or pick a material for Framed.", self._target_theme))
        self._target_font = self._font_combo("enemy_overlay_font", "Target bar font", self._save_overlay)
        tl.addWidget(SettingRow("Font", "Follow the app default or pick a font just for this bar.", self._target_font))

        self._target_box_cb = QCheckBox()
        self._target_box_cb.setAccessibleName("Show box behind enemy bar")
        self._target_box_cb.setChecked(values["enemy_overlay_box"])
        self._target_box_cb.toggled.connect(lambda on: self._save_overlay("enemy_overlay_box", on))
        tl.addWidget(SettingRow(
            "Show box behind enemy bar",
            "Turn off to place the text, bars, and status icons straight on the game view.",
            self._target_box_cb,
        ))

        self._target_always_red_cb = QCheckBox()
        self._target_always_red_cb.setAccessibleName("Enemy bar health always red")
        self._target_always_red_cb.setChecked(values["enemy_hp_always_red"])
        self._target_always_red_cb.toggled.connect(lambda on: self._save_overlay("enemy_hp_always_red", on))
        tl.addWidget(SettingRow(
            "Enemy bar health always red",
            "Keep the enemy HP fill solid red at any health instead of shifting green → gold → crimson.",
            self._target_always_red_cb,
        ))

        self._quiet_cb = QCheckBox()
        self._quiet_cb.setChecked(values["enemy_quiet_check"])
        self._quiet_cb.toggled.connect(lambda on: self._save_overlay("enemy_quiet_check", on))
        tl.addWidget(SettingRow("Quietly check enemy levels", "Reads target level without printing a /check line to chat.", self._quiet_cb))

        self._everyone_cb = QCheckBox()
        self._everyone_cb.setChecked(values["target_bar_everyone"])
        self._everyone_cb.toggled.connect(lambda on: self._save_overlay("target_bar_everyone", on))
        tl.addWidget(SettingRow("Show on players and NPCs too", "Turn off to show the target bar only on enemies.", self._everyone_cb))

        self._hide_menus_cb = QCheckBox()
        self._hide_menus_cb.setChecked(values["target_bar_hide_in_menus"])
        self._hide_menus_cb.toggled.connect(lambda on: self._save_overlay("target_bar_hide_in_menus", on))
        tl.addWidget(SettingRow("Hide while a game menu is open", "Clears the bar during equipment, macro, or map menus.", self._hide_menus_cb))

        t_chars = PerCharacterRow(self.ctx, "nexus.enemy_target_bar")
        self._nexus_char_rows.append(t_chars)
        tl.addWidget(t_chars)

        self._target_preview = TargetPreview()
        self._target_stage = LiveOverlayStage(self._target_preview, on_place_in_layout=self._open_layout)
        target_bar.set_split_body(t_left, self._target_stage)
        self._nexus_bars["enemy_target_bar"] = target_bar
        lay.addWidget(target_bar)

        # 2. Skillchain Box
        sc_bar = AddonBar(
            "Skillchain Box",
            "Tracks open skillchain windows, burst elements, and next chain steps.",
            kind_label="Overlay", kind_tone="accent",
            checked=values["skillchain_box"],
            on_check=lambda on: (self._save_overlay("skillchain_box", on), sc_bar.set_running_state(on)),
            on_reload=self._reload_nexus,
        )
        sc_left = QWidget()
        sc_left.setStyleSheet("background: transparent;")
        scl = QVBoxLayout(sc_left)
        scl.setContentsMargins(0, 0, 0, 0)
        scl.setSpacing(0)
        self._sc_size_slider, sc_size_box = self._size_slider(
            "skillchain_box_size", 50, 150, values["skillchain_box_size"], self._save_overlay)
        scl.addWidget(SettingRow("Overlay size", "Scales the skillchain box size in game (50% to 150%).", sc_size_box))
        self._sc_theme = self._theme_combo("skillchain_overlay_theme", "Skillchain box theme", self._save_overlay)
        scl.addWidget(SettingRow("Theme", "Follow the app default or pick a custom theme for this box.", self._sc_theme))
        self._sc_font = self._font_combo("skillchain_overlay_font", "Skillchain box font", self._save_overlay)
        scl.addWidget(SettingRow("Font", "Follow the app default or pick a font for this box.", self._sc_font))
        sc_chars = PerCharacterRow(self.ctx, "nexus.skillchain_box")
        self._nexus_char_rows.append(sc_chars)
        scl.addWidget(sc_chars)

        self._sc_preview = SkillchainPreview()
        self._sc_stage = LiveOverlayStage(self._sc_preview, on_place_in_layout=self._open_layout)
        sc_bar.set_split_body(sc_left, self._sc_stage)
        self._nexus_bars["skillchain_box"] = sc_bar
        lay.addWidget(sc_bar)

        # 3. Burst Glow
        burst_on = burst["burst_glow"] != "off"
        burst_bar = AddonBar(
            "Burst Glow",
            "Highlights your screen edges with an elemental glow during magic burst windows.",
            kind_label="Overlay", kind_tone="accent",
            checked=burst_on,
            on_check=self._toggle_burst_bar,
            on_reload=self._reload_nexus,
        )
        b_left = QWidget()
        b_left.setStyleSheet("background: transparent;")
        bl = QVBoxLayout(b_left)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(0)
        self._burst_glow = self._choice_combo("burst_glow", "Burst glow style", overlay_look.BURST_LOOKS,
                                              burst["burst_glow"], self._on_burst_look_changed)
        bl.addWidget(SettingRow("Glow style", "Visual pattern shown around the screen during a magic burst window.", self._burst_glow))
        self._burst_glow_size = self._choice_combo("burst_glow_size", "Burst glow size", overlay_look.BURST_SIZES,
                                                   burst["burst_glow_size"], self._save_overlay)
        bl.addWidget(SettingRow("Glow size", "Thickness of the elemental border around the game window.", self._burst_glow_size))
        self._burst_motion = QCheckBox()
        self._burst_motion.setChecked(burst["burst_motion"])
        self._burst_motion.toggled.connect(lambda on: self._save_overlay("burst_motion", on))
        bl.addWidget(SettingRow("Moving glow", "Animates the glow along the screen edges while active.", self._burst_motion))
        self._burst_sound = QCheckBox()
        self._burst_sound.setChecked(burst["burst_sound"])
        self._burst_sound.toggled.connect(lambda on: self._save_overlay("burst_sound", on))
        bl.addWidget(SettingRow("BURST sound", "Plays an audio cue when a magic burst window opens.", self._burst_sound))
        self._go_sound = QCheckBox()
        self._go_sound.setChecked(burst["go_sound"])
        self._go_sound.toggled.connect(lambda on: self._save_overlay("go_sound", on))
        bl.addWidget(SettingRow("GO! sound", "Plays a cue when it is time to close the next skillchain step.", self._go_sound))
        b_chars = PerCharacterRow(self.ctx, "nexus.burst_glow")
        self._nexus_char_rows.append(b_chars)
        bl.addWidget(b_chars)

        self._burst_preview = BurstGlowPreview()
        self._burst_stage = LiveOverlayStage(self._burst_preview)
        burst_bar.set_split_body(b_left, self._burst_stage)
        self._nexus_bars["burst_glow"] = burst_bar
        lay.addWidget(burst_bar)

        # 4. Info Line
        info_on = self.ctx.settings.get("info_line") is True
        info_bar = AddonBar(
            "Info Line",
            "Compact strip for time in zone, movement speed, and distance/height to target.",
            kind_label="Overlay", kind_tone="accent",
            checked=info_on,
            on_check=lambda on: (self._save_small("info_line", on), info_bar.set_running_state(on)),
            on_reload=self._reload_nexus,
        )
        i_left = QWidget()
        i_left.setStyleSheet("background: transparent;")
        il = QVBoxLayout(i_left)
        il.setContentsMargins(0, 0, 0, 0)
        il.setSpacing(0)
        self._info_size_slider, i_size_box = self._size_slider("info_line_size", 70, 150, 100, self._save_small)
        il.addWidget(SettingRow("Overlay size", "Scales the info line boxes and text in game.", i_size_box))
        self._info_look = self._choice_combo("info_look", "Info line look", small_addons.INFO_LOOKS,
                                             small_addons.info_look(self.ctx.settings.get("info_look")), self._save_small)
        il.addWidget(SettingRow("Style", "Show separate icon boxes or a single thin strip.", self._info_look))
        self._info_theme = self._theme_combo("info_theme", "Info line theme", self._save_small)
        il.addWidget(SettingRow("Theme", "Follow the app default or pick a custom theme.", self._info_theme))
        self._info_font = self._font_combo("info_font", "Info line font", self._save_small)
        il.addWidget(SettingRow("Font", "Follow the app default or pick a custom font.", self._info_font))

        self._info_zone = QCheckBox()
        self._info_zone.setChecked(self.ctx.settings.get("info_zone_time") is True)
        self._info_zone.toggled.connect(lambda on: self._save_small("info_zone_time", on))
        il.addWidget(SettingRow("Time in zone", "Shows how long you have been in the current area.", self._info_zone))

        self._info_speed = QCheckBox()
        self._info_speed.setChecked(self.ctx.settings.get("info_speed") is True)
        self._info_speed.toggled.connect(lambda on: self._save_small("info_speed", on))
        il.addWidget(SettingRow("Movement speed", "Displays your current movement speed bonus.", self._info_speed))

        self._info_dist = QCheckBox()
        self._info_dist.setChecked(self.ctx.settings.get("info_distance") is True)
        self._info_dist.toggled.connect(lambda on: self._save_small("info_distance", on))
        il.addWidget(SettingRow("Distance to target", "Shows yalms, vertical height difference, and pet distance.", self._info_dist))

        i_chars = PerCharacterRow(self.ctx, "nexus.info_line")
        self._nexus_char_rows.append(i_chars)
        il.addWidget(i_chars)

        self._info_preview = InfoLinePreview()
        self._info_stage = LiveOverlayStage(self._info_preview, on_place_in_layout=self._open_layout)
        info_bar.set_split_body(i_left, self._info_stage)
        self._nexus_bars["info_line"] = info_bar
        lay.addWidget(info_bar)

        # 5. Player Bars
        pb_on = self.ctx.settings.get("player_bars") is True
        pb_bar = AddonBar(
            "Player Bars",
            "Custom HP, MP, TP, and pet status bars with multiple visual themes.",
            kind_label="Overlay", kind_tone="accent",
            checked=pb_on,
            on_check=lambda on: (self._save_small("player_bars", on), pb_bar.set_running_state(on)),
            on_reload=self._reload_nexus,
        )
        p_left = QWidget()
        p_left.setStyleSheet("background: transparent;")
        pl = QVBoxLayout(p_left)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.setSpacing(0)
        self._pb_scale_slider, pb_scale_box = self._size_slider("player_bars_scale", 70, 150, 100, self._save_small)
        pl.addWidget(SettingRow("Overlay size", "Scales the player and pet bar frame in game.", pb_scale_box))
        self._pb_look = self._choice_combo("player_bars_look", "Player Bars look", small_addons.PLAYER_LOOKS,
                                           small_addons.choice(self.ctx.settings, "player_bars_look", small_addons.PLAYER_LOOKS),
                                           self._save_small)
        pl.addWidget(SettingRow("Bar style", "Visual layout for your HP, MP, and TP bars.", self._pb_look))
        self._pb_size = self._choice_combo("player_bars_size", "Player Bars preset", small_addons.BAR_SIZES,
                                           small_addons.choice(self.ctx.settings, "player_bars_size", small_addons.BAR_SIZES),
                                           self._save_small)
        pl.addWidget(SettingRow("Layout preset", "Choose full or compact bar proportions.", self._pb_size))
        self._pb_theme = QComboBox()
        self._pb_theme.setAccessibleName("Player Bars theme")
        self._refresh_player_theme_combo()
        self._pb_theme.currentIndexChanged.connect(
            lambda _i: self._save_small("player_bars_theme", self._pb_theme.currentData()))
        pl.addWidget(SettingRow("Theme", "Follow the app default or pick a theme (classic looks keep their own colors).", self._pb_theme))
        self._pb_font = self._font_combo("player_bars_font", "Player Bars font", self._save_small)
        pl.addWidget(SettingRow("Font", "Follow the app default or pick a font for your bars.", self._pb_font))

        self._pet_look = self._choice_combo("pet_bars_look", "Pet look", small_addons.PET_LOOKS,
                                            small_addons.choice(self.ctx.settings, "pet_bars_look", small_addons.PET_LOOKS),
                                            self._save_small)
        pl.addWidget(SettingRow("Pet bar style", "Appearance of the pet bar when a pet is active.", self._pet_look))
        self._pet_size = self._choice_combo("pet_bars_size", "Pet size", small_addons.PET_SIZES,
                                            small_addons.choice(self.ctx.settings, "pet_bars_size", small_addons.PET_SIZES),
                                            self._save_small)
        pl.addWidget(SettingRow("Pet bar size", "Match player bars or pick a separate size.", self._pet_size))
        self._pet_details = self._choice_combo(
            "pet_bars_details", "Pet job line",
            {"saved": "Use previous setting", "show": "Show", "hide": "Hide"},
            small_addons.choice(self.ctx.settings, "pet_bars_details", {"saved", "show", "hide"}),
            self._save_small)
        pl.addWidget(SettingRow("Pet job line", "Show or hide extra pet info below the pet bar.", self._pet_details))
        self._pet_down = QCheckBox()
        self._pet_down.setChecked(self.ctx.settings.get("pet_bars_down") is True)
        self._pet_down.toggled.connect(lambda on: self._save_small("pet_bars_down", on))
        pl.addWidget(SettingRow("Open pet bar below", "Places the pet bar beneath your bars (classic looks always open below).", self._pet_down))

        p_chars = PerCharacterRow(self.ctx, "nexus.player_bars")
        self._nexus_char_rows.append(p_chars)
        pl.addWidget(p_chars)

        self._pb_preview = PlayerBarsPreview()
        self._pb_stage = LiveOverlayStage(self._pb_preview, on_place_in_layout=self._open_layout)
        pb_bar.set_split_body(p_left, self._pb_stage)
        self._nexus_bars["player_bars"] = pb_bar
        lay.addWidget(pb_bar)

        # 6. Party Bars
        party_on = self.ctx.settings.get("party_bars") is True
        party_bar = AddonBar(
            "Party Bars",
            "Displays party TP and sub-target health on the party list or in a compact panel.",
            kind_label="Overlay", kind_tone="accent",
            checked=party_on,
            on_check=lambda on: (self._save_small("party_bars", on), party_bar.set_running_state(on)),
            on_reload=self._reload_nexus,
        )
        pt_left = QWidget()
        pt_left.setStyleSheet("background: transparent;")
        ptl = QVBoxLayout(pt_left)
        ptl.setContentsMargins(0, 0, 0, 0)
        ptl.setSpacing(0)
        self._party_size_slider, pt_size_box = self._size_slider("party_bars_size", 70, 150, 100, self._save_small)
        ptl.addWidget(SettingRow("Overlay size", "Scales the party panel and text size in game.", pt_size_box))
        self._party_look = self._choice_combo("party_bars_look", "Party Bars look", small_addons.PARTY_LOOKS,
                                              small_addons.choice(self.ctx.settings, "party_bars_look", small_addons.PARTY_LOOKS, "game"),
                                              self._save_small)
        ptl.addWidget(SettingRow("Panel style", "Attach to the game party list or draw a separate panel.", self._party_look))
        self._party_theme = self._theme_combo("party_bars_theme", "Party panel theme", self._save_small)
        ptl.addWidget(SettingRow("Theme", "Follow the app default or pick a custom theme.", self._party_theme))
        self._party_font = self._font_combo("party_bars_font", "Party panel font", self._save_small)
        ptl.addWidget(SettingRow("Font", "Follow the app default or pick a custom font.", self._party_font))

        pt_chars = PerCharacterRow(self.ctx, "nexus.party_bars")
        self._nexus_char_rows.append(pt_chars)
        ptl.addWidget(pt_chars)

        self._party_preview = PartyBarsPreview()
        self._party_stage = LiveOverlayStage(self._party_preview, on_place_in_layout=self._open_layout)
        party_bar.set_split_body(pt_left, self._party_stage)
        self._nexus_bars["party_bars"] = party_bar
        lay.addWidget(party_bar)

        # 7. G13 Overlay (P23: overlay settings live on G13 Controls; keep per-character row here)
        g13_on = self.ctx.settings.get("g13_overlay") is True
        g13_bar = AddonBar(
            "G13 Overlay",
            "On-screen keycap overlay for your Logitech G13 banks and action types. Settings live on G13 Controls.",
            kind_label="Overlay", kind_tone="accent",
            checked=g13_on,
            on_check=lambda on: (self._save_small("g13_overlay", on), g13_bar.set_running_state(on)),
            on_reload=self._reload_nexus,
        )
        self.g13_open_controls_btn = widgets.button("Open G13 Controls ↗", on_click=self._open_g13_overlay)
        g13_bar.drawer_layout.addWidget(SettingRow(
            "In-game G13 overlay settings",
            "Size, theme, style, recasts, and live preview live on the G13 Controls page.",
            self.g13_open_controls_btn,
        ))
        g_chars = PerCharacterRow(self.ctx, "nexus.g13_overlay")
        self._nexus_char_rows.append(g_chars)
        g13_bar.drawer_layout.addWidget(g_chars)
        self._nexus_bars["g13_overlay"] = g13_bar
        lay.addWidget(g13_bar)

        # 8. In-Game Tools (AzureSets by job, Auto-Accept Invites, Find items in chat)
        tools_on = any(self.ctx.settings.get(k) is True for k in ("azure_by_job", "accept_invites", "find_in_chat"))
        tools_bar = AddonBar(
            "In-Game Tools",
            "Auto-load AzureSets on BLU, accept invites from trusted players, and search inventory in chat.",
            kind_label="Tool", kind_tone="gold",
            checked=tools_on,
            on_check=self._toggle_tools_bar,
            on_reload=self._reload_nexus,
        )
        self._azure_cb = QCheckBox()
        self._azure_cb.setChecked(self.ctx.settings.get("azure_by_job") is True)
        self._azure_cb.toggled.connect(lambda on: self._save_small("azure_by_job", on))
        tools_bar.drawer_layout.addWidget(SettingRow(
            "AzureSets only when needed",
            "Loads AzureSets automatically when Blue Mage is your main job or subjob.",
            self._azure_cb,
        ))
        self._invites_cb = QCheckBox()
        self._invites_cb.setChecked(self.ctx.settings.get("accept_invites") is True)
        self._invites_cb.toggled.connect(lambda on: self._save_small("accept_invites", on))
        tools_bar.drawer_layout.addWidget(SettingRow(
            "Accept invites from trusted names",
            "Only the names listed below can invite you automatically while solo.",
            self._invites_cb,
        ))
        self.invite_names = QLineEdit(self.ctx.settings.get("invite_names") or "")
        self.invite_names.setAccessibleName("Names allowed to invite you")
        self.invite_names.setPlaceholderText("Character names, separated by commas")
        self.invite_names.setMaxLength(680)
        self.invite_names.setMinimumWidth(240)
        self.invite_names.editingFinished.connect(
            lambda: self._save_small("invite_names", self.invite_names.text()))
        tools_bar.drawer_layout.addWidget(SettingRow(
            "Allowed invite names",
            "Separate multiple character names with commas.",
            self.invite_names,
        ))
        self._find_cb = QCheckBox()
        self._find_cb.setChecked(self.ctx.settings.get("find_in_chat") is True)
        self._find_cb.toggled.connect(lambda on: self._save_small("find_in_chat", on))
        tools_bar.drawer_layout.addWidget(SettingRow(
            "Find items in chat",
            "Type //vn find and part of an item name to search all characters' bags.",
            self._find_cb,
        ))
        tools_chars = PerCharacterRow(self.ctx, "nexus.in_game_tools")
        self._nexus_char_rows.append(tools_chars)
        tools_bar.drawer_layout.addWidget(tools_chars)
        self._nexus_bars["in_game_tools"] = tools_bar
        lay.addWidget(tools_bar)

        lay.addStretch(1)
        scroll.setWidget(container)

        # Compatibility namespace for tests and callers inspecting overlay controls
        self.overlay_controls = SimpleNamespace(
            theme_buttons=self.defaults_strip.theme_buttons,
            enabled=target_bar.checkbox,
            quiet=self._quiet_cb,
            everyone=self._everyone_cb,
            hide_in_menus=self._hide_menus_cb,
            skillchain=sc_bar.checkbox,
            override=self._target_theme,
            enemy_look=self._target_look,
            enemy_box=self._target_box_cb,
            enemy_always_red=self._target_always_red_cb,
            skillchain_override=self._sc_theme,
            burst_glow=self._burst_glow,
            burst_motion=self._burst_motion,
            burst_glow_size=self._burst_glow_size,
            burst_sound=self._burst_sound,
            go_sound=self._go_sound,
            skillchain_size=self._sc_size_slider,
            text_size=self.defaults_strip.text_size,
            see_through=self.defaults_strip.see_through,
            key=self.defaults_strip.key,
            preview=self._target_preview,
        )
        self._refresh_all_previews()
        return scroll

    def _toggle_burst_bar(self, on: bool) -> None:
        style = self._last_burst_style if on else "off"
        blocked = self._burst_glow.blockSignals(True)
        self._burst_glow.setCurrentIndex(max(0, self._burst_glow.findData(style)))
        self._burst_glow.blockSignals(blocked)
        self._save_overlay("burst_glow", style)
        self._nexus_bars["burst_glow"].set_running_state(on)

    def _on_burst_look_changed(self, key: str, value: str) -> None:
        if value != "off":
            self._last_burst_style = value
        bar = self._nexus_bars["burst_glow"]
        blocked = bar.checkbox.blockSignals(True)
        bar.checkbox.setChecked(value != "off")
        bar.checkbox.blockSignals(blocked)
        bar.set_running_state(value != "off")
        self._save_overlay(key, value)

    def _toggle_tools_bar(self, on: bool) -> None:
        if not on:
            for cb, key in ((self._azure_cb, "azure_by_job"), (self._invites_cb, "accept_invites"), (self._find_cb, "find_in_chat")):
                cb.setChecked(False)
                self._save_small(key, False)
        elif not any(self.ctx.settings.get(k) is True for k in ("azure_by_job", "accept_invites", "find_in_chat")):
            self._find_cb.setChecked(True)
            self._save_small("find_in_chat", True)
        self._nexus_bars["in_game_tools"].set_running_state(on)

    def _refresh_enemy_theme_combo(self) -> None:
        resolved = overlay_look.resolve_enemy_look(self.ctx.settings)
        is_classic = resolved in overlay_look.ENEMY_CLASSIC_LOOKS
        # F25: "Same as Player bar" takes the Player bar's colours too, so the theme is locked like a classic look.
        follows = overlay_look.read(self.ctx.settings)["enemy_overlay_look"] == "same"
        combo = self._target_theme
        blocked = combo.blockSignals(True)
        combo.clear()
        if follows:
            combo.addItem("Follows Player bar", "global")
            combo.setEnabled(False)
            combo.blockSignals(blocked)
            return
        combo.addItem("Own classic colors" if is_classic else "Follow app default", "global")
        if not is_classic:
            for key, t in overlay_look.themes().items():
                combo.addItem(t["name"], key)
            if resolved == "framed":
                for key, label in overlay_look.BAR_MATERIALS.items():
                    combo.addItem(label, key)
        current = self.ctx.settings.get("enemy_overlay_theme") or "global"
        combo.setCurrentIndex(max(0, combo.findData(current)))
        combo.setEnabled(not is_classic)
        combo.blockSignals(blocked)

    def _refresh_player_theme_combo(self) -> None:
        look = self.ctx.settings.get("player_bars_look")
        combo = self._pb_theme
        blocked = combo.blockSignals(True)
        combo.clear()
        combo.addItem("Classic looks keep their own colors" if look in small_addons.CLASSIC_LOOKS
                      else "Follow app default", "global")
        if look not in small_addons.CLASSIC_LOOKS:
            for key, t in overlay_look.themes().items():
                combo.addItem(t["name"], key)
            if look == "framed":
                for key, label in small_addons.BAR_MATERIALS.items():
                    combo.addItem(label, key)
        combo.setCurrentIndex(max(0, combo.findData(self.ctx.settings.get("player_bars_theme") or "global")))
        combo.setEnabled(look not in small_addons.CLASSIC_LOOKS)
        combo.blockSignals(blocked)

    def _refresh_all_previews(self) -> None:
        values = overlay_look.read(self.ctx.settings)
        burst = overlay_look.burst_options(self.ctx.settings)
        see = values["overlay_see_through"]

        # Keep target size slider synced with defaults text_size
        if self._target_size_slider.value() != values["overlay_text_size"]:
            b = self._target_size_slider.blockSignals(True)
            self._target_size_slider.setValue(values["overlay_text_size"])
            self._target_size_slider.blockSignals(b)
        self._target_size_slider.readout.setText(f"{values['overlay_text_size']}%")

        # Target bar
        resolved_look = overlay_look.resolve_enemy_look(self.ctx.settings)
        theme_key = ("player_bars_theme" if values["enemy_overlay_look"] == "same"
                     else "enemy_overlay_theme")   # F25: the preview matches the game
        raw_theme = self.ctx.settings.get(theme_key) or "global"
        material = overlay_look.MATERIAL_THEMES.get(raw_theme) if resolved_look == "framed" else None
        t_look = material or self._effective_theme(theme_key)
        t_font = self._effective_font("enemy_overlay_font")
        self._target_preview.show_level = values["enemy_quiet_check"]
        self._target_preview.set_target(
            t_look,
            values["overlay_text_size"],
            see,
            t_font,
            enemy_look=resolved_look,
            show_box=values["enemy_overlay_box"],
            always_red=values["enemy_hp_always_red"],
            material_mark=material["mark"] if material else 0,
        )
        if resolved_look in overlay_look.ENEMY_CLASSIC_LOOKS:
            meta_name = overlay_look.ENEMY_LOOKS[resolved_look]
        elif resolved_look == "framed":
            meta_name = f"Framed · {t_look['name']}"
        else:
            meta_name = t_look["name"]
        self._target_stage.meta_pill.setText(f"{values['overlay_text_size']}% · {meta_name}")

        # Skillchain box
        sc_look = self._effective_theme("skillchain_overlay_theme")
        sc_font = self._effective_font("skillchain_overlay_font")
        self._sc_preview.set_style(sc_look, values["skillchain_box_size"], see, sc_font)
        self._sc_stage.meta_pill.setText(f"{values['skillchain_box_size']}% · {sc_look['name']}")

        # Burst glow
        self._burst_preview.set_burst(burst["burst_glow"], burst["burst_glow_size"], burst["burst_motion"],
                                      self.ctx.settings.get("overlay_font") or OVERLAY_FONTS[0])
        self._burst_stage.meta_pill.setText(
            "Off" if burst["burst_glow"] == "off" else f"{burst['burst_glow_size'].title()} · {burst['burst_glow'].title()}"
        )

        # Info line
        i_look = self._effective_theme("info_theme")
        i_font = self._effective_font("info_font")
        i_size = self._info_size_slider.value()
        self._info_preview.set_info(
            i_look, small_addons.info_look(self.ctx.settings.get("info_look")),
            self.ctx.settings.get("info_zone_time") is True,
            self.ctx.settings.get("info_speed") is True,
            self.ctx.settings.get("info_distance") is True,
            i_size, see, i_font,
        )
        self._info_stage.meta_pill.setText(f"{i_size}% · {i_look['name']}")

        # Player bars
        p_look = self._effective_theme("player_bars_theme")
        p_font = self._effective_font("player_bars_font")
        p_size = self._pb_scale_slider.value()
        self._pb_preview.set_style(p_look, p_size, see, p_font)
        self._pb_stage.meta_pill.setText(f"{p_size}% · {p_look['name']}")

        # Party bars
        pt_look = self._effective_theme("party_bars_theme")
        pt_font = self._effective_font("party_bars_font")
        pt_size = self._party_size_slider.value()
        self._party_preview.set_style(pt_look, pt_size, see, pt_font)
        self._party_stage.meta_pill.setText(f"{pt_size}% · {pt_look['name']}")

        # Sync G13 overlay on/off state in case it was toggled on G13 Controls
        g13_bar = self._nexus_bars.get("g13_overlay")
        if g13_bar is not None:
            g13_on = self.ctx.settings.get("g13_overlay") is True
            b = g13_bar.checkbox.blockSignals(True)
            g13_bar.checkbox.setChecked(g13_on)
            g13_bar.checkbox.blockSignals(b)
            g13_bar.set_running_state(g13_on)

        self.defaults_strip.refresh_summary()

    # --- Tab 1: Windower Addons ---------------------------------------------

    def _build_windower_view(self) -> QWidget:
        self.kind = QComboBox()
        self.kind.addItems(["Addons and plugins", "Addons", "Plugins"])
        self.autoload_only = QCheckBox("Starts with game")
        self.toolbar = widgets.SearchToolbar("Search Windower addons and plugins…")
        self.scan_btn = widgets.button("Scan for updates", "primary", self._scan_updates,
                                       tooltip="Compares each addon with its source on GitHub")
        self.update_all_btn = widgets.button("Update all", on_click=self._update_all)
        self.update_all_btn.hide()
        self.toolbar.add(self.kind, self.autoload_only, widgets.button("Rescan folder", "ghost", self.refresh),
                         self.update_all_btn, self.scan_btn)

        # Collapsible bars for Windower addons with editable settings (P17, P24)
        self.editable_header = widgets.label("Editable Windower Addons", "SectionTitle")
        self.editable_scroll = QScrollArea()
        self.editable_scroll.setFrameShape(QFrame.NoFrame)
        self.editable_scroll.setWidgetResizable(True)
        self.editable_scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        self.editable_container = QWidget()
        self.editable_layout = QVBoxLayout(self.editable_container)
        self.editable_layout.setContentsMargins(0, 0, 4, 4)
        self.editable_layout.setSpacing(8)
        self.editable_scroll.setWidget(self.editable_container)
        self.editable_scroll.setMinimumHeight(80)

        self.table = DataTable([
            Column("Name", "name", 220, tone=lambda r: theme.ACCENT if r["name"] == windower.ADDON_NAME else None),
            Column("Type", lambda r: "Addon" if r["kind"] == "addons" else "Plugin", 90),
            Column("Updates", self._update_label, 150, tone=self._update_tone, tooltip=self._update_tooltip),
            Column("Starts with game", lambda r: "Yes" if r["autoload"] else "—", 140, Qt.AlignCenter,
                   tone=lambda r: theme.SUCCESS if r["autoload"] else theme.FAINT),
            Column("Startup source", lambda r: ", ".join(r.get("autoload_sources", [])) or "—", 180),
            Column("Settings", lambda r: "Editable" if r["settings_file"] else "—", 110,
                   tone=lambda r: None if r["settings_file"] else theme.FAINT),
            Column("Description", lambda r: r.get("description") or "—", 380,
                   tone=lambda r: None if r.get("description") else theme.FAINT),
            Column("Folder", "folder", stretch=True, tone=lambda _r: theme.FAINT),
        ], sort_column=0, name="addons")
        self.toolbar.text_changed.connect(self._on_search_changed)
        self.kind.currentTextChanged.connect(self._apply_filters)
        self.autoload_only.toggled.connect(self._apply_filters)
        self.table.selectionModel().selectionChanged.connect(self._update_buttons)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._context_menu)
        self.table.row_activated.connect(lambda _r: self._open_settings())

        self.choose_btn = widgets.button("Choose Windower folder", "primary", self._choose_windower)
        self.empty = widgets.EmptyState("Windower folder not found",
                                        "Point the app at the folder that contains windower.exe.", self.choose_btn)

        # Selected non-editable/table addon per-character strip (P24 covers every addon)
        self.selected_char_card = QFrame()
        self.selected_char_card.setObjectName("Card")
        sc_lay = QVBoxLayout(self.selected_char_card)
        sc_lay.setContentsMargins(14, 8, 14, 10)
        sc_lay.setSpacing(4)
        self.selected_char_title = widgets.label("", "Caption")
        sc_lay.addWidget(self.selected_char_title)
        self.selected_char_host = QVBoxLayout()
        self.selected_char_host.setContentsMargins(0, 0, 0, 0)
        sc_lay.addLayout(self.selected_char_host)
        self.selected_char_row = None
        self.selected_char_card.hide()

        self.autoload_btn = widgets.button("Start with game", on_click=self._toggle_autoload)
        self.load_btn = widgets.button("Load", on_click=lambda: self._live("load"))
        self.unload_btn = widgets.button("Unload", on_click=lambda: self._live("unload"))
        self.reload_btn = widgets.button("Reload", on_click=self._reload_selected)
        self.update_btn = widgets.button("Update", on_click=self._update_selected)
        self.update_btn.hide()
        self.count = widgets.label("", "Caption")
        self.hint = widgets.label(
            "Startup is configured, not live loaded state. Click any editable addon bar above to change its settings. "
            "Who has an addon loaded is set by its character boxes; Reload reloads it on every ticked character "
            "that is online.", "Caption", wrap=True)

        content = QWidget()
        cl = QVBoxLayout(content)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(10)
        cl.addWidget(self.toolbar)
        # F16: the editable addons and the table share a remembered divider, so an open addon's
        # settings are never squeezed behind the table.
        editable_host = QWidget()
        el = QVBoxLayout(editable_host)
        el.setContentsMargins(0, 0, 0, 0)
        el.setSpacing(6)
        el.addWidget(self.editable_header)
        el.addWidget(self.editable_scroll, 1)
        self.editable_host = editable_host
        self.windower_split = widgets.Splitter(Qt.Vertical)
        self.windower_split.setChildrenCollapsible(False)
        self.windower_split.addWidget(editable_host)
        self.windower_split.addWidget(self.table)
        self.windower_split.setStretchFactor(0, 1)
        self.windower_split.setStretchFactor(1, 1)
        self.windower_split.remember(self.ctx.settings, "addons_windower")
        cl.addWidget(self.windower_split, 1)
        cl.addWidget(self.selected_char_card)
        cl.addLayout(widgets.hbox(self.count, None, self.update_btn, self.load_btn, self.unload_btn, self.reload_btn,
                                  self.autoload_btn))
        cl.addWidget(self.hint)

        self.stack = QStackedWidget()
        self.stack.addWidget(content)
        self.stack.addWidget(self.empty)
        return self.stack

    def _gearinfo_patched(self, row: dict) -> bool:
        if row["name"].lower() != "gearinfo":
            return False
        try:
            with open(os.path.join(row["folder"], "Buff_Processing.lua"), encoding="utf-8", errors="ignore") as f:
                return "apply_unknown_haste_buffs" in f.read()
        except OSError:
            return False

    def _rebuild_windower_bars(self, rows: list[dict]) -> None:
        while self.editable_layout.count():
            item = self.editable_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self._windower_bars.clear()

        editable = [r for r in rows if r.get("kind") == "addons" and r.get("settings_file")]
        # Put GearInfo first if installed, then alphabetical
        editable.sort(key=lambda r: (0 if r["name"].lower() == "gearinfo" else 1, r["name"].lower()))

        self.editable_header.setVisible(bool(editable))
        self.editable_scroll.setVisible(bool(editable))
        self.editable_host.setVisible(bool(editable))

        for row in editable:
            name = row["name"]
            desc = row.get("description") or "Windower addon with editable settings."
            extra = None
            if name.lower() == "gearinfo":
                patched = self._gearinfo_patched(row)
                extra = ("Haste fix on", "success") if patched else ("Original", "")
                if patched:
                    desc = ("In-game overlay for haste, Dual Wield and stats. Unmatched Haste, Marches, and "
                            "Geo-Haste count using your assumed bard/geomancer bonuses below.")

            bar = AddonBar(
                name,
                desc,
                kind_label="Windower",
                kind_tone="gold",
                checked=bool(row.get("autoload")),
                extra_pill=extra,
                on_reload=lambda _c=False, n=name: self._reload_windower_addon(n),
            )
            bar.set_running_state(bool(row.get("autoload")), "Starts with game" if row.get("autoload") else "Off")
            bar.set_reload_enabled(self.ctx.bridge.connected)

            # Startup checkbox respects managed sources
            managed = [s for s in row.get("autoload_sources", []) if s != "scripts/init.txt"]
            replacement = self._overlay_replacement(row) and row["autoload"]
            partial = replacement and name.lower() in addon_replacements.PARTIAL
            if partial:
                bar.checkbox.setEnabled(False)
                bar.checkbox.setToolTip("The Nexus tool covers part of what this addon does.")
            elif managed and not replacement:
                bar.checkbox.setEnabled(False)
                bar.checkbox.setToolTip("Managed by " + ", ".join(managed) + "; edit that source instead.")
            else:
                bar.checkbox.setToolTip("Edits scripts/init.txt (a backup is kept)")
                bar.checkbox.toggled.connect(lambda _on, r=row: self._toggle_autoload_for(r))

            # Lazily build inline XML settings editor when expanded so refresh stays fast
            char_row = PerCharacterRow(self.ctx, f"windower.{name.lower()}",
                                       default_on=bool(row.get("autoload")))
            loaded = {"done": False}

            def _on_expand(is_open, b=bar, r=row, cr=char_row, state=loaded):
                if is_open and not state["done"]:
                    state["done"] = True
                    editor = AddonSettingsEditorWidget(self.ctx, r, b.drawer, embedded=True)
                    editor.saved.connect(self._on_inline_settings_saved)
                    b.drawer_layout.addWidget(editor)
                    b.drawer_layout.addWidget(cr)

            bar.toggled_expanded.connect(_on_expand)
            self.editable_layout.addWidget(bar)
            self._windower_bars[name.lower()] = (row, bar, char_row)

        self.editable_layout.addStretch(1)

    def _on_inline_settings_saved(self, message: str) -> None:
        if self.ctx.bridge.connected:
            self.status(message)
        else:
            self.action_status(message)

    def _reload_windower_addon(self, name: str) -> None:
        """Reload on every online character whose box is ticked (the boxes are the one control, F15)."""
        bridge = self.ctx.bridge
        sessions = bridge.sessions() if hasattr(bridge, "sessions") else []
        if not sessions:  # an addon older than multibox: only the one game window
            bridge.addon("reload", name)
            self.status(f"Reloading {name} in game.")
            return
        store = getattr(self.ctx, "addon_chars", None)
        key = f"windower.{name.lower()}"
        row = next((r for r in self.table.model_.rows
                    if r["kind"] == "addons" and r["name"].lower() == name.lower()), None)
        default = bool(row and row.get("autoload"))
        sent = [s["character"] for s in sessions
                if (store is None or store.enabled(key, s["character"], default))
                and bridge.send_to(s["character"], s["server"], f"ADDON|reload|{name}")]
        self.status(f"Reloading {name} on {', '.join(sent)}." if sent
                    else f"{name} isn't ticked for any character that's online.")

    def _reload_selected(self) -> None:
        row = self.table.selected_row()
        if row and row["kind"] == "addons":
            self._reload_windower_addon(row["name"])

    def _on_connection_changed(self) -> None:
        live = self.ctx.bridge.connected
        for bar in self._nexus_bars.values():
            bar.set_reload_enabled(live)
        for _row, bar, _cr in self._windower_bars.values():
            bar.set_reload_enabled(live)
        self._update_buttons()

    def _on_search_changed(self, text: str) -> None:
        self.table.proxy.set_needle(text)
        self._filter_windower_bars()

    def _filter_windower_bars(self) -> None:
        needle = self.toolbar.search.text().lower().strip()
        kind = {"Addons": "addons", "Plugins": "plugins"}.get(self.kind.currentText())
        only_auto = self.autoload_only.isChecked()
        any_visible = False
        for row, bar, _cr in self._windower_bars.values():
            ok_kind = not kind or row["kind"] == kind
            ok_auto = not only_auto or bool(row["autoload"])
            ok_text = not needle or needle in row["name"].lower() or needle in (row.get("description") or "").lower()
            vis = ok_kind and ok_auto and ok_text
            bar.setVisible(vis)
            any_visible = any_visible or vis
        self.editable_header.setVisible(any_visible)
        self.editable_scroll.setVisible(any_visible)

    def refresh(self) -> None:
        wd = self.ctx.windower_dir
        found = windower.is_windower_dir(wd)
        self.stack.setCurrentIndex(0 if found else 1)
        rows = (windower.list_addons(wd) + windower.list_plugins(wd)) if found else []
        for r in rows:
            r["description"] = addon_info.describe(r["name"], r["kind"], r["folder"] if r["kind"] == "addons" else "")
        for r in rows:
            replacement = self._overlay_replacement(r)
            if replacement:
                r["description"] = f"Nexus does this now: {replacement}"
        self.table.set_rows(rows)
        self._rebuild_windower_bars(rows)
        self._apply_filters()
        self._on_connection_changed()
        for cr in self._nexus_char_rows:
            cr.refresh()
        self._refresh_all_previews()
        self.tabs.setTabText(0, f"Nexus Addons ({len(self._nexus_bars)})")
        self.tabs.setTabText(1, f"Windower Addons ({len(rows)})")

    def on_shown(self) -> None:
        self.refresh()

    def _switch_view(self, index: int) -> None:
        self.views.setCurrentIndex(index)

    def edit_settings_for(self, row: dict) -> None:
        if row.get("settings_file") and AddonSettingsDialog(self, self.ctx, row).exec():
            if self.ctx.bridge.connected and row["name"].lower() != "treasury":
                self.status(f"Saved {row['name']} settings and reloaded it in game.")
            else:
                self.action_status(f"Saved {row['name']} settings. Reload it in game to apply.")
        elif not row.get("settings_file"):
            self.info("No settings yet", f"{row['name']} hasn't saved a settings file yet. Load it in game once, "
                                         "then its settings show up here.")

    def _apply_filters(self, *_args) -> None:
        kind = {"Addons": "addons", "Plugins": "plugins"}.get(self.kind.currentText())
        only_auto = self.autoload_only.isChecked()
        self.table.proxy.set_predicate(lambda r: (not kind or r["kind"] == kind) and (not only_auto or r["autoload"]))
        self._filter_windower_bars()
        rows = self.table.model_.rows
        self.count.setText(f"{sum(1 for r in rows if r['kind'] == 'addons')} addons · "
                           f"{sum(1 for r in rows if r['kind'] == 'plugins')} plugins · "
                           f"{sum(1 for r in rows if r['autoload'])} start with the game")
        self._update_buttons()

    def _overlay_replacement(self, row) -> str | None:
        if not row or row["kind"] != "addons":
            return None
        return addon_replacements.replacement(self.ctx.settings, row["name"])

    def _update_buttons(self, *_args) -> None:
        row = self.table.selected_row()
        live = self.ctx.bridge.connected
        # Addons: the character boxes are the one load/unload control (F15). Plugins have no boxes.
        plugin = bool(row) and row["kind"] == "plugins"
        for b in (self.load_btn, self.unload_btn):
            b.setVisible(plugin)
            b.setEnabled(plugin and live)
            b.setToolTip("" if live else "Needs the game running with the Nexus addon loaded")
        self.reload_btn.setEnabled(bool(row) and live and row["kind"] == "addons")
        is_addon = bool(row) and row["kind"] == "addons"
        managed = [s for s in row.get("autoload_sources", []) if s != "scripts/init.txt"] if row else []
        replacement = self._overlay_replacement(row) and row["autoload"]
        partial = replacement and row["name"].lower() in addon_replacements.PARTIAL
        if partial:
            self.autoload_btn.setEnabled(False)
            self.autoload_btn.setText("Keep addon for its other features")
            self.autoload_btn.setToolTip("The Nexus tool covers part of what this addon does.")
            self._update_details(row)
            return

        self.autoload_btn.setEnabled(is_addon and (replacement or not managed))
        self.autoload_btn.setText("Don't start with game" if is_addon and row["autoload"] else "Start with game")
        self.autoload_btn.setToolTip(f"Stops {row['name']} from starting with the game. Keeps its files."
                                     if replacement else "Managed by " + ", ".join(managed) + "; edit that source instead."
                                     if managed else "Edits scripts/init.txt (a backup is kept)" if is_addon
                                     else "Plugins are set in the Windower launcher profile")
        self._update_details(row)

    def _update_details(self, row) -> None:
        result = self.updates.get(row["name"]) if row else None
        self.update_btn.setVisible(bool(result) and result["status"] == "update_available")
        # Show per-character checkboxes for the selected Windower addon/plugin too (P24)
        while self.selected_char_host.count():
            item = self.selected_char_host.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.selected_char_row = None
        if row and row.get("kind") != "plugins":  # plugins can't be loaded per character
            self.selected_char_title.setText(f"Per-character loading — {row['name']}")
            self.selected_char_row = PerCharacterRow(self.ctx, f"windower.{row['name'].lower()}",
                                                     default_on=bool(row.get("autoload")))
            self.selected_char_host.addWidget(self.selected_char_row)
            self.selected_char_card.show()
        else:
            self.selected_char_card.hide()

    def _toggle_autoload_for(self, row: dict) -> None:
        if not row or row["kind"] != "addons":
            return
        try:
            if self._overlay_replacement(row) and row["autoload"]:
                if row["name"].lower() in addon_replacements.PARTIAL:
                    return
                windower.stop_addon_startup(self.ctx.windower_dir, row["name"])
            else:
                windower.set_autoload(self.ctx.windower_dir, row["name"], "addons", not row["autoload"])
        except (ValueError, OSError) as exc:
            self.status(f"Startup unchanged: {exc}")
            self.refresh()
            return
        hidden = 0
        layouts = getattr(self.ctx, "layouts", None)
        if row["autoload"] and layouts is not None:
            hidden = layouts.stop_showing(row["name"])
        extra = f" Saved layouts no longer load it ({hidden})." if hidden else ""
        self.status(f"{row['name']} will {'not ' if row['autoload'] else ''}start with the game.{extra}")
        self.refresh()

    def _toggle_autoload(self) -> None:
        self._toggle_autoload_for(self.table.selected_row())

    def _live(self, action: str) -> None:
        row = self.table.selected_row()
        if not row:
            return
        if row["kind"] == "addons":
            self.ctx.bridge.addon(action, row["name"])
        else:
            self.ctx.bridge.plugin(action, row["name"])
        self.status(f"Sent '{action} {row['name']}' to the game.")

    def _open_settings(self) -> None:
        row = self.table.selected_row()
        if row and row["settings_file"]:
            entry = self._windower_bars.get(row["name"].lower())
            if entry:
                entry[1].set_expanded(True)
            else:
                self.edit_settings_for(row)

    # --- updates ------------------------------------------------------------
    def _sources(self) -> dict:
        return dict(self.ctx.settings.get("addon_sources") or {})

    def _update_label(self, r) -> str:
        if r["kind"] != "addons":
            return ""
        res = self.updates.get(r["name"])
        return UPDATE_LABELS.get(res["status"], "") if res else ""

    def _update_tone(self, r):
        res = self.updates.get(r["name"])
        return {"up_to_date": theme.SUCCESS, "update_available": theme.WARNING,
                "error": theme.DANGER}.get(res["status"], theme.FAINT) if res else None

    def _update_tooltip(self, r):
        res = self.updates.get(r["name"])
        if not res:
            return "Click Scan for updates to check" if r["kind"] == "addons" else None
        if res["status"] == "update_available":
            return "Changed files: " + ", ".join(res["changed"][:12]) + (" …" if len(res["changed"]) > 12 else "")
        if res["status"] == "no_source":
            return "Not an official Windower addon. Right-click > Set update source… to add its GitHub page."
        if res["status"] == "error":
            return res.get("error", "")
        src = res.get("source", {})
        return f"Matches {src.get('owner')}/{src.get('repo')} ({src.get('branch')})"

    def _scan_updates(self) -> None:
        addons = [r for r in self.table.model_.rows if r["kind"] == "addons"]
        if not addons:
            return
        self.scan_btn.setEnabled(False)
        self.scan_btn.setText("Checking…")
        self.status(f"Checking {len(addons)} addons against GitHub…")
        job = _Scan(addons, self._sources())
        job.signals.done.connect(self._scan_done)
        self._scan_job = job
        QThreadPool.globalInstance().start(job)

    def _refresh_update_count(self) -> list:
        pending = [n for n, r in self.updates.items() if r["status"] == "update_available"]
        self.update_all_btn.setText(f"Update all ({len(pending)})")
        self.update_all_btn.setVisible(bool(pending))
        self.table.model_.layoutChanged.emit()
        self._update_buttons()
        return pending

    def _scan_done(self, results: dict) -> None:
        self.updates = results
        self.scan_btn.setEnabled(True)
        self.scan_btn.setText("Scan for updates")
        pending = self._refresh_update_count()
        errors = [n for n, r in results.items() if r["status"] == "error"]
        msg = (f"{len(pending)} update{'s' if len(pending) != 1 else ''} available" if pending
               else "Every addon with a known source is up to date")
        if errors:
            msg += f" · {len(errors)} couldn't be checked ({results[errors[0]].get('error', '')[:80]})"
        self.status(msg + ".")

    def _confirm_update(self, names: list) -> bool:
        files = sum(len(self.updates[n]["changed"]) for n in names)
        after = ("Updated addons are reloaded in game." if self.ctx.bridge.connected
                 else "Reload them in game afterwards, or restart the game.")
        return self.confirm(
            "Update addons",
            f"Update {', '.join(names)} ({files} file{'s' if files != 1 else ''})?\n\n"
            "Each addon folder is zipped to your data\\backups folder first, and its saved settings "
            f"(the data folder) are never touched.\n\n{after}", "Update")

    def _run_updates(self, names: list) -> None:
        rows = {r["name"]: r for r in self.table.model_.rows}
        backup_dir = os.path.join(self.ctx.data_dir, "backups")
        done, failed = [], []
        for name in names:
            try:
                addon_updates.apply_update(rows[name]["folder"], self.updates[name], backup_dir)
                self.updates[name] = {**self.updates[name], "status": "up_to_date", "changed": []}
                done.append(name)
                if self.ctx.bridge.connected:
                    self._reload_windower_addon(name)
            except Exception as e:
                failed.append(f"{name} ({e})")
        self.refresh()
        self._refresh_update_count()
        message = (f"Updated {', '.join(done)}." if done else "") + (
            f" Couldn't update: {'; '.join(failed)}" if failed else "")
        if done and not self.ctx.bridge.connected:
            self.action_status(message + " Reload the updated addons in game or restart the game.")
        else:
            self.status(message)

    def _update_selected(self) -> None:
        row = self.table.selected_row()
        if row and self.updates.get(row["name"], {}).get("status") == "update_available" \
                and self._confirm_update([row["name"]]):
            self._run_updates([row["name"]])

    def _update_all(self) -> None:
        names = [n for n, r in self.updates.items() if r["status"] == "update_available"]
        if names and self._confirm_update(names):
            self._run_updates(names)

    def _set_source(self, row: dict, clear: bool = False) -> None:
        sources = self._sources()
        key = row["name"].lower()
        if clear:
            sources.pop(key, None)
        else:
            text, ok = QInputDialog.getText(
                self, "Update source", f"GitHub page for {row['name']} "
                                       "(e.g. https://github.com/owner/repo or owner/repo/folder):",
                text=sources.get(key, ""))
            if not ok:
                return
            if text.strip() and not addon_updates.parse_source(text):
                self.info("Couldn't read that", "Use a GitHub link like https://github.com/owner/repo, "
                                                "or owner/repo/folder.")
                return
            if text.strip():
                sources[key] = text.strip()
            else:
                sources.pop(key, None)
        self.ctx.settings.set("addon_sources", sources)
        self.updates.pop(row["name"], None)
        self._refresh_update_count()
        self.action_status(f"Update source for {row['name']} saved. Click Scan for updates to check it.")

    def _choose_windower(self) -> None:
        win = self.window()
        if hasattr(win, "choose_windower"):
            win.choose_windower()

    def _context_menu(self, pos) -> None:
        row = self.table.selected_row()
        if row is None:
            return
        menu = QMenu(self)
        if row["kind"] == "addons":
            action = menu.addAction(self.autoload_btn.text(), self._toggle_autoload)
            action.setEnabled(self.autoload_btn.isEnabled())
            action.setToolTip(self.autoload_btn.toolTip())
        if row["settings_file"]:
            menu.addAction("Open settings file", lambda: self.ctx.open_path(row["settings_file"]))
        menu.addAction("Open folder", lambda: self.ctx.open_path(row["folder"]))
        if row["kind"] == "addons":
            menu.addSeparator()
            menu.addAction("Set update source…", lambda: self._set_source(row))
            if self._sources().get(row["name"].lower()):
                menu.addAction("Use the official Windower source", lambda: self._set_source(row, clear=True))
        menu.exec(self.table.viewport().mapToGlobal(pos))
