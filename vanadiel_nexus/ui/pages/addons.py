"""Addons & Plugins: Nexus Addons (with live previews & per-character loading) and Windower Addons."""
import os
from types import SimpleNamespace

from PySide6.QtCore import QObject, QRunnable, QSize, Qt, QThreadPool, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QHBoxLayout, QInputDialog, QLineEdit, QMenu, QScrollArea,
    QSlider, QSpinBox, QStackedWidget, QTabBar, QVBoxLayout, QWidget,
)

from ...core import (
    addon_info, addon_replacements, addon_updates, bag_overlay, loot_popups, overlay_look, overlay_sizes,
    party_extras, small_addons, stats_overlay, windower,
)
from .. import theme, widgets
from ..framework_dialogs import _guard_wheel
from ..addon_bar import (
    OVERLAY_FONTS, PARTY_LAYOUT_LABELS, PARTY_STYLE_LABELS, PARTY_TP_SYMBOL_LABELS, AddonBar,
    BurstGlowPreview, DockSettings, InfoLinePreview, LiveOverlayStage, ParserBoardPreview,
    PartyBarsPreview, PerCharacterRow, PlayerBarsPreview, SettingRow, SharedOverlayDefaultsStrip,
    SingleCollectorRow, SkillchainPreview, StatusPanelPreview, TargetPreview, set_see_through_enabled,
    tp_symbol_icon,
)
from ..addon_details_panel import (
    AddonDetailsPanel, AddonNameDelegate, LoadedChipsDelegate, LoadedLegendBar,
    chips_display_text, chips_tooltip, session_list_for_bridge, table_chips,
)
from ..addon_settings_dialog import AddonSettingsDialog
from ..dock_preview import DockPreviewWrapper
from ..saved_buff_casters import SavedBuffCastersSection
from ..treasury_editor import TreasuryPanel
from ..trusted_names import TrustedNamesWidget
from ..stats_bag_overlays import (
    AddonUpdateNote, BagReadoutPreview, LootPopupsPreview, StatsColorPickers, StatsLayoutEditor, StatsOverlayPreview,
    addon_needs_info_pills_update, addon_needs_loot_update, addon_needs_party_bars_update, addon_needs_party_extras_update,
)
from ..widgets import Column, DataTable
from .base import Page
from .parser import BOARD_LOOKS, BOARD_MAX_ROWS, BOARD_SIZES, read_board_settings, resolve_board_look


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
        self._protocol_notes: list[AddonUpdateNote] = []
        self._last_burst_style = "veil"

        # Top tab bar: Nexus Addons | Windower Addons | Treasury
        self.tabs = QTabBar()
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        self.tabs.setUsesScrollButtons(False)
        self.tabs.addTab("Nexus Addons")
        self.tabs.addTab("Windower Addons")
        self.tabs.addTab("Treasury")
        self.bar_hint = widgets.label(
            "Click any addon bar to open or close its settings. All closed by default.",
            "Caption",
            wrap=True,
        )
        self.bar_hint.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        top_row = QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(12)
        top_row.addWidget(self.tabs, 0)
        top_row.addWidget(self.bar_hint, 1)
        self.layout_.addLayout(top_row)

        self.views = QStackedWidget()
        self.nexus_view = self._build_nexus_view()
        self.windower_view = self._build_windower_view()
        self.treasury_panel = TreasuryPanel(self.ctx)
        self.treasury_panel.unsaved_changed.connect(self._on_treasury_unsaved_changed)
        self.views.addWidget(self.nexus_view)
        self.views.addWidget(self.windower_view)
        self.views.addWidget(self.treasury_panel)
        self.tabs.currentChanged.connect(self._switch_view)
        self.layout_.addWidget(self.views, 1)

        ctx.windower_changed.connect(lambda _p: self.refresh())
        ctx.bridge.connection_changed.connect(lambda _c: self._on_connection_changed())
        for sig_name in ("parser_changed", "sessions_changed"):
            sig = getattr(ctx.bridge, sig_name, None)
            if sig is not None and hasattr(sig, "connect"):
                sig.connect(self._on_parser_state_changed)
        for sig_name in ("sessions_changed", "addon_state_changed", "state_received"):
            sig = getattr(ctx.bridge, sig_name, None)
            if sig is not None and hasattr(sig, "connect"):
                sig.connect(self._on_live_addons_changed)
        theme_sig = getattr(ctx, "app_theme_changed", None)
        if theme_sig is not None and hasattr(theme_sig, "connect"):
            theme_sig.connect(self._refresh_party_tp_symbol_icons)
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

    def _overlay_size_slider(self, kind: str, label: str, save_fn) -> tuple[widgets.OverlaySizeSlider, QWidget]:
        key = overlay_sizes.KEYS[kind]
        val = overlay_sizes.size(self.ctx.settings, kind)
        host = QWidget()
        host.setStyleSheet("background: transparent;")
        slider = widgets.OverlaySizeSlider()
        slider.setAccessibleName(label)
        slider.setValue(val)
        slider.setMinimumWidth(140)
        readout = widgets.SizeReadout(slider)

        def on_change(v: int):
            save_fn(key, int(v))
            layouts = getattr(self.ctx, "layouts", None)
            if layouts is not None and hasattr(layouts, "changed"):
                layouts.changed.emit()

        slider.valueChanged.connect(on_change)
        lay = QHBoxLayout(host)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(slider, 1)
        lay.addWidget(readout)
        return slider, host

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
        if key == "enemy_overlay_box":
            set_see_through_enabled(self._target_see_through_slider, bool(value), row=self._target_see_through_row)
        if hasattr(self.ctx, "sync_overlay_look"):
            self.ctx.sync_overlay_look()
        self._refresh_all_previews()

    def _info_reading_pair(
        self,
        reading_key: str,
        reading_label: str,
        separate_key: str,
        separate_checked: bool,
    ) -> tuple[QCheckBox, QCheckBox, QWidget]:
        reading_on = self.ctx.settings.get(reading_key) is True
        cb = QCheckBox()
        cb.setAccessibleName(reading_label)
        cb.setChecked(reading_on)

        sep_cb = QCheckBox("Separate")
        sep_cb.setAccessibleName(f"Separate {reading_label.lower()} pill")
        sep_cb.setStyleSheet("background: transparent;")
        sep_cb.setChecked(separate_checked)
        sep_cb.setAttribute(Qt.WA_AlwaysShowToolTips, True)
        sep_cb.setEnabled(reading_on)
        sep_cb.setToolTip("" if reading_on else "Turn this reading on to make it a separate pill.")

        def on_reading_toggled(on: bool) -> None:
            sep_cb.setEnabled(bool(on))
            sep_cb.setToolTip("" if on else "Turn this reading on to make it a separate pill.")
            self._save_small(reading_key, on)

        cb.toggled.connect(on_reading_toggled)
        sep_cb.toggled.connect(lambda on: self._save_small(separate_key, on))

        host = QWidget()
        host.setStyleSheet("background: transparent;")
        hl = QHBoxLayout(host)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(12)
        hl.addWidget(cb)
        hl.addWidget(sep_cb)
        return cb, sep_cb, host

    def _sync_party_job_icon_controls(self, jobs_on: bool, tile_on: bool) -> None:
        on = bool(jobs_on)
        box_on = on and bool(tile_on)
        self._party_job_icon_set_row.setVisible(on)
        self._party_job_icon_set.setEnabled(on)
        self._party_job_icon_tile_row.setVisible(on)
        self._party_job_icon_tile_cb.setEnabled(on)
        self._party_job_icon_theme_row.setVisible(on)
        self._party_job_icon_theme.setAttribute(Qt.WA_AlwaysShowToolTips, True)
        self._party_job_icon_theme.setEnabled(box_on)
        hint = "" if box_on else "Turn Box behind icons on to pick a box theme."
        self._party_job_icon_theme.setToolTip(hint)
        self._party_job_icon_theme_row.setToolTip(hint)
        for lbl_attr in ("title_lbl", "desc_lbl"):
            lbl = getattr(self._party_job_icon_theme_row, lbl_attr, None)
            if lbl is not None:
                lbl.setAttribute(Qt.WA_AlwaysShowToolTips, True)
                lbl.setEnabled(box_on)
                lbl.setToolTip(hint)

    def _on_party_job_icons_toggled(self, on: bool) -> None:
        self._sync_party_job_icon_controls(on, self._party_job_icon_tile_cb.isChecked())
        self._save_small("party_job_icons", on)

    def _on_party_job_icon_tile_toggled(self, on: bool) -> None:
        self._sync_party_job_icon_controls(self._party_job_icons_cb.isChecked(), on)
        self._save_small("party_job_icon_tile", on)

    def _sync_party_buff_controls(self, buffs_on: bool, *, snapped: bool = False) -> None:
        on = bool(buffs_on)
        self._party_buffs_max_row.setVisible(on)
        self._party_buffs_max_spin.setEnabled(on)
        self._party_buffs_side_row.setVisible(on)
        self._party_buffs_side_row.set_enabled_with_reason(
            on and not snapped,
            "Snapped bars always place buffs to the left of the game's list.",
            (self._party_buffs_side,),
        )
        self._party_chat2_row.setVisible(on)
        self._party_chat2_row.set_enabled_with_reason(
            on and snapped,
            "Only applies while snapped beside chat Window 2.",
            (self._party_chat2_cb,),
        )

    def _on_party_buffs_toggled(self, on: bool) -> None:
        design = small_addons.party_bars_settings(self.ctx.settings)
        self._sync_party_buff_controls(on, snapped=design["snap"])
        self._save_small("party_buffs", on)

    def _refresh_party_tp_symbol_icons(self, *_args) -> None:
        combo = getattr(self, "_party_tp_symbol", None)
        if combo is None:
            return
        for idx in range(combo.count()):
            sym = combo.itemData(idx)
            combo.setItemIcon(idx, tp_symbol_icon(sym))

    def _on_party_layout_changed(self, value: str) -> None:
        # Preserve free-standing snap=False for players coming from legacy deck/stacked panels.
        had_layout = small_addons.choice(
            self.ctx.settings, "party_bars_layout", small_addons.PARTY_BARS_LAYOUTS, None,
        ) is not None
        legacy_look = self.ctx.settings.get("party_bars_look")
        has_snap = type(self.ctx.settings.get("party_bars_snap")) is bool
        if not had_layout and legacy_look in ("deck", "stacked") and not has_snap:
            self.ctx.settings.set("party_bars_snap", False)
        self._save_party_setting("party_bars_layout", value)

    def _save_party_setting(self, key: str, value) -> None:
        self._save_small(key, value)
        if key in ("party_bars_layout", "party_bars_style", "party_bars_snap"):
            layouts = getattr(self.ctx, "layouts", None)
            if layouts is not None and hasattr(layouts, "changed"):
                layouts.changed.emit()

    def _sync_party_controls(self, design: dict, pe_cfg: dict) -> None:
        layout = design["layout"]
        style = design["style"]
        snap = design["snap"]
        is_numbers = layout == "numbers"
        is_nobox = style == "nobox"

        for combo, val in (
            (self._party_layout, layout),
            (self._party_style, style),
            (
                self._party_tp_symbol,
                small_addons.choice(self.ctx.settings, "party_bars_tp_symbol", small_addons.PARTY_BARS_TP_SYMBOLS, "auto"),
            ),
        ):
            idx = combo.findData(val)
            if idx >= 0 and combo.currentIndex() != idx:
                b = combo.blockSignals(True)
                combo.setCurrentIndex(idx)
                combo.blockSignals(b)

        for cb, val in (
            (self._party_snap_cb, snap),
            (self._party_casting_cb, design["casting"]),
            (self._party_chat2_cb, design["chat2"]),
        ):
            if cb.isChecked() != val:
                b = cb.blockSignals(True)
                cb.setChecked(val)
                cb.blockSignals(b)

        self._party_style_row.set_enabled_with_reason(
            not is_numbers,
            "Numbers only draws directly on the game's party list.",
            (self._party_style,),
        )
        snap_reason = (
            "Numbers only already sits on the game's party list."
            if is_numbers
            else "No Box can't snap because it can't hide the game's party list."
        )
        self._party_snap_row.set_enabled_with_reason(
            not is_numbers and not is_nobox,
            snap_reason,
            (self._party_snap_cb,),
        )
        self._party_tp_symbol_row.set_enabled_with_reason(
            not is_numbers,
            "Numbers only shows TP digits without symbols.",
            (self._party_tp_symbol,),
        )
        self._party_casting_row.set_enabled_with_reason(
            not is_numbers,
            "Casting badges are shown with Stacked or Wide layouts.",
            (self._party_casting_cb,),
        )
        self._party_size_row.set_enabled_with_reason(
            not snap,
            "Matches the game's party list while snapped (shared see-through doesn't apply either).",
            (self._party_size_slider,),
        )
        theme_enabled = is_numbers or style in ("glass", "nobox")
        style_name = PARTY_STYLE_LABELS.get(style, style)
        self._party_theme_row.set_enabled_with_reason(
            theme_enabled,
            f"{style_name} uses its own colors.",
            (self._party_theme,),
        )
        self._party_font_row.set_enabled_with_reason(
            not snap,
            "Matches the game's party list while snapped.",
            (self._party_font,),
        )
        self._sync_party_job_icon_controls(pe_cfg["party_job_icons"], pe_cfg["party_job_icon_tile"])
        self._sync_party_buff_controls(pe_cfg["party_buffs"], snapped=snap)
        self._party_stage.set_place_visible(
            not snap,
            "Snapped to the game's party list (not placed in Layout)." if snap
            else "Position is set on the Layout page.",
        )

    def _save_small(self, key: str, value) -> None:
        self.ctx.settings.set(key, value)
        if key == "player_bars_look":
            self._refresh_player_theme_combo()
            self._refresh_enemy_theme_combo()
            self._refresh_parser_theme_combo()
        if hasattr(self.ctx, "sync_small_addons"):
            self.ctx.sync_small_addons()
        self._refresh_all_previews()

    def _save_parser_board(self, key: str, value) -> None:
        self.ctx.settings.set(key, value)
        if key == "parser_board_look":
            self._refresh_parser_theme_combo()
        if key == "parser_board_box":
            set_see_through_enabled(self._parser_see_through_slider, bool(value), row=self._parser_see_through_row)
        if hasattr(self.ctx, "sync_small_addons"):
            self.ctx.sync_small_addons()
        self._refresh_all_previews()

    def _save_status_panel(self, key: str, value) -> None:
        self.ctx.settings.set(key, value)
        if key == "status_panel_box":
            set_see_through_enabled(
                self._status_panel_see_through_slider, bool(value), row=self._status_panel_see_through_row,
            )
        if hasattr(self.ctx, "sync_small_addons"):
            self.ctx.sync_small_addons()
        self._refresh_all_previews()

    def _save_bag_overlay(self, key: str, value) -> None:
        self.ctx.settings.set(key, value)
        if key == "bag_box":
            set_see_through_enabled(
                self._bag_see_through_slider, bool(value), row=self._bag_see_through_row,
            )
        if hasattr(self.ctx, "sync_small_addons"):
            self.ctx.sync_small_addons()
        self._refresh_all_previews()

    def _menu_switch(self, key: str, name: str, save) -> QCheckBox:
        box = QCheckBox()
        box.setAccessibleName(f"Hide {name} while a game menu is open")
        box.setChecked(overlay_look.hides_in_menus(self.ctx.settings, key))
        box.toggled.connect(lambda on: save(key, on))
        return box

    def _save_loot(self, key: str, value) -> None:
        self.ctx.settings.set(key, value)
        if hasattr(self.ctx, "sync_small_addons"):
            self.ctx.sync_small_addons()
        self._refresh_all_previews()

    def _on_bag_orange_changed(self, value: int) -> None:
        self.ctx.settings.set("bag_orange", value)
        self._bag_red_spin.setMaximum(value)
        if self._bag_red_spin.value() > value:
            b = self._bag_red_spin.blockSignals(True)
            self._bag_red_spin.setValue(value)
            self._bag_red_spin.blockSignals(b)
            self.ctx.settings.set("bag_red", value)
        if hasattr(self.ctx, "sync_small_addons"):
            self.ctx.sync_small_addons()
        self._refresh_all_previews()

    def _on_bag_red_changed(self, value: int) -> None:
        clamped = min(value, self._bag_orange_spin.value())
        if clamped != value:
            b = self._bag_red_spin.blockSignals(True)
            self._bag_red_spin.setValue(clamped)
            self._bag_red_spin.blockSignals(b)
        self._save_bag_overlay("bag_red", clamped)

    def _on_bag_visibility_toggled(self, bag_id: str, visible: bool) -> None:
        cfg = bag_overlay.read(self.ctx.settings)
        hidden = set(cfg["hidden"])
        if visible:
            hidden.discard(bag_id)
        else:
            hidden.add(bag_id)
        ordered = [bid for bid in bag_overlay.BAGS if bid in hidden]
        self._save_bag_overlay("bag_hidden", ordered)

    def _on_stat_overlay_char_toggled(self, *_args) -> None:
        self._on_nexus_char_toggled()
        if hasattr(self.ctx, "sync_small_addons"):
            self.ctx.sync_small_addons()

    def _stats_active_job(self) -> str:
        editor = getattr(self, "_stats_layout_editor", None)
        if editor is not None:
            return editor.current_job
        job = str(getattr(self.ctx, "job", "") or "").upper()
        return job if job in stats_overlay.JOBS else "NIN"

    def _on_stats_layout_changed(self) -> None:
        if hasattr(self.ctx, "sync_small_addons"):
            self.ctx.sync_small_addons()
        self._refresh_all_previews()

    def _save_stats_overlay(self, key: str, value) -> None:
        self.ctx.settings.set(key, value)
        if key == "stats_box":
            set_see_through_enabled(
                self._stats_see_through_slider, bool(value), row=self._stats_see_through_row,
            )
        if hasattr(self.ctx, "sync_small_addons"):
            self.ctx.sync_small_addons()
        self._refresh_all_previews()

    def _on_stats_group_color_picked(self, group_id: str, hex_color: str) -> None:
        raw = self.ctx.settings.get("stats_group_colors")
        saved = dict(raw) if isinstance(raw, dict) else {}
        saved[group_id] = hex_color.lower()
        self._save_stats_overlay("stats_group_colors", saved)

    def _on_stats_cap_color_picked(self, hex_color: str) -> None:
        self._save_stats_overlay("stats_cap_color", hex_color.lower())

    def _on_stats_colors_reset(self) -> None:
        self.ctx.settings.set("stats_group_colors", {})
        self.ctx.settings.set("stats_cap_color", None)
        if hasattr(self.ctx, "sync_small_addons"):
            self.ctx.sync_small_addons()
        self._refresh_all_previews()

    def _on_nexus_char_toggled(self, *_args) -> None:
        bridge = getattr(self.ctx, "bridge", None)
        if bridge is not None and hasattr(bridge, "_apply_addon_characters"):
            bridge._apply_addon_characters()

    def _on_parser_state_changed(self, *_args) -> None:
        if hasattr(self, "_parser_collector_row"):
            self._parser_collector_row.refresh()
        self._refresh_all_previews()

    def _open_parser_page(self) -> None:
        win = self.window()
        if hasattr(win, "show_page"):
            win.show_page("parser")

    def open_parser_card(self) -> None:
        """Jump to Nexus Addons tab, expand the Combat Parser card, and scroll it into view."""
        self.tabs.setCurrentIndex(0)
        bar = self._nexus_bars.get("combat_parser")
        if bar is not None:
            bar.set_expanded(True)
            if isinstance(self.nexus_view, QScrollArea):
                self.nexus_view.ensureWidgetVisible(bar, 0, 120)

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
        self._target_size_slider, t_size_box = self._overlay_size_slider(
            "target", "Enemy target bar size", self._save_overlay)
        tl.addWidget(SettingRow("Overlay size", widgets.OVERLAY_SIZE_HINT, t_size_box))
        self._target_hp_length_slider, t_hp_len_box = self._size_slider(
            "enemy_hp_bar_length", 60, 160, values["enemy_hp_bar_length"], self._save_overlay)
        self._target_hp_length_slider.setAccessibleName("Enemy HP bar length")
        tl.addWidget(SettingRow(
            "HP bar length",
            "Adjusts the enemy HP bar length on its own (60% to 160%), separate from overall size.",
            t_hp_len_box,
        ))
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

        self._target_see_through_slider, t_see_box = self._size_slider(
            "overlay_see_through", 0, 60, values["overlay_see_through"], self._save_overlay)
        self._target_see_through_slider.setAccessibleName("Enemy bar see-through")
        self._target_see_through_row = SettingRow(
            "See-through",
            "Fades the box behind the enemy bar over the game view.",
            t_see_box,
        )
        set_see_through_enabled(
            self._target_see_through_slider, values["enemy_overlay_box"], row=self._target_see_through_row,
        )
        tl.addWidget(self._target_see_through_row)

        self._target_always_red_cb = QCheckBox()
        self._target_always_red_cb.setAccessibleName("Enemy bar health always red")
        self._target_always_red_cb.setChecked(values["enemy_hp_always_red"])
        self._target_always_red_cb.toggled.connect(lambda on: self._save_overlay("enemy_hp_always_red", on))
        tl.addWidget(SettingRow(
            "Enemy bar health always red",
            "Keep the enemy HP fill solid red at any health instead of shifting green → gold → crimson.",
            self._target_always_red_cb,
        ))

        self._target_debuff_timers_cb = QCheckBox()
        self._target_debuff_timers_cb.setAccessibleName("Show debuff timers on enemy bar")
        self._target_debuff_timers_cb.setChecked(self.ctx.settings.get("enemy_bar_debuff_timers") is not False)
        self._target_debuff_timers_cb.toggled.connect(lambda on: self._save_small("enemy_bar_debuff_timers", on))
        tl.addWidget(SettingRow(
            "Show debuff timers on enemy bar",
            "Time left under each debuff icon. Debuffs whose length can't be known (Gravity, Bind, Helix, "
            "Saboteur) show the icon without a number.",
            self._target_debuff_timers_cb,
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
        self._sc_size_slider, sc_size_box = self._overlay_size_slider(
            "skillchain", "Skillchain box size", self._save_overlay)
        scl.addWidget(SettingRow("Overlay size", widgets.OVERLAY_SIZE_HINT, sc_size_box))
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

        self._info_pills_update_note = AddonUpdateNote(
            "Update the VanadielNexus addon in game for separate Info line pills.",
            check=addon_needs_info_pills_update,
        )
        self._protocol_notes.append(self._info_pills_update_note)
        il.addWidget(self._info_pills_update_note)

        self._info_size_slider, i_size_box = self._overlay_size_slider("info", "Info line size", self._save_small)
        il.addWidget(SettingRow("Overlay size", widgets.OVERLAY_SIZE_HINT, i_size_box))
        self._info_look = self._choice_combo("info_look", "Info line look", small_addons.INFO_LOOKS,
                                             small_addons.info_look(self.ctx.settings.get("info_look")), self._save_small)
        il.addWidget(SettingRow("Style", "Show separate icon boxes or a single thin strip.", self._info_look))
        self._info_theme = self._theme_combo("info_theme", "Info line theme", self._save_small)
        il.addWidget(SettingRow("Theme", "Follow the app default or pick a custom theme.", self._info_theme))
        self._info_font = self._font_combo("info_font", "Info line font", self._save_small)
        il.addWidget(SettingRow("Font", "Follow the app default or pick a custom font.", self._info_font))

        sep_zone, sep_speed, sep_dist = small_addons.info_separate(self.ctx.settings)
        self._info_zone, self._info_sep_zone, zone_host = self._info_reading_pair(
            "info_zone_time", "Time in zone", "info_separate_zone_time", sep_zone,
        )
        il.addWidget(SettingRow("Time in zone", "Shows how long you have been in the current area.", zone_host))

        self._info_speed, self._info_sep_speed, speed_host = self._info_reading_pair(
            "info_speed", "Movement speed", "info_separate_speed", sep_speed,
        )
        il.addWidget(SettingRow("Movement speed", "Displays your current movement speed bonus.", speed_host))

        self._info_dist, self._info_sep_dist, dist_host = self._info_reading_pair(
            "info_distance", "Distance to target", "info_separate_distance", sep_dist,
        )
        il.addWidget(SettingRow("Distance to target", "Shows yalms, vertical height difference, and pet distance.", dist_host))

        self._info_separate_note = widgets.label(
            "A separate reading becomes its own pill you can drag anywhere in game.",
            "Caption", wrap=True,
        )
        theme.set_style(self._info_separate_note, "color: @MUTED@; padding: 6px 0 4px 0; background: transparent;")
        il.addWidget(self._info_separate_note)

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
        self._pb_scale_slider, pb_scale_box = self._overlay_size_slider("player", "Player Bars size", self._save_small)
        pl.addWidget(SettingRow("Overlay size", widgets.OVERLAY_SIZE_HINT, pb_scale_box))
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
        party_design = small_addons.party_bars_settings(self.ctx.settings)
        party_bar = AddonBar(
            "Party Bars",
            "Stacked, Wide, or Numbers-only party HP, MP, TP, casting, job icons, and buffs.",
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

        self._party_bars_update_note = AddonUpdateNote(
            "Update the VanadielNexus addon in game for the redesigned Party Bars.",
            check=addon_needs_party_bars_update,
        )
        self._protocol_notes.append(self._party_bars_update_note)
        ptl.addWidget(self._party_bars_update_note)

        self._party_extras_update_note = AddonUpdateNote(
            "Update the VanadielNexus addon in game for party job icons and buffs.",
            check=addon_needs_party_extras_update,
        )
        self._protocol_notes.append(self._party_extras_update_note)
        ptl.addWidget(self._party_extras_update_note)

        self._party_layout = self._choice_combo(
            "party_bars_layout", "Party Bars layout", PARTY_LAYOUT_LABELS,
            party_design["layout"], lambda _k, v: self._on_party_layout_changed(v),
        )
        self._party_layout_row = SettingRow(
            "Layout",
            "Stacked compact rows, Wide columns, or Numbers only on the game's party list.",
            self._party_layout,
        )
        ptl.addWidget(self._party_layout_row)

        self._party_style = self._choice_combo(
            "party_bars_style", "Party Bars style", PARTY_STYLE_LABELS,
            party_design["style"], self._save_party_setting,
        )
        self._party_style_row = SettingRow(
            "Style",
            "Visual look for Stacked and Wide party bars.",
            self._party_style,
        )
        ptl.addWidget(self._party_style_row)

        self._party_snap_cb = QCheckBox()
        self._party_snap_cb.setAccessibleName("Snap to the game's party list")
        self._party_snap_cb.setChecked(party_design["snap"])
        self._party_snap_cb.toggled.connect(lambda on: self._save_party_setting("party_bars_snap", on))
        self._party_snap_row = SettingRow(
            "Snap to the game's party list",
            "Anchor the bars over the game's built-in party list.",
            self._party_snap_cb,
        )
        ptl.addWidget(self._party_snap_row)
        self._party_snap_note = widgets.label(
            "While snapped it covers the game's party list and pet bar, and clicks still go to the game's list.",
            "Caption", wrap=True,
        )
        theme.set_style(self._party_snap_note, "color: @MUTED@; padding: 4px 0 6px 0; background: transparent;")
        ptl.addWidget(self._party_snap_note)

        self._party_tp_symbol = QComboBox()
        self._party_tp_symbol.setAccessibleName("Party TP symbol")
        self._party_tp_symbol.setIconSize(QSize(16, 16))
        self._party_tp_symbol.setMinimumContentsLength(18)   # the icon takes room the style sheet doesn't count
        for sym_key, sym_label in PARTY_TP_SYMBOL_LABELS.items():
            self._party_tp_symbol.addItem(tp_symbol_icon(sym_key), sym_label, sym_key)
        saved_sym = small_addons.choice(
            self.ctx.settings, "party_bars_tp_symbol", small_addons.PARTY_BARS_TP_SYMBOLS, "auto",
        )
        self._party_tp_symbol.setCurrentIndex(max(0, self._party_tp_symbol.findData(saved_sym)))
        self._party_tp_symbol.currentIndexChanged.connect(
            lambda _i: self._save_party_setting("party_bars_tp_symbol", self._party_tp_symbol.currentData()),
        )
        self._party_tp_symbol_row = SettingRow(
            "TP symbol",
            "Match each style's own mark or pick one symbol for every style.",
            self._party_tp_symbol,
        )
        ptl.addWidget(self._party_tp_symbol_row)

        self._party_casting_cb = QCheckBox()
        self._party_casting_cb.setAccessibleName("Show casting")
        self._party_casting_cb.setChecked(party_design["casting"])
        self._party_casting_cb.toggled.connect(lambda on: self._save_party_setting("party_bars_casting", on))
        self._party_casting_row = SettingRow(
            "Show casting",
            "Shows a casting badge beside any party member casting a spell, ability, or weapon skill.",
            self._party_casting_cb,
        )
        ptl.addWidget(self._party_casting_row)

        self._party_size_slider, pt_size_box = self._overlay_size_slider("party", "Party Bars size", self._save_small)
        self._party_size_row = SettingRow(
            "Overlay size",
            f"{widgets.OVERLAY_SIZE_HINT} Numbers only stops at 100%.",
            pt_size_box,
        )
        ptl.addWidget(self._party_size_row)

        self._party_theme = self._theme_combo("party_bars_theme", "Party panel theme", self._save_small)
        self._party_theme_row = SettingRow("Theme", "Follow the app default or pick a custom theme.", self._party_theme)
        ptl.addWidget(self._party_theme_row)

        self._party_font = self._font_combo("party_bars_font", "Party panel font", self._save_small)
        self._party_font_row = SettingRow("Font", "Follow the app default or pick a custom font.", self._party_font)
        ptl.addWidget(self._party_font_row)

        pe_cfg = party_extras.read(self.ctx.settings)
        self._party_job_icons_cb = QCheckBox()
        self._party_job_icons_cb.setAccessibleName("Party job icons")
        self._party_job_icons_cb.setChecked(pe_cfg["party_job_icons"])
        self._party_job_icons_cb.toggled.connect(self._on_party_job_icons_toggled)
        ptl.addWidget(SettingRow(
            "Job icons",
            "Show a job headpiece to the left of each member's name.",
            self._party_job_icons_cb,
        ))

        self._party_job_icon_set = self._choice_combo(
            "party_job_icon_set",
            "Headpiece",
            {"empyrean": "Empyrean", "artifact": "Artifact", "relic": "Relic"},
            pe_cfg["party_job_icon_set"],
            self._save_small,
        )
        self._party_job_icon_set_row = SettingRow(
            "Headpiece",
            "Choose which job armour headpiece to show beside each name.",
            self._party_job_icon_set,
        )
        ptl.addWidget(self._party_job_icon_set_row)

        self._party_job_icon_tile_cb = QCheckBox()
        self._party_job_icon_tile_cb.setAccessibleName("Box behind icons")
        self._party_job_icon_tile_cb.setChecked(pe_cfg["party_job_icon_tile"])
        self._party_job_icon_tile_cb.toggled.connect(self._on_party_job_icon_tile_toggled)
        self._party_job_icon_tile_row = SettingRow(
            "Box behind icons",
            "Show a rounded theme-colored box behind each headpiece.",
            self._party_job_icon_tile_cb,
        )
        ptl.addWidget(self._party_job_icon_tile_row)

        self._party_job_icon_theme = QComboBox()
        self._party_job_icon_theme.setAccessibleName("Box theme")
        self._party_job_icon_theme.addItem("Follow Party bars", "party")
        for tkey, look in overlay_look.themes().items():
            self._party_job_icon_theme.addItem(look["name"], tkey)
        self._party_job_icon_theme.setCurrentIndex(
            max(0, self._party_job_icon_theme.findData(pe_cfg["party_job_icon_theme"]))
        )
        self._party_job_icon_theme.currentIndexChanged.connect(
            lambda _i: self._save_small("party_job_icon_theme", self._party_job_icon_theme.currentData())
        )
        self._party_job_icon_theme_row = SettingRow(
            "Box theme",
            "Follow Party bars or pick any overlay theme for the box.",
            self._party_job_icon_theme,
        )
        ptl.addWidget(self._party_job_icon_theme_row)
        self._sync_party_job_icon_controls(pe_cfg["party_job_icons"], pe_cfg["party_job_icon_tile"])

        self._party_buffs_cb = QCheckBox()
        self._party_buffs_cb.setAccessibleName("Party buffs")
        self._party_buffs_cb.setChecked(pe_cfg["party_buffs"])
        self._party_buffs_cb.toggled.connect(self._on_party_buffs_toggled)
        ptl.addWidget(SettingRow(
            "Buffs",
            "Show a row of buff icons beside each member.",
            self._party_buffs_cb,
        ))

        self._party_buffs_max_spin = _guard_wheel(QSpinBox())
        self._party_buffs_max_spin.setAccessibleName("Most buffs per member")
        self._party_buffs_max_spin.setRange(4, 32)
        self._party_buffs_max_spin.setValue(pe_cfg["party_buffs_max"])
        self._party_buffs_max_spin.valueChanged.connect(lambda v: self._save_small("party_buffs_max", int(v)))
        self._party_buffs_max_row = SettingRow(
            "Most buffs per member",
            "Icons per member before extra buffs collapse into +N (4 to 32).",
            self._party_buffs_max_spin,
        )
        ptl.addWidget(self._party_buffs_max_row)

        self._party_buffs_side = self._choice_combo(
            "party_buffs_side",
            "Buff side",
            {"auto": "Auto (roomier side)", "left": "Left", "right": "Right"},
            pe_cfg["party_buffs_side"],
            self._save_small,
        )
        self._party_buffs_side_row = SettingRow(
            "Buff side",
            "Which side of the party list to place the buff row on.",
            self._party_buffs_side,
        )
        ptl.addWidget(self._party_buffs_side_row)

        self._party_chat2_cb = QCheckBox()
        self._party_chat2_cb.setAccessibleName("Keep clear of chat Window 2")
        self._party_chat2_cb.setChecked(party_design["chat2"])
        self._party_chat2_cb.toggled.connect(lambda on: self._save_party_setting("party_bars_chat2", on))
        self._party_chat2_row = SettingRow(
            "Keep clear of chat Window 2",
            "Turn off after closing Window 2 so buffs may spread further left, up to Most buffs per member.",
            self._party_chat2_cb,
        )
        ptl.addWidget(self._party_chat2_row)

        self._party_buffs_note = widgets.label("Buffs show for your own party only.", "Caption", wrap=True)
        theme.set_style(self._party_buffs_note, "color: @MUTED@; padding: 6px 0 4px 0; background: transparent;")
        ptl.addWidget(self._party_buffs_note)

        pt_chars = PerCharacterRow(self.ctx, "nexus.party_bars")
        self._nexus_char_rows.append(pt_chars)
        ptl.addWidget(pt_chars)

        self._party_preview = PartyBarsPreview()
        self._party_stage = LiveOverlayStage(self._party_preview, on_place_in_layout=self._open_layout)
        party_bar.set_split_body(pt_left, self._party_stage)
        self._sync_party_controls(party_design, pe_cfg)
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

        # 8. Combat Parser (P26: single-collector light multiboxing + in-game board look)
        pb_cfg = read_board_settings(self.ctx.settings)
        parser_bar = AddonBar(
            "Combat Parser",
            "Live in-game DPS board on your parsing character + full per-ability, multi-hit, skillchain/MB and defense breakdown.",
            kind_label="Overlay + App Page", kind_tone="accent",
            extra_pill=("Replaces Scoreboard & Parse", ""),
            checked=pb_cfg["parser_board_enabled"],
            on_check=lambda on: (self._save_parser_board("parser_board_enabled", on), self._refresh_parser_status()),
            on_reload=self._reload_nexus,
        )
        cp_left = QWidget()
        cp_left.setStyleSheet("background: transparent;")
        cpl = QVBoxLayout(cp_left)
        cpl.setContentsMargins(0, 0, 0, 0)
        cpl.setSpacing(6)

        self._parser_update_note = AddonUpdateNote(
            "Update the VanadielNexus addon in game for per-board parser scaling."
        )
        self._protocol_notes.append(self._parser_update_note)
        cpl.addWidget(self._parser_update_note)

        self._parser_collector_row = SingleCollectorRow(self.ctx)
        self._parser_collector_row.changed.connect(lambda _v: self._refresh_all_previews())
        cpl.addWidget(self._parser_collector_row)

        self._parser_size = self._choice_combo(
            "parser_board_size", "Parser board size", BOARD_SIZES,
            pb_cfg["parser_board_size"], self._save_parser_board,
        )
        cpl.addWidget(SettingRow(
            "Board size / detail",
            "Small (compact strip), Medium (Scoreboard), or Detailed (Hit%/Crit%/Top ability + stacked bars).",
            self._parser_size,
        ))

        self._parser_scale_slider, cp_scale_box = self._overlay_size_slider(
            "parser", "Parser board scale", self._save_parser_board,
        )
        cpl.addWidget(SettingRow(
            "Board scale",
            widgets.OVERLAY_SIZE_HINT,
            cp_scale_box,
        ))

        self._parser_look = self._choice_combo(
            "parser_board_look", "Parser board style", BOARD_LOOKS,
            pb_cfg["parser_board_look"], self._save_parser_board,
        )
        cpl.addWidget(SettingRow(
            "Board style",
            "Matches your Nexus overlay family (all 5 looks, or follow your Player bar).",
            self._parser_look,
        ))

        self._parser_theme = QComboBox()
        self._parser_theme.setAccessibleName("Parser board theme")
        self._refresh_parser_theme_combo()
        self._parser_theme.currentIndexChanged.connect(
            lambda _i: self._save_parser_board("parser_board_theme", self._parser_theme.currentData()))
        cpl.addWidget(SettingRow(
            "Theme",
            "Follow the app default, pick a theme, or pick a material for Framed.",
            self._parser_theme,
        ))

        self._parser_font = self._font_combo("parser_board_font", "Parser board font", self._save_parser_board)
        cpl.addWidget(SettingRow(
            "Font",
            "Follow the app default or pick a font just for the parser board.",
            self._parser_font,
        ))

        self._parser_box_cb = QCheckBox()
        self._parser_box_cb.setAccessibleName("Show box behind board")
        self._parser_box_cb.setChecked(pb_cfg["parser_board_box"])
        self._parser_box_cb.toggled.connect(lambda on: self._save_parser_board("parser_board_box", on))
        cpl.addWidget(SettingRow(
            "Show box behind board",
            "Turn off for borderless floating text & bars straight on the game view.",
            self._parser_box_cb,
        ))

        self._parser_see_through_slider, cp_see_box = self._size_slider(
            "overlay_see_through", 0, 60, values["overlay_see_through"], self._save_overlay)
        self._parser_see_through_slider.setAccessibleName("Parser board see-through")
        self._parser_see_through_row = SettingRow(
            "See-through",
            "Fades the box behind the parser board over the game view.",
            cp_see_box,
        )
        set_see_through_enabled(
            self._parser_see_through_slider, pb_cfg["parser_board_box"], row=self._parser_see_through_row,
        )
        cpl.addWidget(self._parser_see_through_row)

        self._parser_max_rows = QComboBox()
        self._parser_max_rows.setAccessibleName("Max rows shown")
        for cap, cap_label in BOARD_MAX_ROWS.items():
            self._parser_max_rows.addItem(cap_label, cap)
        self._parser_max_rows.setCurrentIndex(max(0, self._parser_max_rows.findData(pb_cfg["parser_board_max_rows"])))
        self._parser_max_rows.currentIndexChanged.connect(
            lambda _i: self._save_parser_board("parser_board_max_rows", self._parser_max_rows.currentData()))
        cpl.addWidget(SettingRow(
            "Max rows shown (Alliance cap)",
            "Caps tall alliance lists and pins your own character if outside Top N.",
            self._parser_max_rows,
        ))

        cpl.addWidget(DockSettings(self.ctx.settings, "parser", self._save_parser_board))
        self.parser_open_page_btn = widgets.button("Open Parser Page ↗", on_click=self._open_parser_page)
        cpl.addWidget(SettingRow(
            "Full Combat Parser page",
            "Live DPS graph, multi-hit rounds, defense mitigation, Discord/FFXI/CSV/JSON export, and chat report.",
            self.parser_open_page_btn,
            divider=False,
        ))

        self._parser_preview = ParserBoardPreview()
        self._parser_dock_wrap = DockPreviewWrapper(
            self._parser_preview, label="Parser", default_edge="right", show_status_dot=True,
        )
        self._parser_stage = LiveOverlayStage(
            self._parser_dock_wrap, title="Live Board Preview", on_place_in_layout=self._open_layout,
        )
        parser_bar.set_split_body(cp_left, self._parser_stage)
        self._nexus_bars["combat_parser"] = parser_bar
        lay.addWidget(parser_bar)

        # 9. Job Status Panel (GearSwap mode & job lines overlay)
        sp_on = self.ctx.settings.get("status_panel") is True
        sp_box = self.ctx.settings.get("status_panel_box") is not False
        sp_job_lines = self.ctx.settings.get("status_panel_job_lines") is not False
        sp_bar = AddonBar(
            "Job Status Panel",
            "Shows every GearSwap mode for your current job (highlighting anything off its default) "
            "plus live job info like ninja tools and shadows.",
            kind_label="Overlay", kind_tone="accent",
            extra_pill=("GearSwap", "gold"),
            checked=sp_on,
            on_check=lambda on: (self._save_status_panel("status_panel", on), sp_bar.set_running_state(on)),
            on_reload=self._reload_nexus,
        )
        sp_left = QWidget()
        sp_left.setStyleSheet("background: transparent;")
        spl = QVBoxLayout(sp_left)
        spl.setContentsMargins(0, 0, 0, 0)
        spl.setSpacing(0)

        self._status_panel_size_slider, sp_size_box = self._overlay_size_slider(
            "panel", "Job Status Panel size", self._save_status_panel,
        )
        spl.addWidget(SettingRow(
            "Overlay size",
            widgets.OVERLAY_SIZE_HINT,
            sp_size_box,
        ))

        self._status_panel_theme = self._theme_combo(
            "status_panel_theme", "Job Status Panel theme", self._save_status_panel,
        )
        spl.addWidget(SettingRow(
            "Theme",
            "Follow the app default or pick any Nexus overlay theme.",
            self._status_panel_theme,
        ))

        self._status_panel_font = self._font_combo(
            "status_panel_font", "Job Status Panel font", self._save_status_panel,
        )
        spl.addWidget(SettingRow(
            "Font",
            "Follow the app default or pick a font from the G13 font list.",
            self._status_panel_font,
        ))

        self._status_panel_box_cb = QCheckBox()
        self._status_panel_box_cb.setAccessibleName("Show box behind status panel")
        self._status_panel_box_cb.setChecked(sp_box)
        self._status_panel_box_cb.toggled.connect(lambda on: self._save_status_panel("status_panel_box", on))
        spl.addWidget(SettingRow(
            "Show box behind status panel",
            "Default on. Turn off for borderless floating text straight on the game view.",
            self._status_panel_box_cb,
        ))

        self._status_panel_see_through_slider, sp_see_box = self._size_slider(
            "status_panel_see_through", 0, 60, values["overlay_see_through"], self._save_status_panel,
        )
        self._status_panel_see_through_slider.setAccessibleName("Job Status Panel see-through")
        self._status_panel_see_through_row = SettingRow(
            "See-through",
            "Fades the box behind the status panel over the game view (0% to 60%).",
            sp_see_box,
        )
        set_see_through_enabled(
            self._status_panel_see_through_slider, sp_box, row=self._status_panel_see_through_row,
        )
        spl.addWidget(self._status_panel_see_through_row)

        self._status_panel_job_lines_cb = QCheckBox()
        self._status_panel_job_lines_cb.setAccessibleName("Show job lines")
        self._status_panel_job_lines_cb.setChecked(sp_job_lines)
        self._status_panel_job_lines_cb.toggled.connect(
            lambda on: self._save_status_panel("status_panel_job_lines", on),
        )
        spl.addWidget(SettingRow(
            "Show job lines",
            "Show live job counts (NIN tools, spare toolbags, Utsusemi shadows). Turn off for modes only.",
            self._status_panel_job_lines_cb,
        ))

        sp_chars = PerCharacterRow(self.ctx, "nexus.status_panel")
        sp_chars.changed.connect(self._on_nexus_char_toggled)
        self._nexus_char_rows.append(sp_chars)
        spl.addWidget(sp_chars)

        self._status_panel_preview = StatusPanelPreview()
        self._status_panel_stage = LiveOverlayStage(
            self._status_panel_preview,
            subtitle="Updates in real time as you change size, theme, font, box, see-through, or job lines.",
            foot_text="Position is set on the Layout page or dragged in game (//gs c ps panel reset).",
            on_place_in_layout=self._open_layout,
        )
        sp_bar.set_split_body(sp_left, self._status_panel_stage)
        self._nexus_bars["status_panel"] = sp_bar
        lay.addWidget(sp_bar)

        # 10. Stats Overlay
        st_cfg = stats_overlay.read(self.ctx.settings, self._stats_active_job())
        stats_bar = AddonBar(
            "Stats Overlay",
            "Live combat, haste, Dual Wield, defense, magic, and pet stats in a customizable grid.",
            kind_label="Overlay", kind_tone="accent",
            checked=st_cfg["enabled"],
            on_check=lambda on: (self._save_stats_overlay("stats_overlay", on), stats_bar.set_running_state(on)),
            on_reload=self._reload_nexus,
        )
        st_left = QWidget()
        st_left.setStyleSheet("background: transparent;")
        stl = QVBoxLayout(st_left)
        stl.setContentsMargins(0, 0, 0, 0)
        stl.setSpacing(0)

        self._stats_update_note = AddonUpdateNote(
            "Update the VanadielNexus addon in game to use the Stats Overlay."
        )
        self._protocol_notes.append(self._stats_update_note)
        stl.addWidget(self._stats_update_note)

        style_labels = {
            "plain": "Plain (text only)",
            "pills": "Pills",
            "cards": "Cards",
            "bars": "Bars",
            "strip": "Strip",
        }
        self._stats_style_combo = self._choice_combo(
            "stats_style", "Stats overlay style",
            {key: style_labels.get(key, key.title()) for key in stats_overlay.STYLES},
            st_cfg["style"], self._save_stats_overlay,
        )
        stl.addWidget(SettingRow(
            "Style",
            "Pick how stat cells are drawn in game (Plain has no boxes; Bars show fill toward cap).",
            self._stats_style_combo,
        ))

        self._stats_labels_combo = self._choice_combo(
            "stats_labels", "Stats label length",
            {"short": "Short", "full": "Full"},
            st_cfg["labels"], self._save_stats_overlay,
        )
        stl.addWidget(SettingRow(
            "Labels",
            "Compact abbreviations (Acc, G.Haste, DT) or full names (Accuracy, Gear Haste, Damage Taken).",
            self._stats_labels_combo,
        ))

        self._stats_size_slider, st_size_box = self._overlay_size_slider(
            "stats", "Stats overlay size", self._save_stats_overlay,
        )
        stl.addWidget(SettingRow(
            "Overlay size",
            widgets.OVERLAY_SIZE_HINT,
            st_size_box,
        ))

        self._stats_theme = self._theme_combo("stats_theme", "Stats overlay theme", self._save_stats_overlay)
        stl.addWidget(SettingRow("Theme", "Follow the app default or pick a custom overlay theme.", self._stats_theme))

        self._stats_font = self._font_combo("stats_font", "Stats overlay font", self._save_stats_overlay)
        stl.addWidget(SettingRow("Font", "Follow the app default or pick a font for the stats overlay.", self._stats_font))

        self._stats_box_cb = QCheckBox()
        self._stats_box_cb.setAccessibleName("Show box behind stats")
        self._stats_box_cb.setChecked(st_cfg["box"])
        self._stats_box_cb.toggled.connect(lambda on: self._save_stats_overlay("stats_box", on))
        stl.addWidget(SettingRow(
            "Show box behind stats",
            "Default off. Turn on for a backdrop panel behind the grid.",
            self._stats_box_cb,
        ))

        self._stats_see_through_slider, st_see_box = self._size_slider(
            "stats_see_through", 0, 60, st_cfg["see_through"], self._save_stats_overlay,
        )
        self._stats_see_through_slider.setAccessibleName("Stats overlay see-through")
        self._stats_see_through_row = SettingRow(
            "See-through",
            "Fades the box behind the stats overlay over the game view (0% to 60%).",
            st_see_box,
        )
        set_see_through_enabled(self._stats_see_through_slider, st_cfg["box"], row=self._stats_see_through_row)
        stl.addWidget(self._stats_see_through_row)

        self._stats_menus_cb = self._menu_switch("stats_hide_in_menus", "stats", self._save_stats_overlay)
        stl.addWidget(SettingRow("Hide while a game menu is open", "The game also counts being in a fight as a menu, so this hides it in fights too.", self._stats_menus_cb))

        self._stats_color_pickers = StatsColorPickers()
        self._stats_color_pickers.group_color_picked.connect(self._on_stats_group_color_picked)
        self._stats_color_pickers.cap_color_picked.connect(self._on_stats_cap_color_picked)
        self._stats_color_pickers.reset_requested.connect(self._on_stats_colors_reset)
        stl.addWidget(self._stats_color_pickers)

        st_chars = PerCharacterRow(self.ctx, "nexus.stats_overlay")
        st_chars.changed.connect(self._on_stat_overlay_char_toggled)
        self._nexus_char_rows.append(st_chars)
        stl.addWidget(st_chars)

        self._stats_preview = StatsOverlayPreview()
        self._stats_stage = LiveOverlayStage(
            self._stats_preview,
            subtitle="Updates live as you change style, labels, colors, layout, theme, font, or size.",
            on_place_in_layout=self._open_layout,
        )
        stats_bar.set_split_body(st_left, self._stats_stage)
        self._stats_layout_editor = StatsLayoutEditor(self.ctx, initial_job=self._stats_active_job())
        self._stats_layout_editor.layout_changed.connect(self._on_stats_layout_changed)
        stats_bar.drawer_layout.addWidget(self._stats_layout_editor)
        self._saved_buff_casters = SavedBuffCastersSection(self.ctx)
        self._protocol_notes.append(self._saved_buff_casters.update_note)
        stats_bar.drawer_layout.addWidget(self._saved_buff_casters)
        self._nexus_bars["stats_overlay"] = stats_bar
        lay.addWidget(stats_bar)

        # 11. Bag Readout overlay
        bag_cfg = bag_overlay.read(self.ctx.settings)
        bag_bar = AddonBar(
            "Bag Readout",
            "Live bag fullness with green, orange, and red free-slot warnings plus Gil readout.",
            kind_label="Overlay", kind_tone="accent",
            checked=bag_cfg["enabled"],
            on_check=lambda on: (self._save_bag_overlay("bag_overlay", on), bag_bar.set_running_state(on)),
            on_reload=self._reload_nexus,
        )
        bag_left = QWidget()
        bag_left.setStyleSheet("background: transparent;")
        bgl = QVBoxLayout(bag_left)
        bgl.setContentsMargins(0, 0, 0, 0)
        bgl.setSpacing(0)

        self._bag_update_note = AddonUpdateNote(
            "Update the VanadielNexus addon in game to use the Bag Readout overlay."
        )
        self._protocol_notes.append(self._bag_update_note)
        bgl.addWidget(self._bag_update_note)

        self._bag_layout_combo = self._choice_combo(
            "bag_layout", "Bag readout layout",
            {"row": "Row (wraps ~6 per line)", "column": "Column"},
            bag_cfg["layout"], self._save_bag_overlay,
        )
        bgl.addWidget(SettingRow(
            "Layout",
            "Row fits each bag to its text and wraps onto lines; Column stacks full bag names vertically.",
            self._bag_layout_combo,
        ))

        self._bag_show_combo = self._choice_combo(
            "bag_show", "Bag count format",
            {"both": "Used / Total (Free)", "used": "Used / Total", "free": "Free slots"},
            bag_cfg["show"], self._save_bag_overlay,
        )
        bgl.addWidget(SettingRow(
            "Counts",
            "Choose how each bag's slot count is formatted.",
            self._bag_show_combo,
        ))

        thresh_host = QWidget()
        thresh_host.setStyleSheet("background: transparent;")
        tlay = QHBoxLayout(thresh_host)
        tlay.setContentsMargins(0, 0, 0, 0)
        tlay.setSpacing(8)
        self._bag_orange_spin = _guard_wheel(QSpinBox())
        self._bag_orange_spin.setAccessibleName("Orange free-slot threshold")
        self._bag_orange_spin.setRange(0, 80)
        self._bag_orange_spin.setValue(bag_cfg["orange"])
        self._bag_orange_spin.valueChanged.connect(self._on_bag_orange_changed)
        self._bag_red_spin = _guard_wheel(QSpinBox())
        self._bag_red_spin.setAccessibleName("Red free-slot threshold")
        self._bag_red_spin.setRange(0, bag_cfg["orange"])
        self._bag_red_spin.setValue(bag_cfg["red"])
        self._bag_red_spin.valueChanged.connect(self._on_bag_red_changed)
        tlay.addWidget(widgets.label("Orange ≤", "Caption"))
        tlay.addWidget(self._bag_orange_spin)
        tlay.addWidget(widgets.label("Red ≤", "Caption"))
        tlay.addWidget(self._bag_red_spin)
        bgl.addWidget(SettingRow(
            "Turn orange / red at free slots",
            "Green above orange; orange at or under orange; red at or under red (red cannot exceed orange).",
            thresh_host,
        ))

        self._bag_gil_cb = QCheckBox()
        self._bag_gil_cb.setAccessibleName("Show Gil on bag readout")
        self._bag_gil_cb.setChecked(bag_cfg["gil"])
        self._bag_gil_cb.toggled.connect(lambda on: self._save_bag_overlay("bag_gil", on))
        bgl.addWidget(SettingRow(
            "Show Gil",
            "Displays your current Gil alongside your bags.",
            self._bag_gil_cb,
        ))

        self._bag_size_slider, bag_size_box = self._overlay_size_slider(
            "bags", "Bag readout size", self._save_bag_overlay,
        )
        bgl.addWidget(SettingRow(
            "Overlay size",
            widgets.OVERLAY_SIZE_HINT,
            bag_size_box,
        ))

        self._bag_theme = self._theme_combo("bag_theme", "Bag readout theme", self._save_bag_overlay)
        bgl.addWidget(SettingRow("Theme", "Follow the app default or pick a custom overlay theme.", self._bag_theme))

        self._bag_font = self._font_combo("bag_font", "Bag readout font", self._save_bag_overlay)
        bgl.addWidget(SettingRow("Font", "Follow the app default or pick a font for the bag readout.", self._bag_font))

        self._bag_box_cb = QCheckBox()
        self._bag_box_cb.setAccessibleName("Show box behind bag readout")
        self._bag_box_cb.setChecked(bag_cfg["box"])
        self._bag_box_cb.toggled.connect(lambda on: self._save_bag_overlay("bag_box", on))
        bgl.addWidget(SettingRow(
            "Show box behind bags",
            "Turn off for borderless outlined text straight on the game view.",
            self._bag_box_cb,
        ))

        self._bag_see_through_slider, bag_see_box = self._size_slider(
            "bag_see_through", 0, 60, bag_cfg["see_through"], self._save_bag_overlay,
        )
        self._bag_see_through_slider.setAccessibleName("Bag readout see-through")
        self._bag_see_through_row = SettingRow(
            "See-through",
            "Fades the box behind the bag readout over the game view (0% to 60%).",
            bag_see_box,
        )
        set_see_through_enabled(self._bag_see_through_slider, bag_cfg["box"], row=self._bag_see_through_row)
        bgl.addWidget(self._bag_see_through_row)

        self._bag_menus_cb = self._menu_switch("bag_hide_in_menus", "bag readout", self._save_bag_overlay)
        bgl.addWidget(SettingRow("Hide while a game menu is open", "The game also counts being in a fight as a menu, so this hides it in fights too.", self._bag_menus_cb))

        # Individual switch for every bag from BAGS (all on by default; only owned bags show in game)
        bags_box = QWidget()
        bags_box.setStyleSheet("background: transparent;")
        bags_v = QVBoxLayout(bags_box)
        bags_v.setContentsMargins(0, 10, 0, 6)
        bags_v.setSpacing(6)
        bags_hdr = widgets.label("Visible bags")
        bags_hdr.setStyleSheet("font-weight: 600; background: transparent;")
        bags_desc = widgets.label(
            "All bags start on; uncheck any bag to hide it. Only bags the character owns appear in game.",
            "Caption", wrap=True,
        )
        theme.set_style(bags_desc, "color: @MUTED@; background: transparent;")
        bags_v.addWidget(bags_hdr)
        bags_v.addWidget(bags_desc)
        bags_flow_host = QWidget()
        bags_flow_host.setStyleSheet("background: transparent;")
        bags_flow = widgets.FlowLayout(bags_flow_host, spacing=8)
        self._bag_switches: dict[str, QCheckBox] = {}
        hidden_set = set(bag_cfg["hidden"])
        for bag_id, bag_label in bag_overlay.BAGS.items():
            cb = QCheckBox(bag_label)
            cb.setStyleSheet("background: transparent;")
            cb.setChecked(bag_id not in hidden_set)
            cb.toggled.connect(lambda on, bid=bag_id: self._on_bag_visibility_toggled(bid, on))
            bags_flow.addWidget(cb)
            self._bag_switches[bag_id] = cb
        bags_v.addWidget(bags_flow_host)
        bgl.addWidget(bags_box)

        bag_chars = PerCharacterRow(self.ctx, "nexus.bag_overlay")
        bag_chars.changed.connect(self._on_stat_overlay_char_toggled)
        self._nexus_char_rows.append(bag_chars)
        bgl.addWidget(bag_chars)

        self._bag_preview = BagReadoutPreview()
        self._bag_stage = LiveOverlayStage(
            self._bag_preview,
            subtitle="Updates live as you change layout, counts, thresholds, bags, theme, font, or size.",
            on_place_in_layout=self._open_layout,
        )
        bag_bar.set_split_body(bag_left, self._bag_stage)
        self._nexus_bars["bag_overlay"] = bag_bar
        lay.addWidget(bag_bar)

        # 12. Loot pop-ups
        loot_cfg = loot_popups.read(self.ctx.settings)
        loot_bar = AddonBar(
            "Loot Pop-ups",
            "Shows what dropped and what you got. Click an item to cast lots, or Pass on it.",
            kind_label="Overlay", kind_tone="accent",
            checked=loot_cfg["enabled"],
            on_check=lambda on: (self._save_loot("loot_popups", on), loot_bar.set_running_state(on)),
            on_reload=self._reload_nexus,
        )
        loot_left = QWidget()
        loot_left.setStyleSheet("background: transparent;")
        ltl = QVBoxLayout(loot_left)
        ltl.setContentsMargins(0, 0, 0, 0)
        ltl.setSpacing(0)
        self._loot_update_note = AddonUpdateNote(
            "Update the VanadielNexus addon in game to use the Loot Pop-ups.", check=addon_needs_loot_update,
        )
        self._protocol_notes.append(self._loot_update_note)
        ltl.addWidget(self._loot_update_note)
        details = {
            "loot_pool": "Click the item to cast lots; Pass is the small button. Nothing is lotted without your click.",
            "loot_got": "Items you win from the treasure pool.",
            "loot_gil": "Gil from the enemies you defeat.",
            "loot_crystals": "Turn off to skip them, both in the pool and when you get them.",
        }
        self._loot_switches: dict[str, QCheckBox] = {}
        for key, title in loot_popups.SHOWN.items():
            box = QCheckBox()
            box.setAccessibleName(title)
            box.setChecked(loot_cfg[key[5:]])
            box.toggled.connect(lambda on, k=key: self._save_loot(k, on))
            self._loot_switches[key] = box
            ltl.addWidget(SettingRow(title, details[key], box))
        self._loot_seconds = self._choice_combo(
            "loot_seconds", "How long pool items stay", loot_popups.SECONDS, loot_cfg["seconds"], self._save_loot,
        )
        ltl.addWidget(SettingRow(
            "Pool items stay for",
            "Pointing at an item keeps it up. //vn loot brings back everything still in the pool.",
            self._loot_seconds,
        ))
        self._loot_size_slider, loot_size_box = self._overlay_size_slider("loot", "Loot pop-ups size", self._save_loot)
        ltl.addWidget(SettingRow("Overlay size", widgets.OVERLAY_SIZE_HINT, loot_size_box))
        self._loot_theme = self._theme_combo("loot_theme", "Loot pop-ups theme", self._save_loot)
        ltl.addWidget(SettingRow("Theme", "Follow the app default or pick a custom overlay theme.", self._loot_theme))
        self._loot_font = self._font_combo("loot_font", "Loot pop-ups font", self._save_loot)
        ltl.addWidget(SettingRow("Font", "Follow the app default or pick a font for the pop-ups.", self._loot_font))
        self._loot_see_through_slider, loot_see_box = self._size_slider(
            "loot_see_through", 0, 60, loot_cfg["see_through"], self._save_loot,
        )
        self._loot_see_through_slider.setAccessibleName("Loot pop-ups see-through")
        ltl.addWidget(SettingRow("See-through", "Fades the boxes over the game view (0% to 60%).", loot_see_box))
        self._loot_menus_cb = self._menu_switch("loot_hide_in_menus", "loot pop-ups", self._save_loot)
        ltl.addWidget(SettingRow("Hide while a game menu is open", "On to start with, so a pop-up never lands under a click meant for a menu. Fights count as a menu too; "
            "the time left waits while they are hidden.", self._loot_menus_cb))
        self.loot_treasury_btn = widgets.button("Edit Treasury lists", on_click=self.open_treasury_tab)
        ltl.addWidget(SettingRow(
            "Treasury lists",
            "Edit Treasury's Pass, Lot, and Drop lists on the Treasury tab. Loot Pop-ups don't need Treasury.",
            self.loot_treasury_btn,
        ))
        loot_chars = PerCharacterRow(self.ctx, "nexus.loot_popups")
        loot_chars.changed.connect(self._on_stat_overlay_char_toggled)
        self._nexus_char_rows.append(loot_chars)
        ltl.addWidget(loot_chars)
        self._loot_preview = LootPopupsPreview()
        self._loot_stage = LiveOverlayStage(
            self._loot_preview,
            subtitle="Sample drops. The line under each one is its time left.",
            on_place_in_layout=self._open_layout,
        )
        loot_bar.set_split_body(loot_left, self._loot_stage)
        self._nexus_bars["loot_popups"] = loot_bar
        lay.addWidget(loot_bar)

        # 10. In-Game Tools (AzureSets by job, Auto-Accept Invites, Find items in chat)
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
        self.trusted_names = TrustedNamesWidget(self.ctx, self._save_small)
        self.invite_names = self.trusted_names.input_box
        tools_bar.drawer_layout.addWidget(self.trusted_names)
        self._find_cb = QCheckBox()
        self._find_cb.setChecked(self.ctx.settings.get("find_in_chat") is True)
        self._find_cb.toggled.connect(lambda on: self._save_small("find_in_chat", on))
        tools_bar.drawer_layout.addWidget(SettingRow(
            "Find items in chat",
            "Type //vn find and part of an item name to search all characters' bags.",
            self._find_cb,
        ))
        self._find_count = _guard_wheel(QSpinBox())   # scrolling the page never changes it
        self._find_count.setAccessibleName("Find results to show")
        self._find_count.setRange(3, small_addons.FIND_RESULTS_MOST)
        self._find_count.setValue(small_addons.find_result_count(self.ctx.settings.get("find_result_count")))
        self._find_count.valueChanged.connect(lambda n: self.ctx.settings.set("find_result_count", n))
        tools_bar.drawer_layout.addWidget(SettingRow(
            "Find results to show",
            "How many matches //vn find lists in chat before it says how many more there are.",
            self._find_count,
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
            enemy_hp_bar_length=self._target_hp_length_slider,
            enemy_see_through=self._target_see_through_slider,
            parser_see_through=self._parser_see_through_slider,
            skillchain_override=self._sc_theme,
            burst_glow=self._burst_glow,
            burst_motion=self._burst_motion,
            burst_glow_size=self._burst_glow_size,
            burst_sound=self._burst_sound,
            go_sound=self._go_sound,
            skillchain_size=self._sc_size_slider,
            target_size=self._target_size_slider,
            text_size=self.defaults_strip.text_size,
            apply_all_sizes_btn=self.defaults_strip.apply_all_sizes_btn,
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

    def _refresh_parser_theme_combo(self) -> None:
        resolved = resolve_board_look(self.ctx.settings)
        is_classic = resolved in overlay_look.ENEMY_CLASSIC_LOOKS
        # F25 parity: "Same as Player bar" takes the Player bar's colours too, so the theme is locked.
        follows = read_board_settings(self.ctx.settings)["parser_board_look"] == "same"
        combo = self._parser_theme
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
        current = self.ctx.settings.get("parser_board_theme") or "global"
        combo.setCurrentIndex(max(0, combo.findData(current)))
        combo.setEnabled(not is_classic)
        combo.blockSignals(blocked)

    def _refresh_parser_status(self) -> None:
        bar = self._nexus_bars.get("combat_parser")
        if bar is None:
            return
        cfg = read_board_settings(self.ctx.settings)
        active = getattr(self.ctx.bridge, "parser_character", None)
        if active and cfg["parser_board_enabled"]:
            bar.set_running_state(True, f"Collecting · {active}")
        elif active:
            bar.set_running_state(True, f"App only · {active}")
        elif cfg["parser_board_enabled"]:
            bar.set_running_state(True, "Board on")
        else:
            bar.set_running_state(False, "Off")

    def _refresh_all_previews(self) -> None:
        settings = self.ctx.settings
        values = overlay_look.read(settings)
        burst = overlay_look.burst_options(settings)
        see = values["overlay_see_through"]

        sizes = {kind: overlay_sizes.size(settings, kind) for kind in overlay_sizes.KEYS}
        drawn_sizes = {kind: overlay_sizes.drawn(settings, kind) for kind in overlay_sizes.KEYS}

        # Keep every overlay size slider and shared see-through readout in step across the strip and cards.
        for slider, val in (
            (self._target_size_slider, sizes["target"]),
            (self._sc_size_slider, sizes["skillchain"]),
            (self._info_size_slider, sizes["info"]),
            (self._pb_scale_slider, sizes["player"]),
            (self._party_size_slider, sizes["party"]),
            (self._parser_scale_slider, sizes["parser"]),
            (self._status_panel_size_slider, sizes["panel"]),
            (self._stats_size_slider, sizes["stats"]),
            (self._bag_size_slider, sizes["bags"]),
            (self._loot_size_slider, sizes["loot"]),
            (self._target_hp_length_slider, values["enemy_hp_bar_length"]),
            (self.defaults_strip.see_through, see),
            (self._target_see_through_slider, see),
            (self._parser_see_through_slider, see),
        ):
            if slider.value() != val:
                b = slider.blockSignals(True)
                slider.setValue(val)
                slider.blockSignals(b)
            if hasattr(slider, "readout"):
                slider.readout.setText(f"{val}%")

        set_see_through_enabled(
            self._target_see_through_slider, values["enemy_overlay_box"], row=self._target_see_through_row,
        )

        # Target bar
        resolved_look = overlay_look.resolve_enemy_look(settings)
        theme_key = ("player_bars_theme" if values["enemy_overlay_look"] == "same"
                     else "enemy_overlay_theme")   # F25: the preview matches the game
        raw_theme = settings.get(theme_key) or "global"
        material = overlay_look.MATERIAL_THEMES.get(raw_theme) if resolved_look == "framed" else None
        t_look = material or self._effective_theme(theme_key)
        t_font = self._effective_font("enemy_overlay_font")
        hp_len = values["enemy_hp_bar_length"]
        self._target_preview.show_level = values["enemy_quiet_check"]
        self._target_preview.set_target(
            t_look,
            drawn_sizes["target"],
            see,
            t_font,
            enemy_look=resolved_look,
            show_box=values["enemy_overlay_box"],
            always_red=values["enemy_hp_always_red"],
            material_mark=material["mark"] if material else 0,
            hp_length_pct=hp_len,
            show_debuff_timers=settings.get("enemy_bar_debuff_timers") is not False,
        )
        if resolved_look in overlay_look.ENEMY_CLASSIC_LOOKS:
            meta_name = overlay_look.ENEMY_LOOKS[resolved_look]
        elif resolved_look == "framed":
            meta_name = f"Framed · {t_look['name']}"
        else:
            meta_name = t_look["name"]
        hp_meta = f" · HP {hp_len}%" if hp_len != 100 else ""
        self._target_stage.meta_pill.setText(f"{sizes['target']}% · {meta_name}{hp_meta}")

        # Skillchain box
        sc_look = self._effective_theme("skillchain_overlay_theme")
        sc_font = self._effective_font("skillchain_overlay_font")
        self._sc_preview.set_style(sc_look, drawn_sizes["skillchain"], see, sc_font)
        self._sc_stage.meta_pill.setText(f"{sizes['skillchain']}% · {sc_look['name']}")

        # Burst glow
        self._burst_preview.set_burst(burst["burst_glow"], burst["burst_glow_size"], burst["burst_motion"],
                                      settings.get("overlay_font") or OVERLAY_FONTS[0])
        self._burst_stage.meta_pill.setText(
            "Off" if burst["burst_glow"] == "off" else f"{burst['burst_glow_size'].title()} · {burst['burst_glow'].title()}"
        )

        # Info line
        i_look = self._effective_theme("info_theme")
        i_font = self._effective_font("info_font")
        i_zone = settings.get("info_zone_time") is True
        i_speed = settings.get("info_speed") is True
        i_dist = settings.get("info_distance") is True
        i_sep = small_addons.info_separate(settings)
        for reading_on, sep_cb in (
            (i_zone, self._info_sep_zone),
            (i_speed, self._info_sep_speed),
            (i_dist, self._info_sep_dist),
        ):
            sep_cb.setEnabled(reading_on)
            sep_cb.setToolTip("" if reading_on else "Turn this reading on to make it a separate pill.")
        self._info_preview.set_info(
            i_look, small_addons.info_look(settings.get("info_look")),
            i_zone, i_speed, i_dist,
            drawn_sizes["info"], see, i_font,
            separate=i_sep,
        )
        self._info_stage.meta_pill.setText(f"{sizes['info']}% · {i_look['name']}")

        # Player bars
        p_bar_look = small_addons.choice(settings, "player_bars_look", small_addons.PLAYER_LOOKS)
        p_bar_size = small_addons.choice(settings, "player_bars_size", small_addons.BAR_SIZES)
        p_pet_look = small_addons.choice(settings, "pet_bars_look", small_addons.PET_LOOKS)
        p_pet_size = small_addons.choice(settings, "pet_bars_size", small_addons.PET_SIZES)
        p_pet_details = small_addons.choice(settings, "pet_bars_details", {"saved", "show", "hide"})
        p_pet_down = settings.get("pet_bars_down") is True
        p_raw_theme = settings.get("player_bars_theme") or "global"
        p_resolved_look = "framed" if p_bar_look == "saved" else p_bar_look
        p_mat = overlay_look.MATERIAL_THEMES.get(p_raw_theme) if p_resolved_look == "framed" else None
        p_look = p_mat or self._effective_theme("player_bars_theme")
        p_font = self._effective_font("player_bars_font")
        self._pb_preview.set_player(
            p_look, drawn_sizes["player"], see, p_font,
            bar_look=p_bar_look,
            bar_size=p_bar_size,
            material_mark=p_mat["mark"] if p_mat else 0,
            pet_look=p_pet_look,
            pet_size=p_pet_size,
            pet_details=p_pet_details,
            pet_down=p_pet_down,
        )
        if p_resolved_look in small_addons.CLASSIC_LOOKS:
            p_meta = small_addons.CLASSIC_LOOKS[p_resolved_look]
        elif p_mat:
            p_meta = f"Framed · {p_mat['name']}"
        else:
            p_meta = f"{small_addons.PLAYER_LOOKS.get(p_bar_look, p_bar_look)} · {p_look['name']}"
        self._pb_stage.meta_pill.setText(f"{sizes['player']}% · {p_meta}")

        # Party bars
        pt_design = small_addons.party_bars_settings(settings)
        pt_look = self._effective_theme("party_bars_theme")
        pt_font = self._effective_font("party_bars_font")
        pe_cfg = party_extras.read(settings)
        self._sync_party_controls(pt_design, pe_cfg)
        icon_theme_key = pe_cfg["party_job_icon_theme"]
        icon_tile_theme = (
            pt_look if icon_theme_key == "party"
            else overlay_look.themes().get(icon_theme_key, pt_look)
        )
        self._party_preview.set_party(
            pt_look, drawn_sizes["party"], see, pt_font,
            layout=pt_design["layout"],
            style=pt_design["style"],
            snap=pt_design["snap"],
            casting=pt_design["casting"],
            chat2=pt_design["chat2"],
            tp_symbol=pt_design["tp_symbol"],
            show_job_icons=pe_cfg["party_job_icons"],
            job_icon_set=pe_cfg["party_job_icon_set"],
            job_icon_tile=pe_cfg["party_job_icon_tile"],
            job_icon_theme=icon_tile_theme,
            show_buffs=pe_cfg["party_buffs"],
            buffs_max=pe_cfg["party_buffs_max"],
            buffs_side=pe_cfg["party_buffs_side"],
        )
        layout_lbl = PARTY_LAYOUT_LABELS.get(pt_design["layout"], pt_design["layout"])
        if pt_design["layout"] == "numbers":
            self._party_stage.meta_pill.setText(f"{sizes['party']}% · {layout_lbl} · {pt_look['name']}")
        else:
            style_lbl = PARTY_STYLE_LABELS.get(pt_design["style"], pt_design["style"])
            mode_lbl = "Snapped" if pt_design["snap"] else f"{sizes['party']}%"
            theme_part = f" · {pt_look['name']}" if pt_design["style"] in ("glass", "nobox") else ""
            self._party_stage.meta_pill.setText(f"{mode_lbl} · {layout_lbl} · {style_lbl}{theme_part}")

        # Combat Parser board
        cp_cfg = read_board_settings(settings)
        set_see_through_enabled(
            self._parser_see_through_slider, cp_cfg["parser_board_box"], row=self._parser_see_through_row,
        )
        cp_resolved = resolve_board_look(settings)
        cp_theme_key = ("player_bars_theme" if cp_cfg["parser_board_look"] == "same"
                        else "parser_board_theme")
        cp_raw_theme = settings.get(cp_theme_key) or "global"
        cp_mat = overlay_look.MATERIAL_THEMES.get(cp_raw_theme) if cp_resolved == "framed" else None
        cp_look = cp_mat or self._effective_theme(cp_theme_key)
        cp_font = self._effective_font("parser_board_font")
        cp_pref = small_addons.parser_collector(settings.get("parser_collector"))
        cp_collector = (
            getattr(self.ctx.bridge, "parser_character", None)
            or (cp_pref.capitalize() if cp_pref != "auto" else "Kaelen")
        )
        self._parser_preview.set_board(
            cp_look,
            board_size=cp_cfg["parser_board_size"],
            board_look=cp_resolved,
            show_box=cp_cfg["parser_board_box"],
            material_mark=cp_mat["mark"] if cp_mat else 0,
            max_rows=cp_cfg["parser_board_max_rows"],
            collector_name=cp_collector,
            see_through=see,
            font_family=cp_font,
            scale_pct=drawn_sizes["parser"],
        )
        cp_dock_look = ParserBoardPreview._CLASSIC_THEMES.get(cp_resolved, cp_look)
        self._parser_dock_wrap.configure_dock(
            enabled=settings.get("parser_dock") is True,
            edge=small_addons.choice(
                settings, "parser_dock_edge", small_addons.DOCK_EDGES, small_addons.DOCK_DEFAULT_EDGE["parser"],
            ),
            tab=small_addons.choice(settings, "parser_dock_tab", small_addons.DOCK_TABS, "live"),
            slide=small_addons.choice(settings, "parser_dock_slide", small_addons.DOCK_SLIDES, "smooth"),
            look=cp_dock_look,
            show_box=cp_cfg["parser_board_box"],
            see_through=see,
            font_family=cp_font,
            readout="14.8k/s",
        )
        base_px = {"small": 248, "medium": 348, "detailed": 524}.get(cp_cfg["parser_board_size"], 348)
        size_px = f"{round(base_px * drawn_sizes['parser'] / 100)} px"
        if cp_resolved in overlay_look.ENEMY_CLASSIC_LOOKS:
            cp_meta = BOARD_LOOKS[cp_resolved]
        elif cp_resolved == "framed":
            cp_meta = f"Framed · {cp_look['name']}"
        else:
            cp_meta = cp_look["name"]
        self._parser_stage.meta_pill.setText(f"{cp_cfg['parser_board_size'].title()} · {sizes['parser']}% · {cp_meta} · {size_px}")
        self._refresh_parser_status()

        # Sync G13 overlay on/off state in case it was toggled on G13 Controls
        g13_bar = self._nexus_bars.get("g13_overlay")
        if g13_bar is not None:
            g13_on = settings.get("g13_overlay") is True
            b = g13_bar.checkbox.blockSignals(True)
            g13_bar.checkbox.setChecked(g13_on)
            g13_bar.checkbox.blockSignals(b)
            g13_bar.set_running_state(g13_on)

        # Job Status Panel
        sp_raw_see = settings.get("status_panel_see_through")
        sp_see = (max(0, min(60, int(sp_raw_see)))
                  if isinstance(sp_raw_see, (int, float)) and not isinstance(sp_raw_see, bool)
                  else see)
        if self._status_panel_see_through_slider.value() != sp_see:
            b = self._status_panel_see_through_slider.blockSignals(True)
            self._status_panel_see_through_slider.setValue(sp_see)
            self._status_panel_see_through_slider.blockSignals(b)
        if hasattr(self._status_panel_see_through_slider, "readout"):
            self._status_panel_see_through_slider.readout.setText(f"{sp_see}%")
        sp_box = settings.get("status_panel_box") is not False
        sp_job_lines = settings.get("status_panel_job_lines") is not False
        set_see_through_enabled(
            self._status_panel_see_through_slider, sp_box, row=self._status_panel_see_through_row,
        )
        sp_look = self._effective_theme("status_panel_theme")
        sp_font = self._effective_font("status_panel_font")
        self._status_panel_preview.set_panel(
            sp_look, drawn_sizes["panel"], sp_see, sp_font, show_box=sp_box, show_job_lines=sp_job_lines,
        )
        self._status_panel_stage.meta_pill.setText(f"{sizes['panel']}% · {sp_look['name']} · {sp_font}")

        # Stats Overlay
        st_cfg = stats_overlay.read(settings, self._stats_active_job())
        set_see_through_enabled(self._stats_see_through_slider, st_cfg["box"], row=self._stats_see_through_row)
        st_look = self._effective_theme("stats_theme")
        st_font = self._effective_font("stats_font")
        self._stats_color_pickers.refresh(
            st_cfg["colors"], st_cfg["cap_color"], is_light=bool(st_look.get("light")),
        )
        if hasattr(self, "_stats_layout_editor"):
            self._stats_layout_editor.set_overlay_light(bool(st_look.get("light")))
            self._stats_layout_editor.refresh()
        self._stats_preview.set_stats_state(
            st_look,
            style=st_cfg["style"],
            labels=st_cfg["labels"],
            columns=st_cfg["columns"],
            rows=st_cfg["rows"],
            cells=st_cfg["cells"],
            colors=st_cfg["colors"],
            cap_color=st_cfg["cap_color"],
            size_pct=drawn_sizes["stats"],
            see_through=st_cfg["see_through"],
            show_box=st_cfg["box"],
            font_family=st_font,
        )
        st_box_lbl = "Box ON" if st_cfg["box"] else "Box OFF"
        self._stats_stage.meta_pill.setText(
            f"{st_cfg['style'].title()} · {sizes['stats']}% · {st_box_lbl} · {st_look['name']}"
        )

        # Bag Readout
        bag_cfg = bag_overlay.read(settings)
        set_see_through_enabled(self._bag_see_through_slider, bag_cfg["box"], row=self._bag_see_through_row)
        bag_look = self._effective_theme("bag_theme")
        bag_font = self._effective_font("bag_font")
        self._bag_preview.set_bag_state(
            bag_look,
            layout=bag_cfg["layout"],
            show=bag_cfg["show"],
            hidden=bag_cfg["hidden"],
            gil=bag_cfg["gil"],
            orange=bag_cfg["orange"],
            red=bag_cfg["red"],
            size_pct=drawn_sizes["bags"],
            see_through=bag_cfg["see_through"],
            show_box=bag_cfg["box"],
            font_family=bag_font,
        )
        layout_lbl = "Column" if bag_cfg["layout"] == "column" else "Row"
        box_lbl = "Box ON" if bag_cfg["box"] else "Box OFF"
        self._bag_stage.meta_pill.setText(f"{layout_lbl} · {sizes['bags']}% · {box_lbl} · {bag_look['name']}")

        # Loot pop-ups
        loot_look = self._effective_theme("loot_theme")
        self._loot_preview.set_loot_state(loot_look, loot_popups.read(settings), size_pct=drawn_sizes["loot"],
                                          font_family=self._effective_font("loot_font"))
        self._loot_stage.meta_pill.setText(f"{sizes['loot']}% · {loot_look['name']}")

        self.defaults_strip.refresh_summary()

    # --- Tab 1: Windower Addons (S60 Option C) ------------------------------

    def _row_for_proxy_index(self, index) -> dict | None:
        if not index.isValid():
            return None
        src = self.table.proxy.mapToSource(index)
        if not src.isValid() or not (0 <= src.row() < len(self.table.model_.rows)):
            return None
        return self.table.model_.rows[src.row()]

    def _has_update(self, row: dict) -> bool:
        return bool(row) and self.updates.get(row["name"], {}).get("status") == "update_available"

    def _row_chips(self, row: dict) -> list[tuple[str, str]]:
        return table_chips(row, session_list_for_bridge(getattr(self.ctx, "bridge", None)))

    def _loaded_text(self, row: dict) -> str:
        return chips_display_text(self._row_chips(row))

    def _loaded_tooltip(self, row: dict) -> str:
        return chips_tooltip(row, session_list_for_bridge(getattr(self.ctx, "bridge", None)))

    def _name_tooltip(self, row: dict) -> str:
        parts = [row["name"]]
        parts.append("Plugin" if row.get("kind") == "plugins" else "Addon")
        if self._has_update(row):
            n = len(self.updates[row["name"]].get("changed") or ())
            parts.append(f"Update available ({n} file{'s' if n != 1 else ''} changed)")
        if row.get("autoload"):
            src = ", ".join(row.get("autoload_sources") or ())
            parts.append(f"Starts with game ({src})" if src else "Starts with game")
        return " · ".join(parts)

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

        self.table = DataTable([
            Column("Name", "name", 185,
                   tone=lambda r: theme.ACCENT if r["name"] == windower.ADDON_NAME else None,
                   tooltip=self._name_tooltip),
            Column("Loaded", self._loaded_text, 195, tooltip=self._loaded_tooltip),
            Column("What it does", lambda r: r.get("description") or "—", 180, stretch=True,
                   tone=lambda r: None if r.get("description") else theme.FAINT),
        ], sort_column=0, name="addons")
        self.table.setItemDelegateForColumn(
            0, AddonNameDelegate(self._row_for_proxy_index, self._has_update, self.table),
        )
        self.table.setItemDelegateForColumn(
            1, LoadedChipsDelegate(self._row_for_proxy_index, self._row_chips, self.table),
        )
        self.toolbar.text_changed.connect(self._on_search_changed)
        self.kind.currentTextChanged.connect(self._apply_filters)
        self.autoload_only.toggled.connect(self._apply_filters)
        self.table.selectionModel().selectionChanged.connect(self._on_table_selection_changed)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._context_menu)
        self.table.row_activated.connect(self._on_row_activated)

        self.legend_bar = LoadedLegendBar()
        self.count = self.legend_bar.count_label

        left_pane = QWidget()
        ll = QVBoxLayout(left_pane)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(6)
        ll.addWidget(self.table, 1)
        ll.addWidget(self.legend_bar)

        self.details_panel = AddonDetailsPanel(self.ctx)
        self.details_panel.hide()
        self.details_panel.close_requested.connect(self._close_details_panel)
        self.details_panel.character_toggled.connect(self._on_windower_char_toggled)
        self.details_panel.reload_ticked_requested.connect(lambda r: self._reload_windower_addon(r["name"]))
        self.details_panel.reapply_boxes_requested.connect(self._reapply_boxes)
        self.details_panel.plugin_action_requested.connect(self._live_for_row)
        self.details_panel.toggle_autoload_requested.connect(self._toggle_autoload_for)
        self.details_panel.update_requested.connect(self._update_row)
        self.details_panel.open_folder_requested.connect(lambda r: self.ctx.open_path(r["folder"]))
        self.details_panel.settings_saved.connect(self._on_inline_settings_saved)
        self.details_panel.command_copied.connect(lambda cmd: self.status(f"Copied {cmd}"))
        self.details_panel.treasury_lists_requested.connect(self.open_treasury_tab)

        # Convenient aliases for panel buttons (kept in sync with the selected row)
        self.autoload_btn = self.details_panel.startup_btn
        self.load_btn = self.details_panel.plugin_load_btn
        self.unload_btn = self.details_panel.plugin_unload_btn
        self.reload_btn = self.details_panel.reload_ticked_btn
        self.reapply_btn = self.details_panel.reapply_btn
        self.update_btn = self.details_panel.updates_btn

        self.windower_split = widgets.Splitter(Qt.Horizontal)
        self.windower_split.setChildrenCollapsible(False)
        self.windower_split.addWidget(left_pane)
        self.windower_split.addWidget(self.details_panel)
        self.windower_split.setStretchFactor(0, 3)
        self.windower_split.setStretchFactor(1, 1)
        self.windower_split.remember(self.ctx.settings, "addons_details")

        self.choose_btn = widgets.button("Choose Windower folder", "primary", self._choose_windower)
        self.empty = widgets.EmptyState("Windower folder not found",
                                        "Point the app at the folder that contains windower.exe.", self.choose_btn)

        self.hint = widgets.label(
            "Click any character box to load or unload live; use Re-apply boxes after manual //lua commands.",
            "Caption", wrap=True,
        )

        content = QWidget()
        cl = QVBoxLayout(content)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(10)
        cl.addWidget(self.toolbar)
        cl.addWidget(self.windower_split, 1)
        cl.addWidget(self.hint)

        self._esc_shortcut = QShortcut(QKeySequence(Qt.Key_Escape), content)
        self._esc_shortcut.setContext(Qt.WidgetWithChildrenShortcut)
        self._esc_shortcut.activated.connect(self._close_details_panel)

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

    def _sync_details_panel(self, row: dict | None, *, reset_tab: bool = False) -> None:
        if row is None:
            self.details_panel.set_row(None)
            return
        self.details_panel.set_row(
            row,
            update_info=self.updates.get(row["name"]),
            gearinfo_patched=self._gearinfo_patched(row),
            replacement=self._overlay_replacement(row),
            reset_tab=reset_tab,
        )

    def _open_details_panel(self, row: dict, *, settings_tab: bool = False) -> None:
        was_hidden = self.details_panel.isHidden()
        self._sync_details_panel(row, reset_tab=not settings_tab)
        if settings_tab and row.get("kind") == "addons":
            self.details_panel.open_settings_tab()
        if was_hidden:
            self.details_panel.show()
            total = sum(self.windower_split.sizes()) or self.windower_split.width()
            if total > 0:
                saved = self.ctx.settings.get("divider_addons_details")
                panel_w = int(saved) if isinstance(saved, (int, float)) and saved >= 330 else 360
                panel_w = max(330, min(panel_w, max(330, total - 420)))
                self.windower_split.setSizes([max(200, total - panel_w), panel_w])

    def _close_details_panel(self) -> None:
        if not self.details_panel.isHidden():
            self.details_panel.hide()
        self.table.clearSelection()

    def _on_table_selection_changed(self, *_args) -> None:
        row = self.table.selected_row()
        if row is None:
            self.details_panel.hide()
            return
        self._open_details_panel(row, settings_tab=False)

    def _on_row_activated(self, row: dict) -> None:
        if not row:
            return
        self._open_details_panel(row, settings_tab=bool(row.get("settings_file") and row.get("kind") == "addons"))

    def _on_windower_char_toggled(self, row: dict, character: str, enabled: bool) -> None:
        if not row or row.get("kind") != "addons":
            return
        key = f"windower.{row['name'].lower()}"
        store = getattr(self.ctx, "addon_chars", None)
        if store is not None and hasattr(store, "set_enabled"):
            store.set_enabled(key, character, bool(enabled))
        bridge = getattr(self.ctx, "bridge", None)
        if bridge is not None and hasattr(bridge, "_apply_addon_characters"):
            bridge._apply_addon_characters()

    def _reapply_boxes(self, row: dict) -> None:
        """Send ADDON|load or ADDON|unload for each online character to match ticked boxes (sends only on click)."""
        if not row or row.get("kind") != "addons":
            return
        name = row["name"]
        if name.lower() == windower.ADDON_NAME.lower():
            return
        bridge = self.ctx.bridge
        if not getattr(bridge, "connected", False):
            self.status("Needs the game running with the Nexus addon loaded.")
            return
        sessions = bridge.sessions() if hasattr(bridge, "sessions") else []
        store = getattr(self.ctx, "addon_chars", None)
        key = f"windower.{name.lower()}"
        default = bool(row.get("autoload"))
        if not sessions:
            char = str((getattr(bridge, "state", None) or {}).get("player_name") or "").strip()
            want = store.enabled(key, char, default) if (store is not None and char) else default
            action = "load" if want else "unload"
            bridge.addon(action, name)
            self.status(f"Re-applied {name}: sent {action} to game.")
            return
        loaded, unloaded = [], []
        for s in sessions:
            char = s["character"]
            want = store.enabled(key, char, default) if store is not None else default
            action = "load" if want else "unload"
            if bridge.send_to(char, s["server"], f"ADDON|{action}|{name}"):
                (loaded if want else unloaded).append(char)
        parts = []
        if loaded:
            parts.append(f"load on {', '.join(loaded)}")
        if unloaded:
            parts.append(f"unload on {', '.join(unloaded)}")
        self.status(f"Re-applied {name} boxes: {'; '.join(parts)}." if parts
                    else f"No online characters to re-apply {name}.")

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
        self._on_live_addons_changed()

    def _on_live_addons_changed(self, *_args) -> None:
        for note in self._protocol_notes:
            note.sync_bridge(self.ctx.bridge)
        if hasattr(self, "_saved_buff_casters"):
            self._saved_buff_casters.sync_bridge(self.ctx.bridge)
        if hasattr(self, "table"):
            count = self.table.model_.rowCount()
            if count > 0:
                self.table.model_.dataChanged.emit(
                    self.table.model_.index(0, 1),
                    self.table.model_.index(count - 1, 1),
                )
        if hasattr(self, "details_panel") and self.details_panel.row is not None:
            self.details_panel.refresh_live_state()
        if hasattr(self, "treasury_panel"):
            self.treasury_panel.refresh_status()

    def _on_search_changed(self, text: str) -> None:
        self.table.proxy.set_needle(text)

    def refresh(self) -> None:
        wd = self.ctx.windower_dir
        found = windower.is_windower_dir(wd)
        self.stack.setCurrentIndex(0 if found else 1)
        prev = self.table.selected_row()
        prev_key = (prev["kind"], prev["name"].lower()) if prev else None
        panel_open = not self.details_panel.isHidden()

        rows = (windower.list_addons(wd) + windower.list_plugins(wd)) if found else []
        for r in rows:
            r["description"] = addon_info.describe(r["name"], r["kind"], r["folder"] if r["kind"] == "addons" else "")
            if r["kind"] == "addons" and r["name"].lower() == "gearinfo" and self._gearinfo_patched(r):
                r["description"] = "In-game haste, Dual Wield, and gear stats HUD (Haste fix on)."
        for r in rows:
            replacement = self._overlay_replacement(r)
            if replacement:
                r["description"] = f"Nexus does this now: {replacement}"
        self.table.set_rows(rows)
        self._apply_filters()

        if prev_key is not None and panel_open:
            match = next((r for r in rows if (r["kind"], r["name"].lower()) == prev_key), None)
            if match is not None:
                self.table.select_row(match)
                self._sync_details_panel(match, reset_tab=False)
            else:
                self.details_panel.hide()
        else:
            self.details_panel.hide()

        self._on_connection_changed()
        for cr in self._nexus_char_rows:
            cr.refresh()
        if hasattr(self, "_parser_collector_row"):
            self._parser_collector_row.refresh()
        if hasattr(self, "_saved_buff_casters"):
            self._saved_buff_casters.refresh()
        if hasattr(self, "trusted_names"):
            self.trusted_names.refresh()
        self._refresh_all_previews()
        self.tabs.setTabText(0, f"Nexus Addons ({len(self._nexus_bars)})")
        self.tabs.setTabText(1, f"Windower Addons ({len(rows)})")
        treasury_row = next(
            (r for r in rows if r["kind"] == "addons" and r["name"].lower() == "treasury"),
            None,
        )
        if hasattr(self, "treasury_panel"):
            self.treasury_panel.on_windower_changed(wd or "", treasury_row, row_known=True)
            self._on_treasury_unsaved_changed(self.treasury_panel.has_unsaved_changes())

    def on_shown(self) -> None:
        self.refresh()
        if self.tabs.currentIndex() == 2 and hasattr(self, "treasury_panel"):
            self.treasury_panel.on_shown()

    def open_treasury_tab(self) -> None:
        if self.tabs.currentIndex() == 2:
            self.treasury_panel.on_shown()
        else:
            self.tabs.setCurrentIndex(2)

    def _on_treasury_unsaved_changed(self, unsaved: bool) -> None:
        self.tabs.setTabText(2, "Treasury (unsaved)" if unsaved else "Treasury")

    def has_unsaved_changes(self) -> bool:
        return hasattr(self, "treasury_panel") and self.treasury_panel.has_unsaved_changes()

    def unsaved_change_count(self) -> int:
        return self.treasury_panel.unsaved_change_count() if hasattr(self, "treasury_panel") else 0

    def confirm_discard(self, discard: bool = True) -> bool:
        if not hasattr(self, "treasury_panel"):
            return True
        return self.treasury_panel.confirm_discard(discard=discard)

    def _switch_view(self, index: int) -> None:
        self.views.setCurrentIndex(index)
        if index == 0:
            self.bar_hint.setText("Click any addon bar to open or close its settings. All closed by default.")
        elif index == 1:
            self.bar_hint.setText("Click any addon or plugin to inspect settings, updates, and per-character loading.")
        else:
            self.bar_hint.setText("Review and save changes before reloading Treasury in game.")
            self.treasury_panel.on_shown()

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
        rows = self.table.model_.rows
        self.count.setText(
            f"{sum(1 for r in rows if r['kind'] == 'addons')} addons · "
            f"{sum(1 for r in rows if r['kind'] == 'plugins')} plugins"
        )
        selected = self.table.selected_row()
        if selected is not None and not self.details_panel.isHidden():
            self._sync_details_panel(selected, reset_tab=False)

    def _overlay_replacement(self, row) -> str | None:
        if not row or row["kind"] != "addons":
            return None
        return addon_replacements.replacement(self.ctx.settings, row["name"])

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

    def _live_for_row(self, row: dict | None, action: str) -> None:
        if not row:
            return
        if row["kind"] == "addons":
            self.ctx.bridge.addon(action, row["name"])
        else:
            self.ctx.bridge.plugin(action, row["name"])
        self.status(f"Sent '{action} {row['name']}' to the game.")

    def _live(self, action: str) -> None:
        self._live_for_row(self.table.selected_row(), action)

    def _open_settings(self) -> None:
        row = self.table.selected_row()
        if row and row["settings_file"]:
            self._open_details_panel(row, settings_tab=True)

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
        # Only the Name delegate's update badge changed. A layout change would
        # rebuild the proxy's index mapping while the view holds a selection.
        model = self.table.model_
        row_count = model.rowCount()
        if row_count:
            model.dataChanged.emit(model.index(0, 0), model.index(row_count - 1, 0))
        selected = self.table.selected_row()
        if selected is not None and not self.details_panel.isHidden():
            self._sync_details_panel(selected, reset_tab=False)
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

    def _update_row(self, row: dict | None) -> None:
        if row and self.updates.get(row["name"], {}).get("status") == "update_available" \
                and self._confirm_update([row["name"]]):
            self._run_updates([row["name"]])

    def _update_selected(self) -> None:
        self._update_row(self.table.selected_row())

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
            menu.addAction("Edit settings", lambda: self._open_details_panel(row, settings_tab=True))
            menu.addAction("Open settings file", lambda: self.ctx.open_path(row["settings_file"]))
        menu.addAction("Open folder", lambda: self.ctx.open_path(row["folder"]))
        if row["kind"] == "addons":
            menu.addSeparator()
            menu.addAction("Set update source…", lambda: self._set_source(row))
            if self._sources().get(row["name"].lower()):
                menu.addAction("Use the official Windower source", lambda: self._set_source(row, clear=True))
        menu.exec(self.table.viewport().mapToGlobal(pos))
