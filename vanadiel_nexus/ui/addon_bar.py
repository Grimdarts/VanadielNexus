"""Reusable collapsible addon bars, folded shared-defaults strip, per-character loader row, and live overlay previews."""
from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QButtonGroup, QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QSizePolicy, QSlider, QVBoxLayout, QWidget,
)

from ..core import overlay_look, small_addons
from . import theme, widgets
from .overlay_look import TargetSample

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

DRAWER_BG = "#0E1528"
BORDER_SUBTLE = "#1C2640"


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
            self.setStyleSheet(f"QWidget#SettingRow {{ border-bottom: 1px solid {BORDER_SUBTLE}; }}")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 8, 0, 8)
        outer.setSpacing(14)

        left = QVBoxLayout()
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(2)
        title_lbl = widgets.label(title)
        title_lbl.setStyleSheet("font-weight: 500; background: transparent;")
        left.addWidget(title_lbl)
        if description:
            desc_lbl = widgets.label(description, "Caption", wrap=True)
            desc_lbl.setStyleSheet(f"color: {theme.MUTED}; background: transparent;")
            left.addWidget(desc_lbl)
        outer.addLayout(left, 1)
        outer.addWidget(control, 0, Qt.AlignVCenter | Qt.AlignRight)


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
        desc.setStyleSheet(f"color: {theme.MUTED}; background: transparent;")
        outer.addWidget(title)
        outer.addWidget(desc)

        self._box_host = QWidget()
        self._box_host.setStyleSheet("background: transparent;")
        self._flow = widgets.FlowLayout(self._box_host, spacing=12)
        outer.addWidget(self._box_host)
        self._empty_label = widgets.label("No characters detected yet. Log in once or scan inventory to see characters here.",
                                          "Caption", wrap=True)
        self._empty_label.setStyleSheet(f"color: {theme.FAINT}; background: transparent;")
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


# --- Live overlay preview widgets -------------------------------------------

def _theme_color(look: dict, token: str, see_through: int = 0) -> QColor:
    c = QColor("#" + look[token])
    if token in ("panel", "header"):
        c.setAlpha(round(look["alpha"] * (1 - see_through / 100)))
    return c


class _BasePreview(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.look = overlay_look.themes()["nexus"]
        self.size_pct = 100
        self.see_through = 0
        self.font_family = "Segoe UI"
        self.setMinimumSize(220, 110)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_style(self, look: dict, size_pct: int = 100, see_through: int = 0, font_family: str = "Segoe UI"):
        self.look = look
        self.size_pct = max(50, min(150, int(size_pct)))
        self.see_through = max(0, min(60, int(see_through)))
        self.font_family = font_family or "Segoe UI"
        self.update()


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
        self.setFixedHeight(138)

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
    ):
        self.enemy_look = enemy_look or "panel"
        self.show_box = bool(show_box)
        self.always_red = bool(always_red)
        self.material_mark = int(material_mark or 0)
        self.set_style(look, size_pct, see_through, font_family)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        classic = self._CLASSIC_THEMES.get(self.enemy_look)
        t = classic or self.look
        framed = self.enemy_look == "framed"
        scale = self.size_pct / 100.0
        w = min(self.width() - 16, max(172, round(248 * scale)))
        h = min(self.height() - 10, max(82, round(92 * scale)))
        box = QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)
        edge_col = _theme_color(t, "edge")

        if self.show_box:
            p.setPen(QPen(edge_col, 1))
            p.setBrush(_theme_color(t, "panel", self.see_through))
            p.drawRoundedRect(box, 8, 8)
            if self.enemy_look == "panel":
                hdr = QRectF(box.left() + 4, box.top() + 4, box.width() - 8, max(22, round(24 * scale)))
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

        hdr = QRectF(box.left() + 4, box.top() + 4, box.width() - 8, max(22, round(24 * scale)))
        font = QFont(self.font_family)
        font.setPixelSize(max(10, round(13 * scale)))
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor("#7E1920" if t["light"] else "#FFABA7"))
        p.drawText(hdr.adjusted(8, 0, -44, 0), Qt.AlignVCenter | Qt.AlignLeft, "Apex Bat")
        p.setPen(_theme_color(t, "text"))
        p.drawText(hdr.adjusted(8, 0, -8, 0), Qt.AlignVCenter | Qt.AlignRight, "62%")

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

        bar_y = hdr.bottom() + max(6, round(7 * scale))
        bar_h = max(7, round((10 if classic else 8) * scale))
        bar_w = box.width() - 20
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
        font.setPixelSize(max(9, round(10 * scale)))
        p.setFont(font)
        p.setPen(_theme_color(t, "muted"))
        foot = "Lv.129 · 1A4" if self.show_level else "1A4"
        p.drawText(QRectF(box.left() + 10, foot_y, bar_w * 0.52, 16), Qt.AlignVCenter | Qt.AlignLeft, foot)

        # Mini preview of 24x24-style dark-backed 1px-rimmed status tiles
        tile_sz = max(12, round(15 * min(scale, 1.15)))
        ix = box.right() - 10 - tile_sz * 3 - 8
        for idx, rim_col in enumerate(("#62D279", "#62D279", "#F96C70")):
            tr = QRectF(ix + idx * (tile_sz + 4), foot_y, tile_sz, tile_sz)
            p.setPen(QPen(QColor(rim_col), 1))
            p.setBrush(QColor(10, 14, 22, 220))
            p.drawRoundedRect(tr, 3, 3)


