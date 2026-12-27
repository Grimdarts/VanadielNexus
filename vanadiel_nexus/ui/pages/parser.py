"""Combat Parser page (P26): live party/alliance breakdown, DPS over time, multi-hit, defense, and exports."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QComboBox, QFrame, QGridLayout, QHBoxLayout, QHeaderView,
    QLabel, QLineEdit, QMenu, QScrollArea, QSizePolicy, QStackedWidget, QStyledItemDelegate,
    QTabBar, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from ...core import item_res, overlay_look, parser_exports, small_addons
from .. import theme, widgets
from ..addon_bar import OVERLAY_FONTS, known_characters
from .base import Page

# --- Shared board settings helpers (UI-side; core/ untouched by Vesper) -----

BOARD_SIZES = {
    "small": "Small (Compact)",
    "medium": "Medium (Default)",
    "detailed": "Detailed (Full)",
}
BOARD_LOOKS = dict(overlay_look.ENEMY_LOOKS)
BOARD_MAX_ROWS = {
    5: "Top 5 + You",
    8: "Top 8 + You",
    12: "Top 12 + You",
    18: "All 18",
}
BOARD_DEFAULTS = {
    "parser_board_enabled": False,
    "parser_board_size": "medium",
    "parser_board_look": "framed",
    "parser_board_theme": "global",
    "parser_board_font": "global",
    "parser_board_box": True,
    "parser_board_max_rows": 8,
}

# 7 engine damage buckets in display order
DAMAGE_BUCKETS = (
    ("weapon_skills", "Weapon Skills", "#E0B04A"),
    ("melee", "Melee", "#38BDF8"),
    ("skillchains", "Skillchains", "#F472B6"),
    ("magic_bursts", "Magic Bursts", "#A78BFA"),
    ("spells", "Spells", "#2DD4BF"),
    ("ranged", "Ranged", "#FB923C"),
    ("abilities", "Abilities / Counter", "#34D399"),
)
BUCKET_COLOR_MAP = {key: color for key, _label, color in DAMAGE_BUCKETS}

RANK_LINE_COLORS = ("#E0B04A", "#22D3EE", "#A78BFA")

_STRIKE_LABELS = {
    0: "0 hits (Full miss)",
    1: "1 hit (Single)",
    2: "2 hits (Double Atk)",
    3: "3 hits (Triple Atk)",
    4: "4 hits (Quad Atk)",
}
_STRIKE_COLORS = {
    0: "#F87171",
    1: "#7D89A6",
    2: "#22D3EE",
    3: "#34D399",
    4: "#E0B04A",
}


def read_board_settings(settings) -> dict:
    """Read and clamp Combat Parser in-game board settings."""
    out = {}
    for key, default in BOARD_DEFAULTS.items():
        val = settings.get(key) if settings is not None else default
        if type(val) is not type(default):
            val = default
        out[key] = val
    if out["parser_board_size"] not in BOARD_SIZES:
        out["parser_board_size"] = BOARD_DEFAULTS["parser_board_size"]
    if out["parser_board_look"] not in BOARD_LOOKS:
        out["parser_board_look"] = BOARD_DEFAULTS["parser_board_look"]
    valid_themes = set(overlay_look.themes()) | set(overlay_look.BAR_MATERIALS) | {"global"}
    if out["parser_board_theme"] not in valid_themes:
        out["parser_board_theme"] = "global"
    if out["parser_board_font"] != "global" and out["parser_board_font"] not in OVERLAY_FONTS:
        out["parser_board_font"] = "global"
    if out["parser_board_max_rows"] not in BOARD_MAX_ROWS:
        out["parser_board_max_rows"] = BOARD_DEFAULTS["parser_board_max_rows"]
    return out


def resolve_board_look(settings) -> str:
    """Resolve 'same' against Player Bars look, matching overlay_look.resolve_enemy_look."""
    look = read_board_settings(settings)["parser_board_look"]
    if look != "same":
        return look
    player_look = settings.get("player_bars_look") if settings is not None else None
    if player_look in ("framed", "ffxi", "ffxiv", "ffxiv-legacy"):
        return player_look
    return "framed"


def _fmt_clock(seconds: float) -> str:
    total = max(0, int(round(seconds or 0)))
    hrs, rem = divmod(total, 3600)
    mins, secs = divmod(rem, 60)
    return f"{hrs}:{mins:02d}:{secs:02d}" if hrs else f"{mins:02d}:{secs:02d}"


def _fmt_compact(value: float) -> str:
    n = float(value or 0)
    if n >= 1_000_000:
        return f"{n / 1_000_000:.2f}M"
    if n >= 1_000:
        return f"{n / 1_000:.1f}k"
    return f"{int(round(n)):,}"


def _fmt_int(value: float) -> str:
    return f"{int(round(float(value or 0))):,}"


def _hit_rate(row: dict) -> float | None:
    hits = int(row.get("hits") or 0)
    misses = int(row.get("misses") or 0)
    total = hits + misses
    return (hits * 100.0 / total) if total > 0 else None


def _crit_rate(row: dict) -> float | None:
    hits = int(row.get("hits") or 0)
    crits = int(row.get("crits") or 0)
    return (crits * 100.0 / hits) if hits > 0 else None


def _avg_hits_per_round(row: dict) -> float | None:
    rounds = int(row.get("melee_rounds") or 0)
    hist = row.get("melee_hits_per_round") or []
    if rounds <= 0 or not hist:
        return None
    total_strikes = sum(int(b.get("strikes") or 0) * int(b.get("rounds") or 0) for b in hist if isinstance(b, dict))
    return total_strikes / rounds if rounds > 0 else None


def _load_name_table(path: str | None) -> dict[int, str]:
    out: dict[int, str] = {}
    for row in item_res.parse_rows(path) if path else ():
        rid = row.get("id")
        name = row.get("en")
        if isinstance(rid, int) and isinstance(name, str) and name:
            out[rid] = name
    return out


def _resolve_ws_names(windower_dir: str) -> dict[int, str]:
    return item_res.cached("parser_ws", windower_dir, "weapon_skills.lua", _load_name_table)


def _resolve_spell_names(windower_dir: str) -> dict[int, str]:
    return item_res.cached("parser_spells", windower_dir, "spells.lua", _load_name_table)


# --- Custom Visual Widgets --------------------------------------------------

class SourceMixDelegate(QStyledItemDelegate):
    """Paints a calm stacked horizontal bar of the player's 7 damage buckets inside the table."""

    ROLE_SEGMENTS = Qt.UserRole + 21

    def paint(self, painter: QPainter, option, index):
        self.initStyleOption(option, index)
        painter.save()
        if option.state & QStyledItemDelegate.State_Selected if hasattr(QStyledItemDelegate, "State_Selected") else False:
            pass
        # Draw base selection/hover background cleanly via super without text
        option.text = ""
        super().paint(painter, option, index)

        payload = index.data(self.ROLE_SEGMENTS)
        if not isinstance(payload, tuple) or len(payload) != 2:
            painter.restore()
            return
        ratio, segments = payload
        rect = option.rect.adjusted(8, 0, -8, 0)
        bar_h = 7
        bar_y = rect.center().y() - bar_h / 2
        bar_w = max(12.0, float(rect.width()))

        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(theme.SURFACE_2))
        painter.drawRoundedRect(QRectF(rect.left(), bar_y, bar_w, bar_h), 3.5, 3.5)

        fill_w = bar_w * max(0.0, min(1.0, float(ratio)))
        if fill_w >= 1.5 and segments:
            clip = QPainterPath()
            clip.addRoundedRect(QRectF(rect.left(), bar_y, fill_w, bar_h), 3.5, 3.5)
            painter.setClipPath(clip)
            cursor = float(rect.left())
            for frac, color_hex in segments:
                seg_w = max(2.0, fill_w * frac)
                painter.setBrush(QColor(color_hex))
                painter.drawRect(QRectF(cursor, bar_y, seg_w + 0.5, bar_h))
                cursor += seg_w
        painter.restore()


