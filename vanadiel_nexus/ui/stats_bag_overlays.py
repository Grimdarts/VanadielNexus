"""UI components for Stats Overlay, Bag Readout, and addon protocol notices."""
from __future__ import annotations

from PySide6.QtCore import QMimeData, QPoint, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QDrag, QFont, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QColorDialog, QComboBox, QFrame, QGridLayout, QHBoxLayout,
    QLineEdit, QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSpinBox, QToolButton,
    QVBoxLayout, QWidget,
)

from ..core import bag_overlay, overlay_look, stats_overlay
from . import theme, widgets
from .framework_dialogs import _guard_wheel
from .party_preview import _draw_scale_grid

_BAG_SHORT_LABELS = {
    "inventory": "Inv",
    "safe": "Safe",
    "storage": "Stor",
    "temporary": "Temp",
    "locker": "Lock",
    "satchel": "Satc",
    "sack": "Sack",
    "case": "Case",
    "wardrobe": "W1",
    "safe2": "Safe2",
    **{f"wardrobe{n}": f"W{n}" for n in range(2, 9)},
    "recycle": "Rec",
}

# Realistic made-up counts across every bag (includes green, orange, red, and one nil unknown).
_SAMPLE_BAG_COUNTS = {
    "inventory": (48, 80),
    "safe": (66, 80),
    "storage": (52, 80),
    "temporary": (4, 80),
    "locker": (None, 80),
    "satchel": (74, 80),
    "sack": (80, 80),
    "case": (58, 80),
    "wardrobe": (72, 80),
    "safe2": (45, 80),
    "wardrobe2": (64, 80),
    "wardrobe3": (70, 80),
    "wardrobe4": (61, 80),
    "wardrobe5": (55, 80),
    "wardrobe6": (76, 80),
    "wardrobe7": (49, 80),
    "wardrobe8": (68, 80),
    "recycle": (3, 10),
}
_SAMPLE_GIL = 14820450


def _look_color(look: dict, token: str, see_through: int = 0) -> QColor:
    c = QColor("#" + look[token])
    if token in ("panel", "header"):
        c.setAlpha(round(look["alpha"] * (1 - see_through / 100)))
    return c


def _bag_status_palette(is_light: bool) -> dict[str, QColor]:
    base = theme.THEMES["parchment" if is_light else "nexus"]["colors"]
    return {
        "green": QColor(base["SUCCESS"]),
        "orange": QColor(base["WARNING"]),
        "red": QColor(base["DANGER"]),
        "gold": QColor(base["GOLD"]),
    }


def _draw_outlined_text(
    p: QPainter, rect: QRectF, flags, text: str, fg: QColor, outline: QColor, outlined: bool,
) -> None:
    if outlined:
        p.setPen(outline)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            p.drawText(rect.translated(dx, dy), flags, text)
    p.setPen(fg)
    p.drawText(rect, flags, text)


class BagReadoutPreview(QWidget):
    """Live preview mirroring nexus_overlay/bag_view.lua (row wrap ~6/line, column, thresholds, gil, -- unknown)."""

    fit_changed = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.look = overlay_look.themes()["nexus"]
        self.layout_mode = "row"
        self.show_mode = "both"
        self.hidden_bags: set[str] = set()
        self.show_gil = True
        self.orange = 10
        self.red = 0
        self.size_pct = 100
        self.see_through = 0
        self.show_box = False
        self.font_family = "Segoe UI"
        self.fit_ratio = 1.0
        self.shrunk_to_fit = False
        self.setMinimumSize(220, 126)
        self.setFixedHeight(164)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def _finish_fit(self, new_fit: float) -> None:
        old = self.fit_ratio
        self.fit_ratio = new_fit
        self.shrunk_to_fit = new_fit < 0.995
        if abs(new_fit - old) > 0.005:
            self.fit_changed.emit(new_fit)

    def set_bag_state(
        self,
        look: dict,
        *,
        layout: str = "row",
        show: str = "both",
        hidden: list[str] | set[str] = (),
        gil: bool = True,
        orange: int = 10,
        red: int = 0,
        size_pct: int = 100,
        see_through: int = 0,
        show_box: bool = False,
        font_family: str = "Segoe UI",
    ) -> None:
        self.look = look
        self.layout_mode = "column" if layout == "column" else "row"
        self.show_mode = show if show in ("both", "used", "free") else "both"
        self.hidden_bags = set(hidden or ())
        self.show_gil = bool(gil)
        self.orange = max(0, min(80, int(orange)))
        self.red = max(0, min(self.orange, int(red)))
        self.size_pct = max(35, min(360, int(size_pct)))
        self.see_through = max(0, min(60, int(see_through)))
        self.show_box = bool(show_box)
        self.font_family = font_family or "Segoe UI"
        self.update()

    def _visible_bags(self) -> list[dict]:
        rows = []
        for bag_id, label in bag_overlay.BAGS.items():
            if bag_id in self.hidden_bags:
                continue
            used, mx = _SAMPLE_BAG_COUNTS.get(bag_id, (50, 80))
            if used is None:
                free = None
                tier = "unknown"
                count_txt = "--"
            else:
                free = max(0, mx - used)
                tier = "red" if free <= self.red else ("orange" if free <= self.orange else "green")
                if self.show_mode == "used":
                    count_txt = f"{used}/{mx}"
                elif self.show_mode == "free":
                    count_txt = f"{free} free"
                else:
                    count_txt = f"{used}/{mx} ({free})"
            rows.append({
                "id": bag_id,
                "short": _BAG_SHORT_LABELS.get(bag_id, label[:4]),
                "label": label,
                "tier": tier,
                "text": count_txt,
            })
        return rows

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.look
        is_light = bool(t.get("light"))
        palette = _bag_status_palette(is_light)
        muted_col = _look_color(t, "muted")
        outline_col = _look_color(t, "outline")
        edge_col = _look_color(t, "edge")
        s = max(0.35, min(3.60, self.size_pct / 100.0))
        vis_scale = 1.0

        bags = self._visible_bags()
        if not bags and not self.show_gil:
            f = QFont(self.font_family)
            f.setPixelSize(11)
            p.setFont(f)
            p.setPen(muted_col)
            p.drawText(self.rect(), Qt.AlignCenter, "All bags and gil hidden")
            p.end()
            self._finish_fit(1.0)
            return

        lbl_font = QFont(self.font_family)
        lbl_font.setPixelSize(10)
        lbl_font.setBold(True)
        val_font = QFont(self.font_family)
        val_font.setPixelSize(11)
        val_font.setBold(True)

        p.setFont(lbl_font)
        fm_lbl = p.fontMetrics()
        p.setFont(val_font)
        fm_val = p.fontMetrics()

        gil_str = f"{_SAMPLE_GIL:,}"
        gil_row_txt = f"{gil_str} G"
        outlined = not self.show_box
        pip = 5.0
        row_h = 18

        if self.layout_mode == "row":
            pad_x = 9 if self.show_box else 4
            pad_y = 6 if self.show_box else 4
            gap_x = 9
            gap_y = 3
            max_avail = 360

            # Pack up to 6 bags per line (matching bag_view.lua)
            lines: list[list[dict]] = []
            cur: list[dict] = []
            for b in bags:
                lw = fm_lbl.horizontalAdvance(b["short"])
                vw = fm_val.horizontalAdvance(b["text"])
                iw = pip + 3 + lw + 4 + vw
                if cur and len(cur) >= 6:
                    lines.append(cur)
                    cur = []
                cur.append({**b, "lw": lw, "vw": vw, "w": iw})
            if cur:
                lines.append(cur)

            gil_w = fm_val.horizontalAdvance(gil_row_txt) + 2 if self.show_gil else 0
            gil_line = -1
            if self.show_gil:
                if not lines:
                    lines.append([])
                if len(lines[-1]) >= 6:
                    lines.append([])
                gil_line = len(lines) - 1

            shown_lines = lines

            line_widths = []
            for idx, ln in enumerate(shown_lines):
                lw = sum(it["w"] for it in ln) + gap_x * max(0, len(ln) - 1)
                if self.show_gil and idx == gil_line:
                    lw += (gap_x if ln else 0) + gil_w
                line_widths.append(lw)
            w = max(line_widths or [80]) + 2 * pad_x
            h = len(shown_lines) * row_h + max(0, len(shown_lines) - 1) * gap_y + 2 * pad_y
            fit = min(1.0, max(0.12, (self.width() - 10.0) / max(1.0, w * s)),
                      max(0.12, (self.height() - 8.0) / max(1.0, h * s)))
            _draw_scale_grid(p, self.width(), self.height(), fit)
            eff = s * fit
            p.save()
            p.translate((self.width() - w * eff) / 2.0, (self.height() - h * eff) / 2.0)
            p.scale(eff, eff)
            box = QRectF(0.0, 0.0, w, h)

            if self.show_box:
                p.setPen(QPen(edge_col, 1))
                p.setBrush(_look_color(t, "panel", self.see_through))
                p.drawRoundedRect(box, 7, 7)

            for idx, ln in enumerate(shown_lines):
                ly = box.top() + pad_y + idx * (row_h + gap_y)
                cx = box.left() + pad_x
                for j, it in enumerate(ln):
                    if j > 0:
                        div = QColor(muted_col)
                        div.setAlpha(75)
                        p.setPen(QPen(div, 1))
                        p.drawLine(round(cx - gap_x / 2), round(ly + 3), round(cx - gap_x / 2), round(ly + row_h - 3))
                    col = muted_col if it["tier"] == "unknown" else palette[it["tier"]]
                    p.setPen(Qt.NoPen)
                    p.setBrush(col)
                    p.drawEllipse(QRectF(cx, ly + (row_h - pip) / 2, pip, pip))
                    p.setFont(lbl_font)
                    _draw_outlined_text(
                        p, QRectF(cx + pip + 3, ly, it["lw"] + 4, row_h),
                        Qt.AlignVCenter | Qt.AlignLeft, it["short"], muted_col, outline_col, outlined,
                    )
                    p.setFont(val_font)
                    _draw_outlined_text(
                        p, QRectF(cx + pip + 3 + it["lw"] + 4, ly, it["vw"] + 4, row_h),
                        Qt.AlignVCenter | Qt.AlignLeft, it["text"], col, outline_col, outlined,
                    )
                    cx += it["w"] + gap_x
                if self.show_gil and idx == gil_line:
                    if ln:
                        div = QColor(palette["gold"])
                        div.setAlpha(130)
                        p.setPen(QPen(div, 1))
                        p.drawLine(round(cx - gap_x / 2), round(ly + 3), round(cx - gap_x / 2), round(ly + row_h - 3))
                    p.setFont(val_font)
                    _draw_outlined_text(
                        p, QRectF(cx, ly, gil_w + 4, row_h),
                        Qt.AlignVCenter | Qt.AlignLeft, gil_row_txt, palette["gold"], outline_col, outlined,
                    )
            p.restore()
            p.end()
            self._finish_fit(fit)
        else:
            pad_x = 10 if self.show_box else 5
            pad_y = 7 if self.show_box else 4
            gap_y = 2
            w = 178 if self.show_mode == "both" else 156
            gil_extra = (row_h + 6) if self.show_gil else 0
            avail_rows = 6
            shown_bags = bags[:avail_rows]
            extra_count = len(bags) - len(shown_bags)
            if extra_count > 0 and len(shown_bags) >= 2:
                shown_bags = shown_bags[:-1]
                extra_count = len(bags) - len(shown_bags)
            total_rows = len(shown_bags) + (1 if extra_count > 0 else 0)
            bags_h = total_rows * row_h + max(0, total_rows - 1) * gap_y if total_rows else 0
            h = 2 * pad_y + bags_h + (gil_extra if total_rows else row_h)
            fit = min(1.0, max(0.12, (self.width() - 12.0) / max(1.0, w * s)),
                      max(0.12, (self.height() - 8.0) / max(1.0, h * s)))
            _draw_scale_grid(p, self.width(), self.height(), fit)
            eff = s * fit
            p.save()
            p.translate((self.width() - w * eff) / 2.0, (self.height() - h * eff) / 2.0)
            p.scale(eff, eff)
            box = QRectF(0.0, 0.0, w, h)

            if self.show_box:
                p.setPen(QPen(edge_col, 1))
                p.setBrush(_look_color(t, "panel", self.see_through))
                p.drawRoundedRect(box, 7, 7)

            cy = box.top() + pad_y
            left = box.left() + pad_x
            inner = box.width() - 2 * pad_x
            for b in shown_bags:
                col = muted_col if b["tier"] == "unknown" else palette[b["tier"]]
                p.setPen(Qt.NoPen)
                p.setBrush(col)
                p.drawEllipse(QRectF(left, cy + (row_h - pip) / 2, pip, pip))
                p.setFont(lbl_font)
                _draw_outlined_text(
                    p, QRectF(left + pip + 5, cy, inner * 0.56, row_h),
                    Qt.AlignVCenter | Qt.AlignLeft, b["label"], muted_col, outline_col, outlined,
                )
                p.setFont(val_font)
                _draw_outlined_text(
                    p, QRectF(left, cy, inner, row_h),
                    Qt.AlignVCenter | Qt.AlignRight, b["text"], col, outline_col, outlined,
                )
                cy += row_h + gap_y
            if extra_count > 0:
                p.setFont(lbl_font)
                _draw_outlined_text(
                    p, QRectF(left, cy, inner, row_h),
                    Qt.AlignVCenter | Qt.AlignLeft, f"+{extra_count} more bags…", muted_col, outline_col, outlined,
                )
                cy += row_h + gap_y
            if self.show_gil:
                if total_rows > 0:
                    div = QColor(palette["gold"])
                    div.setAlpha(110)
                    p.setPen(QPen(div, 1))
                    p.drawLine(round(left), round(cy + 1), round(left + inner), round(cy + 1))
                    cy += 4
                p.setFont(lbl_font)
                _draw_outlined_text(
                    p, QRectF(left, cy, inner * 0.4, row_h),
                    Qt.AlignVCenter | Qt.AlignLeft, "Gil", muted_col, outline_col, outlined,
                )
                p.setFont(val_font)
                _draw_outlined_text(
                    p, QRectF(left, cy, inner, row_h),
                    Qt.AlignVCenter | Qt.AlignRight, gil_str, palette["gold"], outline_col, outlined,
                )
            p.restore()
            p.end()
            self._finish_fit(fit)


