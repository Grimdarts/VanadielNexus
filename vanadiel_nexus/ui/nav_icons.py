"""Sidebar tab icons: our own line drawings (approved by the owner, 2026-11-30), rendered from SVG.

Each icon is drawn in a 24x24 box: stroke in the icon colour, width 1.7, round caps and joins, no fill. The chain
is the exception: two filled link bands, outlined in the colour *behind* the icon (the "halo"), so the gap where
one link passes over the other shows the row background. The art is original; the drawing script and mockups are
in Archive/Screenshots/Sidebar-Icons-2026-11-30 (sidebar_mock.py, sidebar-mock-5.png).
"""
from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

from . import theme


def _link(transform: str, clip: str = "") -> str:
    """One chain link: a 15x9.6 capsule with a 1.8-wide band, rotated about its centre."""
    path = (f'<path transform="{transform}" d="M{{x}} {{y}}h5.4a4.8 4.8 0 0 1 0 9.6h-5.4a4.8 4.8 0 0 1 0 -9.6z '
            f'M{{x}} {{yi}}h5.4a3 3 0 0 1 0 6h-5.4a3 3 0 0 1 0 -6z" fill="currentColor" stroke="{{halo}}" '
            f'fill-rule="evenodd"/>')
    return f'<g clip-path="url(#{clip})">{path}</g>' if clip else path


# Two-link chain (owner: "go with the two link"). The second link is drawn over the first, then the first is
# drawn again inside a small circle at the lower-right crossing, so each link passes in front once. The circle
# comes from the crossing maths in sidebar_mock.py (chain(halo, 2)); it is fixed, so the numbers are pasted here.
_LINK_A = _link("rotate(-36 9.3 14.7)").format(x=6.6, y=9.9, yi=11.7, halo="{halo}")
_LINK_B = _link("rotate(-54 14.7 9.3)").format(x=12, y=4.5, yi=6.3, halo="{halo}")
_LINK_A_FRONT = _link("rotate(-36 9.3 14.7)", "chainfront").format(x=6.6, y=9.9, yi=11.7, halo="{halo}")
_CHAIN_DEFS = '<clipPath id="chainfront"><circle cx="15.39" cy="14.37" r="2.34"/></clipPath>'
_CHAIN = f'<g stroke-width="0.6">{_LINK_A}{_LINK_B}{_LINK_A_FRONT}</g>'