class DpsChartWidget(QWidget):
    """Multi-line DPS Over Time chart sampled by ParserStore in the desktop app."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._samples = ()
        self._top_ids: list[tuple[int, str, str]] = []
        self.setMinimumHeight(76)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_data(self, samples, top_players: list[tuple[int, str]]):
        self._samples = tuple(samples or ())
        self._top_ids = [
            (pid, name, RANK_LINE_COLORS[i])
            for i, (pid, name) in enumerate(top_players[:3])
        ]
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = self.rect().adjusted(4, 4, -4, -4)
        if rect.width() < 40 or rect.height() < 32:
            return

        left_pad = 38
        right_pad = 8
        top_pad = 8
        bot_pad = 16
        plot = QRectF(rect.left() + left_pad, rect.top() + top_pad,
                      max(10, rect.width() - left_pad - right_pad),
                      max(10, rect.height() - top_pad - bot_pad))

        # Subtle horizontal grid lines
        grid_pen = QPen(QColor(theme.BORDER), 1)
        grid_pen.setStyle(Qt.DotLine)
        p.setPen(grid_pen)
        for frac in (0.0, 0.5, 1.0):
            gy = plot.top() + plot.height() * frac
            p.drawLine(QPointF(plot.left(), gy), QPointF(plot.right(), gy))

        font = QFont("Segoe UI")
        font.setPixelSize(10)
        p.setFont(font)

        if len(self._samples) < 2:
            p.setPen(QColor(theme.FAINT))
            msg = "Waiting for samples…" if not self._samples else "Collecting DPS curve…"
            p.drawText(plot, Qt.AlignCenter, msg)
            return

        max_dps = max(max((s.party_dps for s in self._samples), default=0.0), 100.0)
        # Round axis ceiling cleanly
        step = 1000.0 if max_dps >= 2000 else (250.0 if max_dps >= 500 else 100.0)
        y_max = max(step, ((int(max_dps / step) + 1) * step))
        t0 = self._samples[0].active_seconds
        t1 = self._samples[-1].active_seconds
        t_span = max(1.0, t1 - t0)

        # Y-axis labels
        p.setPen(QColor(theme.FAINT))
        p.drawText(QRectF(rect.left(), plot.top() - 6, left_pad - 4, 14),
                   Qt.AlignRight | Qt.AlignVCenter, f"{_fmt_compact(y_max)}/s")
        p.drawText(QRectF(rect.left(), plot.top() + plot.height() * 0.5 - 6, left_pad - 4, 14),
                   Qt.AlignRight | Qt.AlignVCenter, f"{_fmt_compact(y_max * 0.5)}/s")
        # End timestamp
        p.drawText(QRectF(plot.right() - 48, plot.bottom() + 2, 48, 14),
                   Qt.AlignRight | Qt.AlignVCenter, _fmt_clock(t1))

        def map_pt(sec: float, val: float) -> QPointF:
            nx = (sec - t0) / t_span
            ny = max(0.0, min(1.0, val / y_max))
            return QPointF(plot.left() + nx * plot.width(), plot.bottom() - ny * plot.height())

        # Party total (dashed muted line; light themes add a subtle ink halo behind fixed chart lines)
        party_path = QPainterPath()
        for idx, sample in enumerate(self._samples):
            pt = map_pt(sample.active_seconds, sample.party_dps)
            if idx == 0:
                party_path.moveTo(pt)
            else:
                party_path.lineTo(pt)
        light_mode = not theme.is_dark()
        if light_mode:
            halo_pen = QPen(theme.tint(theme.TEXT, 130), 3.2)
            halo_pen.setStyle(Qt.DashLine)
            p.setPen(halo_pen)
            p.drawPath(party_path)
        party_pen = QPen(QColor("#94A3B8"), 1.5)
        party_pen.setStyle(Qt.DashLine)
        p.setPen(party_pen)
        p.drawPath(party_path)

        # Top 3 players
        for pid, _name, col in self._top_ids:
            path = QPainterPath()
            started = False
            for sample in self._samples:
                val = 0.0
                for sid, sdps in sample.player_dps:
                    if sid == pid:
                        val = sdps
                        break
                pt = map_pt(sample.active_seconds, val)
                if not started:
                    path.moveTo(pt)
                    started = True
                else:
                    path.lineTo(pt)
            if started:
                if light_mode:
                    p.setPen(QPen(theme.tint(theme.TEXT, 130), 3.4))
                    p.drawPath(path)
                p.setPen(QPen(QColor(col), 1.8))
                p.drawPath(path)


class DamageBucketsWidget(QWidget):
    """Shows all 7 engine damage buckets with colored proportional horizontal bars."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[tuple[str, str, float, float]] = []
        self.setMinimumHeight(134)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_buckets(self, damage: dict, total_damage: float):
        dmg = damage or {}
        tot = float(total_damage or 0)
        items = []
        for key, label_txt, col in DAMAGE_BUCKETS:
            val = float(dmg.get(key) or 0)
            pct = (val * 100.0 / tot) if tot > 0 else 0.0
            items.append((label_txt, col, val, pct))
        items.sort(key=lambda r: (-r[2], r[0]))
        self._rows = items
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self._rows:
            return
        w = self.width()
        row_h = 19
        max_val = max((r[2] for r in self._rows), default=0.0)
        label_w = 114
        val_w = 68
        pct_w = 42
        bar_x = label_w + 6
        bar_w = max(32, w - bar_x - val_w - pct_w - 12)

        font = QFont("Segoe UI")
        font.setPixelSize(12)
        p.setFont(font)

        light_mode = not theme.is_dark()
        bar_outline = QPen(theme.tint(theme.TEXT, 85), 0.8) if light_mode else Qt.NoPen

        for idx, (lbl, col, val, pct) in enumerate(self._rows):
            y = idx * row_h + 2
            is_zero = val <= 0
            # Color swatch dot
            dot_col = QColor(col)
            if is_zero:
                dot_col.setAlpha(90)
            p.setPen(Qt.NoPen if is_zero else bar_outline)
            p.setBrush(dot_col)
            p.drawRoundedRect(QRectF(2, y + 6, 8, 8), 2, 2)

            # Label
            p.setPen(QColor(theme.FAINT if is_zero else theme.TEXT))
            p.drawText(QRectF(16, y, label_w - 14, row_h), Qt.AlignVCenter | Qt.AlignLeft, lbl)

            # Bar track + fill
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.SURFACE_2))
            p.drawRoundedRect(QRectF(bar_x, y + 7, bar_w, 6), 3, 3)
            if val > 0 and max_val > 0:
                fw = max(4.0, bar_w * (val / max_val))
                p.setPen(bar_outline)
                p.setBrush(QColor(col))
                p.drawRoundedRect(QRectF(bar_x, y + 7, fw, 6), 3, 3)

            # Value + share %
            font.setBold(not is_zero)
            p.setFont(font)
            p.setPen(QColor(theme.FAINT if is_zero else theme.TEXT))
            p.drawText(QRectF(bar_x + bar_w + 8, y, val_w, row_h),
                       Qt.AlignVCenter | Qt.AlignRight, _fmt_int(val))
            font.setBold(False)
            p.setFont(font)
            p.setPen(QColor(theme.FAINT if is_zero else theme.MUTED))
            p.drawText(QRectF(bar_x + bar_w + val_w + 10, y, pct_w, row_h),
                       Qt.AlignVCenter | Qt.AlignRight, f"{pct:.1f}%")


class HistogramWidget(QWidget):
    """Horizontal strike-per-round histogram for melee_hits_per_round / melee_attempts_per_round."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._bins: list[tuple[int, int, float]] = []
        self.setMinimumHeight(140)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_bins(self, raw_bins: list[dict], total_rounds: int):
        counts: dict[int, int] = {}
        for item in raw_bins or ():
            if isinstance(item, dict):
                s = int(item.get("strikes") or 0)
                r = int(item.get("rounds") or 0)
                if r > 0:
                    counts[s] = counts.get(s, 0) + r
        denom = max(1, total_rounds or sum(counts.values()))
        self._bins = [(s, c, c * 100.0 / denom) for s, c in sorted(counts.items())]
        self.setFixedHeight(max(120, len(self._bins) * 28 + 12))
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        font = QFont("Segoe UI")
        font.setPixelSize(12)
        p.setFont(font)
        if not self._bins:
            p.setPen(QColor(theme.FAINT))
            p.drawText(self.rect(), Qt.AlignCenter, "No melee rounds recorded for this player.")
            return
        max_count = max(c for _, c, _ in self._bins) or 1
        w = self.width()
        label_w = 136
        count_w = 46
        pct_w = 48
        bar_x = label_w + 6
        bar_w = max(40, w - bar_x - count_w - pct_w - 14)

        bar_outline = QPen(theme.tint(theme.TEXT, 85), 0.8) if not theme.is_dark() else Qt.NoPen
        for idx, (strikes, count, pct) in enumerate(self._bins):
            y = idx * 28 + 4
            label_txt = _STRIKE_LABELS.get(strikes, f"{strikes} hits")
            col = _STRIKE_COLORS.get(strikes, "#A78BFA")
            p.setPen(QColor(theme.MUTED))
            p.drawText(QRectF(2, y, label_w, 22), Qt.AlignVCenter | Qt.AlignLeft, label_txt)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(theme.SURFACE_2))
            p.drawRoundedRect(QRectF(bar_x, y + 7, bar_w, 8), 4, 4)
            fw = max(6.0, bar_w * (count / max_count))
            p.setPen(bar_outline)
            p.setBrush(QColor(col))
            p.drawRoundedRect(QRectF(bar_x, y + 7, fw, 8), 4, 4)
            p.setPen(QColor(theme.TEXT))
            p.drawText(QRectF(bar_x + bar_w + 6, y, count_w, 22), Qt.AlignVCenter | Qt.AlignRight, str(count))
            p.setPen(QColor(theme.MUTED))
            p.drawText(QRectF(bar_x + bar_w + count_w + 10, y, pct_w, 22), Qt.AlignVCenter | Qt.AlignRight, f"{pct:.1f}%")


class DefenseSplitBar(QWidget):
    """Single stacked horizontal bar showing incoming damage breakdown by source."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._segments: list[tuple[float, str]] = []
        self.setFixedHeight(14)

    def set_damage(self, damage: dict, total: float):
        tot = float(total or 0)
        segs = []
        if tot > 0 and isinstance(damage, dict):
            for key, _lbl, col in DAMAGE_BUCKETS:
                val = float(damage.get(key) or 0)
                if val > 0:
                    segs.append((val / tot, col))
        self._segments = segs
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(0, 3, max(10, self.width()), 8)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.SURFACE_2))
        p.drawRoundedRect(rect, 4, 4)
        if not self._segments:
            return
        clip = QPainterPath()
        clip.addRoundedRect(rect, 4, 4)
        p.setClipPath(clip)
        cx = 0.0
        for frac, col in self._segments:
            sw = rect.width() * frac
            p.setBrush(QColor(col))
            p.drawRect(QRectF(cx, rect.top(), sw + 0.5, rect.height()))
            cx += sw