class SkillchainPreview(_BasePreview):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(130)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.look
        scale = self.size_pct / 100.0
        w = min(self.width() - 16, max(175, round(248 * scale)))
        h = min(self.height() - 10, max(78, round(92 * scale)))
        box = QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

        p.setPen(QPen(_theme_color(t, "edge"), 1))
        p.setBrush(_theme_color(t, "panel", self.see_through))
        p.drawRoundedRect(box, 8, 8)

        hdr = QRectF(box.left() + 4, box.top() + 4, box.width() - 8, max(20, round(24 * scale)))
        p.setPen(Qt.NoPen)
        p.setBrush(_theme_color(t, "header", self.see_through))
        p.drawRoundedRect(hdr, 5, 5)

        font = QFont(self.font_family)
        font.setPixelSize(max(10, round(12 * scale)))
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
        font.setPixelSize(max(9, round(11 * scale)))
        p.setFont(font)
        p.setPen(_theme_color(t, "text"))
        p.drawText(QRectF(box.left() + 10, bar_y + 10, box.width() - 20, 18),
                   Qt.AlignVCenter | Qt.AlignLeft, "Burst: Fire · Wind · Thunder · Light")
        p.setPen(_theme_color(t, "muted"))
        p.drawText(QRectF(box.left() + 10, bar_y + 28, box.width() - 20, 18),
                   Qt.AlignVCenter | Qt.AlignLeft, "Next: Chant du Cygne → Light")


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

        font = QFont(self.font_family)
        font.setPixelSize(13)
        font.setBold(True)
        p.setFont(font)
        p.setPen(QColor(theme.FAINT if self.glow_look == "off" else theme.GOLD))
        label = "Burst glow off" if self.glow_look == "off" else f"MAGIC BURST · {overlay_look.BURST_LOOKS.get(self.glow_look, self.glow_look)}"
        p.drawText(box, Qt.AlignCenter, label)


class InfoLinePreview(_BasePreview):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.info_look = "boxes"
        self.show_zone = True
        self.show_speed = True
        self.show_distance = True
        self.setFixedHeight(104)

    def set_info(self, look: dict, info_look: str, zone: bool, speed: bool, dist: bool,
                 size_pct: int = 100, see_through: int = 0, font_family: str = "Segoe UI"):
        self.info_look = info_look
        self.show_zone, self.show_speed, self.show_distance = zone, speed, dist
        self.set_style(look, size_pct, see_through, font_family)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.look
        scale = self.size_pct / 100.0
        parts = []
        if self.show_zone:
            parts.append("Zone 14m")
        if self.show_speed:
            parts.append("+18% Spd")
        if self.show_distance:
            parts.append("8.4 yalms")
        if not parts:
            parts = ["No readings enabled"]

        font = QFont(self.font_family)
        font.setPixelSize(max(10, round(12 * scale)))
        p.setFont(font)
        h = max(26, round(30 * scale))
        y = (self.height() - h) / 2
        if self.info_look == "strip":
            text = "  ·  ".join(parts)
            w = min(self.width() - 16, max(120, p.fontMetrics().horizontalAdvance(text) + 28))
            box = QRectF((self.width() - w) / 2, y, w, h)
            p.setPen(QPen(_theme_color(t, "edge"), 1))
            p.setBrush(_theme_color(t, "panel", self.see_through))
            p.drawRoundedRect(box, 6, 6)
            p.setPen(_theme_color(t, "text"))
            p.drawText(box, Qt.AlignCenter, text)
        else:
            gap = 6
            widths = [p.fontMetrics().horizontalAdvance(s) + 20 for s in parts]
            total_w = sum(widths) + gap * (len(widths) - 1)
            x = max(8, (self.width() - total_w) / 2)
            for text, w in zip(parts, widths):
                box = QRectF(x, y, min(w, self.width() - x - 8), h)
                p.setPen(QPen(_theme_color(t, "edge"), 1))
                p.setBrush(_theme_color(t, "panel", self.see_through))
                p.drawRoundedRect(box, 6, 6)
                p.setPen(_theme_color(t, "text"))
                p.drawText(box, Qt.AlignCenter, text)
                x += w + gap