ICONS = {
    # JSE & PREMA: crossed swords
    "swords": '<path d="M4 4l11 11M13 17l4-4M16 16l3 3"/><path d="M20 4L9 15M11 17l-4-4M8 16l-3 3"/>',
    # Inventory: treasure chest
    "chest": ('<path d="M3 11V9a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4v2"/><rect x="3" y="11" width="18" height="9" rx="1.5"/>'
              '<rect x="10.5" y="9.5" width="3" height="4" rx="0.8"/>'),
    # Wishlist: scroll with a check mark
    "scroll": ('<path d="M7 4h11a2 2 0 0 1 2 2v1h-3"/><path d="M17 6v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-1h10v1"/>'
               '<path d="M7 4a2 2 0 0 0-2 2v11"/><path d="M8 11l2 2 4-4"/>'),
    # Sets: armour chest piece
    "armor": ('<path d="M8 3l-4 3 2 5v10h12V11l2-5-4-3"/><path d="M8 3a4 4 0 0 0 8 0"/>'
              '<path d="M12 7v14M6 15h12"/>'),
    # Guide Upgrades: open book with an up arrow
    "bookup": ('<path d="M12 10c-2-1.3-5-1.7-8-1.3V20c3-.4 6 0 8 1.3"/>'
               '<path d="M12 10c2-1.3 5-1.7 8-1.3V20c-3-.4-6 0-8 1.3z"/><path d="M12 7V2.5M9.5 5L12 2.5 14.5 5"/>'),
    # Skillchain Calculator: two-link chain (filled; needs the halo colour)
    "chain": _CHAIN,
    # Combat Parser: three vertical bar-chart columns on a baseline
    "chart": '<path d="M4 20h16"/><rect x="5.5" y="12" width="3" height="8" rx="0.8"/><rect x="10.5" y="5" width="3" height="15" rx="0.8"/><rect x="15.5" y="9" width="3" height="11" rx="0.8"/>',
    # World Map: folded map, dotted trail, X
    "map": ('<path d="M3 6l6-2 6 2 6-2v14l-6 2-6-2-6 2z"/>'
            '<path d="M6 17c1-3 3-4 5-3s3 0 4-3" stroke-dasharray="1.6 1.8"/><path d="M15.5 6.5l3 3M18.5 6.5l-3 3"/>'),
    # Addons: plug
    "plug": '<path d="M9 3v4M15 3v4"/><path d="M6 7h12v3a6 6 0 0 1-12 0z"/><path d="M12 16v5"/>',
    # Addon panel: two controls inside a card
    "panel": ('<rect x="3" y="4" width="18" height="16" rx="2"/>'
              '<path d="M7 9h3m4 0h3M7 15h5m4 0h1"/><circle cx="12" cy="9" r="2"/><circle cx="14" cy="15" r="2"/>'),
    # Layout: two overlapping windows
    "layout": ('<rect x="3" y="8" width="12" height="12" rx="1.5"/>'
               '<path d="M9 8V4.5A1.5 1.5 0 0 1 10.5 3h9A1.5 1.5 0 0 1 21 4.5v9a1.5 1.5 0 0 1-1.5 1.5H15"/>'),
    # Hotkeys: keycap with the letter H
    "keyh": ('<rect x="3" y="3" width="18" height="18" rx="3.5"/><path d="M5.5 17.5h13"/>'
             '<path d="M9.5 7v8M14.5 7v8M9.5 11h5"/>'),
    # G13 Controls: the letters G13, drawn as strokes so they don't depend on an installed font
    "g13": ('<path d="M8.4 8.2A3.2 4.6 0 1 0 9.4 12.4H7.1"/><path d="M11.2 9l1.9-1.7V16.6"/>'
            '<path d="M15.4 7.4h4.5l-2.7 3.7c1.9-.2 3 1 3 2.7 0 1.7-1.3 2.9-3 2.9-1 0-1.9-.4-2.4-1.1"/>'),
    # Settings: gear
    "gear": ('<circle cx="12" cy="12" r="3"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1'
             'M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/><circle cx="12" cy="12" r="6.5"/>'),
}


def svg(name: str, color: str, halo: str, path: str = "") -> str:
    """The full SVG document for one icon in one colour; halo is the colour behind it (used by the chain).
    `path` draws this checked path data instead of a named icon (addon pages bring their own)."""
    body = (f'<path d="{path}"/>' if path else ICONS[name]).replace("{halo}", halo)
    defs = f"<defs>{_CHAIN_DEFS}</defs>" if name == "chain" and not path else ""
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">{defs}'
            f'<g fill="none" stroke="{color}" color="{color}" stroke-width="1.7" stroke-linecap="round" '
            f'stroke-linejoin="round">{body}</g></svg>')


def pixmap(name: str, color: str, size: int, ratio: float = 1.0, halo: str | None = None,
           path: str = "") -> QPixmap:
    """Render one icon to a transparent size x size pixmap, sharp at the given device pixel ratio."""
    if halo is None:
        halo = theme.ICON_FALLBACK_HALO
    renderer = QSvgRenderer(QByteArray(svg(name, color, halo, path).encode()))
    pm = QPixmap(round(size * ratio), round(size * ratio))
    pm.fill(Qt.transparent)
    painter = QPainter(pm)
    painter.setRenderHint(QPainter.Antialiasing)
    renderer.render(painter, QRectF(0, 0, pm.width(), pm.height()))
    painter.end()
    pm.setDevicePixelRatio(ratio)
    return pm
