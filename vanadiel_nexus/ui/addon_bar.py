"""Reusable collapsible addon bars, folded shared-defaults strip, per-character loader row, and live overlay previews."""
import math
from pathlib import Path

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QRadioButton, QSizePolicy, QSlider, QVBoxLayout, QWidget,
)

from ..core import overlay_look, overlay_sizes, party_extras, small_addons
from . import theme, widgets
from .overlay_look import TargetSample
from .party_preview import (
    PARTY_LAYOUT_LABELS, PARTY_STYLE_LABELS, PARTY_TP_SYMBOL_LABELS, PartyBarsPreview,
    _draw_scale_grid, _headpiece_box_colors, _scaled_icon_pixmap, resolve_party_style_theme,
    tp_symbol_icon,
)

OVERLAY_FONTS = (
    "Segoe UI",
    "Segoe UI Variable",
    "Consolas",
    "Cascadia Code",
    "Calibri",
    "Cambria",
    "Georgia",
    "Trebuchet MS",
)

SEE_THROUGH_BOX_OFF_HINT = "See-through fades the box. Turn Box on to use it."


def set_see_through_enabled(
    slider: QSlider, enabled: bool, *, row: QWidget | None = None, readout: QWidget | None = None,
) -> None:
    """S65: grey out a See-through control while Box is off without touching the saved value."""
    on = bool(enabled)
    hint = "" if on else SEE_THROUGH_BOX_OFF_HINT
    slider.setAttribute(Qt.WA_AlwaysShowToolTips, True)
    slider.setEnabled(on)
    slider.setToolTip(hint)
    target_readout = readout if readout is not None else getattr(slider, "readout", None)
    if target_readout is not None:
        target_readout.setAttribute(Qt.WA_AlwaysShowToolTips, True)
        target_readout.setEnabled(on)
        target_readout.setToolTip(hint)
    if row is not None:
        row.setToolTip(hint)
        for lbl_attr in ("title_lbl", "desc_lbl"):
            lbl = getattr(row, lbl_attr, None)
            if lbl is not None:
                lbl.setAttribute(Qt.WA_AlwaysShowToolTips, True)
                lbl.setEnabled(on)
                lbl.setToolTip(hint)


def known_characters(ctx, addon_key: str = "") -> list[str]:
    """Collect character names from the per-character store (if wired), live bridge, and saved inventory."""
    seen = {}
    store = getattr(ctx, "addon_chars", None)
    if store is not None and hasattr(store, "characters_for"):
        for name in store.characters_for(addon_key) or ():
            if name and str(name).strip():
                seen.setdefault(str(name).strip().casefold(), str(name).strip())
    bridge = getattr(ctx, "bridge", None)
    state = getattr(bridge, "state", None) or {}
    live_name = str(state.get("player_name") or "").strip()
    if live_name:
        seen.setdefault(live_name.casefold(), live_name)
    snapshot = getattr(ctx, "inventory_snapshot", None) or {}
    for key in snapshot:
        if key and not str(key).startswith("Imported: "):
            clean = str(key).strip()
            seen.setdefault(clean.casefold(), clean)
    return list(seen.values())


class SettingRow(QWidget):
    """One setting line: label + one-line description on the left, control on the right."""

    def __init__(self, title: str, description: str, control: QWidget, parent=None, *, divider: bool = True):
        super().__init__(parent)
        self.setObjectName("SettingRow")
        if divider:
            theme.set_style(self, f"QWidget#SettingRow {{ border-bottom: 1px solid @SUBTLE_BORDER@; }}")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 8, 0, 8)
        outer.setSpacing(14)

        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(2)
        self._base_description = description
        self.title_lbl = widgets.label(title)
        self.title_lbl.setStyleSheet("font-weight: 500; background: transparent;")
        left.addWidget(self.title_lbl)
        self.desc_lbl = widgets.label(description, "Caption", wrap=True)
        self.desc_lbl.setStyleSheet("background: transparent;")
        left.addWidget(self.desc_lbl)
        outer.addLayout(left, 1)
        # Only once it has a parent: showing it earlier flashes a tiny window of its own at startup.
        self.desc_lbl.setVisible(bool(description))
        outer.addWidget(control, 0, Qt.AlignVCenter | Qt.AlignRight)

    def set_enabled_with_reason(
        self, enabled: bool, reason: str = "", controls: tuple[QWidget, ...] | list[QWidget] = (),
    ) -> None:
        """Grey out controls and show a visible short reason (never hover-only), without touching saved values."""
        on = bool(enabled)
        hint = "" if on else reason
        self.setToolTip(hint)
        self.title_lbl.setAttribute(Qt.WA_AlwaysShowToolTips, True)
        self.title_lbl.setEnabled(on)
        self.title_lbl.setToolTip(hint)
        shown_desc = self._base_description if on else (reason or self._base_description)
        self.desc_lbl.setText(shown_desc)
        self.desc_lbl.setVisible(bool(shown_desc))
        self.desc_lbl.setAttribute(Qt.WA_AlwaysShowToolTips, True)
        self.desc_lbl.setEnabled(on)
        self.desc_lbl.setToolTip(hint)
        for ctrl in controls:
            if ctrl is None:
                continue
            ctrl.setAttribute(Qt.WA_AlwaysShowToolTips, True)
            ctrl.setEnabled(on)
            ctrl.setToolTip(hint)
            readout = getattr(ctrl, "readout", None)
            if readout is not None:
                readout.setAttribute(Qt.WA_AlwaysShowToolTips, True)
                readout.setEnabled(on)
                readout.setToolTip(hint)


class DockSettings(QWidget):
    def __init__(self, settings, overlay, save, parent=None):
        super().__init__(parent)
        self.settings = settings
        self.prefix = f"{overlay}_dock"
        self.choices = {}
        self.flags = {}
        body = QVBoxLayout(self)
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        def check(key, title, description):
            control = QCheckBox()
            control.setAccessibleName(title)
            control.toggled.connect(lambda on: save(key, on))
            self.flags[key] = control
            body.addWidget(SettingRow(title, description, control))
            return control

        enable = check(self.prefix, "Dock to screen edge",
                       f"Click the tab or use //vn dock {overlay}. Each character remembers their last position and state.")
        options = (
            ("edge", "Dock edge", "Drag the tab along this edge to move it.",
             small_addons.DOCK_EDGES, small_addons.DOCK_DEFAULT_EDGE[overlay]),
            ("tab", "Tab content", "What the tab shows while the overlay is tucked.", small_addons.DOCK_TABS, "live"),
            ("slide", "Slide animation", "Choose a short slide or an instant switch.", small_addons.DOCK_SLIDES, "smooth"),
        )
        for suffix, title, description, choices, default in options:
            key = f"{self.prefix}_{suffix}"
            combo = QComboBox()
            combo.setAccessibleName(title)
            for value, label in choices.items():
                combo.addItem(label, value)
            self.choices[key] = (combo, choices, default)
            combo.currentIndexChanged.connect(lambda _, k=key, c=combo: save(k, c.currentData()))
            enable.toggled.connect(combo.setEnabled)
            body.addWidget(SettingRow(title, description, combo))
        if overlay == "parser":
            auto = check("parser_dock_auto", "Open after a fight",
                         "Waits 3 seconds for a chain pull, then opens. Tucks again on the next pull.")
            enable.toggled.connect(auto.setEnabled)
        self.refresh()

    def refresh(self):
        enabled = self.settings.get(self.prefix) is True
        for key, control in self.flags.items():
            blocked = control.blockSignals(True)
            control.setChecked(self.settings.get(key) is True)
            control.setEnabled(key == self.prefix or enabled)
            control.blockSignals(blocked)
        for key, (combo, choices, default) in self.choices.items():
            blocked = combo.blockSignals(True)
            combo.setCurrentIndex(combo.findData(small_addons.choice(self.settings, key, choices, default)))
            combo.setEnabled(enabled)
            combo.blockSignals(blocked)


class PerCharacterRow(QWidget):
    """P24: row of character checkboxes ('Load on this character') inside every open addon bar.

    Wires to ctx.addon_chars (Nova's core store with enabled / set_enabled / characters_for) when present.
    """

    changed = Signal(str, str, bool)  # addon_key, character, enabled

    def __init__(self, ctx, addon_key: str, parent=None, default_on: bool = True):
        super().__init__(parent)
        self.ctx = ctx
        self.addon_key = addon_key
        # With no saved choice a box shows what really happens: a Windower addon that doesn't start
        # with the game isn't loaded on anyone (F20).
        self.default_on = default_on
        self.checkboxes: dict[str, QCheckBox] = {}
        self._fallback_state: dict[str, bool] = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 10, 0, 2)
        outer.setSpacing(6)
        title = widgets.label("Load on these characters")
        title.setStyleSheet("font-weight: 600; background: transparent;")
        desc = widgets.label("Turn this addon on or off per character so alts only load what they need.",
                             "Caption", wrap=True)
        theme.set_style(desc, f"color: @MUTED@; background: transparent;")
        outer.addWidget(title)
        outer.addWidget(desc)

        self._box_host = QWidget()
        self._box_host.setStyleSheet("background: transparent;")
        self._flow = widgets.FlowLayout(self._box_host, spacing=12)
        outer.addWidget(self._box_host)
        self._empty_label = widgets.label("No characters detected yet. Log in once or scan inventory to see characters here.",
                                          "Caption", wrap=True)
        theme.set_style(self._empty_label, f"color: @FAINT@; background: transparent;")
        outer.addWidget(self._empty_label)
        self.refresh()

    def _store(self):
        return getattr(self.ctx, "addon_chars", None)

    def refresh(self) -> None:
        while self._flow.count():
            item = self._flow.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.checkboxes.clear()

        chars = known_characters(self.ctx, self.addon_key)
        self._empty_label.setVisible(not chars)
        self._box_host.setVisible(bool(chars))
        store = self._store()
        for char in chars:
            cb = QCheckBox(char)
            cb.setStyleSheet("background: transparent;")
            if store is not None and hasattr(store, "enabled"):
                checked = bool(store.enabled(self.addon_key, char, self.default_on))
            else:
                checked = self._fallback_state.get(char, self.default_on)
            cb.setChecked(checked)
            cb.toggled.connect(lambda on, c=char: self._on_toggled(c, on))
            self._flow.addWidget(cb)
            self.checkboxes[char] = cb

    def _on_toggled(self, character: str, enabled: bool) -> None:
        store = self._store()
        if store is not None and hasattr(store, "set_enabled"):
            store.set_enabled(self.addon_key, character, bool(enabled))
        else:
            self._fallback_state[character] = bool(enabled)
        self.changed.emit(self.addon_key, character, bool(enabled))


class SingleCollectorRow(QFrame):
    """P26 / Decision 1A: single-character radio selector for Combat Parser light multiboxing."""

    changed = Signal(str)

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setObjectName("CollectorCard")
        theme.set_style(self,
            f"QFrame#CollectorCard {{ background: @SURFACE@; border: 1px solid @BORDER@; border-radius: 8px; }}"
        )
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.radios: dict[str, QRadioButton] = {}

        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 10, 12, 10)
        outer.setSpacing(6)

        title = widgets.label("Packet Collector (Light Multiboxing — One Character Only)")
        title.setStyleSheet("font-weight: 600; background: transparent;")
        badge = widgets.pill("Single collector", "success")
        outer.addLayout(widgets.hbox(title, None, badge))

        desc = widgets.label(
            "Only the selected character decodes 0x028 combat packets and draws the in-game board. "
            "Every other logged-in character stays completely disabled (zero Lua parse load).",
            "Caption", wrap=True,
        )
        theme.set_style(desc, f"color: @MUTED@; background: transparent;")
        outer.addWidget(desc)

        self._host = QWidget()
        self._host.setStyleSheet("background: transparent;")
        self._flow = widgets.FlowLayout(self._host, spacing=10)
        outer.addWidget(self._host)
        self.refresh()

    def refresh(self) -> None:
        for btn in list(self.group.buttons()):
            self.group.removeButton(btn)
        while self._flow.count():
            item = self._flow.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.radios.clear()

        pref = small_addons.parser_collector(self.ctx.settings.get("parser_collector"))
        bridge = getattr(self.ctx, "bridge", None)
        active = getattr(bridge, "parser_character", None)
        sessions = bridge.sessions() if bridge is not None and hasattr(bridge, "sessions") else []
        online = [str(s.get("character") or "").strip() for s in sessions if s.get("character")]

        names_seen: dict[str, str] = {}
        for name in online + known_characters(self.ctx):
            if name:
                names_seen.setdefault(name.casefold(), name)
        if pref != "auto" and pref not in names_seen:
            names_seen[pref] = pref.title()

        options: list[tuple[str, str]] = []
        for cf, display in names_seen.items():
            label = f"{display} (Active now)" if active and active.casefold() == cf else display
            options.append((cf, label))
        auto_label = f"Auto (first online · {active})" if pref == "auto" and active else "Auto (first character online)"
        options.append(("auto", auto_label))

        for val, text in options:
            rb = QRadioButton(text)
            theme.set_style(rb,
                f"QRadioButton {{ background: @INSET_BG@; border: 1px solid @BORDER@; border-radius: 6px; "
                f"padding: 5px 10px; color: @TEXT@; }} "
                f"QRadioButton:checked {{ border-color: @ACCENT@; color: @ACCENT@; "
                f"background: @ACCENT:0.10@; font-weight: 600; }}"
            )
            rb.setChecked(val == pref)
            rb.toggled.connect(lambda checked, v=val: self._on_picked(v) if checked else None)
            self.group.addButton(rb)
            self._flow.addWidget(rb)
            self.radios[val] = rb

    def _on_picked(self, value: str) -> None:
        self.ctx.settings.set("parser_collector", value)
        if hasattr(self.ctx, "sync_small_addons"):
            self.ctx.sync_small_addons()
        self.changed.emit(value)


