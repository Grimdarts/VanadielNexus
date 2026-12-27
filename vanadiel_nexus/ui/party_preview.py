"""Live preview widget and TP symbol icons for the redesigned Party Bars card.

Mirrors the addon's Stacked, Wide, and Numbers-only layouts across all seven styles without any game art.
Paints once into a DPR-aware cached QPixmap and never runs a timer while idle.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..core import overlay_look, party_extras, small_addons
from . import theme

_OVERLAY_ART_DIR = Path(__file__).resolve().parents[1] / "resources" / "nexus_overlay" / "art"
_JOB_ART_DIR = _OVERLAY_ART_DIR / "jobs"

_RAW_ART_CACHE: dict[str, QPixmap] = {}
_TINTED_ART_CACHE: dict[tuple[str, int, int, int, int], QPixmap] = {}
_JOB_TILE_CACHE: dict[str, QPixmap] = {}
_SCALED_ICON_CACHE: dict[tuple[str, int, int, int], QPixmap] = {}

PARTY_LAYOUT_LABELS: dict[str, str] = {
    "stacked": "Stacked",
    "wide": "Wide",
    "numbers": "Numbers only",
}

PARTY_STYLE_LABELS: dict[str, str] = {
    "glass": "Nexus Glass",
    "match": "Game Match",
    "crystal": "Aether Crystal",
    "brass": "Forged Brass",
    "rune": "Carved Runestone",
    "tactician": "Vana'diel Tactician",
    "nobox": "No Box",
}

PARTY_TP_SYMBOL_LABELS: dict[str, str] = {
    "auto": "Match the style",
    "hex": "Hexagons",
    "diamond": "Diamonds",
    "gear": "Gears",
    "chevron": "Chevrons",
    "rune": "Runes",
    "bar": "Bars",
}

# Fixed in-game overlay style palettes matching resources/nexus_overlay/overlays.lua & party_view.lua.
_GAME_MATCH_THEME = {
    "id": "match",
    "name": "Game Match",
    "panel": "181B22",
    "header": "242830",
    "edge": "B6BECC",
    "text": "F6F8FF",
    "muted": "B0B8C6",
    "outline": "06080C",
    "track": "2C303A",
    "alpha": 255,
    "light": False,
}

_STYLE_HP_COLORS = {
    "match": "#EC8692",
    "crystal": "#4CE2B8",
    "brass": "#7ECC6C",
    "rune": "#70E0A8",
    "tactician": "#54CC84",
}

_STYLE_MP_COLORS = {
    "match": "#DED072",
    "crystal": "#6CD6FF",
    "brass": "#7EB6E0",
    "rune": "#82DAE8",
}

_STYLE_MARKS = frozenset({"crystal", "brass", "rune", "tactician"})
_PARTY_MATERIALS = {"crystal": "crystal", "brass": "brass", "rune": "runestone"}

_CAST_COLORS = {
    "spell": "#75E8FF",
    "ability": "#8EEE9B",
    "skill": "#FFDA7A",
}
_CAST_PREFIX = {"spell": "· ", "ability": "+ ", "skill": "» "}

# Made-up 6-member party: low HP member (Vexen), TP at 0/490/1000/1450/2120/3000, trust (Mirelle),
# target arrow (Aldric), sub-target arrow (Vexen), buffs & debuffs, and casts (Seraphine & Lyra).
_SAMPLE_MEMBERS = (
    # slot, name, job, hp, hpp, mp, mpp, tp, trust, targeted, subtargeted, cast
    (0, "Aldric",    "DRG", 2418, 95,  612, 68, 2120, False, True,  False, None),
    (1, "Seraphine", "BRD", 1640, 82, 1285, 92,  490, False, False, False, ("spell", "Sentinel's Scherzo", 0.62)),
    (2, "Vexen",     "PLD",  342, 18,  410, 55, 1450, False, False, True,  None),
    (3, "Lyra",      "RDM", 1520, 92,  890, 75, 3000, False, False, False, ("skill", "Savage Blade", 0.72)),
    (4, "Garrick",   "WAR", 1020, 50,    0,  0, 1000, False, False, False, None),
    (5, "Mirelle",   "WHM", 1710, 96,  740, 82,    0, True,  False, False, None),
)

# Stylized sample buffs & debuffs per member: (short glyph, color key, harmful). No game art.
_SAMPLE_BUFFS: tuple[tuple[tuple[str, str, bool], ...], ...] = (
    (
        ("P", "danger", True), ("H", "accent", False), ("Pr", "success", False), ("Sh", "success", False),
        ("Ma", "gold", False), ("Mi", "gold", False), ("Re", "success", False), ("Rf", "accent", False),
        ("Ph", "accent", False), ("St", "accent", False), ("Aq", "success", False), ("Ch", "warning", False),
    ),
    (
        ("H", "accent", False), ("Pr", "success", False), ("Sh", "success", False), ("Ma", "gold", False),
        ("Rf", "accent", False), ("Ph", "accent", False), ("Re", "success", False), ("St", "accent", False),
        ("Aq", "success", False), ("Co", "gold", False),
    ),
    (
        ("Sl", "danger", True), ("Pa", "danger", True), ("Pr", "success", False), ("Sh", "success", False),
        ("Ph", "accent", False), ("Re", "success", False), ("Rf", "accent", False), ("Cr", "gold", False),
        ("St", "accent", False), ("Aq", "success", False), ("Au", "gold", False),
    ),
    (
        ("H", "accent", False), ("Rf", "accent", False), ("Ph", "accent", False), ("Pr", "success", False),
        ("Sh", "success", False), ("En", "warning", False), ("Ga", "gold", False), ("Aq", "success", False),
    ),
    (
        ("P", "danger", True), ("H", "accent", False), ("Pr", "success", False), ("Sh", "success", False),
        ("Be", "warning", False), ("Wa", "gold", False), ("Ma", "gold", False), ("Mi", "gold", False),
        ("Re", "success", False), ("St", "accent", False),
    ),
    (
        ("Pr", "success", False), ("Sh", "success", False), ("Rf", "accent", False), ("Re", "success", False),
    ),
)

_BUFF_ROLE_COLORS = {
    "accent": "#22D3EE",
    "success": "#34D399",
    "gold": "#E0B04A",
    "warning": "#F59E0B",
    "danger": "#FF5C62",
}


def _hex_qcolor(token: str, alpha: int = 255) -> QColor:
    c = QColor("#" + token.lstrip("#"))
    c.setAlpha(max(0, min(255, int(alpha))))
    return c


def _look_color(look: dict, token: str, see_through: int = 0) -> QColor:
    c = QColor("#" + look[token])
    if token in ("panel", "header"):
        c.setAlpha(round(look["alpha"] * (1 - see_through / 100)))
    return c


def _raw_art(filename: str) -> QPixmap:
    pix = _RAW_ART_CACHE.get(filename)
    if pix is not None:
        return pix
    path = _OVERLAY_ART_DIR / filename
    pix = QPixmap(str(path)) if path.is_file() else QPixmap()
    _RAW_ART_CACHE[filename] = pix
    return pix


def _tinted_art(filename: str, color: QColor, alpha: int = 255) -> QPixmap:
    key = (filename, color.red(), color.green(), color.blue(), int(alpha))
    cached = _TINTED_ART_CACHE.get(key)
    if cached is not None:
        return cached
    src = _raw_art(filename)
    if src.isNull():
        return QPixmap()
    out = QPixmap(src.size())
    out.fill(Qt.transparent)
    p = QPainter(out)
    p.drawPixmap(0, 0, src)
    p.setCompositionMode(QPainter.CompositionMode_SourceIn)
    tint = QColor(color.red(), color.green(), color.blue(), max(0, min(255, int(alpha))))
    p.fillRect(out.rect(), tint)
    p.end()
    if len(_TINTED_ART_CACHE) >= 512:
        _TINTED_ART_CACHE.clear()
    _TINTED_ART_CACHE[key] = out
    return out


def _job_tile_pixmap(job: str) -> QPixmap:
    code = (job or "").strip().upper()
    if not code:
        return QPixmap()
    cached = _JOB_TILE_CACHE.get(code)
    if cached is not None:
        return cached
    path = _JOB_ART_DIR / f"{code}.png"
    pix = QPixmap(str(path)) if path.is_file() else QPixmap()
    _JOB_TILE_CACHE[code] = pix
    return pix


def _headpiece_box_colors(tile_theme: dict) -> tuple[QColor, QColor]:
    """Return opaque (fill, border) for a headpiece box matching party_view.lua exactly."""
    edge = QColor("#" + tile_theme["edge"])
    header = QColor("#" + tile_theme["header"])
    if tile_theme.get("light"):
        return header, edge
    text = QColor("#" + tile_theme["text"])
    r = int(header.red() * 0.78 + text.red() * 0.22 + 0.5)
    g = int(header.green() * 0.78 + text.green() * 0.22 + 0.5)
    b = int(header.blue() * 0.78 + text.blue() * 0.22 + 0.5)
    return QColor(r, g, b), edge


def _scaled_icon_pixmap(path: Path, logical_size: float, dpr: float) -> QPixmap:
    """Load and smoothly scale a square icon to physical pixels for crisp high-DPI rendering."""
    try:
        st = path.stat()
    except OSError:
        return QPixmap()
    phys = max(1, round(logical_size * dpr))
    key = (str(path), st.st_mtime_ns, st.st_size, phys)
    cached = _SCALED_ICON_CACHE.get(key)
    if cached is not None:
        return cached
    src = QPixmap(str(path))
    if src.isNull():
        return QPixmap()
    scaled = src.scaled(phys, phys, Qt.KeepAspectRatio, Qt.SmoothTransformation)
    scaled.setDevicePixelRatio(dpr)
    if len(_SCALED_ICON_CACHE) >= 256:
        _SCALED_ICON_CACHE.clear()
    _SCALED_ICON_CACHE[key] = scaled
    return scaled


def _draw_smooth_pixmap(p: QPainter, pix: QPixmap, rect: QRectF, dpr: float) -> None:
    if pix.isNull():
        return
    phys_w = max(1, round(rect.width() * dpr))
    phys_h = max(1, round(rect.height() * dpr))
    if pix.width() != phys_w or pix.height() != phys_h:
        drawn = pix.scaled(phys_w, phys_h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        drawn.setDevicePixelRatio(dpr)
    else:
        drawn = pix
    p.save()
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)
    p.drawPixmap(rect, drawn, QRectF(0.0, 0.0, float(drawn.width()), float(drawn.height())))
    p.restore()


def tp_symbol_icon(symbol: str, *, color: QColor | None = None, size: int = 16) -> QIcon:
    """Small picture icon for the TP symbol dropdown items (uses active theme accent for AA contrast)."""
    fg = color if color is not None else QColor(theme.ACCENT)
    pix = QPixmap(size, size)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setRenderHint(QPainter.SmoothPixmapTransform, True)

    if symbol == "bar":
        gap = 2.0
        bw = (size - 2.0 - 2.0 * gap) / 3.0
        bh = max(4.0, size * 0.38)
        by = (size - bh) / 2.0
        p.setPen(Qt.NoPen)
        for i in range(3):
            col = QColor(fg)
            if i == 2:
                col.setAlpha(115)
            p.setBrush(col)
            p.drawRoundedRect(QRectF(1.0 + i * (bw + gap), by, bw, bh), 1.0, 1.0)
    elif symbol in ("hex", "diamond", "gear", "chevron", "rune"):
        tinted = _tinted_art(f"tp_{symbol}_full.png", fg, 255)
        if not tinted.isNull():
            p.drawPixmap(QRectF(1.0, 1.0, size - 2.0, size - 2.0), tinted,
                         QRectF(0.0, 0.0, float(tinted.width()), float(tinted.height())))
        else:
            p.setPen(Qt.NoPen)
            p.setBrush(fg)
            p.drawEllipse(QRectF(3.0, 3.0, size - 6.0, size - 6.0))
    else:
        # "auto" / Match the style: subtle three-dot triad showing style-matched symbols
        p.setPen(QPen(fg, 1.2))
        p.setBrush(Qt.NoBrush)
        r = size * 0.16
        cy = size / 2.0
        for cx in (size * 0.24, size * 0.50, size * 0.76):
            p.drawEllipse(QPointF(cx, cy), r, r)
    p.end()
    return QIcon(pix)


def resolve_party_style_theme(style: str, layout: str, user_theme: dict) -> dict:
    """Return the effective palette for the given Party Bars style/layout, matching overlays.lua."""
    if layout == "numbers" or style in ("glass", "nobox"):
        return user_theme
    if style == "match":
        return _GAME_MATCH_THEME
    if style == "tactician":
        return overlay_look.themes().get("vanadiel", user_theme)
    mat_key = _PARTY_MATERIALS.get(style)
    if mat_key:
        return overlay_look.MATERIAL_THEMES.get(mat_key, user_theme)
    return user_theme


def _draw_outlined_text(
    p: QPainter, rect: QRectF, flags, text: str, fg: QColor, outline: QColor, outlined: bool,
) -> None:
    if outlined:
        p.setPen(outline)
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            p.drawText(rect.translated(dx, dy), flags, text)
    p.setPen(fg)
    p.drawText(rect, flags, text)


def _draw_scale_grid(p: QPainter, width: int, height: int, fit: float) -> None:
    """Subtle simulated-viewport grid that contracts with `fit` when a large preview is shrunk to fit."""
    if fit >= 0.995:
        return
    step = max(6.0, 28.0 * fit)
    p.save()
    grid_pen = QPen(QColor("#1E324C"), 1.0)
    grid_pen.setCosmetic(True)
    p.setPen(grid_pen)
    cx, cy = width / 2.0, height / 2.0
    x = cx
    while x < width:
        p.drawLine(QPointF(x, 0), QPointF(x, height))
        x += step
    x = cx - step
    while x > 0:
        p.drawLine(QPointF(x, 0), QPointF(x, height))
        x -= step
    y = cy
    while y < height:
        p.drawLine(QPointF(0, y), QPointF(width, y))
        y += step
    y = cy - step
    while y > 0:
        p.drawLine(QPointF(0, y), QPointF(width, y))
        y -= step
    p.restore()


class PartyBarsPreview(QWidget):
    """Live preview for Party Bars across Stacked, Wide, and Numbers-only layouts and all 7 styles.

    Paints once into a cached DPR-aware QPixmap whenever inputs or widget geometry change; zero timers.
    """

    fit_changed = Signal(float)  # emits fit ratio in (0, 1] whenever shrunk-to-fit state changes

    def __init__(self, parent=None):
        super().__init__(parent)
        self.look = overlay_look.themes()["nexus"]
        self.size_pct = 100
        self.see_through = 0
        self.font_family = "Segoe UI"
        self.party_layout = "stacked"
        self.party_style = "glass"
        self.party_snap = True
        self.party_casting = False
        self.party_chat2 = True
        self.party_tp_symbol = "hex"
        self.show_job_icons = False
        self.job_icon_set = "empyrean"
        self.job_icon_tile = True
        self.job_icon_theme: dict | None = None
        self.show_buffs = False
        self.buffs_max = 12
        self.buffs_side = "auto"

        self.fit_ratio = 1.0
        self.shrunk_to_fit = False
        self.paint_builds = 0
        self._cache_key = None
        self._cache_pixmap: QPixmap | None = None

        self.setMinimumSize(260, 190)
        self.setFixedHeight(216)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def set_party(
        self,
        look: dict,
        size_pct: int = 100,
        see_through: int = 0,
        font_family: str = "Segoe UI",
        *,
        layout: str = "stacked",
        style: str = "glass",
        snap: bool = True,
        casting: bool = False,
        chat2: bool = True,
        tp_symbol: str = "hex",
        show_job_icons: bool = False,
        job_icon_set: str = "empyrean",
        job_icon_tile: bool = True,
        job_icon_theme: dict | None = None,
        show_buffs: bool = False,
        buffs_max: int = 12,
        buffs_side: str = "auto",
    ) -> None:
        self.look = look
        self.size_pct = max(35, min(360, int(size_pct)))
        self.see_through = max(0, min(60, int(see_through)))
        self.font_family = font_family or "Segoe UI"
        self.party_layout = layout if layout in small_addons.PARTY_BARS_LAYOUTS else "stacked"
        self.party_style = style if style in small_addons.PARTY_BARS_STYLES else "glass"
        self.party_snap = bool(snap) and self.party_layout != "numbers" and self.party_style != "nobox"
        self.party_casting = bool(casting) and self.party_layout != "numbers"
        self.party_chat2 = bool(chat2)
        self.party_tp_symbol = tp_symbol if tp_symbol in ("hex", "diamond", "gear", "chevron", "rune", "bar") else "hex"
        self.show_job_icons = bool(show_job_icons)
        self.job_icon_set = job_icon_set if job_icon_set in ("artifact", "relic", "empyrean") else "empyrean"
        self.job_icon_tile = bool(job_icon_tile)
        self.job_icon_theme = job_icon_theme if isinstance(job_icon_theme, dict) else None
        self.show_buffs = bool(show_buffs)
        self.buffs_max = max(4, min(32, int(buffs_max)))
        self.buffs_side = buffs_side if buffs_side in ("left", "right", "auto") else "auto"
        self._invalidate_cache()
        self.update()

    def _invalidate_cache(self) -> None:
        self._cache_key = None
        self._cache_pixmap = None

    def resizeEvent(self, event) -> None:
        self._invalidate_cache()
        super().resizeEvent(event)

    def _headpiece_paths_snapshot(self) -> tuple[str | None, ...]:
        if not self.show_job_icons:
            return ()
        out = []
        for row in _SAMPLE_MEMBERS:
            if row[8]:  # trust
                out.append(None)
            else:
                hp = party_extras.headpiece_path(row[2], self.job_icon_set)
                out.append(str(hp) if hp is not None else None)
        return tuple(out)

    def _build_cache_key(self, dpr: float, hp_paths: tuple[str | None, ...]):
        return (
            self.width(),
            self.height(),
            round(dpr, 2),
            self.look.get("id"),
            self.look.get("panel"),
            self.look.get("edge"),
            self.size_pct,
            self.see_through,
            self.font_family,
            self.party_layout,
            self.party_style,
            self.party_snap,
            self.party_casting,
            self.party_chat2,
            self.party_tp_symbol,
            self.show_job_icons,
            self.job_icon_set,
            self.job_icon_tile,
            self.job_icon_theme.get("id") if self.job_icon_theme else None,
            self.show_buffs,
            self.buffs_max,
            self.buffs_side,
            hp_paths,
        )

    def paintEvent(self, _event) -> None:
        w, h = self.width(), self.height()
        if w <= 1 or h <= 1:
            return
        dpr = max(1.0, float(self.devicePixelRatioF() or 1.0))
        hp_paths = self._headpiece_paths_snapshot()
        key = self._build_cache_key(dpr, hp_paths)
        emit_fit: float | None = None
        if self._cache_pixmap is None or self._cache_key != key:
            pix = QPixmap(max(1, round(w * dpr)), max(1, round(h * dpr)))
            pix.setDevicePixelRatio(dpr)
            pix.fill(Qt.transparent)
            painter = QPainter(pix)
            painter.setRenderHint(QPainter.Antialiasing, True)
            painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
            new_fit = self._paint_scene(painter, w, h, dpr, hp_paths)
            painter.end()
            self._cache_pixmap = pix
            self._cache_key = key
            self.paint_builds += 1
            old_fit = self.fit_ratio
            self.fit_ratio = new_fit
            self.shrunk_to_fit = new_fit < 0.995
            if abs(new_fit - old_fit) > 0.005:
                emit_fit = new_fit
        pix = self._cache_pixmap
        if pix is not None:
            out = QPainter(self)
            out.drawPixmap(0, 0, pix)
            out.end()
        if emit_fit is not None:
            self.fit_changed.emit(emit_fit)

    # --- Rendering helpers --------------------------------------------------

    def _paint_scene(
        self, p: QPainter, w: int, h: int, dpr: float, hp_paths: tuple[str | None, ...],
    ) -> float:
        if self.party_layout == "numbers":
            return self._paint_numbers(p, w, h, dpr, hp_paths)
        if self.party_snap:
            return self._paint_snapped(p, w, h, dpr, hp_paths)
        return self._paint_free(p, w, h, dpr, hp_paths)

    def _draw_job_tile(
        self, p: QPainter, job: str, is_trust: bool, hp_path: str | None,
        x: float, y: float, size: float, t: dict, dpr: float,
    ) -> None:
        rect = QRectF(x, y, size, size)
        if is_trust:
            well = _tinted_art("icon_well.png", _hex_qcolor(t["header"]), 255)
            if not well.isNull():
                _draw_smooth_pixmap(p, well, rect, dpr)
            else:
                p.setPen(Qt.NoPen)
                p.setBrush(_hex_qcolor(t["header"]))
                p.drawRoundedRect(rect, 3, 3)
            diam = _tinted_art("tp_diamond_full.png", _hex_qcolor(t["muted"]), 255)
            ds = size * 0.44
            dr = QRectF(x + (size - ds) / 2.0, y + (size - ds) / 2.0, ds, ds)
            if not diam.isNull():
                _draw_smooth_pixmap(p, diam, dr, dpr)
            return

        if hp_path is not None:
            img_rect = rect.adjusted(1.0, 1.0, -1.0, -1.0) if self.job_icon_tile else rect
            hp_pix = _scaled_icon_pixmap(Path(hp_path), min(img_rect.width(), img_rect.height()), dpr)
            if not hp_pix.isNull():
                if self.job_icon_tile:
                    tile_theme = self.job_icon_theme or t
                    fill, edge = _headpiece_box_colors(tile_theme)
                    radius = min(4.0, max(2.0, size * 0.22))
                    p.setPen(Qt.NoPen)
                    p.setBrush(fill)
                    p.drawRoundedRect(rect, radius, radius)
                    p.setPen(QPen(edge, 1.0))
                    p.setBrush(Qt.NoBrush)
                    p.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), radius, radius)
                p.save()
                p.setRenderHint(QPainter.SmoothPixmapTransform, True)
                p.drawPixmap(img_rect, hp_pix, QRectF(0.0, 0.0, float(hp_pix.width()), float(hp_pix.height())))
                p.restore()
                return

        pix = _job_tile_pixmap(job)
        if not pix.isNull():
            _draw_smooth_pixmap(p, pix, rect, dpr)
            return

        p.setPen(QPen(_hex_qcolor(t["edge"]), 1.0))
        p.setBrush(_hex_qcolor(t["header"]))
        p.drawRoundedRect(rect, 2.0, 2.0)
        f = QFont(self.font_family)
        f.setPixelSize(max(6, round(size * 0.45)))
        f.setBold(True)
        p.setFont(f)
        p.setPen(_hex_qcolor(t["text"]))
        p.drawText(rect, Qt.AlignCenter, job[:3])

    def _draw_meter(
        self, p: QPainter, x: float, y: float, w: float, h: float,
        pct: float, fill_col: QColor, danger: bool, style: str, t: dict,
    ) -> None:
        is_light = bool(t.get("light"))
        ink = _hex_qcolor(t["text"] if is_light else t["outline"])
        if style == "nobox" and not danger:
            p.setPen(Qt.NoPen)
            p.setBrush(ink)
            p.drawRect(QRectF(x - 1, y - 1, w + 2, h + 2))
        track_col = QColor("#100C10") if (danger and not is_light) else _hex_qcolor(t["track"])
        p.setPen(Qt.NoPen)
        p.setBrush(track_col)
        p.drawRect(QRectF(x, y, w, h))
        filled = max(0.0, min(w, w * max(0.0, min(1.0, pct / 100.0))))
        if filled > 0:
            p.setBrush(fill_col)
            p.drawRect(QRectF(x, y, filled, h))
            if style in ("match", "brass"):
                p.setBrush(QColor(255, 255, 255, 95))
                p.drawRect(QRectF(x, y, filled, max(1.0, h * 0.35)))
            if danger:
                notch_col = QColor(ink)
                notch_col.setAlpha(210)
                p.setBrush(notch_col)
                notch = 3.0
                while notch < min(filled - 1.0, 15.0):
                    p.drawRect(QRectF(x + notch, y, 1.0, h))
                    notch += 4.0
        if danger:
            p.setPen(QPen(fill_col, 1.0))
            p.setBrush(Qt.NoBrush)
            p.drawRect(QRectF(x - 0.5, y - 0.5, w + 1.0, h + 1.0))

    def _draw_badge(
        self, p: QPainter, x: float, y: float, w: float, h: float,
        face: str, fill: QColor, rim: QColor, dpr: float,
    ) -> None:
        rim_pix = _tinted_art(f"party_{face}_face.png", rim, 255)
        fill_pix = _tinted_art(f"party_{face}_face.png", fill, 255)
        if not rim_pix.isNull() and not fill_pix.isNull():
            _draw_smooth_pixmap(p, rim_pix, QRectF(x, y, w, h), dpr)
            _draw_smooth_pixmap(p, fill_pix, QRectF(x + 1, y + 1, max(1.0, w - 2), max(1.0, h - 2)), dpr)
        else:
            p.setPen(QPen(rim, 1.0))
            p.setBrush(fill)
            p.drawRoundedRect(QRectF(x, y, w, h), 3.0, 3.0)

    def _draw_tp_marks(
        self, p: QPainter, x: float, y: float, s: float, tp: int,
        shape: str, accent: QColor, t: dict, dpr: float,
    ) -> None:
        is_light = bool(t.get("light"))
        gold_mark = QColor("#8B5909" if is_light else "#FFE886")
        orange_mark = QColor("#A44410" if is_light else "#FB9234")
        muted = _hex_qcolor(t["muted"])
        size = max(2.0, 7.0 * s)
        bar_y, bar_h = y + 1.0 * s, max(2.0, 4.0 * s)
        if shape == "bar":
            ink = _hex_qcolor(t["text"] if is_light else t["outline"])
            p.setPen(Qt.NoPen)
            p.setBrush(ink)
            p.drawRect(QRectF(x - 1.0, bar_y - 1.0, 3.0 * (size + 1.0) + 1.0, bar_h + 2.0))
        for slot in range(3):
            amount = tp - 1000 * slot
            sx = x + slot * (size + 1.0)
            tint = (gold_mark if slot == 2 else (orange_mark if slot == 1 else accent)) if amount > 0 else muted
            if tp >= 3000:
                tint = gold_mark
            elif tp >= 2000 and amount >= 1000:
                tint = orange_mark
            if shape == "bar":
                p.setPen(Qt.NoPen)
                p.setBrush(_hex_qcolor(t["track"]))
                p.drawRect(QRectF(sx, bar_y, size, bar_h))
                filled = size * max(0.0, min(1.0, amount / 1000.0))
                if filled > 0:
                    p.setBrush(tint)
                    p.drawRect(QRectF(sx, bar_y, filled, bar_h))
            else:
                state = "empty" if amount <= 0 else ("full" if amount >= 1000 else "part")
                art = _tinted_art(f"tp_{shape}_{state}.png", tint if amount > 0 else muted, 255 if amount > 0 else 185)
                if not art.isNull():
                    _draw_smooth_pixmap(p, art, QRectF(sx, y, size, size), dpr)
                else:
                    p.setPen(Qt.NoPen)
                    p.setBrush(tint if amount > 0 else muted)
                    p.drawEllipse(QRectF(sx, y, size, size))

    def _draw_cast_pill(
        self, p: QPainter, cast: tuple[str, str, float], anchor: float, edge: float,
        top: float, s: float, font_family: str, dpr: float,
    ) -> float:
        kind, name, progress = cast
        label = _CAST_PREFIX[kind] + name
        width = min(96.0 * s, max(54.0 * s, (len(name) * 4.4 + 16.0) * s), max(0.0, anchor - edge))
        if width < 22.0 * s:
            return anchor
        x = anchor - width
        y = top + 3.0 * s
        h = 14.0 * s
        tint = QColor(_CAST_COLORS[kind])
        self._draw_badge(p, x, y, width, h, "cast", QColor("#0D1621"), tint, dpr)
        f = QFont(font_family)
        f.setPixelSize(max(6, round(7.6 * s)))
        f.setBold(True)
        p.setFont(f)
        p.setPen(tint)
        txt = p.fontMetrics().elidedText(label, Qt.ElideRight, max(8, int(width - 8.0 * s)))
        p.drawText(QRectF(x + 4.0 * s, y, width - 8.0 * s, h - 2.0 * s), Qt.AlignVCenter | Qt.AlignLeft, txt)
        p.setPen(Qt.NoPen)
        p.setBrush(tint)
        p.drawRect(QRectF(x + 2.0, y + h - max(1.5, 2.0 * s), max(2.0, (width - 4.0) * progress), max(1.0, 1.3 * s)))
        return x - 4.0 * s

    def _draw_buff_strip(
        self, p: QPainter, buffs: tuple[tuple[str, str, bool], ...],
        anchor: float, edge: float, y: float, size: float, on_left: bool,
        t: dict, font_family: str, dpr: float,
    ) -> None:
        if not buffs:
            return
        step = size + 2.0
        label_w = max(16.0, size + 5.0)
        room = (anchor - edge) if on_left else (edge - anchor)
        if room < size:
            return
        count = max(0, min(self.buffs_max, len(buffs), int(room // step)))
        if count < len(buffs):
            count = max(0, min(count, int((room - label_w) // step)))
        glyph_font = QFont(font_family)
        glyph_font.setPixelSize(max(6, round(size * 0.50)))
        glyph_font.setBold(True)
        cur = anchor
        for glyph, role, harmful in buffs[:count]:
            bx = (cur - size) if on_left else cur
            rect = QRectF(bx, y, size, size)
            rim = QColor("#FF5C62") if harmful else _hex_qcolor(t["panel"])
            well = QColor("#0B1020")
            well.setAlpha(232)
            p.setPen(QPen(rim, 1.0))
            p.setBrush(well)
            p.drawRoundedRect(rect, 2.5, 2.5)
            p.setFont(glyph_font)
            p.setPen(QColor(_BUFF_ROLE_COLORS[role]))
            p.drawText(rect, Qt.AlignCenter, glyph)
            cur = cur - step if on_left else cur + step
        if count < len(buffs):
            rem_room = (cur - edge) if on_left else (edge - cur)
            if rem_room >= label_w - 1.0:
                bx = (cur - label_w) if on_left else cur
                self._draw_badge(p, bx, y, label_w, size, "tp",
                                 _hex_qcolor(t["header"]), _hex_qcolor(t["edge"]), dpr)
                of = QFont(font_family)
                of.setPixelSize(max(6, round(size * 0.58)))
                of.setBold(True)
                p.setFont(of)
                p.setPen(_hex_qcolor(t["text"]))
                p.drawText(QRectF(bx, y, label_w, size), Qt.AlignCenter, f"+{len(buffs) - count}")

    def _draw_panel(
        self, p: QPainter, x: float, y: float, s: float, t: dict, style: str, wide: bool,
        see_through: int, font_family: str, snap: bool, left_edge: float, right_edge: float,
        hp_paths: tuple[str | None, ...], dpr: float,
    ) -> None:
        base_w = (253.0 if style == "tactician" else 247.0) if wide else 148.0
        panel_w = base_w * s
        panel_h = (37.0 + 20.0 * (len(_SAMPLE_MEMBERS) - 1)) * s
        name_x = (28.0 if self.show_job_icons else 9.0) if wide else (13.0 if self.show_job_icons else 6.0)
        overhang = (8.0 * s) if (self.show_job_icons and not wide) else 0.0
        is_light = bool(t.get("light"))
        outlined = style == "nobox"
        outline_col = _hex_qcolor(t["outline"])
        panel_alpha = 255 if snap else round(t["alpha"] * (1 - see_through / 100))
        header_col = _hex_qcolor(t["header"], panel_alpha)
        panel_col = _hex_qcolor(t["panel"], panel_alpha)
        edge_col = _hex_qcolor(t["edge"])
        text_col = _hex_qcolor(t["text"])
        muted_col = _hex_qcolor(t["muted"])

        # Shell
        if style != "nobox":
            radius = 5.0 if style == "glass" else 2.0
            if snap:
                p.setPen(Qt.NoPen)
                p.setBrush(_hex_qcolor(t["panel"], 255))
                p.drawRoundedRect(QRectF(x, y, panel_w, panel_h), radius, radius)
            p.setPen(QPen(edge_col, 1.0))
            p.setBrush(panel_col)
            p.drawRoundedRect(QRectF(x, y, panel_w, panel_h), radius, radius)
            p.setPen(Qt.NoPen)
            p.setBrush(header_col)
            p.drawRect(QRectF(x + 2, y + 2, panel_w - 4, 9.0 * s))
        p.setPen(Qt.NoPen)
        p.setBrush(edge_col)
        p.drawRect(QRectF(x + 2, y + 10.0 * s, panel_w - 4, max(1.0, s)))
        if style in _STYLE_MARKS:
            mark = _tinted_art(f"party_mark_{style}.png", edge_col, 255)
            if not mark.isNull():
                ms = 7.0 * s
                _draw_smooth_pixmap(p, mark, QRectF(x + 4.0 * s, y + 2.0, ms, ms), dpr)
                _draw_smooth_pixmap(p, mark, QRectF(x + panel_w - 11.0 * s, y + 2.0, ms, ms), dpr)
            p.setPen(Qt.NoPen)
            p.setBrush(edge_col)
            p.drawRect(QRectF(x + 3, y + panel_h - 3, panel_w - 6, max(1.0, s)))

        hdr_f = QFont(font_family)
        hdr_f.setPixelSize(max(6, round(7.5 * s)))
        hdr_f.setBold(True)
        p.setFont(hdr_f)
        title = "Party" if style == "match" else "PARTY"
        _draw_outlined_text(
            p, QRectF(x + 13.0 * s, y, 70.0 * s, 10.5 * s),
            Qt.AlignVCenter | Qt.AlignLeft, title, muted_col, outline_col, outlined,
        )
        right = x + panel_w
        header_end = right - (13.0 if style in _STYLE_MARKS else 6.0) * s
        if wide:
            _draw_outlined_text(p, QRectF(right - 122.0 * s, y, 34.0 * s, 10.5 * s),
                                Qt.AlignVCenter | Qt.AlignRight, "HP", muted_col, outline_col, outlined)
            _draw_outlined_text(p, QRectF(right - 78.0 * s, y, 34.0 * s, 10.5 * s),
                                Qt.AlignVCenter | Qt.AlignRight, "MP", muted_col, outline_col, outlined)
            _draw_outlined_text(p, QRectF(header_end - 34.0 * s, y, 34.0 * s, 10.5 * s),
                                Qt.AlignVCenter | Qt.AlignRight, "TP", muted_col, outline_col, outlined)
        else:
            _draw_outlined_text(p, QRectF(header_end - 56.0 * s, y, 56.0 * s, 10.5 * s),
                                Qt.AlignVCenter | Qt.AlignRight, "HP / MP", muted_col, outline_col, outlined)

        danger = QColor("#A62028" if is_light else "#FF5C62")
        low_row = QColor("#F6D0D0" if is_light else "#52161A")
        violet = QColor("#BEA6FF")
        gold = QColor("#FFE886")
        orange = QColor("#FB9234")
        dark_ink = QColor("#16100C")
        tp_accent = QColor("#78F78E") if style == "match" else (gold if t.get("id") == "nexus" else edge_col)
        tp_base = text_col if is_light else outline_col
        tp_back = QColor(
            int(tp_base.red() * 0.8 + tp_accent.red() * 0.2),
            int(tp_base.green() * 0.8 + tp_accent.green() * 0.2),
            int(tp_base.blue() * 0.8 + tp_accent.blue() * 0.2),
        )
        if is_light:
            tp_ink = QColor(
                int(tp_accent.red() * 0.42 + 148),
                int(tp_accent.green() * 0.42 + 148),
                int(tp_accent.blue() * 0.42 + 148),
            )
        else:
            tp_ink = tp_accent

        name_f = QFont(font_family)
        name_f.setPixelSize(max(7, round((10.0 if wide else 9.0) * s)))
        name_f.setBold(True)
        num_f = QFont(font_family)
        num_f.setPixelSize(max(6, round(9.0 * s)))
        num_f.setBold(True)
        small_f = QFont(font_family)
        small_f.setPixelSize(max(6, round(7.6 * s)))
        small_f.setBold(True)

        # Rows
        for idx, (slot, name, job, hp, hpp, mp, mpp, tp, is_trust, targeted, subtargeted, _cast) in enumerate(_SAMPLE_MEMBERS):
            top = y + (11.0 + 20.0 * slot) * s
            row_h = 20.0 * s
            low = hpp <= 25
            if low:
                hp_col = danger
            elif hpp <= 50:
                hp_col = QColor("#995C12" if is_light else "#F9CA58")
            elif style in _STYLE_HP_COLORS:
                hp_col = QColor(_STYLE_HP_COLORS[style])
            else:
                hp_col = QColor("#1D7743" if is_light else "#5CD67C")

            if style != "nobox":
                if low or slot % 2 == 1 or targeted or subtargeted:
                    bg = low_row if low else (QColor("#2C224E") if (subtargeted and not is_light) else header_col)
                    bg = QColor(bg)
                    bg.setAlpha(panel_alpha)
                    p.setPen(Qt.NoPen)
                    p.setBrush(bg)
                    p.drawRect(QRectF(x + 2, top, panel_w - 4, row_h))
                if targeted or subtargeted:
                    p.setPen(QPen(edge_col if targeted else violet, 1.0))
                    p.setBrush(Qt.NoBrush)
                    p.drawRect(QRectF(x + 2.5, top + 0.5, panel_w - 5, row_h - 1.0))

            if slot == 0:
                if wide:
                    p.setPen(Qt.NoPen)
                    p.setBrush(gold)
                    p.drawRect(QRectF(x + 3.0 * s, top + 4.0 * s, 3.0 * s, 12.0 * s))
                else:
                    off = 10.0 if overhang > 0 else 3.0
                    ldr = _tinted_art("party_leader.png", gold, 255)
                    if not ldr.isNull():
                        _draw_smooth_pixmap(p, ldr, QRectF(x + off * s, top + 13.0 * s, 4.5 * s, 4.5 * s), dpr)

            p.setFont(name_f)
            name_rect = (
                QRectF(x + name_x * s, top, 88.0 * s, row_h)
                if wide else QRectF(x + name_x * s, top - 1.0 * s, panel_w - name_x * s - 38.0 * s, 11.5 * s)
            )
            _draw_outlined_text(
                p, name_rect, (Qt.AlignVCenter if wide else Qt.AlignTop) | Qt.AlignLeft,
                name, danger if low else text_col, outline_col, outlined,
            )

            raid = wide and style == "tactician"
            hp_x = (right - 135.0 * s) if (wide and not raid) else (x + name_x * s)
            hp_right = (right - 88.0 * s) if wide else (right - 6.0 * s)
            if raid:
                tr = QColor(_hex_qcolor(t["track"]))
                tr.setAlpha(160)
                p.setPen(Qt.NoPen)
                p.setBrush(tr)
                p.drawRect(QRectF(hp_x, top + 1.0, hp_right - hp_x, 17.0 * s))
                wash = QColor(hp_col)
                wash.setAlpha(54)
                p.setBrush(wash)
                p.drawRect(QRectF(hp_x, top + 1.0, (hp_right - hp_x) * (hpp / 100.0), 17.0 * s))
            self._draw_meter(
                p, hp_x, top + (17.0 if raid else (12.0 if wide else 9.0)) * s,
                hp_right - hp_x, (2.0 if raid else 3.0) * s, hpp, hp_col, low, style, t,
            )
            p.setFont(num_f)
            hp_txt = f"! {hp}" if low else str(hp)
            _draw_outlined_text(
                p, QRectF(hp_right - 48.0 * s, top - 1.0 * s, 48.0 * s, 11.5 * s),
                Qt.AlignVCenter | Qt.AlignRight, hp_txt, danger if low else text_col, outline_col, outlined,
            )

            mp_x = (right - 82.0 * s) if wide else (x + 71.0 * s)
            mp_right = (right - 44.0 * s) if wide else (right - 6.0 * s)
            mp_col = QColor(_STYLE_MP_COLORS[style]) if style in _STYLE_MP_COLORS else QColor("#2661A0" if is_light else "#6EB8F8")
            self._draw_meter(
                p, mp_x, top + (12.0 if wide else 17.0) * s,
                mp_right - mp_x, (3.0 if wide else 2.0) * s, mpp, mp_col, False, style, t,
            )
            p.setFont(num_f if wide else small_f)
            _draw_outlined_text(
                p, QRectF(mp_right - 40.0 * s, top + (-1.0 if wide else 9.0) * s, 40.0 * s, 10.5 * s),
                Qt.AlignVCenter | Qt.AlignRight, str(mp), text_col, outline_col, outlined,
            )

            tx = (right - 33.0 * s) if wide else (x + 44.0 * s)
            ty = top + 12.0 * s
            cx = (right - 21.0 * s) if wide else (x + 28.0 * s)
            badge_y = top + (1.0 if wide else 11.5) * s
            badge_h = (10.0 if wide else 7.5) * s
            tp_col = muted_col
            if tp >= 1000:
                hw = (17.0 if wide else 13.0) * s
                fill = gold if tp >= 3000 else (orange if tp >= 2000 else tp_back)
                rim = gold if tp >= 2000 else tp_ink
                self._draw_badge(p, cx - hw, badge_y, 2.0 * hw, badge_h, "tp", fill, rim, dpr)
                tp_col = dark_ink if tp >= 2000 else tp_ink
            self._draw_tp_marks(p, tx, ty, s, tp, self.party_tp_symbol, tp_accent, t, dpr)
            p.setFont(small_f)
            _draw_outlined_text(
                p, QRectF(cx - 18.0 * s, badge_y - 0.5 * s, 36.0 * s, badge_h + 1.0 * s),
                Qt.AlignCenter, str(tp), tp_col, outline_col, outlined and tp < 1000,
            )

        # Extras pass: helmets, target/subtarget arrows, casting pills, buffs
        left = x - overhang
        arrow_x = left - 16.0 * s
        tile_sz = 16.0 * s
        for idx, (slot, _name, job, _hp, _hpp, _mp, _mpp, _tp, is_trust, targeted, subtargeted, _cast) in enumerate(_SAMPLE_MEMBERS):
            top = y + (11.0 + 20.0 * slot) * s
            jx = (x + 8.0 * s) if wide else left
            jy = top + 2.0 * s
            if self.show_job_icons:
                hp_path = hp_paths[idx] if idx < len(hp_paths) else None
                self._draw_job_tile(p, job, is_trust, hp_path, jx, jy, tile_sz, t, dpr)
            if targeted:
                ptr = _raw_art(f"ptr_{style}.png")
                if not ptr.isNull():
                    _draw_smooth_pixmap(p, ptr, QRectF(arrow_x + 1.0 * s, top + 3.0 * s, 14.0 * s, 14.0 * s), dpr)
                if self.show_job_icons or style == "nobox":
                    fr = _tinted_art("party_target_frame.png", edge_col, 255)
                    if not fr.isNull():
                        _draw_smooth_pixmap(p, fr, QRectF(jx, jy, tile_sz, tile_sz), dpr)
            if subtargeted:
                ptr = _raw_art("ptr_sub.png")
                if not ptr.isNull():
                    _draw_smooth_pixmap(p, ptr, QRectF(arrow_x + 1.0 * s, top + 3.0 * s, 14.0 * s, 14.0 * s), dpr)
                if self.show_job_icons or style == "nobox":
                    fr = _tinted_art("party_sub_frame.png", violet, 255)
                    if not fr.isNull():
                        _draw_smooth_pixmap(p, fr, QRectF(jx, jy, tile_sz, tile_sz), dpr)

        if not self.party_casting and not self.show_buffs:
            return

        attach = arrow_x - 4.0 * s
        right_start = x + panel_w + 4.0 * s
        starts: list[float] = []
        for idx, (slot, *_rest, cast) in enumerate(_SAMPLE_MEMBERS):
            top = y + (11.0 + 20.0 * slot) * s
            if self.party_casting and cast is not None:
                starts.append(self._draw_cast_pill(p, cast, attach, 4.0, top, s, font_family, dpr))
            else:
                starts.append(attach)

        if self.show_buffs:
            bsize = max(8.0, 14.0 * s)
            for idx, (slot, *_rest, cast) in enumerate(_SAMPLE_MEMBERS):
                top = y + (11.0 + 20.0 * slot) * s
                has_cast = self.party_casting and cast is not None
                on_left = snap or has_cast or self.buffs_side == "left" or (
                    self.buffs_side == "auto" and (attach - left_edge) >= (right_edge - right_start)
                )
                self._draw_buff_strip(
                    p, _SAMPLE_BUFFS[idx],
                    starts[idx] if on_left else right_start,
                    left_edge if on_left else right_edge,
                    top + 3.0 * s, bsize, on_left, t, font_family, dpr,
                )

    def _paint_snapped(
        self, p: QPainter, w: int, h: int, dpr: float, hp_paths: tuple[str | None, ...],
    ) -> float:
        wide = self.party_layout == "wide"
        t = resolve_party_style_theme(self.party_style, self.party_layout, self.look)
        scene_w = 480.0 if wide else 390.0
        scene_h = 202.0
        fit = min(1.0, (w - 8.0) / scene_w, (h - 8.0) / scene_h)
        ox = (w - scene_w * fit) / 2.0
        oy = (h - scene_h * fit) / 2.0

        p.save()
        p.translate(ox, oy)
        p.scale(fit, fit)

        # Plain schematic game corner backdrop (no game art)
        corner_r = QRectF(2.0, 2.0, scene_w - 4.0, scene_h - 4.0)
        p.setPen(QPen(QColor("#1F334D"), 1.0))
        p.setBrush(QColor("#0B1524"))
        p.drawRoundedRect(corner_r, 6.0, 6.0)

        # Schematic Chat Window 2 on the left
        chat2_w = 72.0
        chat2_r = QRectF(8.0, 36.0, chat2_w, scene_h - 46.0)
        if self.party_chat2:
            p.setPen(QPen(QColor("#3E5673"), 1.0))
            p.setBrush(QColor("#111D2E"))
            p.drawRoundedRect(chat2_r, 4.0, 4.0)
            guide = QPen(QColor("#22D3EE"), 1.0, Qt.DotLine)
            p.setPen(guide)
            p.drawLine(QPointF(chat2_r.right() + 4.0, 28.0), QPointF(chat2_r.right() + 4.0, scene_h - 10.0))
        else:
            p.setPen(QPen(QColor("#2A3B52"), 1.0, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(chat2_r, 4.0, 4.0)

        cf = QFont("Segoe UI")
        cf.setPixelSize(9)
        cf.setBold(True)
        p.setFont(cf)
        p.setPen(QColor("#9AA6BF" if self.party_chat2 else "#5D6B82"))
        p.drawText(chat2_r.adjusted(6, 4, -4, -4), Qt.AlignTop | Qt.AlignLeft,
                   "Chat 2" if self.party_chat2 else "Chat 2\n(closed)")
        if self.party_chat2:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#22344D"))
            for row_i in range(4):
                ly = chat2_r.top() + 24.0 + row_i * 12.0
                p.drawRoundedRect(QRectF(chat2_r.left() + 6.0, ly, chat2_w - 14.0 - (row_i % 2) * 12.0, 4.0), 2, 2)

        # Panel anchored at bottom-right of schematic corner (matches sw-15, sh-15)
        base_w = (253.0 if self.party_style == "tactician" else 247.0) if wide else 148.0
        panel_h = 137.0
        px = scene_w - 12.0 - base_w
        py = scene_h - 12.0 - panel_h

        # Plain schematic Target box above party panel
        tgt_w = min(112.0, base_w - 12.0)
        tgt_r = QRectF(px + base_w - tgt_w, py - 32.0, tgt_w, 26.0)
        p.setPen(QPen(QColor("#3E5673"), 1.0))
        p.setBrush(QColor("#142134"))
        p.drawRoundedRect(tgt_r, 3.0, 3.0)
        p.setFont(cf)
        p.setPen(QColor("#9AA6BF"))
        p.drawText(tgt_r.adjusted(6, 2, -6, -10), Qt.AlignVCenter | Qt.AlignLeft, "Target")
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#2A3B52"))
        p.drawRoundedRect(QRectF(tgt_r.left() + 6, tgt_r.bottom() - 8, tgt_r.width() - 12, 4), 2, 2)
        p.setBrush(QColor("#F96C70"))
        p.drawRoundedRect(QRectF(tgt_r.left() + 6, tgt_r.bottom() - 8, (tgt_r.width() - 12) * 0.62, 4), 2, 2)

        left_edge = (chat2_r.right() + 6.0) if self.party_chat2 else 6.0
        self._draw_panel(
            p, px, py, 1.0, t, self.party_style, wide, 0, "Segoe UI", True,
            left_edge, scene_w - 4.0, hp_paths, dpr,
        )
        p.restore()
        # Snapped preview always matches the game's fixed list scale; never report as user-size shrunk.
        return 1.0

    def _paint_free(
        self, p: QPainter, w: int, h: int, dpr: float, hp_paths: tuple[str | None, ...],
    ) -> float:
        wide = self.party_layout == "wide"
        t = resolve_party_style_theme(self.party_style, self.party_layout, self.look)
        s = self.size_pct / 100.0
        base_w = (253.0 if self.party_style == "tactician" else 247.0) if wide else 148.0
        panel_w = base_w * s
        panel_h = 137.0 * s
        overhang = (8.0 * s) if (self.show_job_icons and not wide) else 0.0
        left_extra = overhang + 20.0 * s + (98.0 * s if self.party_casting else 0.0)
        buff_gutter = (116.0 * s) if self.show_buffs else 0.0
        right_extra = 0.0
        if self.show_buffs:
            if self.buffs_side == "right":
                right_extra = buff_gutter
            elif self.buffs_side == "left":
                left_extra += buff_gutter
            else:
                left_extra += buff_gutter
                right_extra = buff_gutter * 0.28

        nat_w = panel_w + left_extra + right_extra + 16.0
        nat_h = panel_h + 16.0
        fit = min(1.0, max(0.15, (w - 8.0) / nat_w), max(0.15, (h - 8.0) / nat_h))
        _draw_scale_grid(p, w, h, fit)

        p.save()
        ox = (w - nat_w * fit) / 2.0
        oy = (h - nat_h * fit) / 2.0
        p.translate(ox, oy)
        p.scale(fit, fit)

        px = 8.0 + left_extra
        py = 8.0
        self._draw_panel(
            p, px, py, s, t, self.party_style, wide, self.see_through, self.font_family, False,
            4.0, nat_w - 4.0, hp_paths, dpr,
        )
        p.restore()
        return fit

    def _paint_numbers(
        self, p: QPainter, w: int, h: int, dpr: float, hp_paths: tuple[str | None, ...],
    ) -> float:
        t = self.look
        s = self.size_pct / 100.0
        # Numbers only caps at 100% over the native party list in game, while still responding to <100% & scaling preview
        eff_s = min(1.0, s) if s <= 1.0 else s
        base_w = 186.0 * eff_s
        base_h = 148.0 * eff_s
        buff_gutter = (116.0 * eff_s) if self.show_buffs else 0.0
        left_extra = buff_gutter if (self.show_buffs and self.buffs_side != "right") else 0.0
        right_extra = (
            buff_gutter if (self.show_buffs and self.buffs_side == "right")
            else (buff_gutter * 0.28 if (self.show_buffs and self.buffs_side == "auto") else 0.0)
        )
        nat_w = base_w + left_extra + right_extra + 16.0
        nat_h = base_h + 16.0
        fit = min(1.0, max(0.15, (w - 8.0) / nat_w), max(0.15, (h - 8.0) / nat_h))
        _draw_scale_grid(p, w, h, fit)

        p.save()
        ox = (w - nat_w * fit) / 2.0
        oy = (h - nat_h * fit) / 2.0
        p.translate(ox, oy)
        p.scale(fit, fit)

        box = QRectF(8.0 + left_extra, 8.0, base_w, base_h)
        p.setPen(QPen(_hex_qcolor(t["edge"]), 1.0))
        p.setBrush(_look_color(_GAME_MATCH_THEME, "panel", self.see_through))
        p.drawRoundedRect(box, 5.0, 5.0)

        hdr_f = QFont(self.font_family)
        hdr_f.setPixelSize(max(7, round(9.0 * eff_s)))
        hdr_f.setBold(True)
        hdr_f.setItalic(True)
        p.setFont(hdr_f)
        p.setPen(QColor("#73A6D5"))
        p.drawText(QRectF(box.left() + 8 * eff_s, box.top() + 3 * eff_s, box.width() - 16 * eff_s, 15 * eff_s),
                   Qt.AlignVCenter | Qt.AlignRight, "62%")
        p.setPen(_hex_qcolor(t["muted"]))
        p.drawText(QRectF(box.left() + 8 * eff_s, box.top() + 3 * eff_s, box.width() * 0.65, 15 * eff_s),
                   Qt.AlignVCenter | Qt.AlignLeft, "Game Party List")

        row_top = box.top() + 19.0 * eff_s
        row_h = (box.bottom() - row_top - 4.0 * eff_s) / len(_SAMPLE_MEMBERS)
        name_f = QFont(self.font_family)
        name_f.setPixelSize(max(7, round(9.5 * eff_s)))
        tp_f = QFont(self.font_family)
        tp_f.setPixelSize(max(7, round(9.0 * eff_s)))
        tp_f.setBold(True)
        tp_f.setItalic(True)
        tile_sz = max(9.0, min(row_h - 3.0, 14.0 * eff_s))
        name_off = (tile_sz + 4.0 * eff_s) if self.show_job_icons else 0.0
        outline_col = _hex_qcolor(t["outline"])

        for idx, (slot, name, job, _hp, hpp, _mp, _mpp, tp, is_trust, _tgt, _sub, _cast) in enumerate(_SAMPLE_MEMBERS):
            ry = row_top + slot * row_h
            ty = ry + (row_h - tile_sz) / 2.0
            if self.show_job_icons:
                hp_path = hp_paths[idx] if idx < len(hp_paths) else None
                self._draw_job_tile(p, job, is_trust, hp_path, box.left() + 6.0 * eff_s, ty, tile_sz, t, dpr)
            p.setFont(name_f)
            p.setPen(QColor("#FF5C62" if hpp <= 25 else "#F6F8FF"))
            nx = box.left() + 8.0 * eff_s + name_off
            nw = max(36.0 * eff_s, 54.0 * eff_s)
            p.drawText(QRectF(nx, ry, nw, row_h), Qt.AlignVCenter | Qt.AlignLeft, name)
            bx = nx + nw + 3.0 * eff_s
            bw = max(20.0 * eff_s, box.right() - 42.0 * eff_s - bx)
            bh = max(3.0, row_h * 0.28)
            p.setPen(Qt.NoPen)
            p.setBrush(_hex_qcolor(_GAME_MATCH_THEME["track"]))
            p.drawRoundedRect(QRectF(bx, ry + (row_h - bh) / 2.0, bw, bh), 1.5, 1.5)
            p.setBrush(QColor("#FF5C62" if hpp <= 25 else "#34D399"))
            p.drawRoundedRect(QRectF(bx, ry + (row_h - bh) / 2.0, bw * (hpp / 100.0), bh), 1.5, 1.5)
            tp_r = QRectF(box.right() - 40.0 * eff_s, ry, 34.0 * eff_s, row_h)
            p.setFont(tp_f)
            _draw_outlined_text(
                p, tp_r, Qt.AlignVCenter | Qt.AlignRight, str(tp),
                QColor("#34D399" if tp >= 1000 else "#F6F8FF"), outline_col, True,
            )
            if self.show_buffs:
                on_left = self.buffs_side != "right"
                self._draw_buff_strip(
                    p, _SAMPLE_BUFFS[idx],
                    (box.left() - 4.0) if on_left else (box.right() + 4.0),
                    4.0 if on_left else (nat_w - 4.0),
                    ty, tile_sz, on_left, t, self.font_family, dpr,
                )

        p.restore()
        return fit