# --- Stats Overlay color pickers & live preview -----------------------------

_REDUCTION_STAT_IDS = frozenset({"dt", "pdt", "mdt", "bdt", "pet_dt", "spell_interruption"})

# Representative made-up sample values for previewing stats (covers combat, capped, unknown, and est).
_SAMPLE_STAT_VALUES: dict[str, int | float | None] = {
    "acc_main": 1284,
    "acc_sub": None,       # shows '--' unknown handling
    "acc_ranged": 1246,
    "att_main": 1460,
    "att_sub": 1310,
    "att_ranged": 1390,
    "double_attack": 34,
    "triple_attack": 18,
    "quad_attack": 6,
    "crit_rate": 24,
    "crit_damage": 18,
    "ws_damage": 42,
    "subtle_blow": 50,
    "haste_total": 68,
    "haste_gear": 25,
    "haste_magic": 43.75,
    "haste_ja": 10,
    "dual_wield": 31,
    "dw_needed": 11,
    "martial_arts": 40,
    "store_tp": 58,
    "tp_per_hit": 162,
    "hits_to_ws": 6.5,
    "snapshot": 60,
    "rapid_shot": 35,
    "defense": 1142,
    "evasion": 1210,
    "magic_evasion": 715,
    "dt": -50,
    "pdt": -50,
    "mdt": -42,
    "bdt": -30,
    "enmity": 64,
    "magic_accuracy": 485,
    "magic_attack": 392,
    "magic_damage": 245,
    "magic_burst": 40,
    "fast_cast": 80,
    "quick_cast": 6,
    "cure_potency": 50,
    "spell_interruption": -102,
    "regen": 24,
    "refresh": 12,
    "pet_acc": 1190,
    "pet_att": 1340,
    "pet_haste": 25,
    "pet_dt": -50,
    "pet_regen": 18,
}


def _swatch_icon(hex_color: str, size: int = 12) -> QIcon:
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(theme.BORDER), 1))
    p.setBrush(QColor(hex_color))
    p.drawRoundedRect(QRectF(0.5, 0.5, size - 1, size - 1), 3, 3)
    p.end()
    return QIcon(pix)


def _format_preview_stat(stat_id: str) -> tuple[str, float | None, bool]:
    stat = stats_overlay.STATS.get(stat_id)
    if stat is None:
        return "--", None, False
    val = _SAMPLE_STAT_VALUES.get(stat_id, 20)
    if val is None:
        return "--", None, False
    prefix = "~" if stat.source == "est" else ""
    num_str = f"{val:g}"
    txt = f"{prefix}{num_str}{stat.unit}"
    cap = stat.cap
    is_red = stat_id in _REDUCTION_STAT_IDS
    capped = False
    ratio = None
    if cap is not None and cap != 0:
        abs_cap = abs(float(cap))
        if is_red:
            capped = val <= -abs_cap
            ratio = max(0.0, min(1.0, (-val) / abs_cap)) if val < 0 else 0.0
        else:
            capped = val >= abs_cap
            ratio = max(0.0, min(1.0, val / abs_cap)) if val > 0 else 0.0
    return txt, ratio, capped