class PlayerBarsPreview(_BasePreview):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.bar_look = "framed"
        self.setFixedHeight(124)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.look
        scale = self.size_pct / 100.0
        w = min(self.width() - 16, max(180, round(246 * scale)))
        h = min(self.height() - 12, max(68, round(80 * scale)))
        box = QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

        p.setPen(QPen(_theme_color(t, "edge"), 1))
        p.setBrush(_theme_color(t, "panel", self.see_through))
        p.drawRoundedRect(box, 8, 8)

        font = QFont(self.font_family)
        font.setPixelSize(max(9, round(11 * scale)))
        font.setBold(True)
        p.setFont(font)

        rows = [("HP", 0.92, "#34D399", "2180"), ("MP", 0.74, "#38BDF8", "1240"), ("TP", 0.56, "#F59E0B", "1680")]
        row_h = (box.height() - 16) / 3
        for i, (lbl, pct, col, val) in enumerate(rows):
            ry = box.top() + 8 + i * row_h
            p.setPen(_theme_color(t, "muted"))
            p.drawText(QRectF(box.left() + 8, ry, 24, row_h), Qt.AlignVCenter | Qt.AlignLeft, lbl)
            bar_x = box.left() + 34
            bar_w = box.width() - 84
            p.setPen(Qt.NoPen)
            p.setBrush(_theme_color(t, "track"))
            p.drawRoundedRect(QRectF(bar_x, ry + row_h * 0.25, bar_w, max(6, row_h * 0.5)), 3, 3)
            p.setBrush(QColor(col))
            p.drawRoundedRect(QRectF(bar_x, ry + row_h * 0.25, bar_w * pct, max(6, row_h * 0.5)), 3, 3)
            p.setPen(_theme_color(t, "text"))
            p.drawText(QRectF(box.right() - 46, ry, 38, row_h), Qt.AlignVCenter | Qt.AlignRight, val)


class PartyBarsPreview(_BasePreview):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.party_look = "game"
        self.setFixedHeight(124)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.look
        scale = self.size_pct / 100.0
        w = min(self.width() - 16, max(180, round(240 * scale)))
        h = min(self.height() - 12, max(72, round(84 * scale)))
        box = QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)

        p.setPen(QPen(_theme_color(t, "edge"), 1))
        p.setBrush(_theme_color(t, "panel", self.see_through))
        p.drawRoundedRect(box, 8, 8)

        font = QFont(self.font_family)
        font.setPixelSize(max(9, round(11 * scale)))
        p.setFont(font)
        members = [("Smalls", 0.95, 1420), ("Tiny", 0.81, 2150), ("Sylvie", 1.0, 890)]
        row_h = (box.height() - 12) / 3
        for i, (name, hp, tp) in enumerate(members):
            ry = box.top() + 6 + i * row_h
            p.setPen(_theme_color(t, "text"))
            p.drawText(QRectF(box.left() + 8, ry, 58, row_h), Qt.AlignVCenter | Qt.AlignLeft, name)
            bx = box.left() + 68
            bw = box.width() - 118
            p.setPen(Qt.NoPen)
            p.setBrush(_theme_color(t, "track"))
            p.drawRoundedRect(QRectF(bx, ry + row_h * 0.28, bw, max(5, row_h * 0.44)), 3, 3)
            p.setBrush(QColor("#34D399"))
            p.drawRoundedRect(QRectF(bx, ry + row_h * 0.28, bw * hp, max(5, row_h * 0.44)), 3, 3)
            p.setPen(QColor("#F59E0B"))
            p.drawText(QRectF(box.right() - 46, ry, 38, row_h), Qt.AlignVCenter | Qt.AlignRight, str(tp))