# --- Live overlay preview widgets -------------------------------------------

def _theme_color(look: dict, token: str, see_through: int = 0) -> QColor:
    c = QColor("#" + look[token])
    if token in ("panel", "header"):
        c.setAlpha(round(look["alpha"] * (1 - see_through / 100)))
    return c


class _BasePreview(QWidget):
    fit_changed = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.look = overlay_look.themes()["nexus"]
        self.size_pct = 100
        self.see_through = 0
        self.font_family = "Segoe UI"
        self.fit_ratio = 1.0
        self.shrunk_to_fit = False
        self.setMinimumSize(220, 110)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_style(self, look: dict, size_pct: int = 100, see_through: int = 0, font_family: str = "Segoe UI"):
        self.look = look
        self.size_pct = max(35, min(360, int(size_pct)))
        self.see_through = max(0, min(60, int(see_through)))
        self.font_family = font_family or "Segoe UI"
        self.update()

    def _begin_fitted(
        self, p: QPainter, base_w: float, base_h: float, pad_x: float = 12.0, pad_y: float = 10.0,
    ) -> float:
        w, h = self.width(), self.height()
        s = max(0.35, min(3.60, self.size_pct / 100.0))
        nat_w, nat_h = base_w * s, base_h * s
        fit = min(1.0, max(0.12, (w - pad_x) / max(1.0, nat_w)), max(0.12, (h - pad_y) / max(1.0, nat_h)))
        _draw_scale_grid(p, w, h, fit)
        eff = s * fit
        p.save()
        p.translate((w - base_w * eff) / 2.0, (h - base_h * eff) / 2.0)
        p.scale(eff, eff)
        return fit

    def _board_frame(self) -> tuple[float, float, float, float] | None:
        """Unscaled board width and height plus the padding around it, for a preview that can dock."""
        return None

    def docked_size(self, max_w: int, max_h: int) -> tuple[int, int]:
        """The smallest space that shows the board as large as max_w x max_h would, so a dock tab can sit beside it."""
        frame = self._board_frame()
        if frame is None:
            return max_w, max_h
        base_w, base_h, pad_x, pad_y = frame
        s = max(0.35, min(3.60, self.size_pct / 100.0))
        eff = s * min(1.0, max(0.12, (max_w - pad_x) / (base_w * s)), max(0.12, (max_h - pad_y) / (base_h * s)))
        return min(max_w, math.ceil(base_w * eff + pad_x)), min(max_h, math.ceil(base_h * eff + pad_y))

    def _finish_fit(self, new_fit: float) -> None:
        old = self.fit_ratio
        self.fit_ratio = new_fit
        self.shrunk_to_fit = new_fit < 0.995
        if abs(new_fit - old) > 0.005:
            self.fit_changed.emit(new_fit)


class TargetPreview(_BasePreview):
    _CLASSIC_THEMES = {
        "ffxi": {
            "panel": "1C233E", "edge": "7086B2", "text": "F5F8FF", "muted": "C4D0E6",
            "track": "3A4266", "alpha": 224, "light": False, "hp": "#68DE7C", "red": "#F25C62",
            "frame": "#C7AF72",
        },
        "ffxiv": {
            "panel": "1F1913", "edge": "C69E5C", "text": "FFF8E8", "muted": "DAC8A4",
            "track": "3E3226", "alpha": 228, "light": False, "hp": "#8AD63A", "red": "#EC4C54",
            "frame": "#DEAE6B",
        },
        "ffxiv-legacy": {
            "panel": "1A1E26", "edge": "A6AEBA", "text": "F2F6FC", "muted": "C0C8D4",
            "track": "32363E", "alpha": 226, "light": False, "hp": "#68DE7C", "red": "#F25C62",
            "frame": "#C8C9BE",
        },
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self.show_level = True
        self.enemy_look = "panel"
        self.show_box = True
        self.always_red = False
        self.material_mark = 0
        self.hp_length_pct = 100
        self.show_debuff_timers = True
        self.setFixedHeight(148)

    def set_target(
        self,
        look: dict,
        size_pct: int = 100,
        see_through: int = 0,
        font_family: str = "Segoe UI",
        *,
        enemy_look: str = "panel",
        show_box: bool = True,
        always_red: bool = False,
        material_mark: int = 0,
        hp_length_pct: int = 100,
        show_debuff_timers: bool = True,
    ):
        self.enemy_look = enemy_look or "panel"
        self.show_box = bool(show_box)
        self.always_red = bool(always_red)
        self.material_mark = int(material_mark or 0)
        self.hp_length_pct = max(60, min(160, int(hp_length_pct)))
        self.show_debuff_timers = bool(show_debuff_timers)
        self.set_style(look, size_pct, see_through, font_family)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        classic = self._CLASSIC_THEMES.get(self.enemy_look)
        t = classic or self.look
        framed = self.enemy_look == "framed"
        hp_scale = self.hp_length_pct / 100.0
        base_bar_w = 184.0
        hp_bar_w = max(48.0, round(base_bar_w * hp_scale))
        w = max(204.0, hp_bar_w + 20.0)
        h = 102.0 if self.show_debuff_timers else 92.0
        fit = self._begin_fitted(p, w, h)
        box = QRectF(0.0, 0.0, w, h)
        edge_col = _theme_color(t, "edge")

        if self.show_box:
            p.setPen(QPen(edge_col, 1))
            p.setBrush(_theme_color(t, "panel", self.see_through))
            p.drawRoundedRect(box, 8, 8)
            if self.enemy_look == "panel":
                hdr = QRectF(box.left() + 4, box.top() + 4, box.width() - 8, 24)
                p.setPen(Qt.NoPen)
                p.setBrush(_theme_color(t, "header", self.see_through))
                p.drawRoundedRect(hdr, 5, 5)
            elif framed:
                p.setPen(QPen(edge_col, 1))
                p.drawLine(round(box.left() + 8), round(box.top() + 2), round(box.right() - 8), round(box.top() + 2))
                if self.material_mark:
                    p.setPen(Qt.NoPen)
                    p.setBrush(edge_col)
                    for dx in (8, w - 13):
                        p.drawEllipse(QRectF(box.left() + dx, box.top() + 4, 5, 5))

        hdr = QRectF(box.left() + 4, box.top() + 4, box.width() - 8, 24)
        lift = 2 if (framed and not self.show_box) else 0
        font = QFont(self.font_family)
        font.setPixelSize(13)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor("#7E1920" if t["light"] else "#FFABA7"))
        p.drawText(hdr.adjusted(8, -lift, -44, -lift), Qt.AlignVCenter | Qt.AlignLeft, "Apex Bat")
        p.setPen(_theme_color(t, "text"))
        p.drawText(hdr.adjusted(8, -lift, -8, -lift), Qt.AlignVCenter | Qt.AlignRight, "62%")

        if not self.show_box and framed:
            hair_y = round(hdr.bottom() + 2)
            inset = 16 if self.material_mark else 10
            p.setPen(QPen(edge_col, 1))
            p.drawLine(round(box.left() + inset), hair_y, round(box.right() - inset), hair_y)
            if self.material_mark:
                p.setPen(Qt.NoPen)
                p.setBrush(edge_col)
                p.drawEllipse(QRectF(box.left() + 9, hair_y - 2.5, 5, 5))
                p.drawEllipse(QRectF(box.right() - 14, hair_y - 2.5, 5, 5))

        bar_y = hdr.bottom() + 7
        bar_h = 10 if classic else 8
        inner_w = box.width() - 20
        bar_w = min(inner_w, hp_bar_w)
        bar_rect = QRectF(box.left() + 10, bar_y, bar_w, bar_h)
        if classic:
            p.setPen(QPen(QColor(classic["frame"]), 1.2))
            p.setBrush(_theme_color(t, "track"))
            p.drawRoundedRect(bar_rect, bar_h / 2 if self.enemy_look == "ffxiv" else 2,
                              bar_h / 2 if self.enemy_look == "ffxiv" else 2)
            hp_col = QColor(classic["red"] if self.always_red else classic["hp"])
            p.setPen(Qt.NoPen)
            p.setBrush(hp_col)
            p.drawRoundedRect(QRectF(bar_rect.left() + 2, bar_rect.top() + 1.5,
                                     (bar_w - 4) * 0.62, bar_h - 3), 2, 2)
        else:
            p.setPen(QPen(_theme_color(t, "outline"), 1) if not self.show_box else Qt.NoPen)
            p.setBrush(_theme_color(t, "track"))
            p.drawRoundedRect(bar_rect, 4, 4)
            if self.always_red:
                hp_col = QColor("#A42C30" if t["light"] else "#F96C70")
            else:
                hp_col = QColor("#1F763A" if t["light"] else "#62D279")
            p.setPen(Qt.NoPen)
            p.setBrush(hp_col)
            p.drawRoundedRect(QRectF(bar_rect.left(), bar_rect.top(), bar_w * 0.62, bar_h), 4, 4)

        foot_y = bar_y + bar_h + 4
        font.setBold(False)
        font.setPixelSize(10)
        p.setFont(font)
        p.setPen(_theme_color(t, "muted"))
        foot = "Lv.129 · 1A4" if self.show_level else "1A4"
        p.drawText(QRectF(box.left() + 10, foot_y, inner_w * 0.52, 16), Qt.AlignVCenter | Qt.AlignLeft, foot)

        # Mini preview of 24x24-style dark-backed 1px-rimmed status tiles + optional debuff timers
        tile_sz = 15
        ix = box.right() - 10 - tile_sz * 3 - 8
        timer_font = QFont(self.font_family)
        timer_font.setPixelSize(9)
        timer_labels = ("", "1:42", "0:28")
        for idx, rim_col in enumerate(("#62D279", "#62D279", "#F96C70")):
            tr = QRectF(ix + idx * (tile_sz + 4), foot_y, tile_sz, tile_sz)
            p.setPen(QPen(QColor(rim_col), 1))
            p.setBrush(QColor(10, 14, 22, 220))
            p.drawRoundedRect(tr, 3, 3)
            if self.show_debuff_timers and timer_labels[idx]:
                p.setFont(timer_font)
                p.setPen(_theme_color(t, "text"))
                p.drawText(
                    QRectF(tr.left() - 4, tr.bottom() + 1, tr.width() + 8, 11),
                    Qt.AlignHCenter | Qt.AlignTop,
                    timer_labels[idx],
                )
        p.restore()
        p.end()
        self._finish_fit(fit)