def _make_kpi_card(title: str, accent_color: str) -> tuple[QFrame, QLabel, QLabel]:
    card = QFrame()
    card.setObjectName("Card")
    lay = QVBoxLayout(card)
    lay.setContentsMargins(14, 10, 14, 10)
    lay.setSpacing(3)
    t_lbl = widgets.label(title, "Caption")
    theme.set_style(t_lbl, f"color: @MUTED@; background: transparent;")
    v_lbl = widgets.label("—", "CardValue")
    theme.set_style(v_lbl, f"color: {accent_color}; background: transparent; font-size: 20px; font-weight: 700;")
    c_lbl = widgets.label("", "Caption")
    theme.set_style(c_lbl, f"color: @MUTED@; background: transparent;")
    lay.addWidget(t_lbl)
    lay.addWidget(v_lbl)
    lay.addWidget(c_lbl)
    return card, v_lbl, c_lbl


def _make_mini_stat(title: str, value_color: str = '@TEXT@') -> tuple[QFrame, QLabel, QLabel]:
    card = QFrame()
    card.setObjectName("Card")
    theme.set_style(card,
        f"QFrame#Card {{ background: @INSET_BG@; border: 1px solid @BORDER@; border-radius: 8px; }}"
    )
    lay = QVBoxLayout(card)
    lay.setContentsMargins(10, 8, 10, 8)
    lay.setSpacing(2)
    t = widgets.label(title, "Caption")
    theme.set_style(t, f"color: @MUTED@; background: transparent;")
    v = widgets.label("0", "SectionTitle")
    theme.set_style(v, f"color: {value_color}; background: transparent; font-size: 17px; font-weight: 700;")
    c = widgets.label("", "Caption")
    theme.set_style(c, f"color: @FAINT@; background: transparent;")
    lay.addWidget(t)
    lay.addWidget(v)
    lay.addWidget(c)
    return card, v, c


# --- Main Combat Parser Page ------------------------------------------------