class G13Preview(_BasePreview):
    """Live preview of the in-game G13 overlay: unclipped header + staggered G1–G22 mini keycaps."""

    ACTION_COLORS = {
        "ws": "#E0B04A",
        "spell": "#22D3EE",
        "ja": "#34D399",
        "mode": "#A78BFA",
        "item": "#F59E0B",
    }
    _DEMO_KEYS = {
        1: ("Dimid.", "ws", ""),
        2: ("Resol.", "ws", ""),
        3: ("Flash", "spell", "14s"),
        4: ("Foil", "spell", ""),
        5: ("Vallat.", "ja", "1:42"),
        6: ("Pflug", "ja", ""),
        7: ("Rune+", "mode", ""),
        8: ("Provoke", "ja", "8s"),
        9: ("Crusade", "spell", ""),
        10: ("Phalanx", "spell", ""),
        11: ("Temper", "spell", ""),
        12: ("Battuta", "ja", ""),
        13: ("Liement", "ja", ""),
        14: ("DT", "mode", ""),
        15: ("Swdplay", "ja", ""),
        16: ("1 for All", "ja", ""),
        17: ("Refresh", "spell", ""),
        18: ("Panacea", "item", ""),
        19: ("WpnSet", "mode", ""),
        20: ("Remedy", "item", ""),
        21: ("Holy W.", "item", ""),
        22: ("Idle", "mode", ""),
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
        self.show_recasts = True
        self.bank_title = "M1 · Combat"
        self.character_title = "Smalls · RUN/WAR"
        self.key_entries: dict[int, tuple[str, str]] = {}
        self.setMinimumSize(180, 176)
        self.setFixedHeight(192)

    def set_board_context(self, bank_title: str, character_title: str,
                          key_entries: dict[int, tuple[str, str]] | None = None) -> None:
        self.bank_title = bank_title or "M1"
        self.character_title = character_title or ""
        self.key_entries = dict(key_entries or {})
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.look
        scale = max(0.70, min(1.50, self.size_pct / 100.0))
        # Clamp outer HUD dimensions cleanly inside the preview stage so header and keys never clip.
        hud_w = min(self.width() - 10, max(172, round(360 * min(scale, 1.25))))
        hud_h = min(self.height() - 10, max(136, round(162 * min(scale, 1.16))))
        box = QRectF((self.width() - hud_w) / 2, (self.height() - hud_h) / 2, hud_w, hud_h)

        p.setPen(QPen(_theme_color(t, "edge"), 1.5))
        p.setBrush(_theme_color(t, "panel", self.see_through))
        p.drawRoundedRect(box, 8, 8)

        # Unclipped header bar with bank name on the left and character/job on the right
        hdr_h = max(24, min(32, round(26 * scale)))
        hdr = QRectF(box.left() + 4, box.top() + 4, box.width() - 8, hdr_h)
        p.setPen(Qt.NoPen)
        p.setBrush(_theme_color(t, "header", self.see_through))
        p.drawRoundedRect(hdr, 5, 5)

        font = QFont(self.font_family)
        font.setPixelSize(max(10, min(13, round(11 * scale))))
        font.setBold(True)
        p.setFont(font)
        fm = p.fontMetrics()
        right_txt = self.character_title
        right_w = fm.horizontalAdvance(right_txt) + 8 if right_txt else 0
        left_avail = max(40, int(hdr.width() - 16 - right_w))
        left_txt = fm.elidedText(self.bank_title, Qt.ElideRight, left_avail)
        p.setPen(QColor("#0F5D73" if t["light"] else theme.ACCENT))
        p.drawText(hdr.adjusted(8, 0, -8, 0), Qt.AlignVCenter | Qt.AlignLeft, left_txt)
        if right_txt:
            p.setPen(QColor("#8A5A00" if t["light"] else theme.GOLD))
            p.drawText(hdr.adjusted(8, 0, -8, 0), Qt.AlignVCenter | Qt.AlignRight, right_txt)

        # Staggered G1-G22 mini key grid
        pad_x, pad_y, gap = 7, 5, 3
        grid_top = hdr.bottom() + pad_y
        grid_w = box.width() - pad_x * 2
        grid_h = box.bottom() - grid_top - pad_y
        kw = (grid_w - gap * 6) / 7.0
        kh = (grid_h - gap * 3) / 4.0
        radius = 4 if self.g13_look == "keycaps" else 2
        has_real = any(lbl and lbl != "—" for lbl, _k in self.key_entries.values())

        num_font = QFont(self.font_family)
        num_font.setPixelSize(max(7, min(9, round(8 * scale))))
        num_font.setBold(True)
        lbl_font = QFont(self.font_family)
        lbl_font.setPixelSize(max(8, min(10, round(9 * scale))))
        lbl_font.setBold(False)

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

                bg_col = QColor(245, 158, 11, 38) if cd else _theme_color(t, "track")
                p.setPen(QPen(_theme_color(t, "edge"), 1))
                p.setBrush(bg_col)
                p.drawRoundedRect(kr, radius, radius)

                if self.stripes and kind in self.ACTION_COLORS:
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(self.ACTION_COLORS[kind]))
                    p.drawRoundedRect(QRectF(kr.left() + 1, kr.top() + 1, kr.width() - 2, 2.5), 1, 1)

                # Top mini row: G# and optional recast timer
                p.setFont(num_font)
                top_r = QRectF(kr.left() + 3, kr.top() + 3, kr.width() - 6, kh * 0.42)
                p.setPen(_theme_color(t, "muted"))
                p.drawText(top_r, Qt.AlignTop | Qt.AlignLeft, f"G{key_num}")
                if cd:
                    p.setPen(QColor(theme.WARNING))
                    p.drawText(top_r, Qt.AlignTop | Qt.AlignRight, cd)

                # Bottom mini row: action name
                if lbl:
                    p.setFont(lbl_font)
                    bot_r = QRectF(kr.left() + 3, kr.top() + kh * 0.44, kr.width() - 6, kh * 0.52)
                    elided = p.fontMetrics().elidedText(lbl, Qt.ElideRight, max(8, int(bot_r.width())))
                    p.setPen(_theme_color(t, "text"))
                    p.drawText(bot_r, Qt.AlignVCenter | Qt.AlignLeft, elided)