class SkillchainPreview(_BasePreview):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(130)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.look
        w, h = 248.0, 92.0
        fit = self._begin_fitted(p, w, h)
        box = QRectF(0.0, 0.0, w, h)

        p.setPen(QPen(_theme_color(t, "edge"), 1))
        p.setBrush(_theme_color(t, "panel", self.see_through))
        p.drawRoundedRect(box, 8, 8)

        hdr = QRectF(box.left() + 4, box.top() + 4, box.width() - 8, 24)
        p.setPen(Qt.NoPen)
        p.setBrush(_theme_color(t, "header", self.see_through))
        p.drawRoundedRect(hdr, 5, 5)

        font = QFont(self.font_family)
        font.setPixelSize(12)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor("#E0B04A" if not t["light"] else "#8A5A00"))
        p.drawText(hdr.adjusted(8, 0, -44, 0), Qt.AlignVCenter | Qt.AlignLeft, "Light  (Lv.3)")
        p.setPen(_theme_color(t, "text"))
        p.drawText(hdr.adjusted(8, 0, -8, 0), Qt.AlignVCenter | Qt.AlignRight, "6.4s")

        bar_y = hdr.bottom() + 6
        p.setBrush(_theme_color(t, "track"))
        p.drawRoundedRect(QRectF(box.left() + 10, bar_y, box.width() - 20, 6), 3, 3)
        p.setBrush(QColor("#22D3EE"))
        p.drawRoundedRect(QRectF(box.left() + 10, bar_y, (box.width() - 20) * 0.68, 6), 3, 3)

        font.setBold(False)
        font.setPixelSize(11)
        p.setFont(font)
        p.setPen(_theme_color(t, "text"))
        p.drawText(QRectF(box.left() + 10, bar_y + 10, box.width() - 20, 18),
                   Qt.AlignVCenter | Qt.AlignLeft, "Burst: Fire · Wind · Thunder · Light")
        p.setPen(_theme_color(t, "muted"))
        p.drawText(QRectF(box.left() + 10, bar_y + 28, box.width() - 20, 18),
                   Qt.AlignVCenter | Qt.AlignLeft, "Next: Chant du Cygne → Light")
        p.restore()
        p.end()
        self._finish_fit(fit)