class ParserPage(Page):
    title = "Combat Parser"
    key = "parser"

    def __init__(self, ctx):
        super().__init__(ctx)
        self._selected_player_id: int | None = None
        self._ability_mode = "ws"       # "ws" | "spells"
        self._hist_mode = "hits"        # "hits" | "attempts"
        self._displayed_players: list[dict] = []
        self._wide_kpi_mode: bool | None = None

        self.layout_.setSpacing(10)
        self._build_toolbar()
        self._build_kpi_and_chart()
        self._build_body()

        # Subscribe to bridge updates gracefully (works with stubs too)
        bridge = getattr(ctx, "bridge", None)
        if bridge is not None:
            for sig_name in ("parser_changed", "sessions_changed", "connection_changed"):
                sig = getattr(bridge, sig_name, None)
                if sig is not None and hasattr(sig, "connect"):
                    sig.connect(self._on_bridge_update)

        self.refresh()

    # --- UI construction ----------------------------------------------------

    def _build_toolbar(self):
        host = QWidget()
        host.setStyleSheet("background: transparent;")
        self._toolbar_flow = widgets.FlowLayout(host, spacing=8)

        self.status_pill = widgets.pill("● Ready · 00:00")
        self._toolbar_flow.addWidget(self.status_pill)

        # Light-multibox collector picker
        picker_frame = QFrame()
        picker_frame.setObjectName("Card")
        theme.set_style(picker_frame,
            f"QFrame#Card {{ background: @SURFACE@; border: 1px solid @BORDER@; border-radius: 13px; }}"
        )
        pl = QHBoxLayout(picker_frame)
        pl.setContentsMargins(10, 2, 10, 2)
        pl.setSpacing(6)
        pl.addWidget(widgets.label("Parsing on:", "Caption"))
        self.collector_combo = QComboBox()
        self.collector_combo.setAccessibleName("Combat parser collector")
        self.collector_combo.setMinimumWidth(116)
        self.collector_combo.setStyleSheet(
            "QComboBox { background: transparent; border: none; padding: 2px 18px 2px 4px; font-weight: 600; }"
        )
        self.collector_combo.currentIndexChanged.connect(self._on_collector_picked)
        pl.addWidget(self.collector_combo)
        self.multibox_note = widgets.label("", "Caption")
        theme.set_style(self.multibox_note, f"color: @MUTED@; background: transparent;")
        pl.addWidget(self.multibox_note)
        self._toolbar_flow.addWidget(picker_frame)

        self.board_pill = widgets.pill("In-game board: Off")
        self._toolbar_flow.addWidget(self.board_pill)

        self.start_pause_btn = widgets.button("Start", on_click=self._toggle_start_pause)
        self.reset_btn = widgets.button("Reset", "danger", on_click=self._reset_parse)
        self.board_settings_btn = widgets.button("Board Settings ↗", on_click=self._open_board_settings)

        # Decision 5B: Explicit-click Send to Party / LS menu button
        self.report_btn = widgets.button("Send to Party / LS ▾")
        self.report_btn.setProperty("ownArrow", "true")
        self.report_menu = QMenu(self.report_btn)
        self.report_party_action = self.report_menu.addAction("Send to Party (/p)")
        self.report_party_action.triggered.connect(lambda: self._send_report("p"))
        self.report_ls1_action = self.report_menu.addAction("Send to Linkshell 1 (/l)")
        self.report_ls1_action.triggered.connect(lambda: self._send_report("l"))
        self.report_ls2_action = self.report_menu.addAction("Send to Linkshell 2 (/l2)")
        self.report_ls2_action.triggered.connect(lambda: self._send_report("l2"))
        self.report_btn.setMenu(self.report_menu)

        # Decision 5A: Clipboard Export menu button (Primary CTA)
        self.export_btn = widgets.button("Export ▾", "primary")
        self.export_btn.setProperty("ownArrow", "true")
        theme.set_style(self.export_btn,
            f"QPushButton {{ background: @ACCENT@; color: @BG@; border: 1px solid @ACCENT@; "
            f"border-radius: 6px; padding: 6px 14px; font-weight: 600; }} "
            f"QPushButton:hover {{ background: @ACCENT_STRONG@; border-color: @ACCENT_STRONG@; }} "
            f"QPushButton:disabled {{ background: @SURFACE_2@; color: @FAINT@; border-color: @BORDER@; }} "
            f"QPushButton::menu-indicator {{ image: none; width: 0px; }}"
        )
        self.export_menu = QMenu(self.export_btn)
        self.export_discord_action = self.export_menu.addAction("Copy Discord Summary")
        self.export_discord_action.triggered.connect(lambda: self._export("discord"))
        self.export_ffxi_action = self.export_menu.addAction("Copy FFXI Chat Line (120 chars)")
        self.export_ffxi_action.triggered.connect(lambda: self._export("ffxi"))
        self.export_csv_action = self.export_menu.addAction("Copy CSV Spreadsheet")
        self.export_csv_action.triggered.connect(lambda: self._export("csv"))
        self.export_json_action = self.export_menu.addAction("Copy Full Snapshot JSON (v1)")
        self.export_json_action.triggered.connect(lambda: self._export("json"))
        self.export_btn.setMenu(self.export_menu)

        for btn in (self.start_pause_btn, self.reset_btn, self.board_settings_btn,
                    self.report_btn, self.export_btn):
            self._toolbar_flow.addWidget(btn)

        self.layout_.addWidget(host)

    def _build_kpi_and_chart(self):
        self._kpi_host = QWidget()
        self._kpi_host.setStyleSheet("background: transparent;")
        self._kpi_grid = QGridLayout(self._kpi_host)
        self._kpi_grid.setContentsMargins(0, 0, 0, 0)
        self._kpi_grid.setHorizontalSpacing(10)
        self._kpi_grid.setVerticalSpacing(8)

        self.kpi_dps_card, self.kpi_dps_val, self.kpi_dps_cap = _make_kpi_card("Alliance DPS", '@GOLD@')
        self.kpi_dmg_card, self.kpi_dmg_val, self.kpi_dmg_cap = _make_kpi_card("Total Damage", '@TEXT@')
        self.kpi_top_card, self.kpi_top_val, self.kpi_top_cap = _make_kpi_card("Top Performer", '@ACCENT@')
        self.kpi_sc_card, self.kpi_sc_val, self.kpi_sc_cap = _make_kpi_card("Skillchains & Bursts", "@MAGIC_TEXT@")

        self.chart_card = QFrame()
        self.chart_card.setObjectName("Card")
        cl = QVBoxLayout(self.chart_card)
        cl.setContentsMargins(12, 8, 12, 6)
        cl.setSpacing(2)
        chart_hdr = widgets.label("DPS Over Time", "Caption")
        theme.set_style(chart_hdr, f"color: @TEXT@; font-weight: 600; background: transparent;")
        chart_sub = widgets.label("(app-sampled every 2s)", "Caption")
        theme.set_style(chart_sub, f"color: @FAINT@; background: transparent;")
        self._legend_names = None   # set with the first data
        self.chart_legend = widgets.label("— Party", "Caption")
        theme.set_style(self.chart_legend, f"color: @MUTED@; background: transparent;")
        cl.addLayout(widgets.hbox(chart_hdr, chart_sub, None, self.chart_legend, spacing=6))
        self.dps_chart = DpsChartWidget()
        cl.addWidget(self.dps_chart, 1)

        self._place_kpi_strip(wide=True)
        self.layout_.addWidget(self._kpi_host)

    def _place_kpi_strip(self, wide: bool):
        if self._wide_kpi_mode == wide:
            return
        self._wide_kpi_mode = wide
        for w in (self.kpi_dps_card, self.kpi_dmg_card, self.kpi_top_card, self.kpi_sc_card, self.chart_card):
            self._kpi_grid.removeWidget(w)
        for c in range(7):
            self._kpi_grid.setColumnStretch(c, 0)

        cards = (self.kpi_dps_card, self.kpi_dmg_card, self.kpi_top_card, self.kpi_sc_card)
        for idx, card in enumerate(cards):
            self._kpi_grid.addWidget(card, 0, idx)
            self._kpi_grid.setColumnStretch(idx, 1)
        if wide:
            self._kpi_grid.addWidget(self.chart_card, 0, 4, 1, 3)
            self._kpi_grid.setColumnStretch(4, 1)
            self._kpi_grid.setColumnStretch(5, 1)
            self._kpi_grid.setColumnStretch(6, 1)
            self.chart_card.setMaximumHeight(118)
            self.chart_card.show()
        else:
            # Compact layout (1280x800): keep all 4 KPI cards crisp across row 0 and maximize table/detail height.
            self.chart_card.hide()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._place_kpi_strip(self.width() >= 1180)

    def _build_body(self):
        self.body_stack = QStackedWidget()

        # View 0: Empty / waiting state
        self.empty_start_btn = widgets.button("Start Parse", "primary", on_click=self._start_parse)
        self.empty_state = widgets.EmptyState(
            "No combat data yet",
            "Connect the game, pick a parsing character above, and click Start (or type //vn parse start) to begin tracking damage.",
            self.empty_start_btn,
        )
        self.body_stack.addWidget(self.empty_state)

        # View 1: Live split view (Left: Party & Alliance table, Right: Selected player detail)
        self.splitter = widgets.Splitter(Qt.Horizontal).remember(self.ctx.settings, "parser")

        # Left Panel
        left_panel = QFrame()
        left_panel.setObjectName("Panel")
        ll = QVBoxLayout(left_panel)
        ll.setContentsMargins(14, 12, 14, 10)
        ll.setSpacing(8)

        l_title = widgets.label("Party & Alliance Breakdown", "SectionTitle")
        l_sub = widgets.label("Click any player to inspect abilities, multi-hit rounds, and defense on the right.", "Caption")
        l_title_col = QVBoxLayout()
        l_title_col.setContentsMargins(0, 0, 0, 0)
        l_title_col.setSpacing(1)
        l_title_col.addWidget(l_title)
        l_title_col.addWidget(l_sub)

        self.filter_input = QLineEdit()
        self.filter_input.setPlaceholderText("Filter player…")
        self.filter_input.setClearButtonEnabled(True)
        self.filter_input.setMaximumWidth(180)
        self.filter_input.textChanged.connect(self._render_table)

        self.sort_combo = QComboBox()
        self.sort_combo.setAccessibleName("Sort players")
        for key, lbl in (("damage", "Sort: Damage"), ("dps", "Sort: DPS"),
                         ("hit", "Sort: Hit %"), ("crit", "Sort: Crit %"),
                         ("taken", "Sort: Taken"), ("name", "Sort: Name")):
            self.sort_combo.addItem(lbl, key)
        self.sort_combo.currentIndexChanged.connect(self._render_table)

        top_l = QHBoxLayout()
        top_l.setContentsMargins(0, 0, 0, 0)
        top_l.setSpacing(8)
        top_l.addLayout(l_title_col, 1)
        top_l.addWidget(self.filter_input)
        top_l.addWidget(self.sort_combo)
        ll.addLayout(top_l)

        self.player_table = QTableWidget(0, 10)
        self.player_table.setStyleSheet(
            "QTableWidget::item { padding: 0 5px; } QHeaderView::section { padding: 6px 5px; }"
        )
        self.player_table.setHorizontalHeaderLabels(
            ["#", "PLAYER", "SOURCE MIX", "TOTAL", "%", "DPS", "HIT%", "CRIT%", "HITS/RD", "TAKEN"]
        )
        self.player_table.verticalHeader().setVisible(False)
        self.player_table.setAlternatingRowColors(True)
        self.player_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.player_table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.player_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.player_table.setShowGrid(False)
        self.player_table.setItemDelegateForColumn(2, SourceMixDelegate(self.player_table))
        self.player_table.itemSelectionChanged.connect(self._on_player_selected)
        hdr = self.player_table.horizontalHeader()
        hdr.setDefaultAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        hdr.setSectionResizeMode(QHeaderView.Interactive)
        hdr.setSectionResizeMode(2, QHeaderView.Stretch)
        for col, width in ((0, 28), (1, 96), (3, 84), (4, 54), (5, 60), (6, 56), (7, 56), (8, 62), (9, 66)):
            self.player_table.setColumnWidth(col, width)
        ll.addWidget(self.player_table, 1)

        # Source legend footer
        legend_parts = "   ".join(
            f'<span style="color:{col};">■</span> {short}'
            for short, col in (
                ("Melee", BUCKET_COLOR_MAP["melee"]),
                ("WS", BUCKET_COLOR_MAP["weapon_skills"]),
                ("SC", BUCKET_COLOR_MAP["skillchains"]),
                ("MB", BUCKET_COLOR_MAP["magic_bursts"]),
                ("Spell", BUCKET_COLOR_MAP["spells"]),
                ("Ranged", BUCKET_COLOR_MAP["ranged"]),
                ("JA/Pet", BUCKET_COLOR_MAP["abilities"]),
            )
        )
        legend_lbl = QLabel(legend_parts)
        legend_lbl.setTextFormat(Qt.RichText)
        theme.set_style(legend_lbl, f"font-size: 11px; color: @MUTED@; background: transparent;")
        zero_note = widgets.label("0-activity members hidden", "Caption")
        ll.addLayout(widgets.hbox(legend_lbl, None, zero_note))

        # Right Panel (Selected player detail)
        right_panel = QFrame()
        right_panel.setObjectName("Panel")
        rl = QVBoxLayout(right_panel)
        rl.setContentsMargins(14, 12, 14, 10)
        rl.setSpacing(10)

        self.detail_name = widgets.label("Select a player", "SectionTitle")
        self.detail_dps_pill = widgets.pill("—", "gold")
        self.detail_tabs = QTabBar()
        self.detail_tabs.setExpanding(False)
        self.detail_tabs.setDrawBase(False)
        self.detail_tabs.setStyleSheet("QTabBar::tab { padding: 5px 10px; font-size: 12px; }")
        self.detail_tabs.addTab("Abilities && Sources")
        self.detail_tabs.addTab("Multi-Hit && Acc")
        self.detail_tabs.addTab("Defense")
        self.detail_tabs.currentChanged.connect(self._on_detail_tab_changed)

        rl.addLayout(widgets.hbox(self.detail_name, self.detail_dps_pill, None))
        rl.addWidget(self.detail_tabs)

        self.detail_stack = QStackedWidget()
        self.detail_stack.addWidget(self._build_abilities_tab())
        self.detail_stack.addWidget(self._build_multihit_tab())
        self.detail_stack.addWidget(self._build_defense_tab())
        rl.addWidget(self.detail_stack, 1)

        self.splitter.addWidget(left_panel)
        self.splitter.addWidget(right_panel)
        self.splitter.setStretchFactor(0, 12)
        self.splitter.setStretchFactor(1, 10)
        self.splitter.setSizes([560, 440])
        self.body_stack.addWidget(self.splitter)
        self.layout_.addWidget(self.body_stack, 1)

    def _build_abilities_tab(self) -> QWidget:
        page = QWidget()
        page.setStyleSheet("background: transparent;")
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(8)

        buckets_card = QFrame()
        buckets_card.setObjectName("Card")
        theme.set_style(buckets_card,
            f"QFrame#Card {{ background: @INSET_BG@; border: 1px solid @BORDER@; border-radius: 8px; }}"
        )
        bl = QVBoxLayout(buckets_card)
        bl.setContentsMargins(12, 8, 12, 8)
        bl.setSpacing(4)
        b_title = widgets.label("Damage Buckets (All 7 Engine Categories)")
        b_title.setStyleSheet("font-weight: 600; font-size: 12px; background: transparent;")
        self.buckets_total_lbl = widgets.label("Total: 0", "Caption")
        theme.set_style(self.buckets_total_lbl, f"color: @TEXT@; font-weight: 600; background: transparent;")
        bl.addLayout(widgets.hbox(b_title, None, self.buckets_total_lbl))
        self.buckets_widget = DamageBucketsWidget()
        bl.addWidget(self.buckets_widget)
        lay.addWidget(buckets_card)

        # Weapon Skills / Spells sub-toggle
        sec_lbl = widgets.label("Weapon Skills & Spells")
        sec_lbl.setStyleSheet("font-weight: 600; background: transparent;")
        self.ws_toggle_btn = widgets.pill("Weapon Skills (0)", "gold", clickable=True)
        self.ws_toggle_btn.setCheckable(True)
        self.ws_toggle_btn.setChecked(True)
        self.ws_toggle_btn.clicked.connect(lambda: self._set_ability_mode("ws"))
        self.spell_toggle_btn = widgets.pill("Spells (0)", "", clickable=True)
        self.spell_toggle_btn.setCheckable(True)
        self.spell_toggle_btn.clicked.connect(lambda: self._set_ability_mode("spells"))
        lay.addLayout(widgets.hbox(sec_lbl, None, self.ws_toggle_btn, self.spell_toggle_btn, spacing=6))

        self.ability_table = QTableWidget(0, 7)
        self.ability_table.setStyleSheet(
            "QTableWidget::item { padding: 0 5px; } QHeaderView::section { padding: 6px 5px; }"
        )
        self.ability_table.setHorizontalHeaderLabels(["ABILITY", "COUNT", "TOTAL", "AVG", "MIN", "MAX", "SHARE"])
        self.ability_table.verticalHeader().setVisible(False)
        self.ability_table.setAlternatingRowColors(True)
        self.ability_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.ability_table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.ability_table.setShowGrid(False)
        ah = self.ability_table.horizontalHeader()
        ah.setSectionResizeMode(QHeaderView.Interactive)
        ah.setSectionResizeMode(0, QHeaderView.Stretch)
        for col, width in ((1, 56), (2, 82), (3, 66), (4, 64), (5, 64), (6, 56)):
            self.ability_table.setColumnWidth(col, width)
        self.ability_table.setMinimumHeight(110)
        lay.addWidget(self.ability_table, 1)

        summary_card = QFrame()
        summary_card.setObjectName("Card")
        theme.set_style(summary_card,
            f"QFrame#Card {{ background: @INSET_BG@; border: 1px solid @BORDER@; border-radius: 8px; }}"
        )
        sl = QVBoxLayout(summary_card)
        sl.setContentsMargins(10, 8, 10, 8)
        self.quick_summary_lbl = widgets.label("", "Caption", wrap=True)
        theme.set_style(self.quick_summary_lbl, f"color: @MUTED@; background: transparent;")
        sl.addWidget(self.quick_summary_lbl)
        lay.addWidget(summary_card)
        return page

    def _build_multihit_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(10)

        self.hist_hits_btn = widgets.pill("Landed Hits / Rd", "accent", clickable=True)
        self.hist_hits_btn.setCheckable(True)
        self.hist_hits_btn.setChecked(True)
        self.hist_hits_btn.clicked.connect(lambda: self._set_hist_mode("hits"))
        self.hist_attempts_btn = widgets.pill("Attempts / Rd", "", clickable=True)
        self.hist_attempts_btn.setCheckable(True)
        self.hist_attempts_btn.clicked.connect(lambda: self._set_hist_mode("attempts"))
        lay.addLayout(widgets.hbox(
            widgets.label("Melee multi-hit distribution", "Caption"), None,
            self.hist_hits_btn, self.hist_attempts_btn, spacing=6,
        ))

        stats_grid = QGridLayout()
        stats_grid.setSpacing(8)
        c1, self.mh_hit_val, self.mh_hit_cap = _make_mini_stat("Hit Rate", '@SUCCESS@')
        c2, self.mh_crit_val, self.mh_crit_cap = _make_mini_stat("Crit Rate", '@GOLD@')
        c3, self.mh_rounds_val, self.mh_rounds_cap = _make_mini_stat("Melee Rounds", '@TEXT@')
        c4, self.mh_avg_val, self.mh_avg_cap = _make_mini_stat("Avg Hits / Rd", '@ACCENT@')
        for idx, card in enumerate((c1, c2, c3, c4)):
            stats_grid.addWidget(card, idx // 2, idx % 2)
        lay.addLayout(stats_grid)

        hist_card = QFrame()
        hist_card.setObjectName("Card")
        theme.set_style(hist_card,
            f"QFrame#Card {{ background: @INSET_BG@; border: 1px solid @BORDER@; border-radius: 8px; }}"
        )
        hl = QVBoxLayout(hist_card)
        hl.setContentsMargins(12, 10, 12, 10)
        self.histogram_widget = HistogramWidget()
        hl.addWidget(self.histogram_widget)
        lay.addWidget(hist_card)
        lay.addStretch(1)
        scroll.setWidget(page)
        return scroll

    def _build_defense_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(10)

        self.def_taken_pill = widgets.pill("Taken: 0", "warning")
        lay.addLayout(widgets.hbox(widgets.label("Incoming damage & mitigation", "Caption"), None, self.def_taken_pill))

        grid = QGridLayout()
        grid.setSpacing(8)
        d1, self.def_hits_val, self.def_hits_cap = _make_mini_stat("Hits Taken", '@DANGER@')
        d2, self.def_evade_val, self.def_evade_cap = _make_mini_stat("Evades", '@ACCENT@')
        d3, self.def_parry_val, self.def_parry_cap = _make_mini_stat("Parries", '@ACCENT@')
        d4, self.def_block_val, self.def_block_cap = _make_mini_stat("Shield Blocks", '@TEXT@')
        d5, self.def_ambig_val, self.def_ambig_cap = _make_mini_stat("Block / Guard *", '@GOLD@')
        d6, self.def_shadow_val, self.def_shadow_cap = _make_mini_stat("Shadows Absorbed", "@MAGIC_TEXT@")
        for idx, card in enumerate((d1, d2, d3, d4, d5, d6)):
            grid.addWidget(card, idx // 2, idx % 2)
        lay.addLayout(grid)

        self.def_split_lbl = widgets.label("Damage Taken Split: —", "Caption", wrap=True)
        lay.addWidget(self.def_split_lbl)
        self.def_split_bar = DefenseSplitBar()
        lay.addWidget(self.def_split_bar)

        honest_box = QFrame()
        theme.set_style(honest_box,
            "QFrame { background: @WARNING:0.08@; border: 1px solid @WARNING:0.35@; border-radius: 8px; }"
        )
        hbl = QVBoxLayout(honest_box)
        hbl.setContentsMargins(10, 8, 10, 8)
        honest_lbl = widgets.label(
            "* Honest engine attribution: Windower melee reactions 4 & 12 can be either shield block or guard; "
            "ambiguous hits stay in Block / Guard instead of guessing by job.",
            "Caption", wrap=True,
        )
        theme.set_style(honest_lbl, f"color: @GOLD@; background: transparent;")
        hbl.addWidget(honest_lbl)
        lay.addWidget(honest_box)
        lay.addStretch(1)
        scroll.setWidget(page)
        return scroll

    # --- State & Refresh ----------------------------------------------------

    def _snapshot(self) -> dict | None:
        bridge = getattr(self.ctx, "bridge", None)
        store = getattr(bridge, "parser_store", None)
        return store.latest if store is not None else None

    def _samples(self):
        bridge = getattr(self.ctx, "bridge", None)
        store = getattr(bridge, "parser_store", None)
        return store.samples if store is not None else ()

    def _collector_name(self) -> str | None:
        bridge = getattr(self.ctx, "bridge", None)
        return getattr(bridge, "parser_character", None)

    def _on_bridge_update(self, *_args):
        self.refresh()

    def on_shown(self):
        self.refresh()

    def refresh(self):
        self._refresh_collector_picker()
        self._refresh_board_pill()

        snap = self._snapshot()
        collector = self._collector_name()
        has_collector = bool(collector)
        players = list(snap.get("players") or []) if isinstance(snap, dict) else []
        mode = snap.get("mode", "stopped") if isinstance(snap, dict) else "stopped"
        seconds = float(snap.get("active_seconds") or 0) if isinstance(snap, dict) else 0.0

        # Status pill + Start/Pause button
        if not has_collector and snap is None:
            self.status_pill.setText("● Waiting for game")
            widgets.set_tone(self.status_pill, "")
            self.start_pause_btn.setText("Start")
        elif mode == "running":
            self.status_pill.setText(f"● Running · {_fmt_clock(seconds)}")
            widgets.set_tone(self.status_pill, "success")
            self.start_pause_btn.setText("Pause")
        elif mode == "auto_paused":
            label = f"● Ready · {_fmt_clock(seconds)}" if not players else f"● Auto-paused · {_fmt_clock(seconds)}"
            self.status_pill.setText(label)
            widgets.set_tone(self.status_pill, "warning" if players else "accent")
            self.start_pause_btn.setText("Pause" if players else "Pause")
        elif mode == "paused":
            self.status_pill.setText(f"● Paused · {_fmt_clock(seconds)}")
            widgets.set_tone(self.status_pill, "warning")
            self.start_pause_btn.setText("Resume")
        else:
            self.status_pill.setText(f"● Stopped · {_fmt_clock(seconds)}")
            widgets.set_tone(self.status_pill, "")
            self.start_pause_btn.setText("Start")

        self.start_pause_btn.setEnabled(has_collector)
        self.reset_btn.setEnabled(has_collector)
        self.report_btn.setEnabled(has_collector and bool(players))
        self.export_btn.setEnabled(bool(snap and players))
        self.empty_start_btn.setEnabled(has_collector)

        # KPIs + chart
        total_damage = sum(float(r.get("total_damage") or 0) for r in players)
        party_dps = (total_damage / seconds) if seconds > 0 else 0.0
        samples = self._samples()
        peak_sample = max(samples, key=lambda s: s.party_dps) if samples else None

        self.kpi_dps_val.setText(f"{_fmt_int(party_dps)} /s" if players else "—")
        if peak_sample and peak_sample.party_dps > 0:
            self.kpi_dps_cap.setText(f"Peak {_fmt_int(peak_sample.party_dps)}/s at {_fmt_clock(peak_sample.active_seconds)}")
        else:
            self.kpi_dps_cap.setText("Waiting for combat samples" if has_collector else "No active collector")

        self.kpi_dmg_val.setText(_fmt_int(total_damage) if players else "—")
        self.kpi_dmg_cap.setText(
            f"{len(players)} active · companions rolled in" if players else "Pets & trusts roll into owner"
        )

        ranked = sorted(players, key=lambda r: (-float(r.get("total_damage") or 0), int(r.get("id") or 0)))
        if ranked:
            top = ranked[0]
            top_dmg = float(top.get("total_damage") or 0)
            top_share = (top_dmg * 100.0 / total_damage) if total_damage > 0 else 0.0
            hr = _hit_rate(top)
            cr = _crit_rate(top)
            parts = [f"{_fmt_int(top.get('dps') or 0)}/s"]
            if hr is not None:
                parts.append(f"{hr:.1f}% hit")
            if cr is not None:
                parts.append(f"{cr:.1f}% crit")
            self.kpi_top_val.setText(f"{top.get('name', 'Player')}  {top_share:.1f}%")
            self.kpi_top_cap.setText(" · ".join(parts))
        else:
            self.kpi_top_val.setText("—")
            self.kpi_top_cap.setText("Top damage contributor")

        sc_total = sum(float((r.get("damage") or {}).get("skillchains") or 0) for r in players)
        mb_total = sum(float((r.get("damage") or {}).get("magic_bursts") or 0) for r in players)
        sc_mb = sc_total + mb_total
        sc_mb_pct = (sc_mb * 100.0 / total_damage) if total_damage > 0 else 0.0
        self.kpi_sc_val.setText(_fmt_int(sc_mb) if players else "—")
        self.kpi_sc_cap.setText(
            f"SC {_fmt_compact(sc_total)} · MB {_fmt_compact(mb_total)} ({sc_mb_pct:.1f}%)" if players else "SC + MB total"
        )

        top_pairs = [(int(r.get("id") or 0), str(r.get("name") or "Player")) for r in ranked[:3]]
        self.dps_chart.set_data(samples, top_pairs)
        self._legend_names = [pname for _pid, pname in top_pairs]
        self._render_chart_legend()

        # Body empty vs live split
        if not players:
            self.body_stack.setCurrentIndex(0)
            self._displayed_players = []
            return
        self.body_stack.setCurrentIndex(1)
        self._render_table()

    def _render_chart_legend(self) -> None:
        # The fixed line colors are too faint as thin dashes on a light theme, so those use blocks.
        mark = "—" if theme.is_dark() else "■"
        bits = [f'<span style="color:#94A3B8;">{mark}</span> Party']
        for color, name in zip(RANK_LINE_COLORS, self._legend_names):
            bits.append(f'<span style="color:{color};">{mark}</span> {name}')
        self.chart_legend.setTextFormat(Qt.RichText)
        self.chart_legend.setText("   ".join(bits))

    def _refresh_theme(self) -> None:
        if self._legend_names is not None:
            self._render_chart_legend()
        self.dps_chart.update()
        self.buckets_widget.update()
        if hasattr(self, "hits_hist"):
            self.hits_hist.update()
        if hasattr(self, "attempts_hist"):
            self.attempts_hist.update()

    def _refresh_collector_picker(self):
        pref = small_addons.parser_collector(self.ctx.settings.get("parser_collector"))
        bridge = getattr(self.ctx, "bridge", None)
        sessions = bridge.sessions() if bridge is not None and hasattr(bridge, "sessions") else []
        online_names = [str(s.get("character") or "").strip() for s in sessions if s.get("character")]
        names_seen = {}
        for name in online_names + known_characters(self.ctx):
            if name:
                names_seen.setdefault(name.casefold(), name)
        if pref != "auto" and pref not in names_seen:
            names_seen[pref] = pref.title()

        blocked = self.collector_combo.blockSignals(True)
        self.collector_combo.clear()
        collector = self._collector_name()
        auto_label = f"Auto ({collector})" if pref == "auto" and collector else "Auto (first online)"
        self.collector_combo.addItem(auto_label, "auto")
        for cf, display in names_seen.items():
            self.collector_combo.addItem(display, cf)
        idx = self.collector_combo.findData(pref)
        self.collector_combo.setCurrentIndex(max(0, idx))
        self.collector_combo.blockSignals(blocked)

        others = [n for n in online_names if not collector or n.casefold() != collector.casefold()]
        if others:
            self.multibox_note.setText(f"· {', '.join(others)} idle (light multibox)")
            self.multibox_note.show()
        elif collector:
            self.multibox_note.setText("· single collector")
            self.multibox_note.show()
        else:
            self.multibox_note.hide()

    def _refresh_board_pill(self):
        cfg = read_board_settings(self.ctx.settings)
        if not cfg["parser_board_enabled"]:
            self.board_pill.setText("In-game board: Off")
            widgets.set_tone(self.board_pill, "")
            return
        size_lbl = cfg["parser_board_size"].title()
        resolved = resolve_board_look(self.ctx.settings)
        look_lbl = BOARD_LOOKS.get(resolved, resolved)
        self.board_pill.setText(f"In-game board: {size_lbl} · {look_lbl}")
        widgets.set_tone(self.board_pill, "accent")

    def _render_table(self):
        snap = self._snapshot()
        players = list(snap.get("players") or []) if isinstance(snap, dict) else []
        total_damage = sum(float(r.get("total_damage") or 0) for r in players)
        query = self.filter_input.text().strip().casefold()
        if query:
            players = [r for r in players if query in str(r.get("name") or "").casefold()]

        sort_key = self.sort_combo.currentData() or "damage"
        if sort_key == "dps":
            players.sort(key=lambda r: (-float(r.get("dps") or 0), int(r.get("id") or 0)))
        elif sort_key == "hit":
            players.sort(key=lambda r: (-(_hit_rate(r) or -1.0), -float(r.get("total_damage") or 0)))
        elif sort_key == "crit":
            players.sort(key=lambda r: (-(_crit_rate(r) or -1.0), -float(r.get("total_damage") or 0)))
        elif sort_key == "taken":
            players.sort(key=lambda r: (-float((r.get("defense") or {}).get("total_damage") or 0), int(r.get("id") or 0)))
        elif sort_key == "name":
            players.sort(key=lambda r: str(r.get("name") or "").casefold())
        else:
            players.sort(key=lambda r: (-float(r.get("total_damage") or 0), int(r.get("id") or 0)))

        self._displayed_players = players
        leader_dmg = max((float(r.get("total_damage") or 0) for r in players), default=1.0) or 1.0

        blocked = self.player_table.blockSignals(True)
        self.player_table.setRowCount(len(players))
        selected_row_idx = 0
        for row_idx, row in enumerate(players):
            self.player_table.setRowHeight(row_idx, 34)
            pid = int(row.get("id") or 0)
            if pid == self._selected_player_id:
                selected_row_idx = row_idx
            dmg = float(row.get("total_damage") or 0)
            share = (dmg * 100.0 / total_damage) if total_damage > 0 else 0.0
            dps = float(row.get("dps") or 0)
            hr = _hit_rate(row)
            cr = _crit_rate(row)
            hpr = _avg_hits_per_round(row)
            taken = float((row.get("defense") or {}).get("total_damage") or 0)

            # Build stacked segments for SourceMixDelegate
            dmg_map = row.get("damage") or {}
            segs = []
            if dmg > 0:
                for key, _lbl, col in DAMAGE_BUCKETS:
                    v = float(dmg_map.get(key) or 0)
                    if v > 0:
                        segs.append((v / dmg, col))

            def cell(text: str, align=Qt.AlignRight | Qt.AlignVCenter, color: str | None = None, bold: bool = False):
                it = QTableWidgetItem(text)
                it.setTextAlignment(align)
                if color:
                    theme.set_item_color(it, color)
                if bold:
                    f = it.font()
                    f.setBold(True)
                    it.setFont(f)
                return it

            name_col = '@ACCENT@' if row_idx == 0 else '@TEXT@'
            self.player_table.setItem(row_idx, 0, cell(str(row_idx + 1), Qt.AlignCenter, '@MUTED@'))
            self.player_table.setItem(row_idx, 1, cell(str(row.get("name") or "Player"), Qt.AlignLeft | Qt.AlignVCenter, name_col, bold=row_idx == 0))
            mix_item = QTableWidgetItem("")
            mix_item.setData(SourceMixDelegate.ROLE_SEGMENTS, (dmg / leader_dmg, segs))
            self.player_table.setItem(row_idx, 2, mix_item)
            self.player_table.setItem(row_idx, 3, cell(_fmt_int(dmg), bold=True))
            self.player_table.setItem(row_idx, 4, cell(f"{share:.1f}%", color='@MUTED@'))
            self.player_table.setItem(row_idx, 5, cell(_fmt_int(dps), color='@GOLD@', bold=True))
            self.player_table.setItem(row_idx, 6, cell(f"{hr:.1f}%" if hr is not None else "—", color='@TEXT@' if hr is not None else '@FAINT@'))
            self.player_table.setItem(row_idx, 7, cell(f"{cr:.1f}%" if cr is not None else "—", color='@MUTED@' if cr is not None else '@FAINT@'))
            self.player_table.setItem(row_idx, 8, cell(f"{hpr:.2f}×" if hpr is not None else "—", color='@TEXT@' if hpr is not None else '@FAINT@'))
            self.player_table.setItem(row_idx, 9, cell(_fmt_int(taken), color='@DANGER@' if taken > 0 else '@FAINT@'))

        if players:
            self.player_table.selectRow(selected_row_idx)
            self._selected_player_id = int(players[selected_row_idx].get("id") or 0)
        self.player_table.blockSignals(blocked)
        self._render_selected_detail(total_damage)

    def _on_player_selected(self):
        row_idx = self.player_table.currentRow()
        if 0 <= row_idx < len(self._displayed_players):
            self._selected_player_id = int(self._displayed_players[row_idx].get("id") or 0)
            snap = self._snapshot()
            players = list(snap.get("players") or []) if isinstance(snap, dict) else []
            total_damage = sum(float(r.get("total_damage") or 0) for r in players)
            self._render_selected_detail(total_damage)

    def _selected_player(self) -> dict | None:
        if not self._displayed_players:
            return None
        for row in self._displayed_players:
            if int(row.get("id") or 0) == self._selected_player_id:
                return row
        return self._displayed_players[0]

    def _render_selected_detail(self, party_total_damage: float):
        row = self._selected_player()
        if row is None:
            self.detail_name.setText("No player selected")
            self.detail_dps_pill.setText("—")
            return

        dmg = float(row.get("total_damage") or 0)
        share = (dmg * 100.0 / party_total_damage) if party_total_damage > 0 else 0.0
        dps = float(row.get("dps") or 0)
        self.detail_name.setText(str(row.get("name") or "Player"))
        self.detail_dps_pill.setText(f"{_fmt_int(dps)} DPS · {share:.1f}%")

        # Tab 0: Abilities & Sources
        self.buckets_total_lbl.setText(f"Total: {_fmt_int(dmg)}")
        self.buckets_widget.set_buckets(row.get("damage") or {}, dmg)

        abilities = row.get("abilities") or {}
        ws_list = list(abilities.get("weapon_skills") or [])
        sp_list = list(abilities.get("spells") or [])
        self.ws_toggle_btn.setText(f"Weapon Skills ({len(ws_list)})")
        self.spell_toggle_btn.setText(f"Spells ({len(sp_list)})")
        if self._ability_mode == "ws" and not ws_list and sp_list:
            self._ability_mode = "spells"
        elif self._ability_mode == "spells" and not sp_list and ws_list:
            self._ability_mode = "ws"
        self._sync_ability_pills()

        windower_dir = getattr(self.ctx, "windower_dir", "") or ""
        if self._ability_mode == "ws":
            entries = sorted(ws_list, key=lambda e: (-float(e.get("total") or 0), int(e.get("id") or 0)))
            names = _resolve_ws_names(windower_dir)
            prefix = "WS"
        else:
            entries = sorted(sp_list, key=lambda e: (-float(e.get("total") or 0), int(e.get("id") or 0)))
            names = _resolve_spell_names(windower_dir)
            prefix = "Spell"

        self.ability_table.setRowCount(len(entries))
        for i, entry in enumerate(entries):
            self.ability_table.setRowHeight(i, 30)
            eid = int(entry.get("id") or 0)
            ab_name = entry.get("name") or names.get(eid) or f"{prefix} #{eid}"
            etot = float(entry.get("total") or 0)
            eshare = (etot * 100.0 / dmg) if dmg > 0 else 0.0

            def acell(txt: str, align=Qt.AlignRight | Qt.AlignVCenter, color: str | None = None, bold: bool = False):
                it = QTableWidgetItem(txt)
                it.setTextAlignment(align)
                if color:
                    theme.set_item_color(it, color)
                if bold:
                    f = it.font()
                    f.setBold(True)
                    it.setFont(f)
                return it

            avg_color = '@GOLD@' if self._ability_mode == "ws" else '@ACCENT@'
            self.ability_table.setItem(i, 0, acell(ab_name, Qt.AlignLeft | Qt.AlignVCenter, '@TEXT@', bold=True))
            self.ability_table.setItem(i, 1, acell(str(int(entry.get("count") or 0))))
            self.ability_table.setItem(i, 2, acell(_fmt_int(etot), bold=True))
            self.ability_table.setItem(i, 3, acell(_fmt_int(entry.get("average") or 0), color=avg_color, bold=True))
            self.ability_table.setItem(i, 4, acell(_fmt_int(entry.get("min") or 0), color='@MUTED@'))
            self.ability_table.setItem(i, 5, acell(_fmt_int(entry.get("max") or 0), color='@MUTED@'))
            self.ability_table.setItem(i, 6, acell(f"{eshare:.1f}%", color='@MUTED@'))

        ws_count = sum(int(e.get("count") or 0) for e in ws_list)
        sp_count = sum(int(e.get("count") or 0) for e in sp_list)
        hits = int(row.get("hits") or 0)
        misses = int(row.get("misses") or 0)
        crits = int(row.get("crits") or 0)
        rounds = int(row.get("melee_rounds") or 0)
        hr = _hit_rate(row)
        cr = _crit_rate(row)
        hpr = _avg_hits_per_round(row)
        sc_dmg = float((row.get("damage") or {}).get("skillchains") or 0)
        mb_dmg = float((row.get("damage") or {}).get("magic_bursts") or 0)
        summary_bits = []
        if ws_count:
            summary_bits.append(f"{ws_count} WS finishes")
        if sp_count:
            summary_bits.append(f"{sp_count} spell casts")
        if hits or misses:
            summary_bits.append(f"{hits} hits / {misses} misses ({hr:.1f}%)" if hr is not None else f"{hits} hits")
        if crits and cr is not None:
            summary_bits.append(f"{crits} crits ({cr:.1f}%)")
        if rounds:
            summary_bits.append(f"{rounds} melee rounds ({hpr:.2f} avg hits/rd)" if hpr is not None else f"{rounds} melee rounds")
        if sc_dmg > 0:
            summary_bits.append(f"{_fmt_int(sc_dmg)} SC damage")
        if mb_dmg > 0:
            summary_bits.append(f"{_fmt_int(mb_dmg)} MB damage")
        self.quick_summary_lbl.setText("Quick Summary: " + (" · ".join(summary_bits) if summary_bits else "No combat events yet."))

        # Tab 1: Multi-Hit & Acc
        self.mh_hit_val.setText(f"{hr:.1f}%" if hr is not None else "—")
        self.mh_hit_cap.setText(f"{hits} / {hits + misses}" if (hits + misses) else "No swings")
        self.mh_crit_val.setText(f"{cr:.1f}%" if cr is not None else "—")
        self.mh_crit_cap.setText(f"{crits} of hits" if hits else "No hits")
        self.mh_rounds_val.setText(str(rounds))
        self.mh_rounds_cap.setText("Cat. 1 packets")
        self.mh_avg_val.setText(f"{hpr:.2f}×" if hpr is not None else "—")
        self.mh_avg_cap.setText("DA/TA/QA incl.")
        raw_hist = (row.get("melee_hits_per_round") if self._hist_mode == "hits"
                    else row.get("melee_attempts_per_round")) or []
        self.histogram_widget.set_bins(raw_hist, rounds)

        # Tab 2: Defense
        defense = row.get("defense") or {}
        taken_total = float(defense.get("total_damage") or 0)
        d_hits = int(defense.get("hits") or 0)
        d_crits = int(defense.get("crits") or 0)
        d_evades = int(defense.get("evades") or 0)
        d_parries = int(defense.get("parries") or 0)
        d_blocks = int(defense.get("blocks") or 0)
        d_guards = int(defense.get("guards") or 0)
        d_ambig = int(defense.get("blocks_or_guards") or 0)
        d_shadows = int(defense.get("shadows_absorbed") or 0)
        swings_in = d_hits + d_evades + d_parries + d_shadows

        self.def_taken_pill.setText(f"Taken: {_fmt_int(taken_total)}")
        self.def_hits_val.setText(str(d_hits))
        self.def_hits_cap.setText(f"{d_crits} crits ({d_crits * 100.0 / d_hits:.1f}%)" if d_hits else "0 crits")
        self.def_evade_val.setText(str(d_evades))
        self.def_evade_cap.setText(f"{d_evades * 100.0 / swings_in:.1f}% of swings" if swings_in else "—")
        self.def_parry_val.setText(str(d_parries))
        post_evade = max(0, swings_in - d_evades)
        self.def_parry_cap.setText(f"{d_parries * 100.0 / post_evade:.1f}% post-evade" if post_evade else "—")
        self.def_block_val.setText(str(d_blocks + d_guards))
        self.def_block_cap.setText(f"{d_blocks} blk · {d_guards} grd" if d_guards else "Verified block msgs")
        self.def_ambig_val.setText(str(d_ambig))
        self.def_ambig_cap.setText("Reaction 4/12 (ambig.)")
        self.def_shadow_val.setText(str(d_shadows))
        self.def_shadow_cap.setText("Images consumed")

        def_dmg = defense.get("damage") or {}
        if taken_total > 0:
            parts = []
            for key, lbl, _col in DAMAGE_BUCKETS:
                v = float(def_dmg.get(key) or 0)
                if v > 0:
                    parts.append(f"{lbl} {_fmt_int(v)} ({v * 100.0 / taken_total:.0f}%)")
            self.def_split_lbl.setText("Damage Taken Split: " + (" · ".join(parts) if parts else _fmt_int(taken_total)))
        else:
            self.def_split_lbl.setText("Damage Taken Split: No incoming damage recorded.")
        self.def_split_bar.set_damage(def_dmg, taken_total)

    # --- Interactions -------------------------------------------------------

    def _on_detail_tab_changed(self, index: int):
        self.detail_stack.setCurrentIndex(index)

    def _set_ability_mode(self, mode: str):
        self._ability_mode = mode
        self._sync_ability_pills()
        snap = self._snapshot()
        players = list(snap.get("players") or []) if isinstance(snap, dict) else []
        self._render_selected_detail(sum(float(r.get("total_damage") or 0) for r in players))

    def _sync_ability_pills(self):
        is_ws = self._ability_mode == "ws"
        self.ws_toggle_btn.setChecked(is_ws)
        self.spell_toggle_btn.setChecked(not is_ws)
        widgets.set_tone(self.ws_toggle_btn, "gold" if is_ws else "")
        widgets.set_tone(self.spell_toggle_btn, "accent" if not is_ws else "")

    def _set_hist_mode(self, mode: str):
        self._hist_mode = mode
        is_hits = mode == "hits"
        self.hist_hits_btn.setChecked(is_hits)
        self.hist_attempts_btn.setChecked(not is_hits)
        widgets.set_tone(self.hist_hits_btn, "accent" if is_hits else "")
        widgets.set_tone(self.hist_attempts_btn, "accent" if not is_hits else "")
        snap = self._snapshot()
        players = list(snap.get("players") or []) if isinstance(snap, dict) else []
        self._render_selected_detail(sum(float(r.get("total_damage") or 0) for r in players))

    def _on_collector_picked(self, _index: int):
        value = self.collector_combo.currentData() or "auto"
        self.ctx.settings.set("parser_collector", value)
        if hasattr(self.ctx, "sync_small_addons"):
            self.ctx.sync_small_addons()
        self.refresh()
        self.status(f"Combat parser collector set to {'Auto' if value == 'auto' else value}.")

    def _start_parse(self):
        bridge = getattr(self.ctx, "bridge", None)
        if bridge is not None and hasattr(bridge, "parser_command") and bridge.parser_command("start"):
            self.status("Combat parser started.")
        else:
            self.status("No online collector available to start parsing.")

    def _toggle_start_pause(self):
        snap = self._snapshot()
        mode = snap.get("mode", "stopped") if isinstance(snap, dict) else "stopped"
        action = "pause" if mode in ("running", "auto_paused") else "start"
        bridge = getattr(self.ctx, "bridge", None)
        if bridge is not None and hasattr(bridge, "parser_command") and bridge.parser_command(action):
            self.status("Combat parser paused." if action == "pause" else "Combat parser started.")
        else:
            self.status("No online collector available.")

    def _reset_parse(self):
        bridge = getattr(self.ctx, "bridge", None)
        if bridge is not None and hasattr(bridge, "parser_command") and bridge.parser_command("reset"):
            self.status("Combat parse reset.")
        else:
            self.status("No online collector available to reset.")

    def _send_report(self, channel: str):
        """Explicit user click only: sends one summary line via Nova's throttled report path."""
        bridge = getattr(self.ctx, "bridge", None)
        if bridge is not None and hasattr(bridge, "parser_command") and bridge.parser_command("report", channel):
            labels = {"p": "Party (/p)", "l": "Linkshell 1 (/l)", "l2": "Linkshell 2 (/l2)"}
            self.status(f"Sent parse summary to {labels.get(channel, channel)}.")
        else:
            self.status("No online collector available to send report.")

    def _export(self, fmt: str):
        snap = self._snapshot()
        if not isinstance(snap, dict) or not snap.get("players"):
            self.status("Nothing to export yet.")
            return
        if fmt == "discord":
            text = parser_exports.discord_text(snap)
            label = "Discord summary"
        elif fmt == "ffxi":
            text = parser_exports.ffxi_chat_line(snap)
            label = "FFXI chat line"
        elif fmt == "csv":
            text = parser_exports.csv_text(snap)
            label = "CSV spreadsheet"
        elif fmt == "json":
            text = parser_exports.json_v1(snap)
            label = "JSON v1 snapshot"
        else:
            return
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setText(text)
        self.status(f"Copied {label} to clipboard.")

    def _open_board_settings(self):
        win = self.window()
        if hasattr(win, "show_page"):
            win.show_page("addons")
            addons_page = next((p for p in getattr(win, "pages", ()) if getattr(p, "key", "") == "addons"), None)
            if addons_page is not None and hasattr(addons_page, "open_parser_card"):
                addons_page.open_parser_card()