class LiveOverlayStage(QFrame):
    """Look A right-hand live overlay preview card."""

    def __init__(self, preview: QWidget, *, title: str = "Live Overlay Preview",
                 on_place_in_layout=None, parent=None):
        super().__init__(parent)
        self.setObjectName("LiveStage")
        self.setStyleSheet(
            f"QFrame#LiveStage {{ background: {theme.SURFACE}; border: 1px solid {theme.BORDER}; border-radius: 8px; }}"
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(8)

        self.meta_pill = widgets.pill("100%", "accent")
        hdr = widgets.label(title)
        hdr.setStyleSheet("font-weight: 600; background: transparent;")
        lay.addLayout(widgets.hbox(hdr, None, self.meta_pill))
        sub = widgets.label("Updates in real time as you change size, theme, font, or transparency.", "Caption", wrap=True)
        sub.setStyleSheet(f"color: {theme.MUTED}; background: transparent;")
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
        sim_note = widgets.label("Simulated game view", "Caption")
        sim_note.setAlignment(Qt.AlignRight)
        sim_note.setStyleSheet(f"color: {theme.FAINT}; background: transparent;")
        vlay.addWidget(sim_note)
        lay.addWidget(viewport)

        if on_place_in_layout is not None:
            foot = widgets.label("Position is set on the Layout page.", "Caption", wrap=True)
            foot.setStyleSheet(f"color: {theme.MUTED}; background: transparent;")
            place_btn = widgets.button("Place in Layout ↗", on_click=on_place_in_layout)
            lay.addLayout(widgets.hbox(foot, place_btn, spacing=8))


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
        self.desc_label.setStyleSheet(f"color: {theme.MUTED}; background: transparent;")
        text_col.addWidget(self.desc_label)
        hlay.addLayout(text_col, 1)

        self.reload_btn = widgets.button("Reload in game", on_click=on_reload)
        if on_reload is None:   # showing a widget before it has a parent flashes it as its own window: only ever hide here
            self.reload_btn.hide()
        hlay.addWidget(self.reload_btn, 0, Qt.AlignVCenter)

        self.chevron = widgets.label("▸")
        self.chevron.setStyleSheet(f"color: {theme.MUTED}; font-size: 14px; background: transparent;")
        self.chevron.setFixedWidth(16)
        self.chevron.setAlignment(Qt.AlignCenter)
        hlay.addWidget(self.chevron, 0, Qt.AlignVCenter)
        outer.addWidget(self.header)

        # Collapsible drawer body (hidden by default)
        self.drawer = QFrame(self)
        self.drawer.setObjectName("AddonDrawer")
        self.drawer.setStyleSheet(
            f"QFrame#AddonDrawer {{ background: {DRAWER_BG}; border-top: 1px solid {theme.BORDER}; "
            f"border-bottom-left-radius: 10px; border-bottom-right-radius: 10px; }}"
        )
        self.drawer_layout = QVBoxLayout(self.drawer)
        self.drawer_layout.setContentsMargins(18, 12, 18, 16)
        self.drawer_layout.setSpacing(10)
        self.drawer.hide()
        outer.addWidget(self.drawer)

    def _apply_frame_style(self) -> None:
        border = theme.ACCENT if self._expanded else theme.BORDER
        self.setStyleSheet(
            f"QFrame#AddonBar {{ background: {theme.SURFACE}; border: 1px solid {border}; border-radius: 10px; }}"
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
        self.setStyleSheet(
            f"QFrame#DefaultsStrip {{ background: {theme.SURFACE}; border: 1px solid {theme.BORDER}; border-radius: 10px; }}"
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
        tag.setStyleSheet(f"color: {theme.MUTED}; font-weight: 600; letter-spacing: 0.5px; background: transparent;")
        self.summary_label = widgets.label("", "Caption", wrap=True)
        self.summary_label.setStyleSheet(f"color: {theme.TEXT}; background: transparent;")
        self.toggle_btn = widgets.button("Edit defaults ▾", on_click=self.toggle)
        hlay.addWidget(tag)
        hlay.addWidget(self.summary_label, 1)
        hlay.addWidget(self.toggle_btn)
        outer.addWidget(header)

        self.drawer = QFrame(self)
        self.drawer.setObjectName("DefaultsDrawer")
        self.drawer.setStyleSheet(
            f"QFrame#DefaultsDrawer {{ background: {DRAWER_BG}; border-top: 1px solid {theme.BORDER}; "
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
        theme_desc.setStyleSheet(f"color: {theme.MUTED}; background: transparent;")
        dlay.addWidget(theme_label)
        dlay.addWidget(theme_desc)

        tiles_host = QWidget()
        tiles_host.setStyleSheet("background: transparent;")
        tiles_grid = QGridLayout(tiles_host)
        tiles_grid.setContentsMargins(0, 2, 0, 6)
        tiles_grid.setHorizontalSpacing(10)
        tiles_grid.setVerticalSpacing(8)
        self.theme_buttons = QButtonGroup(self)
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

        # Default text size
        self.text_size, text_size_box = self._make_slider(80, 150, values["overlay_text_size"], "overlay_text_size")
        dlay.addWidget(SettingRow(
            "Default overlay text size",
            "Base text scale across Nexus overlays (80% to 150%).",
            text_size_box,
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
        lay = QHBoxLayout(host)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(slider, 1)
        lay.addWidget(readout)
        return slider, host

    def _save(self, key: str, value) -> None:
        self.ctx.settings.set(key, value)
        self.refresh_summary()
        if hasattr(self.ctx, "sync_overlay_look"):
            self.ctx.sync_overlay_look()
        self.changed.emit()

    def refresh_summary(self) -> None:
        values = overlay_look.read(self.ctx.settings)
        themes = overlay_look.themes()
        theme_name = themes.get(values["overlay_theme"], {}).get("name", "Nexus")
        font_name = self.ctx.settings.get("overlay_font") or OVERLAY_FONTS[0]
        key_name = next((k for k, v in overlay_look.KEYS.items() if v == values["overlay_clean_key"]), "None")
        self.summary_label.setText(
            f"{theme_name} theme · {font_name} · {values['overlay_text_size']}% text · "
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