class BurstGlowPreview(_BasePreview):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.glow_look = "veil"
        self.glow_size = "normal"
        self.motion = True
        self.setFixedHeight(124)

    def set_burst(self, glow_look: str, glow_size: str, motion: bool, font_family: str = "Segoe UI"):
        self.glow_look = glow_look
        self.glow_size = glow_size
        self.motion = motion
        self.font_family = font_family or "Segoe UI"
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        box = QRectF(12, 10, self.width() - 24, self.height() - 20)
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.setBrush(QColor("#0A1220"))
        p.drawRoundedRect(box, 8, 8)

        if self.glow_look != "off":
            thick = {"small": 4, "normal": 8, "large": 13}.get(self.glow_size, 8)
            glow_color = {"veil": QColor(245, 158, 11, 140),
                          "lattice": QColor(34, 211, 238, 170),
                          "astral": QColor(167, 139, 250, 190)}.get(self.glow_look, QColor(245, 158, 11, 140))
            pen = QPen(glow_color, thick)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(box.adjusted(thick / 2, thick / 2, -thick / 2, -thick / 2), 6, 6)
            if self.motion:
                shimmer = QColor(glow_color)
                shimmer.setAlpha(245)
                p.setPen(QPen(shimmer, max(2, thick // 2)))
                arm = min(28.0, box.width() * 0.16)
                inset = thick / 2 + 1
                p.drawLine(round(box.left() + inset), round(box.top() + inset),
                           round(box.left() + inset + arm), round(box.top() + inset))
                p.drawLine(round(box.right() - inset - arm), round(box.bottom() - inset),
                           round(box.right() - inset), round(box.bottom() - inset))
                inner_glow = QColor(glow_color)
                inner_glow.setAlpha(75)
                p.setPen(QPen(inner_glow, 2, Qt.DashLine))
                p.drawRoundedRect(box.adjusted(thick + 2, thick + 2, -thick - 2, -thick - 2), 4, 4)

        font = QFont(self.font_family)
        font.setPixelSize(13)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor(theme.FAINT if self.glow_look == "off" else theme.GOLD))
        label = "Burst glow off" if self.glow_look == "off" else f"MAGIC BURST · {overlay_look.BURST_LOOKS.get(self.glow_look, self.glow_look)}"
        p.drawText(box.adjusted(0, -8 if self.glow_look != "off" else 0, 0, 0), Qt.AlignCenter, label)
        if self.glow_look != "off":
            sub_font = QFont(self.font_family)
            sub_font.setPixelSize(10)
            p.setFont(sub_font)
            p.setPen(QColor(theme.MUTED))
            motion_lbl = "Moving glow" if self.motion else "Steady glow"
            p.drawText(box.adjusted(0, 22, 0, 0), Qt.AlignCenter, motion_lbl)


class InfoLinePreview(_BasePreview):
    _ZONE_CELLS = (("Zone", "0:14:22", "zone"),)
    _SPEED_CELLS = (("Spd", "▲+18%", "speed"),)
    _DISTANCE_CELLS = (("Dist", "8.4y", "dist"), ("Ht", "0.5y", "dist"), ("Pet", "3.2y", "dist"))

    def __init__(self, parent=None):
        super().__init__(parent)
        self.info_look = "boxes"
        self.show_zone = True
        self.show_speed = True
        self.show_distance = True
        self.separate_zone = False
        self.separate_speed = False
        self.separate_distance = False
        self.setFixedHeight(140)

    def set_info(
        self,
        look: dict,
        info_look: str,
        zone: bool,
        speed: bool,
        dist: bool,
        size_pct: int = 100,
        see_through: int = 0,
        font_family: str = "Segoe UI",
        *,
        separate: tuple[bool, bool, bool] = (False, False, False),
    ):
        self.info_look = info_look
        self.show_zone, self.show_speed, self.show_distance = bool(zone), bool(speed), bool(dist)
        sep = tuple(bool(x) for x in separate)
        self.separate_zone = sep[0] if len(sep) > 0 else False
        self.separate_speed = sep[1] if len(sep) > 1 else False
        self.separate_distance = sep[2] if len(sep) > 2 else False
        self.set_style(look, int(size_pct), see_through, font_family)

    def _split_groups(self) -> tuple[list[tuple[str, str, str]], list[list[tuple[str, str, str]]]]:
        shared: list[tuple[str, str, str]] = []
        pills: list[list[tuple[str, str, str]]] = []
        readings = (
            (self.show_zone, self.separate_zone, self._ZONE_CELLS),
            (self.show_speed, self.separate_speed, self._SPEED_CELLS),
            (self.show_distance, self.separate_distance, self._DISTANCE_CELLS),
        )
        for enabled, is_sep, cells in readings:
            if not enabled:
                continue
            if is_sep:
                pills.append(list(cells))
            else:
                shared.extend(cells)
        return shared, pills

    def _measure_group(
        self,
        cells: list[tuple[str, str, str]],
        strip: bool,
        vis: float,
        fm_lbl,
        fm_val,
    ) -> tuple[list[float], float]:
        pad_x = (8.0 if strip else 4.0) * vis
        gap = (10.0 if strip else 3.5) * vis
        cell_ws: list[float] = []
        for label, value, _kind in cells:
            lbl_txt = label.upper() if strip else label
            lw = fm_lbl.horizontalAdvance(lbl_txt)
            vw = fm_val.horizontalAdvance(value)
            extra = (16.0 if strip else 26.0) * vis
            cell_ws.append(max(48.0 * vis, lw + vw + extra))
        total = 2.0 * pad_x + sum(cell_ws) + gap * max(0, len(cell_ws) - 1)
        return cell_ws, total

    def _draw_group(
        self,
        p: QPainter,
        cells: list[tuple[str, str, str]],
        cell_ws: list[float],
        rect: QRectF,
        t: dict,
        strip: bool,
        vis: float,
        lbl_font: QFont,
        val_font: QFont,
    ) -> None:
        is_light = bool(t.get("light"))
        speed_col = QColor(theme.THEMES["parchment" if is_light else "nexus"]["colors"]["SUCCESS"])
        edge_col = _theme_color(t, "edge")
        muted_col = _theme_color(t, "muted")
        text_col = _theme_color(t, "text")
        header_col = _theme_color(t, "header", self.see_through)

        p.setPen(QPen(edge_col, 1))
        p.setBrush(_theme_color(t, "panel", self.see_through))
        p.drawRoundedRect(rect, 6, 6)

        pad_x = (8.0 if strip else 4.0) * vis
        gap = (10.0 if strip else 3.5) * vis
        natural_inner = sum(cell_ws) + gap * max(0, len(cell_ws) - 1)
        avail_inner = max(20.0, rect.width() - 2.0 * pad_x)
        shrink = min(1.0, avail_inner / natural_inner) if natural_inner > 0 else 1.0
        eff_gap = gap * shrink

        if strip:
            inner = rect.adjusted(2.5, 2.5, -2.5, -2.5)
            p.setPen(Qt.NoPen)
            p.setBrush(header_col)
            p.drawRoundedRect(inner, 4, 4)
            bar_h = max(8.0, inner.height() * 0.56)
            p.setBrush(edge_col)
            p.drawRect(QRectF(inner.left() + 2.0, inner.top() + (inner.height() - bar_h) / 2.0, 2.0, bar_h))

        cx = rect.left() + pad_x + (2.0 if strip else 0.0)
        for idx, ((label, value, kind), raw_w) in enumerate(zip(cells, cell_ws)):
            cw = raw_w * shrink
            val_col = speed_col if kind == "speed" else text_col
            if strip:
                if idx > 0:
                    div = QColor(muted_col)
                    div.setAlpha(85)
                    p.setPen(QPen(div, 1))
                    div_x = round(cx - eff_gap / 2.0)
                    p.drawLine(div_x, round(rect.top() + 5), div_x, round(rect.bottom() - 5))
                p.setFont(lbl_font)
                p.setPen(muted_col)
                p.drawText(QRectF(cx, rect.top(), cw * 0.45, rect.height()),
                           Qt.AlignVCenter | Qt.AlignLeft, label.upper())
                p.setFont(val_font)
                p.setPen(val_col)
                p.drawText(QRectF(cx, rect.top(), cw, rect.height()),
                           Qt.AlignVCenter | Qt.AlignRight, value)
            else:
                cell_r = QRectF(cx, rect.top() + 3.0, cw, rect.height() - 6.0)
                p.setPen(Qt.NoPen)
                p.setBrush(header_col)
                p.drawRoundedRect(cell_r, 4, 4)
                pip = max(3.5, 4.5 * vis)
                p.setBrush(speed_col if kind == "speed" else edge_col)
                p.drawEllipse(QRectF(cell_r.left() + 4.0, cell_r.top() + (cell_r.height() - pip) / 2.0, pip, pip))
                text_left = cell_r.left() + 4.0 + pip + 3.5
                p.setFont(lbl_font)
                p.setPen(muted_col)
                p.drawText(QRectF(text_left, cell_r.top(), max(12.0, (cell_r.right() - text_left) * 0.48), cell_r.height()),
                           Qt.AlignVCenter | Qt.AlignLeft, label)
                p.setFont(val_font)
                p.setPen(val_col)
                p.drawText(QRectF(text_left, cell_r.top(), max(14.0, cell_r.right() - text_left - 4.0), cell_r.height()),
                           Qt.AlignVCenter | Qt.AlignRight, value)
            cx += cw + eff_gap

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.look
        strip = self.info_look == "strip"
        vis = 1.0
        shared, pills = self._split_groups()

        lbl_font = QFont(self.font_family)
        lbl_font.setPixelSize(8 if strip else 9)
        lbl_font.setBold(strip or bool(t.get("light")))
        val_font = QFont(self.font_family)
        val_font.setPixelSize(11)
        val_font.setBold(True)
        cap_font = QFont(self.font_family)
        cap_font.setPixelSize(9)

        p.setFont(lbl_font)
        fm_lbl = p.fontMetrics()
        p.setFont(val_font)
        fm_val = p.fontMetrics()

        row_h = 24.0 if strip else 28.0
        avail_w = 340.0

        if not shared and not pills:
            p.setFont(val_font)
            text = "No readings enabled"
            bw = max(124.0, fm_val.horizontalAdvance(text) + 28.0)
            fit = self._begin_fitted(p, bw, row_h)
            box = QRectF(0.0, 0.0, bw, row_h)
            p.setPen(QPen(_theme_color(t, "edge"), 1))
            p.setBrush(_theme_color(t, "panel", self.see_through))
            p.drawRoundedRect(box, 6, 6)
            if strip:
                p.setPen(Qt.NoPen)
                p.setBrush(_theme_color(t, "header", self.see_through))
                p.drawRoundedRect(box.adjusted(2.5, 2.5, -2.5, -2.5), 4, 4)
            p.setPen(_theme_color(t, "muted"))
            p.drawText(box, Qt.AlignCenter, text)
            p.restore()
            p.end()
            self._finish_fit(fit)
            return

        if shared and not pills:
            cell_ws, gw = self._measure_group(shared, strip, vis, fm_lbl, fm_val)
            fit = self._begin_fitted(p, gw, row_h)
            self._draw_group(p, shared, cell_ws, QRectF(0.0, 0.0, gw, row_h), t, strip, vis, lbl_font, val_font)
            p.restore()
            p.end()
            self._finish_fit(fit)
            return

        pill_gap = 10.0
        measured_pills = [(*self._measure_group(cells, strip, vis, fm_lbl, fm_val), cells) for cells in pills]
        pill_rows: list[list[tuple[list[float], float, list[tuple[str, str, str]]]]] = []
        cur_row: list[tuple[list[float], float, list[tuple[str, str, str]]]] = []
        cur_w = 0.0
        for item in measured_pills:
            w = item[1]
            extra = pill_gap if cur_row else 0.0
            if cur_row and cur_w + extra + w > avail_w:
                pill_rows.append(cur_row)
                cur_row = [item]
                cur_w = w
            else:
                cur_row.append(item)
                cur_w += extra + w
        if cur_row:
            pill_rows.append(cur_row)

        cap_h = 12.0
        band_gap = 8.0
        sub_gap = 6.0
        shared_ws, shared_w = self._measure_group(shared, strip, vis, fm_lbl, fm_val) if shared else ([], 0.0)
        row_ws = [sum(it[1] for it in prow) + pill_gap * max(0, len(prow) - 1) for prow in pill_rows]
        base_w = max([shared_w, *row_ws, 140.0])
        base_h = (
            (cap_h + 2.0 + row_h + band_gap if shared else 0.0)
            + cap_h + 2.0 + len(pill_rows) * row_h + max(0, len(pill_rows) - 1) * sub_gap
        )
        fit = self._begin_fitted(p, base_w, base_h)

        y = 0.0
        muted_cap = _theme_color(t, "muted")
        if shared:
            p.setFont(cap_font)
            p.setPen(muted_cap)
            p.drawText(QRectF(0.0, y, base_w, cap_h), Qt.AlignHCenter | Qt.AlignVCenter, "Shared line")
            y += cap_h + 2.0
            rect = QRectF((base_w - shared_w) / 2.0, y, shared_w, row_h)
            self._draw_group(p, shared, shared_ws, rect, t, strip, vis, lbl_font, val_font)
            y += row_h + band_gap

        p.setFont(cap_font)
        p.setPen(muted_cap)
        pill_cap = "Separate pill" if len(pills) == 1 else "Separate pills"
        p.drawText(QRectF(0.0, y, base_w, cap_h), Qt.AlignHCenter | Qt.AlignVCenter, pill_cap)
        y += cap_h + 2.0

        for prow, row_total in zip(pill_rows, row_ws):
            x = (base_w - row_total) / 2.0
            for cell_ws, pw_item, cells in prow:
                rect = QRectF(x, y, pw_item, row_h)
                self._draw_group(p, cells, cell_ws, rect, t, strip, vis, lbl_font, val_font)
                x += pw_item + pill_gap
            y += row_h + sub_gap
        p.restore()
        p.end()
        self._finish_fit(fit)


class PlayerBarsPreview(_BasePreview):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.bar_look = "framed"
        self.bar_size = "full"
        self.material_mark = 0
        self.pet_look = "same"
        self.pet_size = "same"
        self.pet_details = "show"
        self.pet_down = False
        self.setFixedHeight(156)

    def set_player(
        self,
        look: dict,
        size_pct: int = 100,
        see_through: int = 0,
        font_family: str = "Segoe UI",
        *,
        bar_look: str = "saved",
        bar_size: str = "saved",
        material_mark: int = 0,
        pet_look: str = "saved",
        pet_size: str = "same",
        pet_details: str = "saved",
        pet_down: bool = False,
    ):
        self.bar_look = bar_look or "saved"
        self.bar_size = bar_size or "saved"
        self.material_mark = int(material_mark or 0)
        self.pet_look = pet_look or "saved"
        self.pet_size = pet_size or "same"
        self.pet_details = pet_details or "saved"
        self.pet_down = bool(pet_down)
        self.set_style(look, int(size_pct), see_through, font_family)

    def _draw_strip(
        self,
        p: QPainter,
        rect: QRectF,
        look_name: str,
        compact: bool,
        is_pet: bool,
        show_line: bool,
        scale: float,
        material_mark: int,
    ) -> None:
        classic = TargetPreview._CLASSIC_THEMES.get(look_name)
        t = classic or self.look
        edge_col = _theme_color(t, "edge")
        font = QFont(self.font_family)
        font.setPixelSize(max(8, round((9.5 if compact else 10.5) * scale)))
        font.setBold(True)
        p.setFont(font)

        hp_hex, mp_hex, tp_hex = "#34D399", "#38BDF8", "#F59E0B"
        if is_pet:
            rows = [("HP", 0.86, hp_hex, "86%"), ("MP", 0.62, mp_hex, "62%"), ("TP", 0.44, tp_hex, "1320")]
        else:
            rows = [("HP", 0.92, hp_hex, "2180"), ("MP", 0.74, mp_hex, "1240"), ("TP", 0.56, tp_hex, "1680")]

        if classic:
            bar_top = rect.top() + (16 * scale if is_pet else 0)
            strip_r = QRectF(rect.left(), bar_top, rect.width(), rect.bottom() - bar_top)
            p.setPen(QPen(QColor(classic["frame"]), 1.2))
            p.setBrush(_theme_color(t, "panel", 0))
            rad = strip_r.height() / 2 if look_name == "ffxiv" else 2
            p.drawRoundedRect(strip_r, rad, rad)
            if is_pet:
                pet_f = QFont(self.font_family)
                pet_f.setPixelSize(max(8, round(9.5 * scale)))
                pet_f.setBold(True)
                p.setFont(pet_f)
                p.setPen(_theme_color(t, "text"))
                p.drawText(QRectF(rect.left() + 4, rect.top(), rect.width() * 0.44, 15 * scale),
                           Qt.AlignVCenter | Qt.AlignLeft, "Wyvern")
                if show_line:
                    pet_f.setBold(False)
                    p.setFont(pet_f)
                    p.setPen(_theme_color(t, "muted"))
                    p.drawText(QRectF(rect.left() + rect.width() * 0.42, rect.top(), rect.width() * 0.54, 15 * scale),
                               Qt.AlignVCenter | Qt.AlignRight, "Lv.99 · Ready 2/3")
            cell_w = (strip_r.width() - 12) / 3.0
            bar_h = max(4, round((5 if compact else 7) * scale))
            for idx, (lbl, pct, col, val) in enumerate(rows):
                cx = strip_r.left() + 6 + idx * cell_w
                cw = cell_w - 5
                p.setPen(Qt.NoPen)
                p.setBrush(_theme_color(t, "track"))
                p.drawRoundedRect(QRectF(cx, strip_r.top() + 3, cw, bar_h), 2, 2)
                fill_col = QColor(classic["hp"]) if idx == 0 else QColor(col)
                p.setBrush(fill_col)
                p.drawRoundedRect(QRectF(cx, strip_r.top() + 3, cw * pct, bar_h), 2, 2)
                p.setFont(font)
                p.setPen(_theme_color(t, "text"))
                p.drawText(QRectF(cx, strip_r.top() + bar_h + 2, cw, strip_r.height() - bar_h - 3),
                           Qt.AlignVCenter | Qt.AlignHCenter, val)
            return

        if look_name != "open":
            p.setPen(QPen(edge_col, 1))
            p.setBrush(_theme_color(t, "panel", self.see_through))
            p.drawRoundedRect(rect, 7, 7)
            if look_name == "framed" and material_mark:
                p.setPen(QPen(edge_col, 1))
                p.drawLine(round(rect.left() + 8), round(rect.top() + 2), round(rect.right() - 8), round(rect.top() + 2))
                p.setPen(Qt.NoPen)
                p.setBrush(edge_col)
                for dx in (7, rect.width() - 12):
                    p.drawEllipse(QRectF(rect.left() + dx, rect.top() + 3.5, 4.5, 4.5))

        top_off = 0.0
        if is_pet:
            hdr_h = max(14.0, 17.0 * scale)
            if look_name == "wide":
                p.setPen(Qt.NoPen)
                p.setBrush(_theme_color(t, "header", self.see_through))
                p.drawRoundedRect(QRectF(rect.left() + 3, rect.top() + 3, rect.width() - 6, hdr_h), 4, 4)
            p.setFont(font)
            p.setPen(_theme_color(t, "text"))
            p.drawText(QRectF(rect.left() + 8, rect.top() + 2, rect.width() * 0.42, hdr_h),
                       Qt.AlignVCenter | Qt.AlignLeft, "Wyvern")
            if show_line:
                sub_f = QFont(self.font_family)
                sub_f.setPixelSize(max(7, round(8.5 * scale)))
                p.setFont(sub_f)
                p.setPen(_theme_color(t, "muted"))
                p.drawText(QRectF(rect.left() + rect.width() * 0.40, rect.top() + 2, rect.width() * 0.54, hdr_h),
                           Qt.AlignVCenter | Qt.AlignRight, "Lv.99 · Ready 2/3")
            top_off = hdr_h + 2

        fracs = (0.46, 0.27, 0.27) if look_name == "wide" else (1 / 3, 1 / 3, 1 / 3)
        avail_w = rect.width() - 12
        cx = rect.left() + 6
        body_y = rect.top() + top_off + 3
        body_h = max(20.0, rect.bottom() - body_y - 4)
        bar_h = max(4.0, (4.5 if compact else 6.5) * scale)
        for idx, (lbl, pct, col, val) in enumerate(rows):
            cw = avail_w * fracs[idx] - 4
            if look_name == "open":
                p.setPen(QPen(edge_col, 0.8))
                p.setBrush(_theme_color(t, "panel", self.see_through))
                p.drawRoundedRect(QRectF(cx, body_y, cw, body_h), 4, 4)
            p.setFont(font)
            p.setPen(_theme_color(t, "muted"))
            p.drawText(QRectF(cx + 3, body_y + 1, cw * 0.45, body_h - bar_h - 3),
                       Qt.AlignVCenter | Qt.AlignLeft, lbl)
            p.setPen(_theme_color(t, "text"))
            p.drawText(QRectF(cx + 3, body_y + 1, cw - 6, body_h - bar_h - 3),
                       Qt.AlignVCenter | Qt.AlignRight, val)
            by = body_y + body_h - bar_h - 2
            p.setPen(Qt.NoPen)
            p.setBrush(_theme_color(t, "track"))
            p.drawRoundedRect(QRectF(cx + 3, by, cw - 6, bar_h), 2, 2)
            p.setBrush(QColor(col))
            p.drawRoundedRect(QRectF(cx + 3, by, (cw - 6) * pct, bar_h), 2, 2)
            cx += avail_w * fracs[idx]

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        vis = 1.0

        look = "framed" if self.bar_look == "saved" else self.bar_look
        compact = self.bar_size == "compact"
        p_look = look if self.pet_look in ("saved", "same") else self.pet_look
        p_compact = self.pet_size == "compact" or (self.pet_size in ("same", "saved") and compact)
        show_line = self.pet_details != "hide"
        down = self.pet_down or look in TargetPreview._CLASSIC_THEMES or p_look in TargetPreview._CLASSIC_THEMES

        pw = float(276 if look in TargetPreview._CLASSIC_THEMES else (262 if look == "wide" else 244))
        if compact:
            pw -= 24.0
        ph = float(24 if look in TargetPreview._CLASSIC_THEMES else (34 if compact else 44))

        pet_w = float(276 if p_look in TargetPreview._CLASSIC_THEMES else (262 if p_look == "wide" else 244))
        if p_compact:
            pet_w -= 24.0
        pet_h = float(42 if p_look in TargetPreview._CLASSIC_THEMES else (44 if p_compact else 54))

        gap = 6.0
        base_w = max(pw, pet_w)
        base_h = ph + gap + pet_h
        fit = self._begin_fitted(p, base_w, base_h)

        if down:
            player_rect = QRectF((base_w - pw) / 2.0, 0.0, pw, ph)
            pet_rect = QRectF((base_w - pet_w) / 2.0, ph + gap, pet_w, pet_h)
        else:
            pet_rect = QRectF((base_w - pet_w) / 2.0, 0.0, pet_w, pet_h)
            player_rect = QRectF((base_w - pw) / 2.0, pet_h + gap, pw, ph)

        self._draw_strip(p, player_rect, look, compact, False, False, vis,
                         self.material_mark if look == "framed" else 0)
        self._draw_strip(p, pet_rect, p_look, p_compact, True, show_line, vis,
                         self.material_mark if p_look == "framed" else 0)
        p.restore()
        p.end()
        self._finish_fit(fit)


class G13Preview(_BasePreview):
    """Live preview of the in-game G13 overlay: 2-row header + staggered G1–G22 mini keycaps."""

    ACTION_COLORS = {
        "ws": "#E0B04A",
        "spell": "#22D3EE",
        "ja": "#34D399",
        "pet": "#FB7185",
        "item": "#FB923C",
        "addon": "#818CF8",
        "mode": "#C084FC",
    }
    ACTION_COLORS_LIGHT = {
        "ws": "#9A6309",
        "spell": "#0369A1",
        "ja": "#15803D",
        "pet": "#BE123C",
        "item": "#C2410C",
        "addon": "#4338CA",
        "mode": "#7E22CE",
    }
    _DEMO_KEYS = {
        1: ("Savage B.", "ws", ""),
        2: ("Stardiver", "ws", ""),
        3: ("Impulse D.", "ws", ""),
        4: ("Haste", "spell", "14s"),
        5: ("Phalanx", "spell", ""),
        6: ("Cure IV", "spell", ""),
        7: ("Refresh", "spell", ""),
        8: ("Spirit J.", "ja", "42s"),
        9: ("Soul J.", "ja", "1:18"),
        10: ("Angon", "ja", "2:45"),
        11: ("Steady W.", "pet", "1:30"),
        12: ("Restoring", "pet", "8s"),
        13: ("Smiting B.", "pet", ""),
        14: ("Spirit L.", "ja", "55s"),
        15: ("Panacea", "item", ""),
        16: ("Remedy", "item", ""),
        17: ("Holy W.", "item", ""),
        18: ("Mount", "addon", ""),
        19: ("Warp Ring", "addon", "8:20"),
        20: ("Idle Mode", "mode", ""),
        21: ("DT Mode", "mode", ""),
        22: ("Wpn Set", "mode", ""),
    }
    _ROWS = (
        (1, 2, 3, 4, 5, 6, 7),
        (8, 9, 10, 11, 12, 13, 14),
        (None, 15, 16, 17, 18, 19, None),
        (None, None, 20, 21, 22, None, None),
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self.g13_look = "keycaps"
        self.stripes = True
        self.marker = "top"
        self.show_recasts = True
        self.show_box = True
        self.bank_title = "M1 · Combat"
        self.character_title = "Kaelen · DRG/RDM"
        self.key_entries: dict[int, tuple[str, str]] = {}
        self.setMinimumSize(180, 188)
        self.setFixedHeight(204)

    def set_board_context(self, bank_title: str, character_title: str,
                          key_entries: dict[int, tuple[str, str]] | None = None) -> None:
        self.bank_title = bank_title or "M1"
        self.character_title = character_title or ""
        self.key_entries = dict(key_entries or {})
        self.update()

    def _board_frame(self):
        return 344.0, 166.0, 10.0, 8.0

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.look
        is_light = bool(t.get("light"))
        palette = self.ACTION_COLORS_LIGHT if is_light else self.ACTION_COLORS
        scale = 1.0
        hud_w, hud_h, pad_x, pad_y = self._board_frame()
        fit = self._begin_fitted(p, hud_w, hud_h, pad_x=pad_x, pad_y=pad_y)
        box = QRectF(0.0, 0.0, hud_w, hud_h)

        if self.show_box:
            p.setPen(QPen(_theme_color(t, "edge"), 1.5))
            p.setBrush(_theme_color(t, "panel", self.see_through))
            p.drawRoundedRect(box, 8, 8)

        # Two-row header (Row 1: Nexus + Name/Job + Modes, Row 2: M1/M2/M3 pills)
        hdr_h = max(34, min(42, round(36 * scale)))
        hdr = QRectF(box.left() + 4, box.top() + 4, box.width() - 8, hdr_h)
        if self.show_box:
            p.setPen(Qt.NoPen)
            p.setBrush(_theme_color(t, "header", self.see_through))
        else:
            p.setPen(QPen(_theme_color(t, "edge"), 1))
            p.setBrush(_theme_color(t, "panel", self.see_through))
        p.drawRoundedRect(hdr, 5, 5)

        row1 = QRectF(hdr.left() + 6, hdr.top() + 2, hdr.width() - 12, hdr.height() * 0.46)
        row2 = QRectF(hdr.left() + 6, hdr.top() + hdr.height() * 0.50, hdr.width() - 12, hdr.height() * 0.46)

        font = QFont(self.font_family)
        font.setPixelSize(max(9, min(11, round(10 * scale))))
        font.setBold(True)
        p.setFont(font)
        fm = p.fontMetrics()

        mode_txt = "Idle Ref · TP Hyb"
        mode_w = fm.horizontalAdvance(mode_txt) + 10
        p.setPen(_theme_color(t, "edge"))
        brand_w = fm.horizontalAdvance("Nexus") + 6
        p.drawText(row1, Qt.AlignVCenter | Qt.AlignLeft, "Nexus")
        id_avail = max(36, int(row1.width() - brand_w - mode_w - 6))
        id_txt = fm.elidedText(self.character_title, Qt.ElideRight, id_avail)
        p.setPen(_theme_color(t, "text"))
        p.drawText(QRectF(row1.left() + brand_w, row1.top(), id_avail, row1.height()),
                   Qt.AlignVCenter | Qt.AlignLeft, id_txt)
        p.setPen(_theme_color(t, "muted"))
        p.drawText(row1, Qt.AlignVCenter | Qt.AlignRight, mode_txt)

        # Row 2: auto-sized active bank pill + inactive M2 / M3 pills
        pill_font = QFont(self.font_family)
        pill_font.setPixelSize(max(8, min(10, round(9 * scale))))
        pill_font.setBold(True)
        p.setFont(pill_font)
        pfm = p.fontMetrics()
        px = row2.left()
        pill_h = max(12, row2.height() - 2)
        py = row2.top() + (row2.height() - pill_h) / 2
        bank_labels = [self.bank_title, "M2", "M3"]
        for idx, btxt in enumerate(bank_labels):
            active = idx == 0
            max_bw = max(24, int(row2.right() - px - (len(bank_labels) - 1 - idx) * 26))
            shown_txt = pfm.elidedText(btxt, Qt.ElideRight, max_bw - 8)
            bw = min(max_bw, max(22, pfm.horizontalAdvance(shown_txt) + 10))
            pr = QRectF(px, py, bw, pill_h)
            if active:
                p.setPen(Qt.NoPen)
                p.setBrush(_theme_color(t, "edge"))
                p.drawRoundedRect(pr, 3, 3)
                p.setPen(_theme_color(t, "panel"))
            else:
                p.setPen(QPen(_theme_color(t, "track"), 1))
                p.setBrush(_theme_color(t, "panel", self.see_through))
                p.drawRoundedRect(pr, 3, 3)
                p.setPen(_theme_color(t, "muted"))
            p.drawText(pr, Qt.AlignCenter, shown_txt)
            px += bw + 4

        # Staggered G1-G22 mini key grid
        flat = self.g13_look == "flat"
        pad_x, pad_y, gap = (5, 3, 2) if flat else (6, 4, 3)
        grid_top = hdr.bottom() + pad_y
        grid_w = box.width() - pad_x * 2
        grid_h = box.bottom() - grid_top - pad_y
        kw = (grid_w - gap * 6) / 7.0
        kh = (grid_h - gap * 3) / 4.0
        radius = 2 if flat else 4
        has_real = any(lbl and lbl != "—" for lbl, _k in self.key_entries.values())
        left_marker = self.stripes and self.marker == "left"

        num_font = QFont(self.font_family)
        num_font.setPixelSize(max(7, min(9, round(7.5 * scale))))
        num_font.setBold(True)
        lbl_font = QFont(self.font_family)
        lbl_font.setPixelSize(max(8, min(10, round(8.5 * scale))))
        lbl_font.setBold(False)
        recast_col = QColor("#9A3412" if is_light else "#FBBF24")
        recast_pill_bg = QColor(232, 206, 174, 225) if is_light else QColor(11, 16, 32, 220)

        for r_idx, row_keys in enumerate(self._ROWS):
            for c_idx, key_num in enumerate(row_keys):
                if key_num is None:
                    continue
                kx = box.left() + pad_x + c_idx * (kw + gap)
                ky = grid_top + r_idx * (kh + gap)
                kr = QRectF(kx, ky, kw, kh)

                if has_real:
                    raw_lbl, kind = self.key_entries.get(key_num, ("", ""))
                    cd = self._DEMO_KEYS[key_num][2] if (self.show_recasts and raw_lbl and raw_lbl != "—") else ""
                    lbl = "" if raw_lbl == "—" else raw_lbl
                else:
                    lbl, kind, demo_cd = self._DEMO_KEYS[key_num]
                    cd = demo_cd if self.show_recasts else ""

                face_col = _theme_color(t, "header", self.see_through)
                rim_col = _theme_color(t, "track") if self.show_box else _theme_color(t, "outline")
                p.setPen(QPen(rim_col, 1))
                p.setBrush(face_col)
                p.drawRoundedRect(kr, radius, radius)

                if self.stripes and kind in palette:
                    accent = QColor(palette[kind])
                    wash = QColor(accent)
                    wash.setAlpha(22 if is_light else 20)
                    p.setPen(Qt.NoPen)
                    p.setBrush(wash)
                    p.drawRoundedRect(QRectF(kr.left() + 1, kr.top() + 1, kr.width() - 2, kr.height() - 2), radius, radius)
                    p.setBrush(accent)
                    if left_marker:
                        p.drawRoundedRect(QRectF(kr.left() + 1, kr.top() + 2, 2.8, kr.height() - 4), 1, 1)
                    else:
                        p.drawRoundedRect(QRectF(kr.left() + 2, kr.top() + 1, kr.width() - 4, 2.5), 1, 1)

                if cd:
                    p.setPen(Qt.NoPen)
                    p.setBrush(recast_col)
                    p.drawRect(QRectF(kr.left() + (4 if left_marker else 3), kr.bottom() - 2.5,
                                      kr.width() - (7 if left_marker else 6), 1.8))
                elif not flat:
                    bevel = _theme_color(t, "outline")
                    bevel.setAlpha(75 if is_light else 185)
                    p.setPen(Qt.NoPen)
                    p.setBrush(bevel)
                    p.drawRect(QRectF(kr.left() + 3, kr.bottom() - 2.5, kr.width() - 6, 2.0))

                # Top mini row: G# and optional recast pill
                pad_l = 5.5 if left_marker else 3.0
                p.setFont(num_font)
                top_r = QRectF(kr.left() + pad_l, kr.top() + 3.5, kr.width() - pad_l - 3, kh * 0.42)
                p.setPen(_theme_color(t, "muted"))
                p.drawText(top_r, Qt.AlignTop | Qt.AlignLeft, f"G{key_num}")
                if cd:
                    tw = min(kr.width() - pad_l - 14, max(14, p.fontMetrics().horizontalAdvance(cd) + 5))
                    pr = QRectF(kr.right() - tw - 2, kr.top() + 3, tw, max(9, kh * 0.36))
                    p.setPen(QPen(recast_col, 0.8))
                    p.setBrush(recast_pill_bg)
                    p.drawRoundedRect(pr, 2, 2)
                    p.setPen(recast_col)
                    p.drawText(pr, Qt.AlignCenter, cd)

                # Bottom mini row: action name
                if lbl:
                    p.setFont(lbl_font)
                    bot_r = QRectF(kr.left() + pad_l, kr.top() + kh * 0.44, kr.width() - pad_l - 3, kh * 0.50)
                    elided = p.fontMetrics().elidedText(lbl, Qt.ElideRight, max(8, int(bot_r.width())))
                    ink = _theme_color(t, "text")
                    if cd:
                        ink.setAlpha(185)
                    p.setPen(ink)
                    p.drawText(bot_r, Qt.AlignVCenter | Qt.AlignLeft, elided)
        p.restore()
        p.end()
        self._finish_fit(fit)


class ParserBoardPreview(_BasePreview):
    """Live preview of the in-game Combat Parser board (Small / Medium / Detailed × all 5 looks × Box ON/OFF)."""

    _CLASSIC_THEMES = {
        "ffxi": {
            "panel": "1C233E", "header": "2A3456", "edge": "7086B2", "text": "F5F8FF",
            "muted": "C4D0E6", "outline": "080C18", "track": "3A4266", "alpha": 224, "light": False,
            "frame": "#C7AF72",
            "ranks": ("#EEBC6C", "#86ACEE", "#BA9AE4", "#8E9AB6"),
        },
        "ffxiv": {
            "panel": "1F1913", "header": "30271C", "edge": "C69E5C", "text": "FFF8E8",
            "muted": "DAC8A4", "outline": "50461E", "track": "3E3226", "alpha": 228, "light": False,
            "frame": "#DEAE6B",
            "ranks": ("#E8B64C", "#8AD63A", "#DC7A92", "#AC9E88"),
        },
        "ffxiv-legacy": {
            "panel": "1A1E26", "header": "282E3A", "edge": "A6AEBA", "text": "F2F6FC",
            "muted": "C0C8D4", "outline": "0A0D14", "track": "32363E", "alpha": 226, "light": False,
            "frame": "#C8C9BE",
            "ranks": ("#DEAA90", "#94AEC4", "#B2A4C6", "#88909C"),
        },
    }
    _DEMO_ROWS = (
        ("Kaelen", "2.28M", "41.2%", "6,106", "96%", "Savage B. 30k", 1.00, ((0.25, "#38BDF8"), (0.60, "#E0B04A"), (0.15, "#F472B6"))),
        ("Lyra", "1.54M", "27.8%", "4,120", "94%", "Leaden 31k", 0.67, ((0.28, "#38BDF8"), (0.50, "#E0B04A"), (0.14, "#FB923C"), (0.08, "#F472B6"))),
        ("Aelira", "1.10M", "19.9%", "2,949", "98%", "Thunder VI", 0.48, ((0.65, "#A78BFA"), (0.35, "#2DD4BF"))),
        ("Valaineral", "371k", "6.7%", "993", "91%", "Uriel B. 9k", 0.16, ((0.55, "#38BDF8"), (0.35, "#E0B04A"), (0.10, "#34D399"))),
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self.board_size = "medium"
        self.board_look = "framed"
        self.show_box = True
        self.material_mark = 0
        self.max_rows = 8
        self.collector_name = "Kaelen"
        self.setMinimumSize(220, 178)
        self.setFixedHeight(192)

    def set_board(
        self,
        look: dict,
        *,
        board_size: str = "medium",
        board_look: str = "framed",
        show_box: bool = True,
        material_mark: int = 0,
        max_rows: int = 8,
        collector_name: str = "Kaelen",
        see_through: int = 0,
        font_family: str = "Segoe UI",
        scale_pct: int = 100,
    ):
        self.board_size = board_size or "medium"
        self.board_look = board_look or "framed"
        self.show_box = bool(show_box)
        self.material_mark = int(material_mark or 0)
        self.max_rows = int(max_rows or 8)
        self.collector_name = collector_name or "Kaelen"
        self.set_style(look, int(scale_pct), see_through, font_family)

    def _board_frame(self):
        return float({"small": 198, "medium": 274, "detailed": 324}.get(self.board_size, 274)), 156.0, 12.0, 8.0

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        classic = self._CLASSIC_THEMES.get(self.board_look)
        t = classic or self.look
        is_light = bool(t.get("light"))
        framed = self.board_look == "framed"
        vis_scale = 1.0

        w, h, pad_x, pad_y = self._board_frame()
        fit = self._begin_fitted(p, w, h, pad_x=pad_x, pad_y=pad_y)
        box = QRectF(0.0, 0.0, w, h)
        edge_col = _theme_color(t, "edge")

        hdr_h = max(18, round(21 * vis_scale))
        if self.show_box:
            p.setPen(QPen(edge_col, 1))
            p.setBrush(_theme_color(t, "panel", self.see_through))
            p.drawRoundedRect(box, 8, 8)
            if self.board_look == "panel":
                hdr = QRectF(box.left() + 3, box.top() + 3, box.width() - 6, hdr_h)
                p.setPen(Qt.NoPen)
                p.setBrush(_theme_color(t, "header", self.see_through))
                p.drawRoundedRect(hdr, 5, 5)
            elif framed:
                p.setPen(QPen(edge_col, 1))
                p.drawLine(round(box.left() + 8), round(box.top() + 2), round(box.right() - 8), round(box.top() + 2))
                if self.material_mark:
                    p.setPen(Qt.NoPen)
                    p.setBrush(edge_col)
                    for dx in (8, w - 13):
                        p.drawEllipse(QRectF(box.left() + dx, box.top() + 4, 4.5, 4.5))
        elif framed:
            hy = round(box.top() + hdr_h + 2)
            p.setPen(QPen(edge_col, 1))
            p.drawLine(round(box.left() + 10), hy, round(box.right() - 10), hy)

        # Header text
        pad = max(7, round(9 * vis_scale))
        hdr_rect = QRectF(box.left() + pad, box.top() + 3, box.width() - pad * 2, hdr_h)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#15803D" if is_light else "#34D399"))
        dot_sz = max(4.5, 5.5 * vis_scale)
        p.drawEllipse(QRectF(hdr_rect.left(), hdr_rect.top() + (hdr_h - dot_sz) / 2, dot_sz, dot_sz))

        font = QFont(self.font_family)
        font.setPixelSize(max(8, min(13, round(10 * vis_scale))))
        font.setBold(True)
        p.setFont(font)
        p.setPen(_theme_color(t, "text"))
        title = "DPS 06:14" if self.board_size == "small" else f"Combat Parser  06:14 · {self.collector_name}"
        p.drawText(hdr_rect.adjusted(dot_sz + 4, 0, -64, 0), Qt.AlignVCenter | Qt.AlignLeft, title)
        p.setPen(QColor("#9A6309" if is_light else "#E0B04A"))
        p.drawText(hdr_rect, Qt.AlignVCenter | Qt.AlignRight,
                   "14.8k/s" if self.board_size == "small" else "Alli 14,820/s")

        # Rows
        rows = self._DEMO_ROWS[:min(4, max(1, self.max_rows))]
        rank_cols = classic["ranks"] if classic else (
            ("#A8720E", "#0E82A8", "#7248C8", "#6A7486") if is_light
            else ("#E0B04A", "#22D3EE", "#A78BFA", "#7A8CAC")
        )
        foot_h = max(15, round(18 * vis_scale))
        y = box.top() + hdr_h + 6
        row_h = (box.bottom() - foot_h - y) / max(1, len(rows))
        bar_h = max(4, round((6 if classic else 5) * vis_scale))
        txt_h = max(11, round(13 * vis_scale))
        for idx, (name, tot, pct, dps, hit, top_ab, ratio, segs) in enumerate(rows):
            r_rect = QRectF(box.left() + pad, y, box.width() - pad * 2, row_h)
            font.setPixelSize(max(8, min(12, round(9 * vis_scale))))
            font.setBold(idx == 0)
            p.setFont(font)
            p.setPen(QColor("#0369A1" if is_light else "#22D3EE") if idx == 0 else _theme_color(t, "text"))
            left_txt = f"{idx + 1}. {name}" if self.board_size == "small" else (f"* {name}" if idx == 0 else name)
            p.drawText(QRectF(r_rect.left(), y, r_rect.width() * 0.48, txt_h), Qt.AlignVCenter | Qt.AlignLeft, left_txt)

            font.setBold(idx == 0)
            p.setFont(font)
            p.setPen(_theme_color(t, "text"))
            if self.board_size == "small":
                right_txt = f"{dps} ({pct.split('.')[0]}%)"
            elif self.board_size == "medium":
                right_txt = f"{tot}  {pct}  {dps}"
            else:
                right_txt = f"{tot}  {dps}  {hit}  {top_ab}"
            p.drawText(QRectF(r_rect.left() + r_rect.width() * 0.32, y, r_rect.width() * 0.68, txt_h),
                       Qt.AlignVCenter | Qt.AlignRight, right_txt)

            # Bar
            bar_r = QRectF(r_rect.left(), y + txt_h + 1, r_rect.width(), bar_h)
            if classic:
                p.setPen(QPen(QColor(classic["frame"]), 1))
                p.setBrush(_theme_color(t, "track"))
                p.drawRoundedRect(bar_r, bar_h / 2 if self.board_look == "ffxiv" else 2,
                                  bar_h / 2 if self.board_look == "ffxiv" else 2)
            else:
                p.setPen(QPen(_theme_color(t, "outline"), 1) if not self.show_box else Qt.NoPen)
                p.setBrush(_theme_color(t, "track"))
                p.drawRoundedRect(bar_r, 2.5, 2.5)

            fill_w = (bar_r.width() - (2 if classic else 0)) * ratio
            if self.board_size == "detailed":
                cx = bar_r.left() + (1 if classic else 0)
                p.setPen(Qt.NoPen)
                for frac, col in segs:
                    sw = max(2.0, fill_w * frac)
                    p.setBrush(QColor(col))
                    p.drawRect(QRectF(cx, bar_r.top() + (1 if classic else 0), sw, bar_h - (2 if classic else 0)))
                    cx += sw
            else:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(rank_cols[min(idx, len(rank_cols) - 1)]))
                p.drawRoundedRect(QRectF(bar_r.left() + (1 if classic else 0), bar_r.top() + (1 if classic else 0),
                                         fill_w, bar_h - (2 if classic else 0)), 2, 2)
            y += row_h

        # Footer
        font.setBold(False)
        font.setPixelSize(7)
        p.setFont(font)
        p.setPen(_theme_color(t, "muted"))
        foot_rect = QRectF(box.left() + pad, box.bottom() - foot_h, box.width() - pad * 2, foot_h - 2)
        if self.board_size == "small":
            p.drawText(foot_rect, Qt.AlignVCenter | Qt.AlignLeft, f"5.54M · Top {self.max_rows}")
        else:
            left_foot = QRectF(foot_rect.left(), foot_rect.top(), foot_rect.width() * 0.58, foot_rect.height())
            right_foot = QRectF(foot_rect.left() + foot_rect.width() * 0.58, foot_rect.top(),
                                foot_rect.width() * 0.42, foot_rect.height())
            p.drawText(left_foot, Qt.AlignVCenter | Qt.AlignLeft, f"Total 5.54M · Top {self.max_rows}")
            p.drawText(right_foot, Qt.AlignVCenter | Qt.AlignRight,
                       "SC+MB 21.4%" if self.board_size == "detailed" else "Alli DPS 14,820")
        p.restore()
        p.end()
        self._finish_fit(fit)


class StatusPanelPreview(_BasePreview):
    """Live preview of the GearSwap Job Status Panel (Look C + NIN four full-name tool rows + weapon set header)."""

    _MODES = (
        ("Engaged", "Haste30", False),
        ("Idle", "Normal", False),
        ("WS", "Normal", False),
        ("Casting", "MagicBurst", True),
        ("Elemental", "Hyoton", False),
        ("Futae", "Auto", False),
    )
    _NIN_LINES = (
        ("Shihei", "87", "normal"),
        ("Shikanofuda", "9", "warn"),
        ("Chonofuda", "0", "danger"),
        ("Inoshishinofuda", "42", "normal"),
        ("Spare toolbags", "2", "normal"),
    )

    def __init__(self, parent=None):
        super().__init__(parent)
        self.show_box = True
        self.show_job_lines = True
        self.setMinimumSize(220, 236)
        self.setFixedHeight(264)

    def set_panel(
        self,
        look: dict,
        size_pct: int = 100,
        see_through: int = 0,
        font_family: str = "Segoe UI",
        *,
        show_box: bool = True,
        show_job_lines: bool = True,
    ):
        self.show_box = bool(show_box)
        self.show_job_lines = bool(show_job_lines)
        self.set_style(look, int(size_pct), see_through, font_family)

    def _draw_outlined_text(self, p: QPainter, rect: QRectF, flags, text: str, fg: QColor, outline: QColor) -> None:
        if not self.show_box:
            p.setPen(outline)
            for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                p.drawText(rect.translated(dx, dy), flags, text)
        p.setPen(fg)
        p.drawText(rect, flags, text)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.look
        is_light = bool(t.get("light"))
        vis_scale = 1.0

        row_h = 15.5
        hdr_h = 21.0
        chip_h = 16.0
        job_section_h = (6 + 6 * row_h) if self.show_job_lines else 0
        content_h = hdr_h + 6 + len(self._MODES) * row_h + 5 + chip_h + job_section_h + 10

        w = 216.0
        h = content_h
        fit = self._begin_fitted(p, w, h, pad_x=16.0, pad_y=8.0)
        box = QRectF(0.0, 0.0, w, h)

        edge_col = _theme_color(t, "edge")
        text_col = _theme_color(t, "text")
        muted_col = _theme_color(t, "muted")
        accent_col = QColor("#0369A1" if is_light else "#22D3EE")
        warn_col = QColor("#B45309" if is_light else "#F59E0B")
        danger_col = QColor("#B91C1C" if is_light else "#F87171")
        gold_col = QColor("#9A6309" if is_light else "#E0B04A")
        outline_col = QColor("#F7F2E6" if is_light else "#09101C")

        if self.show_box:
            p.setPen(QPen(edge_col, 1))
            p.setBrush(_theme_color(t, "panel", self.see_through))
            p.drawRoundedRect(box, 8, 8)
            hdr_bg = QRectF(box.left() + 3, box.top() + 3, box.width() - 6, hdr_h)
            p.setPen(Qt.NoPen)
            p.setBrush(_theme_color(t, "header", self.see_through))
            p.drawRoundedRect(hdr_bg, 5, 5)

        pad = 9
        font = QFont(self.font_family)
        font.setPixelSize(max(9, min(13, round(10.5 * vis_scale))))
        font.setBold(True)
        p.setFont(font)

        # Header: dot + NIN / WAR left, muted weapon set "Heishi" right
        hdr_rect = QRectF(box.left() + pad, box.top() + 3, box.width() - pad * 2, hdr_h)
        p.setPen(Qt.NoPen)
        p.setBrush(accent_col)
        dot_sz = max(4.5, 5.2 * vis_scale)
        p.drawEllipse(QRectF(hdr_rect.left(), hdr_rect.top() + (hdr_h - dot_sz) / 2, dot_sz, dot_sz))
        self._draw_outlined_text(
            p, hdr_rect.adjusted(dot_sz + 5, 0, -48, 0),
            Qt.AlignVCenter | Qt.AlignLeft, "NIN / WAR", text_col, outline_col,
        )
        font.setBold(False)
        font.setPixelSize(max(8, min(12, round(9.5 * vis_scale))))
        p.setFont(font)
        self._draw_outlined_text(p, hdr_rect, Qt.AlignVCenter | Qt.AlignRight, "Heishi", muted_col, outline_col)

        # Mode rows
        y = box.top() + hdr_h + 6
        val_font = QFont(self.font_family)
        val_font.setPixelSize(max(8, min(12, round(9.5 * vis_scale))))
        for fam, val, non_default in self._MODES:
            rr = QRectF(box.left() + pad, y, box.width() - pad * 2, row_h)
            if non_default and self.show_box:
                hl = QRectF(box.left() + 5, y, box.width() - 10, row_h)
                tint = QColor(accent_col)
                tint.setAlpha(32 if is_light else 36)
                p.setPen(Qt.NoPen)
                p.setBrush(tint)
                p.drawRoundedRect(hl, 3, 3)
                p.setBrush(accent_col)
                p.drawRect(QRectF(hl.left(), hl.top() + 1.5, 2.2, hl.height() - 3))
            val_font.setBold(False)
            p.setFont(val_font)
            self._draw_outlined_text(
                p, rr, Qt.AlignVCenter | Qt.AlignLeft, fam,
                accent_col if non_default else muted_col, outline_col,
            )
            val_font.setBold(non_default)
            p.setFont(val_font)
            self._draw_outlined_text(
                p, rr, Qt.AlignVCenter | Qt.AlignRight, val,
                accent_col if non_default else text_col, outline_col,
            )
            y += row_h

        # Active toggle chip (TH Tag)
        y += 3
        chip_font = QFont(self.font_family)
        chip_font.setPixelSize(max(8, min(11, round(8.5 * vis_scale))))
        chip_font.setBold(True)
        p.setFont(chip_font)
        chip_w = max(40, p.fontMetrics().horizontalAdvance("TH Tag") + 12)
        chip_r = QRectF(box.left() + pad, y, chip_w, chip_h)
        chip_bg = QColor(gold_col)
        chip_bg.setAlpha(36 if self.show_box else 160)
        p.setPen(QPen(gold_col, 1))
        p.setBrush(chip_bg)
        p.drawRoundedRect(chip_r, 3, 3)
        p.setPen(gold_col if self.show_box else QColor("#0B1020"))
        p.drawText(chip_r, Qt.AlignCenter, "TH Tag")
        y += chip_h + 4

        if not self.show_job_lines:
            p.restore()
            p.end()
            self._finish_fit(fit)
            return

        # Divider + NIN job lines (4 full-name tool rows + Spare toolbags + Shadows)
        div_col = _theme_color(t, "track")
        p.setPen(QPen(div_col, 1))
        p.drawLine(round(box.left() + pad), round(y), round(box.right() - pad), round(y))
        y += 4

        for label, count, tone in self._NIN_LINES:
            if y + row_h > box.bottom() - 2:
                break
            rr = QRectF(box.left() + pad, y, box.width() - pad * 2, row_h)
            val_font.setBold(False)
            p.setFont(val_font)
            self._draw_outlined_text(p, rr, Qt.AlignVCenter | Qt.AlignLeft, label, muted_col, outline_col)
            val_col = warn_col if tone == "warn" else danger_col if tone == "danger" else text_col
            val_font.setBold(tone != "normal")
            p.setFont(val_font)
            self._draw_outlined_text(p, rr, Qt.AlignVCenter | Qt.AlignRight, count, val_col, outline_col)
            y += row_h

        # Shadows row (3 cyan dots + 3)
        if y + row_h <= box.bottom() + 2:
            rr = QRectF(box.left() + pad, y, box.width() - pad * 2, row_h)
            val_font.setBold(False)
            p.setFont(val_font)
            self._draw_outlined_text(p, rr, Qt.AlignVCenter | Qt.AlignLeft, "Shadows", muted_col, outline_col)
            val_font.setBold(True)
            p.setFont(val_font)
            self._draw_outlined_text(p, rr, Qt.AlignVCenter | Qt.AlignRight, "3", accent_col, outline_col)
            num_w = p.fontMetrics().horizontalAdvance("3") + 5
            dot = max(4.0, 4.6 * vis_scale)
            dx = rr.right() - num_w - dot * 3 - 6
            dy = rr.top() + (row_h - dot) / 2
            p.setPen(Qt.NoPen)
            p.setBrush(accent_col)
            for idx in range(3):
                p.drawEllipse(QRectF(dx + idx * (dot + 3), dy, dot, dot))
        p.restore()
        p.end()
        self._finish_fit(fit)


class LiveOverlayStage(QFrame):
    """Look A right-hand live overlay preview card."""

    def __init__(self, preview: QWidget, *, title: str = "Live Overlay Preview",
                 subtitle: str = "Updates in real time as you change size, theme, font, or transparency.",
                 foot_text: str = "Position is set on the Layout page.",
                 on_place_in_layout=None, parent=None):
        super().__init__(parent)
        self.setObjectName("LiveStage")
        theme.set_style(self,
            f"QFrame#LiveStage {{ background: @SURFACE@; border: 1px solid @BORDER@; border-radius: 8px; }}"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)

        self.meta_pill = widgets.pill("100%", "accent")
        hdr = widgets.label(title)
        hdr.setStyleSheet("font-weight: 600; background: transparent;")
        lay.addLayout(widgets.hbox(hdr, None, self.meta_pill))
        sub = widgets.label(subtitle, "Caption", wrap=True)
        theme.set_style(sub, f"color: @MUTED@; background: transparent;")
        lay.addWidget(sub)

        viewport = QFrame()
        viewport.setObjectName("SimViewport")
        viewport.setStyleSheet(
            "QFrame#SimViewport { background: qlineargradient(x1:0, y1:0, x2:1, y2:1, "
            "stop:0 #08121E, stop:0.5 #102032, stop:1 #09131F); border: 1px solid #1E2E4A; border-radius: 8px; }"
        )
        vlay = QVBoxLayout(viewport)
        vlay.setContentsMargins(10, 12, 10, 8)
        vlay.setSpacing(4)
        vlay.addWidget(preview)
        self.fit_note = widgets.label("", "Caption")
        theme.set_style(self.fit_note, "color: @MUTED@; background: transparent;")
        self.sim_note = widgets.label("Simulated game view", "Caption")
        self.sim_note.setAlignment(Qt.AlignRight)
        theme.set_style(self.sim_note, f"color: @FAINT@; background: transparent;")
        vlay.addLayout(widgets.hbox(self.fit_note, None, self.sim_note, spacing=8))
        lay.addWidget(viewport)

        self.foot_label = None
        self.place_btn = None
        if on_place_in_layout is not None:
            self.foot_label = widgets.label(foot_text, "Caption", wrap=True)
            theme.set_style(self.foot_label, f"color: @MUTED@; background: transparent;")
            self.place_btn = widgets.button("Place in Layout ↗", on_click=on_place_in_layout)
            lay.addLayout(widgets.hbox(self.foot_label, self.place_btn, spacing=8))

        fit_source = getattr(preview, "preview", preview)
        fit_sig = getattr(fit_source, "fit_changed", None)
        if fit_sig is not None and hasattr(fit_sig, "connect"):
            fit_sig.connect(self.set_fit_ratio)

    def set_place_visible(self, visible: bool, foot_text: str | None = None) -> None:
        if self.place_btn is not None:
            self.place_btn.setVisible(bool(visible))
        if self.foot_label is not None and foot_text is not None:
            self.foot_label.setText(foot_text)

    def set_fit_ratio(self, ratio: float) -> None:
        if ratio < 0.995:
            pct = max(1, round(ratio * 100))
            text = f"Shrunk to fit ({pct}% of game size)"
            if self.fit_note.text() != text:
                self.fit_note.setText(text)
        else:
            if self.fit_note.text():
                self.fit_note.setText("")


# --- Collapsible AddonBar ---------------------------------------------------

class _BarHeader(QWidget):
    clicked = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setCursor(Qt.PointingHandCursor)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            child = self.childAt(event.position().toPoint())
            if not isinstance(child, (QCheckBox, QPushButton)):
                self.clicked.emit()
        super().mouseReleaseEvent(event)


class AddonBar(QFrame):
    """Collapsible bar for one Nexus or Windower addon (P17, P18, P24).

    Closed by default: checkbox left of name, status & kind pills, description underneath,
    Reload in game button on the right, NO Edit settings button.
    Clicking the header opens/closes the settings drawer below.
    """

    toggled_expanded = Signal(bool)

    def __init__(
        self,
        title: str,
        description: str,
        *,
        kind_label: str = "Overlay",
        kind_tone: str = "accent",
        checked: bool = False,
        on_check=None,
        on_reload=None,
        extra_pill: tuple[str, str] | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self.setObjectName("AddonBar")
        self._expanded = False
        self._apply_frame_style()

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Header row
        self.header = _BarHeader(self)
        self.header.clicked.connect(self.toggle)
        hlay = QHBoxLayout(self.header)
        hlay.setContentsMargins(16, 12, 16, 12)
        hlay.setSpacing(12)

        self.checkbox = QCheckBox()
        self.checkbox.setAccessibleName(f"Enable {title}")
        self.checkbox.setChecked(bool(checked))
        if on_check is not None:
            self.checkbox.toggled.connect(on_check)
        hlay.addWidget(self.checkbox, 0, Qt.AlignVCenter)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(3)

        self.title_label = widgets.label(title)
        self.title_label.setStyleSheet("font-size: 15px; font-weight: 600; background: transparent;")
        self.status_pill = widgets.pill("Running" if checked else "Off", "success" if checked else "")
        self.kind_pill = widgets.pill(kind_label, kind_tone)
        top_widgets = [self.title_label, self.status_pill, self.kind_pill]
        self.extra_pill = None
        if extra_pill:
            self.extra_pill = widgets.pill(extra_pill[0], extra_pill[1])
            top_widgets.append(self.extra_pill)
        top_widgets.append(None)
        text_col.addLayout(widgets.hbox(*top_widgets, spacing=8))

        self.desc_label = widgets.label(description, "Caption", wrap=True)
        theme.set_style(self.desc_label, f"color: @MUTED@; background: transparent;")
        text_col.addWidget(self.desc_label)
        hlay.addLayout(text_col, 1)

        self.reload_btn = widgets.button("Reload in game", on_click=on_reload)
        if on_reload is None:   # showing a widget before it has a parent flashes it as its own window: only ever hide here
            self.reload_btn.hide()
        hlay.addWidget(self.reload_btn, 0, Qt.AlignVCenter)

        self.chevron = widgets.label("▸")
        theme.set_style(self.chevron, f"color: @MUTED@; font-size: 14px; background: transparent;")
        self.chevron.setFixedWidth(16)
        self.chevron.setAlignment(Qt.AlignCenter)
        hlay.addWidget(self.chevron, 0, Qt.AlignVCenter)
        outer.addWidget(self.header)

        # Collapsible drawer body (hidden by default)
        self.drawer = QFrame(self)
        self.drawer.setObjectName("AddonDrawer")
        theme.set_style(self.drawer,
            f"QFrame#AddonDrawer {{ background: @INSET_BG@; border-top: 1px solid @BORDER@; "
            f"border-bottom-left-radius: 10px; border-bottom-right-radius: 10px; }}"
        )
        self.drawer_layout = QVBoxLayout(self.drawer)
        self.drawer_layout.setContentsMargins(18, 12, 18, 16)
        self.drawer_layout.setSpacing(10)
        self.drawer.hide()
        outer.addWidget(self.drawer)

    def _apply_frame_style(self) -> None:
        border = '@ACCENT@' if self._expanded else '@BORDER@'
        theme.set_style(self,
            f"QFrame#AddonBar {{ background: @SURFACE@; border: 1px solid {border}; border-radius: 10px; }}"
        )

    def is_expanded(self) -> bool:
        return self._expanded

    def set_expanded(self, expanded: bool) -> None:
        expanded = bool(expanded)
        if expanded == self._expanded:
            return
        self._expanded = expanded
        self.drawer.setVisible(expanded)
        self.chevron.setText("▾" if expanded else "▸")
        self._apply_frame_style()
        self.toggled_expanded.emit(expanded)

    def toggle(self) -> None:
        self.set_expanded(not self._expanded)

    def set_running_state(self, running: bool, text: str | None = None) -> None:
        self.status_pill.setText(text if text is not None else ("Running" if running else "Off"))
        widgets.set_tone(self.status_pill, "success" if running else "")

    def set_reload_enabled(self, connected: bool) -> None:
        self.reload_btn.setEnabled(bool(connected))
        self.reload_btn.setToolTip("" if connected else "Needs the game running with the Nexus addon loaded")

    def set_split_body(self, left_widget: QWidget, stage_widget: QWidget) -> None:
        """Look A: settings on the left (~60%), live preview stage on the right (~40%)."""
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(18)
        row.addWidget(left_widget, 3)
        row.addWidget(stage_widget, 2, Qt.AlignTop)
        self.drawer_layout.addLayout(row)


# --- Folded Shared Overlay Defaults Strip (Look B) --------------------------

class SharedOverlayDefaultsStrip(QFrame):
    """Look B folded strip: closed by default, opens to edit shared overlay theme/font/text size/see-through/key."""

    changed = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.setObjectName("DefaultsStrip")
        theme.set_style(self,
            f"QFrame#DefaultsStrip {{ background: @SURFACE@; border: 1px solid @BORDER@; border-radius: 10px; }}"
        )
        self._expanded = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        header = _BarHeader(self)
        header.clicked.connect(self.toggle)
        hlay = QHBoxLayout(header)
        hlay.setContentsMargins(16, 10, 16, 10)
        hlay.setSpacing(12)

        tag = widgets.label("SHARED OVERLAY DEFAULTS", "Caption")
        theme.set_style(tag, f"color: @MUTED@; font-weight: 600; letter-spacing: 0.5px; background: transparent;")
        self.summary_label = widgets.label("", "Caption", wrap=True)
        theme.set_style(self.summary_label, f"color: @TEXT@; background: transparent;")
        self.toggle_btn = widgets.button("Edit defaults ▾", on_click=self.toggle)
        hlay.addWidget(tag)
        hlay.addWidget(self.summary_label, 1)
        hlay.addWidget(self.toggle_btn)
        outer.addWidget(header)

        self.drawer = QFrame(self)
        self.drawer.setObjectName("DefaultsDrawer")
        theme.set_style(self.drawer,
            f"QFrame#DefaultsDrawer {{ background: @INSET_BG@; border-top: 1px solid @BORDER@; "
            f"border-bottom-left-radius: 10px; border-bottom-right-radius: 10px; }}"
        )
        dlay = QVBoxLayout(self.drawer)
        dlay.setContentsMargins(18, 12, 18, 16)
        dlay.setSpacing(10)

        values = overlay_look.read(ctx.settings)
        themes = overlay_look.themes()

        # Theme tile picker (keeps theme_buttons QButtonGroup for tests & keyboard access)
        theme_label = widgets.label("Default overlay theme")
        theme_label.setStyleSheet("font-weight: 500; background: transparent;")
        theme_desc = widgets.label("Applied to every Nexus overlay set to 'Follow app'.", "Caption", wrap=True)
        theme.set_style(theme_desc, f"color: @MUTED@; background: transparent;")
        dlay.addWidget(theme_label)
        dlay.addWidget(theme_desc)

        tiles_host = QWidget()
        tiles_host.setStyleSheet("background: transparent;")
        tiles_grid = QGridLayout(tiles_host)
        tiles_grid.setContentsMargins(0, 2, 0, 6)
        tiles_grid.setHorizontalSpacing(10)
        tiles_grid.setVerticalSpacing(8)
        self.theme_buttons = QButtonGroup(self)
        self._theme_buttons_by_key: dict[str, QPushButton] = {}
        for index, (key, look) in enumerate(themes.items()):
            card = QWidget()
            card.setStyleSheet("background: transparent;")
            cl = QVBoxLayout(card)
            cl.setContentsMargins(0, 0, 0, 0)
            cl.setSpacing(4)
            btn = widgets.button(look["name"])
            btn.setProperty("pill", True)
            btn.setCheckable(True)
            btn.setChecked(key == values["overlay_theme"])
            btn.setToolTip(f"Use {look['name']} as the default theme for Nexus overlays")
            self.theme_buttons.addButton(btn)
            self._theme_buttons_by_key[key] = btn
            btn.clicked.connect(lambda _c=False, k=key: self._save("overlay_theme", k))
            sample = TargetSample(look)
            sample.setFixedHeight(74)
            sample.setCursor(Qt.PointingHandCursor)
            sample.mousePressEvent = lambda e, b=btn: b.click() if e.button() == Qt.LeftButton else None
            cl.addWidget(sample)
            cl.addWidget(btn)
            tiles_grid.addWidget(card, index // 3, index % 3)
        dlay.addWidget(tiles_host)

        # Default font
        self.font_combo = QComboBox()
        self.font_combo.setAccessibleName("Default overlay font")
        for font_name in OVERLAY_FONTS:
            self.font_combo.addItem(font_name, font_name)
        saved_font = ctx.settings.get("overlay_font") or OVERLAY_FONTS[0]
        self.font_combo.setCurrentIndex(max(0, self.font_combo.findData(saved_font)))
        self.font_combo.currentIndexChanged.connect(
            lambda _i: self._save("overlay_font", self.font_combo.currentData()))
        dlay.addWidget(SettingRow(
            "Default overlay font",
            "Font used by overlays set to 'Follow app'.",
            self.font_combo,
        ))

        # Set every overlay to (slider + Apply button; only the button writes, all 10 at once)
        size_host = QWidget()
        size_host.setStyleSheet("background: transparent;")
        self.text_size = widgets.OverlaySizeSlider()
        self.text_size.setAccessibleName("Set every overlay to")
        self.text_size.setMinimumWidth(140)
        size_readout = widgets.SizeReadout(self.text_size)
        self.apply_all_sizes_btn = widgets.button("Apply to all", on_click=self._apply_all_sizes)
        self.apply_all_sizes_btn.setAccessibleName("Set every overlay to this size")
        slay = QHBoxLayout(size_host)
        slay.setContentsMargins(0, 0, 0, 0)
        slay.setSpacing(8)
        slay.addWidget(self.text_size, 1)
        slay.addWidget(size_readout)
        slay.addWidget(self.apply_all_sizes_btn)
        dlay.addWidget(SettingRow(
            "Set every overlay to",
            f"{widgets.OVERLAY_SIZE_HINT} Clicking Apply to all replaces every overlay's individual size.",
            size_host,
        ))

        # Default see-through
        self.see_through, see_box = self._make_slider(0, 60, values["overlay_see_through"], "overlay_see_through")
        dlay.addWidget(SettingRow(
            "Default see-through",
            "Makes overlay backgrounds more transparent over the game world.",
            see_box,
        ))

        # Clean screen key
        self.key = QComboBox()
        self.key.setAccessibleName("Clean screen key")
        for label_text, code in overlay_look.KEYS.items():
            self.key.addItem(label_text, code)
        self.key.setCurrentIndex(max(0, self.key.findData(values["overlay_clean_key"])))
        self.key.currentIndexChanged.connect(lambda _i: self._save("overlay_clean_key", self.key.currentData()))
        dlay.addWidget(SettingRow(
            "Clean screen key",
            "Press once in game to hide all Nexus overlays and again to bring them back.",
            self.key,
            divider=False,
        ))

        self.drawer.hide()
        outer.addWidget(self.drawer)
        sig = getattr(ctx, "overlay_theme_changed", None)
        if sig is not None and hasattr(sig, "connect"):
            sig.connect(self._on_overlay_theme_changed)
        self.refresh_summary()

    def _make_slider(self, lo: int, hi: int, value: int, key: str) -> tuple[QSlider, QWidget]:
        host = QWidget()
        host.setStyleSheet("background: transparent;")
        slider = QSlider(Qt.Horizontal)
        slider.setRange(lo, hi)
        slider.setValue(value)
        slider.setMinimumWidth(140)
        readout = widgets.label(f"{value}%", "Caption")
        readout.setFixedWidth(42)
        readout.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

        def on_change(val: int):
            readout.setText(f"{val}%")
            self._save(key, val)

        slider.valueChanged.connect(on_change)
        slider.readout = readout
        lay = QHBoxLayout(host)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(slider, 1)
        lay.addWidget(readout)
        return slider, host

    def _on_overlay_theme_changed(self, key: str) -> None:
        btn = self._theme_buttons_by_key.get(key)
        if btn is not None and not btn.isChecked():
            blocked_group = self.theme_buttons.blockSignals(True)
            blocked_btn = btn.blockSignals(True)
            btn.setChecked(True)
            btn.blockSignals(blocked_btn)
            self.theme_buttons.blockSignals(blocked_group)
        self.refresh_summary()
        self.changed.emit()

    def _save(self, key: str, value) -> None:
        if key == "overlay_theme" and hasattr(self.ctx, "set_overlay_theme"):
            self.ctx.set_overlay_theme(value)
            return
        self.ctx.settings.set(key, value)
        self.refresh_summary()
        if hasattr(self.ctx, "sync_overlay_look"):
            self.ctx.sync_overlay_look()
        self.changed.emit()

    def _apply_all_sizes(self) -> None:
        target = int(self.text_size.value())
        for key in overlay_sizes.KEYS.values():
            self.ctx.settings.set(key, target)
        self.refresh_summary()
        if hasattr(self.ctx, "sync_overlay_look"):
            self.ctx.sync_overlay_look()
        layouts = getattr(self.ctx, "layouts", None)
        if layouts is not None and hasattr(layouts, "changed"):
            layouts.changed.emit()
        self.changed.emit()

    def refresh_summary(self) -> None:
        values = overlay_look.read(self.ctx.settings)
        themes = overlay_look.themes()
        theme_name = themes.get(values["overlay_theme"], {}).get("name", "Nexus")
        font_name = self.ctx.settings.get("overlay_font") or OVERLAY_FONTS[0]
        key_name = next((k for k, v in overlay_look.KEYS.items() if v == values["overlay_clean_key"]), "None")
        all_sizes = {overlay_sizes.size(self.ctx.settings, kind) for kind in overlay_sizes.KEYS}
        size_part = f"{next(iter(all_sizes))}% size" if len(all_sizes) == 1 else "Custom sizes"
        self.summary_label.setText(
            f"{theme_name} theme · {font_name} · {size_part} · "
            f"{values['overlay_see_through']}% see-through · Clean screen: {key_name}"
        )

    def is_expanded(self) -> bool:
        return self._expanded

    def set_expanded(self, expanded: bool) -> None:
        self._expanded = bool(expanded)
        self.drawer.setVisible(self._expanded)
        self.toggle_btn.setText("Hide defaults ▴" if self._expanded else "Edit defaults ▾")

    def toggle(self) -> None:
        self.set_expanded(not self._expanded)