class StatsColorPickers(QWidget):
    """Group color pickers (from stats_overlay.GROUPS) + Capped value picker + Reset."""

    group_color_picked = Signal(str, str)  # group_id, "#rrggbb"
    cap_color_picked = Signal(str)         # "#rrggbb"
    reset_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setStyleSheet("background: transparent;")
        self._group_buttons: dict[str, QPushButton] = {}
        self._group_display_hex: dict[str, str] = {}
        self._cap_display_hex: str = stats_overlay.CAP_COLOR

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 8, 0, 6)
        outer.setSpacing(6)

        hdr_lbl = widgets.label("Group and cap colors")
        hdr_lbl.setStyleSheet("font-weight: 600; background: transparent;")
        self.reset_btn = widgets.button("Reset colors", "ghost", on_click=self.reset_requested.emit)
        self.reset_btn.setToolTip("Remove custom colors so groups and capped values follow the overlay theme.")
        outer.addLayout(widgets.hbox(hdr_lbl, None, self.reset_btn))

        desc = widgets.label(
            "Colors you haven't picked automatically adapt to dark and light themes.",
            "Caption", wrap=True,
        )
        theme.set_style(desc, "color: @MUTED@; background: transparent;")
        outer.addWidget(desc)

        grid = QGridLayout()
        grid.setContentsMargins(0, 2, 0, 2)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)

        items = list(stats_overlay.GROUPS.items())
        btn_qss = (
            "QPushButton { background: @SURFACE_2@; color: @TEXT@; border: 1px solid @BORDER@; "
            "border-radius: 6px; padding: 6px 10px; text-align: left; }"
            "QPushButton:hover, QPushButton:focus { border: 1px solid @ACCENT@; background: @CONTROL_HOVER_BG@; }"
        )
        for idx, (gid, glabel) in enumerate(items):
            btn = QPushButton(glabel)
            btn.setAccessibleName(f"{glabel} group color")
            btn.setIconSize(QSize(12, 12))
            btn.setMinimumHeight(34)
            btn.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
            theme.set_style(btn, btn_qss)
            btn.clicked.connect(lambda _c=False, g=gid, lbl=glabel: self._pick_group(g, lbl))
            grid.addWidget(btn, idx // 3, idx % 3)
            self._group_buttons[gid] = btn

        self.cap_button = QPushButton("Capped value")
        self.cap_button.setAccessibleName("Capped value color")
        self.cap_button.setIconSize(QSize(12, 12))
        self.cap_button.setMinimumHeight(34)
        self.cap_button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        theme.set_style(self.cap_button, btn_qss)
        self.cap_button.clicked.connect(self._pick_cap)
        cap_row = (len(items) + 2) // 3
        grid.addWidget(self.cap_button, cap_row, 0, 1, 2)
        outer.addLayout(grid)

    @property
    def group_buttons(self) -> dict[str, QPushButton]:
        return self._group_buttons

    def displayed_group_color(self, group_id: str) -> str:
        return self._group_display_hex.get(group_id, stats_overlay.GROUP_COLORS.get(group_id, stats_overlay.CAP_COLOR))

    def displayed_cap_color(self) -> str:
        return self._cap_display_hex

    def refresh(self, saved_colors: dict[str, str | None], saved_cap: str | None, *, is_light: bool) -> None:
        defaults = stats_overlay.GROUP_COLORS_LIGHT if is_light else stats_overlay.GROUP_COLORS
        default_cap = stats_overlay.CAP_COLOR_LIGHT if is_light else stats_overlay.CAP_COLOR
        any_custom = saved_cap is not None
        for gid, btn in self._group_buttons.items():
            picked = saved_colors.get(gid)
            if picked is not None:
                any_custom = True
            shown = picked or defaults[gid]
            self._group_display_hex[gid] = shown
            btn.setIcon(_swatch_icon(shown))
            btn.setToolTip(
                f"{stats_overlay.GROUPS[gid]}: {shown} (custom)" if picked
                else f"{stats_overlay.GROUPS[gid]}: {shown} (theme default)"
            )
        shown_cap = saved_cap or default_cap
        self._cap_display_hex = shown_cap
        self.cap_button.setIcon(_swatch_icon(shown_cap))
        self.cap_button.setToolTip(
            f"Capped value: {shown_cap} (custom)" if saved_cap
            else f"Capped value: {shown_cap} (theme default)"
        )
        self.reset_btn.setEnabled(any_custom)

    def _pick_group(self, group_id: str, label: str) -> None:
        initial = QColor(self.displayed_group_color(group_id))
        chosen = QColorDialog.getColor(initial, self, f"Choose {label} color")
        if chosen.isValid():
            self.group_color_picked.emit(group_id, chosen.name().lower())

    def _pick_cap(self) -> None:
        initial = QColor(self.displayed_cap_color())
        chosen = QColorDialog.getColor(initial, self, "Choose Capped value color")
        if chosen.isValid():
            self.cap_color_picked.emit(chosen.name().lower())


class StatsOverlayPreview(QWidget):
    """Live preview mirroring nexus_overlay/stats_view.lua across all 5 styles and theme defaults."""

    fit_changed = Signal(float)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.look = overlay_look.themes()["nexus"]
        self.style_name = "plain"
        self.labels_mode = "short"
        self.columns = 2
        self.rows = 3
        self.cells: list[dict] = []
        self.group_colors: dict[str, str | None] = {gid: None for gid in stats_overlay.GROUPS}
        self.cap_color: str | None = None
        self.size_pct = 100
        self.see_through = 0
        self.show_box = False
        self.font_family = "Segoe UI"
        self.fit_ratio = 1.0
        self.shrunk_to_fit = False
        self.setMinimumSize(220, 148)
        self.setFixedHeight(196)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def _finish_fit(self, new_fit: float) -> None:
        old = self.fit_ratio
        self.fit_ratio = new_fit
        self.shrunk_to_fit = new_fit < 0.995
        if abs(new_fit - old) > 0.005:
            self.fit_changed.emit(new_fit)

    def set_stats_state(
        self,
        look: dict,
        *,
        style: str = "plain",
        labels: str = "short",
        columns: int = 2,
        rows: int = 3,
        cells: list[dict] = (),
        colors: dict[str, str | None] | None = None,
        cap_color: str | None = None,
        size_pct: int = 100,
        see_through: int = 0,
        show_box: bool = False,
        font_family: str = "Segoe UI",
    ) -> None:
        self.look = look
        self.style_name = style if style in stats_overlay.STYLES else "plain"
        self.labels_mode = "full" if labels == "full" else "short"
        self.columns = max(1, min(8, int(columns)))
        self.rows = max(1, min(20, int(rows)))
        self.cells = list(cells or ())
        self.group_colors = dict(colors or {gid: None for gid in stats_overlay.GROUPS})
        self.cap_color = cap_color
        self.size_pct = max(35, min(360, int(size_pct)))
        self.see_through = max(0, min(60, int(see_through)))
        self.show_box = bool(show_box)
        self.font_family = font_family or "Segoe UI"
        self.update()

    def resolved_colors(self) -> tuple[dict[str, str], str]:
        is_light = bool(self.look.get("light"))
        defaults = stats_overlay.GROUP_COLORS_LIGHT if is_light else stats_overlay.GROUP_COLORS
        default_cap = stats_overlay.CAP_COLOR_LIGHT if is_light else stats_overlay.CAP_COLOR
        resolved = {gid: (self.group_colors.get(gid) or defaults[gid]) for gid in stats_overlay.GROUPS}
        return resolved, (self.cap_color or default_cap)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t = self.look
        text_col = _look_color(t, "text")
        muted_col = _look_color(t, "muted")
        edge_col = _look_color(t, "edge")
        outline_col = _look_color(t, "outline")
        track_col = _look_color(t, "track")
        header_col = _look_color(t, "header", self.see_through)
        panel_col = _look_color(t, "panel", self.see_through)
        resolved_groups, resolved_cap = self.resolved_colors()
        cap_qcol = QColor(resolved_cap)

        if not self.cells:
            f = QFont(self.font_family)
            f.setPixelSize(11)
            p.setFont(f)
            p.setPen(muted_col)
            p.drawText(self.rect(), Qt.AlignCenter, "Empty layout (no stats placed)")
            p.end()
            self._finish_fit(1.0)
            return

        grid: dict[tuple[int, int], str] = {}
        for cell in self.cells:
            c, r = int(cell["col"]), int(cell["row"])
            if 1 <= c <= self.columns and 1 <= r <= self.rows:
                grid[(c, r)] = cell["id"]

        s = max(0.35, min(3.60, self.size_pct / 100.0))
        vis = 1.0
        full = self.labels_mode == "full"
        st = self.style_name
        outlined = not self.show_box

        lbl_font = QFont(self.font_family)
        lbl_font.setPixelSize(8 if st == "cards" else 10)
        lbl_font.setBold(True)
        val_font = QFont(self.font_family)
        val_font.setPixelSize(11)
        val_font.setBold(True)

        p.setFont(lbl_font)
        fm_lbl = p.fontMetrics()
        p.setFont(val_font)
        fm_val = p.fontMetrics()

        # Fit columns for Cards; uniform columns for other 4 styles (matching stats_view.lua)
        pad_x = (6 if st == "cards" else 9) if self.show_box else 3
        pad_y = (5 if st == "cards" else 8) if self.show_box else 3
        gap_x = 0 if st == "strip" else (4 if st == "cards" else (6 if st == "pills" else 10))
        gap_y = 3 if st in ("plain", "strip", "cards") else 5
        row_h = {"cards": 32, "bars": 22, "pills": 20, "strip": 19, "plain": 17}[st]

        shown_rows = max(1, min(self.rows, 8))
        clipped_rows = self.rows - shown_rows

        if st == "cards":
            in_pad = 4
            col_ws = []
            for c in range(1, self.columns + 1):
                cw = 38
                for r in range(1, shown_rows + 1):
                    sid = grid.get((c, r))
                    if not sid or sid not in stats_overlay.STATS:
                        continue
                    stat = stats_overlay.STATS[sid]
                    lbl = (stat.full if full else stat.short).upper()
                    val_txt, _ratio, _cap = _format_preview_stat(sid)
                    need = max(
                        fm_lbl.horizontalAdvance(lbl) + (8 if stat.cap is not None else 0),
                        fm_val.horizontalAdvance(val_txt),
                    ) + 2 * in_pad + 4
                    cw = max(cw, need)
                col_ws.append(cw)
        else:
            base_cw = {
                "pills": 134 if full else 96,
                "strip": 124 if full else 90,
                "bars": 130 if full else 94,
                "plain": 130 if full else 92,
            }[st]
            col_ws = [base_cw] * self.columns

        total_inner_w = sum(col_ws) + gap_x * max(0, self.columns - 1)
        col_xs = []
        cx_acc = 0
        for cw in col_ws:
            col_xs.append(cx_acc)
            cx_acc += cw + gap_x

        inner_h = shown_rows * row_h + max(0, shown_rows - 1) * gap_y
        extra_h = 14 if clipped_rows > 0 else 0
        w = total_inner_w + 2 * pad_x
        h = inner_h + 2 * pad_y + extra_h
        fit = min(1.0, max(0.12, (self.width() - 10.0) / max(1.0, w * s)),
                  max(0.12, (self.height() - 8.0) / max(1.0, h * s)))
        _draw_scale_grid(p, self.width(), self.height(), fit)
        eff = s * fit
        p.save()
        p.translate((self.width() - w * eff) / 2.0, (self.height() - h * eff) / 2.0)
        p.scale(eff, eff)
        box = QRectF(0.0, 0.0, w, h)

        if self.show_box:
            p.setPen(QPen(edge_col, 1))
            p.setBrush(panel_col)
            p.drawRoundedRect(box, 7, 7)

        for r in range(1, shown_rows + 1):
            ry = box.top() + pad_y + (r - 1) * (row_h + gap_y)
            row_has = any((c, r) in grid for c in range(1, self.columns + 1))
            if st == "strip" and row_has:
                sr = QRectF(box.left() + pad_x, ry, total_inner_w, row_h)
                p.setPen(QPen(outline_col, 1) if outlined else Qt.NoPen)
                p.setBrush(header_col)
                p.drawRoundedRect(sr, 4, 4)

            for c in range(1, self.columns + 1):
                sid = grid.get((c, r))
                if not sid or sid not in stats_overlay.STATS:
                    continue
                stat = stats_overlay.STATS[sid]
                lbl_txt = stat.full if full else stat.short
                val_txt, ratio, capped = _format_preview_stat(sid)
                gcol = QColor(resolved_groups[stat.group])
                vcol = muted_col if val_txt == "--" else (cap_qcol if capped else text_col)
                cx = box.left() + pad_x + col_xs[c - 1]
                cw = col_ws[c - 1]
                cr = QRectF(cx, ry, cw, row_h)

                if st == "plain":
                    p.setFont(lbl_font)
                    _draw_outlined_text(
                        p, QRectF(cx, ry, cw * 0.58, row_h), Qt.AlignVCenter | Qt.AlignLeft,
                        fm_lbl.elidedText(lbl_txt, Qt.ElideRight, max(12, int(cw * 0.58))),
                        gcol, outline_col, outlined,
                    )
                    p.setFont(val_font)
                    _draw_outlined_text(p, cr, Qt.AlignVCenter | Qt.AlignRight, val_txt, vcol, outline_col, outlined)

                elif st == "pills":
                    p.setPen(QPen(outline_col, 1) if outlined else Qt.NoPen)
                    p.setBrush(header_col)
                    p.drawRoundedRect(cr, 4, 4)
                    p.setPen(Qt.NoPen)
                    p.setBrush(gcol)
                    p.drawRect(QRectF(cx, ry + 2, 2.5, row_h - 4))
                    p.setFont(lbl_font)
                    p.setPen(muted_col)
                    p.drawText(QRectF(cx + 6, ry, cw * 0.54, row_h), Qt.AlignVCenter | Qt.AlignLeft,
                               fm_lbl.elidedText(lbl_txt, Qt.ElideRight, max(12, int(cw * 0.54))))
                    p.setFont(val_font)
                    p.setPen(vcol)
                    p.drawText(QRectF(cx + 4, ry, cw - 8, row_h), Qt.AlignVCenter | Qt.AlignRight, val_txt)

                elif st == "cards":
                    p.setPen(QPen(outline_col, 1) if outlined else Qt.NoPen)
                    p.setBrush(header_col)
                    p.drawRoundedRect(cr, 4, 4)
                    p.setPen(Qt.NoPen)
                    p.setBrush(gcol)
                    p.drawRect(QRectF(cx + 2, ry, max(4, cw - 4), 2))
                    in_pad = max(3, round(4 * vis))
                    p.setFont(lbl_font)
                    p.setPen(muted_col)
                    p.drawText(QRectF(cx + in_pad, ry + 2, cw - 2 * in_pad - (6 if capped else 0), row_h * 0.45),
                               Qt.AlignVCenter | Qt.AlignLeft,
                               fm_lbl.elidedText(lbl_txt.upper(), Qt.ElideRight, max(10, int(cw - 2 * in_pad))))
                    if capped:
                        p.setPen(Qt.NoPen)
                        p.setBrush(cap_qcol)
                        p.drawEllipse(QRectF(cx + cw - in_pad - 3.5, ry + 4.5, 3.5, 3.5))
                    p.setFont(val_font)
                    p.setPen(vcol)
                    p.drawText(QRectF(cx + in_pad, ry + row_h * 0.42, cw - 2 * in_pad, row_h * 0.56),
                               Qt.AlignVCenter | Qt.AlignLeft, val_txt)

                elif st == "bars":
                    top_h = row_h - 6
                    p.setFont(lbl_font)
                    _draw_outlined_text(
                        p, QRectF(cx, ry, cw * 0.58, top_h), Qt.AlignVCenter | Qt.AlignLeft,
                        fm_lbl.elidedText(lbl_txt, Qt.ElideRight, max(12, int(cw * 0.58))),
                        gcol, outline_col, outlined,
                    )
                    p.setFont(val_font)
                    _draw_outlined_text(p, QRectF(cx, ry, cw, top_h), Qt.AlignVCenter | Qt.AlignRight,
                                        val_txt, vcol, outline_col, outlined)
                    by = ry + row_h - 4.5
                    if ratio is not None:
                        p.setPen(QPen(outline_col, 0.8) if outlined else Qt.NoPen)
                        p.setBrush(track_col)
                        p.drawRoundedRect(QRectF(cx, by, cw, 3.5), 1.5, 1.5)
                        if ratio > 0:
                            p.setPen(Qt.NoPen)
                            p.setBrush(cap_qcol if capped else gcol)
                            p.drawRoundedRect(QRectF(cx, by, cw * ratio, 3.5), 1.5, 1.5)
                    else:
                        hair = QColor(gcol)
                        hair.setAlpha(115)
                        p.setPen(Qt.NoPen)
                        p.setBrush(hair)
                        p.drawRect(QRectF(cx, by + 1.2, cw, 1.2))

                elif st == "strip":
                    if c > 1:
                        div = QColor(muted_col)
                        div.setAlpha(70)
                        p.setPen(QPen(div, 1))
                        p.drawLine(round(cx), round(ry + 3), round(cx), round(ry + row_h - 3))
                    p.setPen(Qt.NoPen)
                    p.setBrush(gcol)
                    p.drawEllipse(QRectF(cx + 4, ry + (row_h - 4) / 2, 4, 4))
                    p.setFont(lbl_font)
                    p.setPen(muted_col)
                    p.drawText(QRectF(cx + 11, ry, cw * 0.48, row_h), Qt.AlignVCenter | Qt.AlignLeft,
                               fm_lbl.elidedText(lbl_txt, Qt.ElideRight, max(10, int(cw * 0.48))))
                    p.setFont(val_font)
                    p.setPen(vcol)
                    p.drawText(QRectF(cx + 6, ry, cw - 11, row_h), Qt.AlignVCenter | Qt.AlignRight, val_txt)

        if clipped_rows > 0:
            p.setFont(lbl_font)
            p.setPen(muted_col)
            p.drawText(QRectF(box.left() + pad_x, box.bottom() - 14, box.width() - 2 * pad_x, 12),
                       Qt.AlignVCenter | Qt.AlignLeft, f"+{clipped_rows} more row{'s' if clipped_rows != 1 else ''}…")
        p.restore()
        p.end()
        self._finish_fit(fit)


# --- Interactive, keyboard-accessible Stats Grid Layout Editor --------------

_MIME_STAT = "application/x-vn-stat-cell"


def plan_grid_shrink(
    cells: list[list], new_cols: int, new_rows: int,
) -> tuple[list[list], list[list], list[tuple[int, int]]]:
    """Partition layout triples into (kept, displaced, free_coords_in_new_grid)."""
    kept: list[list] = []
    displaced: list[list] = []
    occupied: set[tuple[int, int]] = set()
    for entry in cells:
        if not isinstance(entry, (list, tuple)) or len(entry) != 3:
            continue
        sid, col, row = entry[0], int(entry[1]), int(entry[2])
        if sid not in stats_overlay.STATS:
            continue
        if 1 <= col <= new_cols and 1 <= row <= new_rows and (col, row) not in occupied:
            kept.append([sid, col, row])
            occupied.add((col, row))
        else:
            displaced.append([sid, col, row])
    free_coords = [
        (c, r)
        for r in range(1, new_rows + 1)
        for c in range(1, new_cols + 1)
        if (c, r) not in occupied
    ]
    return kept, displaced, free_coords


def move_displaced_to_free(cells: list[list], new_cols: int, new_rows: int) -> tuple[list[list], list[list]]:
    """Move displaced cells into available free cells inside new_cols x new_rows.

    Returns (updated_cells, still_unplaced).
    """
    kept, displaced, free_coords = plan_grid_shrink(cells, new_cols, new_rows)
    moved = list(kept)
    remaining: list[list] = []
    for idx, entry in enumerate(displaced):
        if idx < len(free_coords):
            c, r = free_coords[idx]
            moved.append([entry[0], c, r])
        else:
            remaining.append(entry)
    return moved, remaining


class _GridCellWidget(QFrame):
    """One cell in the Stats Layout Editor: supports drag/drop, swap, remove, and full keyboard control."""

    drop_received = Signal(str, int, int, int, int)  # stat_id, src_col(0=unused), src_row(0=unused), dst_col, dst_row
    remove_clicked = Signal(int, int)
    activated = Signal(int, int)
    delete_pressed = Signal(int, int)
    arrow_pressed = Signal(int, int, int, int, bool)  # col, row, dcol, drow, shift_held
    escape_pressed = Signal()

    def __init__(self, col: int, row: int, parent=None):
        super().__init__(parent)
        self.col = col
        self.row = row
        self.stat_id: str | None = None
        self._picked = False
        self._drop_hover = False
        self._drag_start: QPoint | None = None

        self.setObjectName("StatGridCell")
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMinimumHeight(32)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(7, 4, 5, 4)
        lay.setSpacing(6)

        self.dot_lbl = widgets.label("")
        self.dot_lbl.setFixedSize(12, 12)
        self.dot_lbl.setStyleSheet("background: transparent;")
        lay.addWidget(self.dot_lbl, 0, Qt.AlignVCenter)

        self.text_lbl = widgets.label("+ Empty", "Caption")
        self.text_lbl.setStyleSheet("background: transparent;")
        lay.addWidget(self.text_lbl, 1, Qt.AlignVCenter)

        self.remove_btn = QToolButton()
        self.remove_btn.setText("×")
        self.remove_btn.setAutoRaise(True)
        self.remove_btn.setFixedSize(20, 20)
        self.remove_btn.setFocusPolicy(Qt.NoFocus)
        self.remove_btn.clicked.connect(lambda: self.remove_clicked.emit(self.col, self.row))
        theme.set_style(
            self.remove_btn,
            "QToolButton { color: @MUTED@; border: none; border-radius: 4px; background: transparent; font-weight: 600; }"
            "QToolButton:hover { color: @DANGER@; background: @SURFACE_2@; }",
        )
        lay.addWidget(self.remove_btn, 0, Qt.AlignVCenter)
        self._apply_style()

    def set_cell(
        self, stat_id: str | None, *, label: str = "", dot_hex: str = "", picked: bool = False,
    ) -> None:
        self.stat_id = stat_id
        self._picked = bool(picked)
        if stat_id:
            stat = stats_overlay.STATS.get(stat_id)
            self.text_lbl.setText(label or (stat.short if stat else stat_id))
            self.dot_lbl.setPixmap(_swatch_icon(dot_hex, 10).pixmap(10, 10))
            self.dot_lbl.show()
            self.remove_btn.show()
            full_name = stat.full if stat else stat_id
            self.remove_btn.setAccessibleName(f"Remove {full_name}")
            self.remove_btn.setToolTip(f"Remove {full_name}")
            self.setAccessibleName(f"Column {self.col} Row {self.row}: {full_name}")
            self.setToolTip(f"{full_name} — drag to move/swap, Space/Enter to pick up, Delete to remove")
            self.setCursor(Qt.OpenHandCursor)
        else:
            self.text_lbl.setText("+ Empty")
            self.dot_lbl.clear()
            self.dot_lbl.hide()
            self.remove_btn.hide()
            self.setAccessibleName(f"Column {self.col} Row {self.row}: Empty cell")
            self.setToolTip("Empty cell — drop a stat here, or press Space/Enter to place")
            self.setCursor(Qt.PointingHandCursor)
        self._apply_style()

    def _apply_style(self) -> None:
        if self._drop_hover or self._picked:
            theme.set_style(
                self,
                "QFrame#StatGridCell { background: @SELECTED_WASH@; border: 2px solid @ACCENT@; border-radius: 6px; }",
            )
            theme.set_style(self.text_lbl, "color: @ACCENT@; font-weight: 600; background: transparent;")
        elif self.stat_id:
            theme.set_style(
                self,
                "QFrame#StatGridCell { background: @SURFACE_2@; border: 1px solid @BORDER@; border-radius: 6px; }"
                "QFrame#StatGridCell:focus { border: 2px solid @ACCENT@; }",
            )
            theme.set_style(self.text_lbl, "color: @TEXT@; font-weight: 500; background: transparent;")
        else:
            theme.set_style(
                self,
                "QFrame#StatGridCell { background: @SURFACE@; border: 1px dashed @BORDER@; border-radius: 6px; }"
                "QFrame#StatGridCell:focus { border: 2px solid @ACCENT@; }",
            )
            theme.set_style(self.text_lbl, "color: @FAINT@; background: transparent;")

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self.setFocus(Qt.MouseFocusReason)
            self._drag_start = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if (self.stat_id and self._drag_start is not None
                and (event.buttons() & Qt.LeftButton)
                and (event.position().toPoint() - self._drag_start).manhattanLength() >= QApplication.startDragDistance()):
            drag = QDrag(self)
            mime = QMimeData()
            mime.setData(_MIME_STAT, f"{self.stat_id}|{self.col}|{self.row}".encode("utf-8"))
            drag.setMimeData(mime)
            self._drag_start = None
            drag.exec(Qt.MoveAction)
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._drag_start is not None:
            self._drag_start = None
            self.activated.emit(self.col, self.row)
        super().mouseReleaseEvent(event)

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasFormat(_MIME_STAT):
            self._drop_hover = True
            self._apply_style()
            event.acceptProposedAction()
            return
        super().dragEnterEvent(event)

    def dragLeaveEvent(self, event) -> None:
        if self._drop_hover:
            self._drop_hover = False
            self._apply_style()
        super().dragLeaveEvent(event)

    def dropEvent(self, event) -> None:
        self._drop_hover = False
        self._apply_style()
        if event.mimeData().hasFormat(_MIME_STAT):
            raw = bytes(event.mimeData().data(_MIME_STAT)).decode("utf-8", errors="ignore")
            parts = raw.split("|")
            if len(parts) == 3 and parts[0] in stats_overlay.STATS:
                try:
                    sc, sr = int(parts[1]), int(parts[2])
                except ValueError:
                    return
                self.drop_received.emit(parts[0], sc, sr, self.col, self.row)
                event.acceptProposedAction()
                return
        super().dropEvent(event)

    def keyPressEvent(self, event) -> None:
        key = event.key()
        shift = bool(event.modifiers() & Qt.ShiftModifier)
        if key in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.activated.emit(self.col, self.row)
            return
        if key in (Qt.Key_Delete, Qt.Key_Backspace):
            if self.stat_id:
                self.delete_pressed.emit(self.col, self.row)
            return
        if key == Qt.Key_Escape:
            self.escape_pressed.emit()
            return
        deltas = {
            Qt.Key_Left: (-1, 0),
            Qt.Key_Right: (1, 0),
            Qt.Key_Up: (0, -1),
            Qt.Key_Down: (0, 1),
        }
        if key in deltas:
            dc, dr = deltas[key]
            self.arrow_pressed.emit(self.col, self.row, dc, dr, shift)
            return
        super().keyPressEvent(event)


class _AvailableStatChip(QPushButton):
    """Draggable & clickable chip for an unused stat in the palette."""

    def __init__(self, stat_id: str, label: str, dot_hex: str, tooltip: str, parent=None):
        super().__init__(label, parent)
        self.stat_id = stat_id
        self._drag_start: QPoint | None = None
        self.setIcon(_swatch_icon(dot_hex, 10))
        self.setIconSize(QSize(10, 10))
        self.setToolTip(tooltip)
        self.setAccessibleName(f"Add {label}")
        self.setCursor(Qt.OpenHandCursor)
        theme.set_style(
            self,
            "QPushButton { background: @SURFACE_2@; color: @TEXT@; border: 1px solid @BORDER@; "
            "border-radius: 6px; padding: 4px 8px; text-align: left; }"
            "QPushButton:hover, QPushButton:focus { border: 1px solid @ACCENT@; background: @CONTROL_HOVER_BG@; }",
        )

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            self._drag_start = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        if (self._drag_start is not None
                and (event.buttons() & Qt.LeftButton)
                and (event.position().toPoint() - self._drag_start).manhattanLength() >= QApplication.startDragDistance()):
            drag = QDrag(self)
            mime = QMimeData()
            mime.setData(_MIME_STAT, f"{self.stat_id}|0|0".encode("utf-8"))
            drag.setMimeData(mime)
            self._drag_start = None
            drag.exec(Qt.CopyAction)
            return
        super().mouseMoveEvent(event)


class StatsLayoutEditor(QFrame):
    """Interactive grid layout editor for the Stats Overlay card.

    Supports columns 1-8, rows 1-20, drag/drop & swap, click or drag unused stats,
    per-job layouts, shared '*' layout toggle, reset for job, grid shrink guard,
    and full keyboard navigation.
    """

    layout_changed = Signal()
    GRID_ROWS_SHOWN = 12

    def __init__(self, ctx, initial_job: str = "NIN", parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self._job = initial_job.upper() if str(initial_job).upper() in stats_overlay.JOBS else "NIN"
        self._picked_coord: tuple[int, int] | None = None
        self._selected_empty: tuple[int, int] | None = None
        self._cell_widgets: dict[tuple[int, int], _GridCellWidget] = {}
        self._available_chips: dict[str, _AvailableStatChip] = {}
        self._is_light_overlay = False
        self._shrink_prompt = self._default_shrink_prompt

        self.setObjectName("StatsLayoutEditor")
        theme.set_style(
            self,
            "QFrame#StatsLayoutEditor { background: @SURFACE@; border: 1px solid @BORDER@; border-radius: 8px; }",
        )

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(10)

        # Header bar: title + job picker + shared toggle + reset
        hdr_title = widgets.label("Grid Layout Editor")
        hdr_title.setStyleSheet("font-weight: 600; background: transparent;")
        self.filled_lbl = widgets.label("", "Caption")
        theme.set_style(self.filled_lbl, "color: @MUTED@; background: transparent;")
        outer.addLayout(widgets.hbox(hdr_title, None, self.filled_lbl))

        controls = QHBoxLayout()
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(10)

        self.cols_spin = _guard_wheel(QSpinBox())
        self.cols_spin.setAccessibleName("Grid columns")
        self.cols_spin.setRange(1, 8)
        self.cols_spin.valueChanged.connect(self._on_cols_changed)

        self.rows_spin = _guard_wheel(QSpinBox())
        self.rows_spin.setAccessibleName("Grid rows")
        self.rows_spin.setRange(1, 20)
        self.rows_spin.valueChanged.connect(self._on_rows_changed)

        self.job_combo = _guard_wheel(QComboBox())
        self.job_combo.setAccessibleName("Layout job")
        for j in stats_overlay.JOBS:
            self.job_combo.addItem(j, j)
        self.job_combo.setCurrentIndex(max(0, self.job_combo.findData(self._job)))
        self.job_combo.currentIndexChanged.connect(self._on_job_changed)

        self.shared_cb = QCheckBox("One layout for all jobs")
        self.shared_cb.setStyleSheet("background: transparent;")
        self.shared_cb.toggled.connect(self._on_shared_toggled)

        self.reset_btn = widgets.button("Reset NIN", "ghost", on_click=self._on_reset_job)

        controls.addWidget(widgets.label("Columns", "Caption"))
        controls.addWidget(self.cols_spin)
        controls.addWidget(widgets.label("Rows", "Caption"))
        controls.addWidget(self.rows_spin)
        controls.addSpacing(6)
        controls.addWidget(widgets.label("Job", "Caption"))
        controls.addWidget(self.job_combo)
        controls.addWidget(self.shared_cb)
        controls.addStretch(1)
        controls.addWidget(self.reset_btn)
        outer.addLayout(controls)

        self.status_hint = widgets.label(
            "Drag stats between cells, click an unused stat to add it, or use Arrows + Space/Enter and Delete.",
            "Caption", wrap=True,
        )
        theme.set_style(self.status_hint, "color: @MUTED@; background: transparent;")
        outer.addWidget(self.status_hint)

        # Every row shows up to GRID_ROWS_SHOWN; taller grids scroll (_fit_grid_height)
        self._grid_scroll = QScrollArea()
        self._grid_scroll.setFrameShape(QFrame.NoFrame)
        self._grid_scroll.setWidgetResizable(True)
        self._grid_scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        self._grid_host = QWidget()
        self._grid_host.setStyleSheet("background: transparent;")
        self._grid_layout = QGridLayout(self._grid_host)
        self._grid_layout.setContentsMargins(0, 2, 0, 2)
        self._grid_layout.setHorizontalSpacing(6)
        self._grid_layout.setVerticalSpacing(6)
        self._grid_scroll.setWidget(self._grid_host)
        outer.addWidget(self._grid_scroll)

        # Available (unused) stats palette with group filter & search so all 48 stats are reachable
        avail_hdr = QHBoxLayout()
        avail_hdr.setContentsMargins(0, 4, 0, 0)
        avail_hdr.setSpacing(8)
        self.avail_title = widgets.label("Available stats (click or drag into a cell)")
        self.avail_title.setStyleSheet("font-weight: 600; background: transparent;")
        self.group_filter = _guard_wheel(QComboBox())
        self.group_filter.setAccessibleName("Filter available stats by group")
        self.group_filter.addItem("All groups", "all")
        for gid, glabel in stats_overlay.GROUPS.items():
            self.group_filter.addItem(glabel, gid)
        self.group_filter.currentIndexChanged.connect(lambda _i: self._rebuild_available())

        self.search_edit = QLineEdit()
        self.search_edit.setAccessibleName("Search available stats")
        self.search_edit.setPlaceholderText("Filter stats…")
        self.search_edit.setMaximumWidth(180)
        self.search_edit.textChanged.connect(lambda _t: self._rebuild_available())

        avail_hdr.addWidget(self.avail_title)
        avail_hdr.addStretch(1)
        avail_hdr.addWidget(self.group_filter)
        avail_hdr.addWidget(self.search_edit)
        outer.addLayout(avail_hdr)

        self._avail_scroll = QScrollArea()
        self._avail_scroll.setFrameShape(QFrame.NoFrame)
        self._avail_scroll.setWidgetResizable(True)
        self._avail_scroll.setFixedHeight(180)
        self._avail_scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        self._avail_host = QWidget()
        self._avail_host.setStyleSheet("background: transparent;")
        self._avail_flow = widgets.FlowLayout(self._avail_host, spacing=6)
        self._avail_scroll.setWidget(self._avail_host)
        outer.addWidget(self._avail_scroll)

        self.refresh()

    @property
    def current_job(self) -> str:
        return self._job

    def set_job(self, job: str) -> None:
        up = str(job or "").upper()
        if up in stats_overlay.JOBS and up != self._job:
            self._job = up
            b = self.job_combo.blockSignals(True)
            self.job_combo.setCurrentIndex(max(0, self.job_combo.findData(up)))
            self.job_combo.blockSignals(b)
            self._picked_coord = None
            self._selected_empty = None
            self.refresh()

    def set_overlay_light(self, is_light: bool) -> None:
        if bool(is_light) != self._is_light_overlay:
            self._is_light_overlay = bool(is_light)
            self.refresh()

    def _layouts_dict(self) -> dict:
        raw = self.ctx.settings.get("stats_layouts")
        return {k: list(v) for k, v in raw.items() if isinstance(v, (list, tuple))} if isinstance(raw, dict) else {}

    def _is_shared(self) -> bool:
        raw = self.ctx.settings.get("stats_layouts")
        return isinstance(raw, dict) and isinstance(raw.get("*"), (list, tuple))

    def _active_key(self) -> str:
        return "*" if self._is_shared() else self._job

    def _current_cells_triples(self) -> list[list]:
        cfg = stats_overlay.read(self.ctx.settings, self._job)
        return [[c["id"], c["col"], c["row"]] for c in cfg["cells"]]

    def _write_active_cells(self, triples: list[list]) -> None:
        layouts = self._layouts_dict()
        layouts[self._active_key()] = [[str(sid), int(c), int(r)] for sid, c, r in triples]
        self.ctx.settings.set("stats_layouts", layouts)
        self._emit_changed()

    def _emit_changed(self) -> None:
        self.refresh()
        self.layout_changed.emit()

    def _group_hex_map(self) -> dict[str, str]:
        cfg = stats_overlay.read(self.ctx.settings, self._job)
        defaults = stats_overlay.GROUP_COLORS_LIGHT if self._is_light_overlay else stats_overlay.GROUP_COLORS
        return {gid: (cfg["colors"].get(gid) or defaults[gid]) for gid in stats_overlay.GROUPS}

    def refresh(self) -> None:
        cfg = stats_overlay.read(self.ctx.settings, self._job)
        cols, rows = cfg["columns"], cfg["rows"]
        shared = self._is_shared()

        for spin, val in ((self.cols_spin, cols), (self.rows_spin, rows)):
            b = spin.blockSignals(True)
            spin.setValue(val)
            spin.blockSignals(b)

        b = self.shared_cb.blockSignals(True)
        self.shared_cb.setChecked(shared)
        self.shared_cb.blockSignals(b)

        self.job_combo.setEnabled(not shared)
        self.reset_btn.setText("Reset shared" if shared else f"Reset {self._job}")

        total_cells = cols * rows
        self.filled_lbl.setText(f"{len(cfg['cells'])} / {total_cells} cells filled")
        self._rebuild_grid(cfg)
        self._rebuild_available(cfg)

    @staticmethod
    def _release_focus(host: QWidget) -> None:
        """Hiding a focused widget hands focus to the next one, and the scroll area follows it to the end."""
        fw = QApplication.focusWidget()
        if fw is not None and host.isAncestorOf(fw):
            fw.clearFocus()

    def _rebuild_grid(self, cfg: dict) -> None:
        cols, rows = cfg["columns"], cfg["rows"]
        full_labels = cfg["labels"] == "full"
        gcolors = self._group_hex_map()
        cell_map = {(c["col"], c["row"]): c["id"] for c in cfg["cells"]}

        # Remember focused cell coordinate if focus is inside the grid
        focus_coord = None
        fw = QApplication.focusWidget()
        if isinstance(fw, _GridCellWidget) and fw.parent() is self._grid_host:
            focus_coord = (fw.col, fw.row)
        self._release_focus(self._grid_host)

        while self._grid_layout.count():
            item = self._grid_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._cell_widgets.clear()

        if self._picked_coord and (self._picked_coord not in cell_map):
            self._picked_coord = None
        if self._selected_empty and (self._selected_empty in cell_map
                                     or self._selected_empty[0] > cols or self._selected_empty[1] > rows):
            self._selected_empty = None

        for r in range(1, rows + 1):
            for c in range(1, cols + 1):
                cell = _GridCellWidget(c, r, self._grid_host)
                sid = cell_map.get((c, r))
                if sid and sid in stats_overlay.STATS:
                    st = stats_overlay.STATS[sid]
                    lbl = st.full if full_labels else st.short
                    cell.set_cell(sid, label=lbl, dot_hex=gcolors[st.group], picked=(self._picked_coord == (c, r)))
                else:
                    cell.set_cell(None, picked=(self._selected_empty == (c, r)))
                cell.drop_received.connect(self._on_drop)
                cell.remove_clicked.connect(self._remove_at)
                cell.activated.connect(self._on_cell_activated)
                cell.delete_pressed.connect(self._remove_at)
                cell.arrow_pressed.connect(self._on_cell_arrow)
                cell.escape_pressed.connect(self._cancel_pickup)
                self._grid_layout.addWidget(cell, r - 1, c - 1)
                self._cell_widgets[(c, r)] = cell

        for c in range(cols):
            self._grid_layout.setColumnStretch(c, 1)
        self._fit_grid_height(rows)

        if focus_coord and focus_coord in self._cell_widgets:
            self._cell_widgets[focus_coord].setFocus(Qt.OtherFocusReason)

    def _fit_grid_height(self, rows: int) -> None:
        """A fixed height, because the page squeezes a scroll area that only has a maximum down to two rows."""
        # Measured from the cells: the layout counts cells that aren't on screen yet as nothing.
        for cell in self._cell_widgets.values():
            cell.ensurePolished()
        row = max(max(cell.sizeHint().height(), cell.minimumHeight()) for cell in self._cell_widgets.values())
        step = row + self._grid_layout.verticalSpacing()
        if rows <= self.GRID_ROWS_SHOWN:
            height = rows * step - self._grid_layout.verticalSpacing() + 4      # 4: the layout's own margins
        else:
            height = self.GRID_ROWS_SHOWN * step + row // 2                     # half a row says there is more
        self._grid_scroll.setFixedHeight(height)

    def _rebuild_available(self, cfg: dict | None = None) -> None:
        if cfg is None:
            cfg = stats_overlay.read(self.ctx.settings, self._job)
        used = {c["id"] for c in cfg["cells"]}
        full_labels = cfg["labels"] == "full"
        gcolors = self._group_hex_map()
        grp_filter = self.group_filter.currentData() or "all"
        needle = self.search_edit.text().strip().casefold()

        chips = list(self._available_chips.values())
        fw = QApplication.focusWidget()
        focus_chip = chips.index(fw) if fw in chips else None
        self._release_focus(self._avail_host)

        while self._avail_flow.count():
            item = self._avail_flow.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._available_chips.clear()

        unused_total = 0
        shown = 0
        for sid, stat in stats_overlay.STATS.items():
            if sid in used:
                continue
            unused_total += 1
            if grp_filter != "all" and stat.group != grp_filter:
                continue
            if needle and needle not in stat.short.casefold() and needle not in stat.full.casefold():
                continue
            label = stat.full if full_labels else stat.short
            cap_note = f" (cap {stat.cap}{stat.unit})" if stat.cap is not None else ""
            tip = f"{stat.full} — {stats_overlay.GROUPS[stat.group]}{cap_note}. Click or drag into any cell."
            chip = _AvailableStatChip(sid, label, gcolors[stat.group], tip, self._avail_host)
            chip.clicked.connect(lambda _c=False, s=sid: self._place_unused_stat(s))
            self._avail_flow.addWidget(chip)
            self._available_chips[sid] = chip
            shown += 1
        if focus_chip is not None and self._available_chips:
            chips = list(self._available_chips.values())
            chips[min(focus_chip, len(chips) - 1)].setFocus(Qt.OtherFocusReason)

        self.avail_title.setText(f"Available stats ({unused_total} unused · click or drag into a cell)")
        if shown == 0:
            msg = "All 48 stats are placed." if unused_total == 0 else "No unused stats match that filter."
            empty_lbl = widgets.label(msg, "Caption")
            theme.set_style(empty_lbl, "color: @FAINT@; background: transparent;")
            self._avail_flow.addWidget(empty_lbl)

    # --- Mutations: drop, swap, add, remove, keyboard -----------------------

    def _on_drop(self, stat_id: str, src_col: int, src_row: int, dst_col: int, dst_row: int) -> None:
        if stat_id not in stats_overlay.STATS:
            return
        if src_col == dst_col and src_row == dst_row:
            return
        triples = self._current_cells_triples()
        by_coord = {(c, r): sid for sid, c, r in triples}

        if src_col >= 1 and src_row >= 1:
            # Drag from grid cell -> move or swap
            src_sid = by_coord.pop((src_col, src_row), None)
            if src_sid is None:
                return
            dst_sid = by_coord.pop((dst_col, dst_row), None)
            by_coord[(dst_col, dst_row)] = src_sid
            if dst_sid is not None:
                by_coord[(src_col, src_row)] = dst_sid
        else:
            # Drag from unused palette -> place (replacing any occupant back to unused)
            by_coord = {k: v for k, v in by_coord.items() if v != stat_id}
            by_coord[(dst_col, dst_row)] = stat_id

        self._picked_coord = None
        self._selected_empty = None
        self._write_active_cells([[sid, c, r] for (c, r), sid in sorted(by_coord.items(), key=lambda kv: (kv[0][1], kv[0][0]))])
        if (dst_col, dst_row) in self._cell_widgets:
            self._cell_widgets[(dst_col, dst_row)].setFocus(Qt.OtherFocusReason)

    def _remove_at(self, col: int, row: int) -> None:
        triples = [t for t in self._current_cells_triples() if not (t[1] == col and t[2] == row)]
        if self._picked_coord == (col, row):
            self._picked_coord = None
        self._write_active_cells(triples)
        if (col, row) in self._cell_widgets:
            self._cell_widgets[(col, row)].setFocus(Qt.OtherFocusReason)

    def _place_unused_stat(self, stat_id: str) -> bool:
        cfg = stats_overlay.read(self.ctx.settings, self._job)
        cols, rows = cfg["columns"], cfg["rows"]
        occupied = {(c["col"], c["row"]) for c in cfg["cells"]}
        target = None
        if self._selected_empty and self._selected_empty not in occupied:
            sc, sr = self._selected_empty
            if 1 <= sc <= cols and 1 <= sr <= rows:
                target = (sc, sr)
        if target is None:
            for r in range(1, rows + 1):
                for c in range(1, cols + 1):
                    if (c, r) not in occupied:
                        target = (c, r)
                        break
                if target is not None:
                    break
        if target is None:
            self.status_hint.setText("Grid is full — increase Columns or Rows, or remove a stat first.")
            return False
        triples = self._current_cells_triples()
        triples.append([stat_id, target[0], target[1]])
        self._selected_empty = None
        self._picked_coord = None
        self.status_hint.setText(f"Placed {stats_overlay.STATS[stat_id].full} at column {target[0]}, row {target[1]}.")
        self._write_active_cells(triples)
        return True

    def _on_cell_activated(self, col: int, row: int) -> None:
        cell = self._cell_widgets.get((col, row))
        if cell is None:
            return
        if self._picked_coord is not None:
            if self._picked_coord == (col, row):
                self._cancel_pickup()
                return
            src_c, src_r = self._picked_coord
            src_cell = self._cell_widgets.get((src_c, src_r))
            if src_cell and src_cell.stat_id:
                self._on_drop(src_cell.stat_id, src_c, src_r, col, row)
                self.status_hint.setText("Moved stat. Use Arrows + Space/Enter to arrange more.")
            else:
                self._cancel_pickup()
            return
        if cell.stat_id:
            self._picked_coord = (col, row)
            self._selected_empty = None
            name = stats_overlay.STATS[cell.stat_id].full
            self.status_hint.setText(f"Picked up {name} — move to any cell and press Space/Enter to place or swap, Esc to cancel.")
            self.refresh()
            if (col, row) in self._cell_widgets:
                self._cell_widgets[(col, row)].setFocus(Qt.OtherFocusReason)
        else:
            self._selected_empty = (col, row)
            self.status_hint.setText(f"Selected empty cell ({col}, {row}) — click or press Enter on any available stat to place it here.")
            self.refresh()
            if (col, row) in self._cell_widgets:
                self._cell_widgets[(col, row)].setFocus(Qt.OtherFocusReason)

    def _on_cell_arrow(self, col: int, row: int, dc: int, dr: int, shift: bool) -> None:
        cfg = stats_overlay.read(self.ctx.settings, self._job)
        nc = max(1, min(cfg["columns"], col + dc))
        nr = max(1, min(cfg["rows"], row + dr))
        if (nc, nr) == (col, row):
            return
        cell = self._cell_widgets.get((col, row))
        if shift and cell and cell.stat_id:
            self._on_drop(cell.stat_id, col, row, nc, nr)
        elif (nc, nr) in self._cell_widgets:
            self._cell_widgets[(nc, nr)].setFocus(Qt.OtherFocusReason)

    def _cancel_pickup(self) -> None:
        if self._picked_coord is not None or self._selected_empty is not None:
            self._picked_coord = None
            self._selected_empty = None
            self.status_hint.setText("Selection cleared.")
            self.refresh()

    # --- Job, shared mode, reset, and safe grid shrink ----------------------

    def _on_job_changed(self, _idx: int) -> None:
        new_job = self.job_combo.currentData()
        if new_job in stats_overlay.JOBS:
            self._job = new_job
            self._picked_coord = None
            self._selected_empty = None
            self._emit_changed()

    def _on_shared_toggled(self, on: bool) -> None:
        layouts = self._layouts_dict()
        if on:
            # Save the currently shown layout under "*" while keeping existing per-job entries intact
            layouts["*"] = self._current_cells_triples()
        else:
            # Remove "*" so every job's own layout comes right back
            layouts.pop("*", None)
        self.ctx.settings.set("stats_layouts", layouts)
        self._picked_coord = None
        self._selected_empty = None
        self._emit_changed()

    def _on_reset_job(self) -> None:
        cfg = stats_overlay.read(self.ctx.settings, self._job)
        if cfg["columns"] < 2:
            self.ctx.settings.set("stats_columns", 2)
        if cfg["rows"] < 3:
            self.ctx.settings.set("stats_rows", 3)
        layouts = self._layouts_dict()
        if self._is_shared():
            layouts["*"] = stats_overlay.default_layout(self._job)
        else:
            layouts.pop(self._job, None)
        self.ctx.settings.set("stats_layouts", layouts)
        self._picked_coord = None
        self._selected_empty = None
        self._emit_changed()

    def _default_shrink_prompt(
        self, new_cols: int, new_rows: int, displaced_names: list[str], can_move_all: bool, extra_jobs: list[str],
    ) -> str:
        """Ask the player how to handle stats outside a smaller grid: 'move', 'drop', or 'cancel'."""
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle("Stats won't fit in the smaller grid")
        names_txt = ", ".join(displaced_names)
        msg = f"Shrinking to {new_cols} × {new_rows} leaves these stats outside the grid:\n{names_txt}"
        if extra_jobs:
            msg += f"\n\nOther saved job layouts also affected: {', '.join(extra_jobs)}."
        if can_move_all:
            msg += "\n\nMove them into free cells inside the smaller grid, or cancel to keep the current size?"
        else:
            msg += "\n\nThere are not enough free cells in the smaller grid to hold them all."
        box.setText(msg)
        theme.title_bar(box)
        move_btn = box.addButton("Move to free cells", QMessageBox.AcceptRole) if can_move_all else None
        drop_btn = None if can_move_all else box.addButton("Remove stats that won't fit", QMessageBox.DestructiveRole)
        cancel_btn = box.addButton("Cancel", QMessageBox.RejectRole)
        box.setDefaultButton(cancel_btn)
        box.exec()
        clicked = box.clickedButton()
        if move_btn is not None and clicked is move_btn:
            return "move"
        if drop_btn is not None and clicked is drop_btn:
            return "drop"
        return "cancel"

    def _on_cols_changed(self, new_cols: int) -> None:
        cfg = stats_overlay.read(self.ctx.settings, self._job)
        self._apply_grid_resize(new_cols, cfg["rows"])

    def _on_rows_changed(self, new_rows: int) -> None:
        cfg = stats_overlay.read(self.ctx.settings, self._job)
        self._apply_grid_resize(cfg["columns"], new_rows)

    def _apply_grid_resize(self, new_cols: int, new_rows: int) -> None:
        cfg = stats_overlay.read(self.ctx.settings, self._job)
        old_cols, old_rows = cfg["columns"], cfg["rows"]
        if new_cols == old_cols and new_rows == old_rows:
            return

        # Growing never loses stats
        if new_cols >= old_cols and new_rows >= old_rows:
            self.ctx.settings.set("stats_columns", new_cols)
            self.ctx.settings.set("stats_rows", new_rows)
            self._emit_changed()
            return

        # Check active layout and any other saved job layouts for cells that would fall outside
        active_key = self._active_key()
        active_triples = self._current_cells_triples()
        _kept, displaced, free_coords = plan_grid_shrink(active_triples, new_cols, new_rows)

        layouts = self._layouts_dict()
        extra_affected_jobs: list[str] = []
        extra_can_move_all = True
        for jkey, jcells in layouts.items():
            if jkey == active_key:
                continue
            _jk, jd, jf = plan_grid_shrink(jcells, new_cols, new_rows)
            if jd:
                extra_affected_jobs.append("Shared (*)" if jkey == "*" else jkey)
                if len(jd) > len(jf):
                    extra_can_move_all = False

        if displaced or extra_affected_jobs:
            displaced_names = [
                stats_overlay.STATS[e[0]].full for e in displaced if e[0] in stats_overlay.STATS
            ]
            if not displaced_names and extra_affected_jobs:
                displaced_names = [f"stats in {', '.join(extra_affected_jobs)}"]
            can_move_all = (len(displaced) <= len(free_coords)) and extra_can_move_all
            action = self._shrink_prompt(new_cols, new_rows, displaced_names, can_move_all, extra_affected_jobs)
            if action == "cancel":
                # Revert spinboxes cleanly without changing saved settings
                for spin, val in ((self.cols_spin, old_cols), (self.rows_spin, old_rows)):
                    b = spin.blockSignals(True)
                    spin.setValue(val)
                    spin.blockSignals(b)
                return
            if action == "move":
                moved_active, _unplaced = move_displaced_to_free(active_triples, new_cols, new_rows)
                layouts[active_key] = moved_active
                for jkey in list(layouts):
                    if jkey == active_key:
                        continue
                    moved_other, _u = move_displaced_to_free(layouts[jkey], new_cols, new_rows)
                    layouts[jkey] = moved_other
                self.ctx.settings.set("stats_layouts", layouts)
            elif action == "drop":
                kept_active, _d, _f = plan_grid_shrink(active_triples, new_cols, new_rows)
                layouts[active_key] = kept_active
                for jkey in list(layouts):
                    if jkey == active_key:
                        continue
                    jk, _jd, _jf = plan_grid_shrink(layouts[jkey], new_cols, new_rows)
                    layouts[jkey] = jk
                self.ctx.settings.set("stats_layouts", layouts)

        self.ctx.settings.set("stats_columns", new_cols)
        self.ctx.settings.set("stats_rows", new_rows)
        self._picked_coord = None
        self._selected_empty = None
        self._emit_changed()


def addon_needs_stats_update(bridge) -> bool:
    """True when a connected game session does not report stats_overlays_protocol == 1."""
    if bridge is None or not getattr(bridge, "connected", False):
        return False
    sessions = getattr(bridge, "_sessions", None)
    if isinstance(sessions, dict) and sessions:
        return any((getattr(s, "state", None) or {}).get("stats_overlays_protocol") != 1 for s in sessions.values())
    state = getattr(bridge, "state", None) or {}
    return state.get("stats_overlays_protocol") != 1


def addon_needs_buff_casters_update(bridge) -> bool:
    """True when a connected game session does not report buff_casters_protocol == 1."""
    if bridge is None or not getattr(bridge, "connected", False):
        return False
    sessions = getattr(bridge, "_sessions", None)
    if isinstance(sessions, dict) and sessions:
        return any((getattr(s, "state", None) or {}).get("buff_casters_protocol") != 1 for s in sessions.values())
    state = getattr(bridge, "state", None) or {}
    return state.get("buff_casters_protocol") != 1


def addon_needs_party_extras_update(bridge) -> bool:
    """True when a connected game session does not report party_extras_protocol == 1."""
    if bridge is None or not getattr(bridge, "connected", False):
        return False
    sessions = getattr(bridge, "_sessions", None)
    if isinstance(sessions, dict) and sessions:
        return any((getattr(s, "state", None) or {}).get("party_extras_protocol") != 1 for s in sessions.values())
    state = getattr(bridge, "state", None) or {}
    return state.get("party_extras_protocol") != 1


def addon_needs_party_bars_update(bridge) -> bool:
    """True when a connected game session does not report party_bars_protocol == 1."""
    if bridge is None or not getattr(bridge, "connected", False):
        return False
    sessions = getattr(bridge, "_sessions", None)
    if isinstance(sessions, dict) and sessions:
        return any((getattr(s, "state", None) or {}).get("party_bars_protocol") != 1 for s in sessions.values())
    state = getattr(bridge, "state", None) or {}
    return state.get("party_bars_protocol") != 1


def addon_needs_info_pills_update(bridge) -> bool:
    """True when a connected game session does not report info_pills_protocol == 1."""
    if bridge is None or not getattr(bridge, "connected", False):
        return False
    sessions = getattr(bridge, "_sessions", None)
    if isinstance(sessions, dict) and sessions:
        return any((getattr(s, "state", None) or {}).get("info_pills_protocol") != 1 for s in sessions.values())
    state = getattr(bridge, "state", None) or {}
    return state.get("info_pills_protocol") != 1


def addon_needs_loot_update(bridge) -> bool:
    """True when a connected game session does not report loot_popups_protocol == 1."""
    if bridge is None or not getattr(bridge, "connected", False):
        return False
    sessions = getattr(bridge, "_sessions", None)
    if isinstance(sessions, dict) and sessions:
        return any((getattr(s, "state", None) or {}).get("loot_popups_protocol") != 1 for s in sessions.values())
    state = getattr(bridge, "state", None) or {}
    return state.get("loot_popups_protocol") != 1


class LootPopupsPreview(QWidget):
    """Live preview mirroring nexus_overlay/loot_popups.lua."""

    fit_changed = Signal(float)
    _COLORS = {"pool": "#4A9EFF", "got": "#52C978", "gil": "#F0BE3C"}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.look = overlay_look.themes()["nexus"]
        self.cfg = {"pool": True, "got": True, "gil": True, "crystals": True, "seconds": 15}
        self.size_pct, self.see_through, self.font_family = 85, 0, "Segoe UI"
        self.fit_ratio, self.shrunk_to_fit = 1.0, False
        self.setMinimumSize(240, 200)
        self.setFixedHeight(220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_loot_state(self, look, cfg, *, size_pct, font_family) -> None:
        self.look, self.cfg = look, cfg
        self.size_pct, self.see_through, self.font_family = size_pct, cfg["see_through"], font_family
        self.update()

    def _cards(self):
        # The longer pool items stay, the slower their line runs out.
        left = {8: .35, 15: .55, 30: .7, 60: .82}.get(self.cfg["seconds"], .96)
        cards = (("pool", "Click to cast lots", "Sample Ring", left, True),
                 ("got", "Item obtained", "Dark Crystal", .7, self.cfg["crystals"]),
                 ("got", "Item obtained", "Sample Hide", .8, True),
                 ("gil", "Gil obtained", "1,258 gil", .5, True))
        return [card for card in cards if self.cfg[card[0]] and card[4]]

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        t, cards = self.look, self._cards()
        text, muted = _look_color(t, "text"), _look_color(t, "muted")
        title_font, name_font = QFont(self.font_family), QFont(self.font_family)
        title_font.setPixelSize(10)
        name_font.setPixelSize(13)
        name_font.setBold(True)
        if not cards:
            p.setFont(title_font)
            p.setPen(muted)
            p.drawText(self.rect(), Qt.AlignCenter, "Nothing is turned on to show")
            p.end()
            return
        s, w, h = self.size_pct / 100, 226, len(cards) * 42 - 4
        fit = min(1.0, (self.width() - 10) / (w * s), (self.height() - 8) / (h * s))
        _draw_scale_grid(p, self.width(), self.height(), fit)
        p.translate((self.width() - w * s * fit) / 2, (self.height() - h * s * fit) / 2)
        p.scale(s * fit, s * fit)
        for i, (kind, title, name, left, _on) in enumerate(cards):
            top, color = i * 42, QColor(self._COLORS[kind])
            p.setPen(Qt.NoPen)
            p.setBrush(_look_color(t, "panel", self.see_through))
            p.drawRoundedRect(QRectF(0, top, w, 38), 6, 6)
            p.setBrush(color)
            p.drawRoundedRect(QRectF(8, top + 8, 20, 20), 4, 4)
            p.setBrush(_look_color(t, "track"))
            p.drawRect(QRectF(3, top + 36, w - 6, 2))
            p.setBrush(color)
            p.drawRect(QRectF(3, top + 36, (w - 6) * left, 2))
            if kind == "pool":
                button = QRectF(w - 48, top + 8, 42, 20)
                p.setBrush(_look_color(t, "header"))
                p.drawRect(button)
                p.setFont(title_font)
                p.setPen(text)
                p.drawText(button, Qt.AlignCenter, "Pass")
            p.setFont(title_font)
            p.setPen(muted)
            p.drawText(QRectF(38, top + 3, 140, 13), Qt.AlignVCenter | Qt.AlignLeft, title)
            p.setFont(name_font)
            p.setPen(text)
            p.drawText(QRectF(38, top + 16, 140, 18), Qt.AlignVCenter | Qt.AlignLeft, name)
        p.end()
        changed = abs(fit - self.fit_ratio) > .005
        self.fit_ratio, self.shrunk_to_fit = fit, fit < .995
        if changed:
            self.fit_changed.emit(fit)


class AddonUpdateNote(QFrame):
    """Short warning strip shown on 2.12 overlay cards when the connected addon is older."""

    def __init__(
        self,
        text: str = "Update the VanadielNexus addon in game to use this overlay.",
        parent=None,
        *,
        check=None,
    ):
        super().__init__(parent)
        self._check = check or addon_needs_stats_update
        self.setObjectName("AddonUpdateNote")
        theme.set_style(
            self,
            "QFrame#AddonUpdateNote { background: @WARNING_WASH@; border: 1px solid @WARNING_BORDER@; "
            "border-radius: 6px; }",
        )
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(8)
        self.badge = widgets.pill("Update addon", "warning")
        self.label = widgets.label(text, "Caption", wrap=True)
        theme.set_style(self.label, "color: @WARNING@; background: transparent;")
        lay.addWidget(self.badge, 0)
        lay.addWidget(self.label, 1)
        self.hide()

    def sync_bridge(self, bridge) -> None:
        self.setVisible(bool(self._check(bridge)))
