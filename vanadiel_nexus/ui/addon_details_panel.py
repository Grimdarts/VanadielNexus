"""Windower Addons S60 Option C widgets: chip/name table delegates, legend footer, and Sets-style details panel."""
import os
import time

from PySide6.QtCore import QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea,
    QSizePolicy, QStackedWidget, QStyle, QStyleOptionViewItem, QStyledItemDelegate, QTabBar,
    QVBoxLayout, QWidget,
)

from ..core import addon_commands, addon_replacements, windower
from . import theme, widgets
from .addon_bar import known_characters
from .addon_settings_dialog import AddonSettingsEditorWidget

LEGEND_TEXT = "Manual //lua changes aren't visible"


def format_clock(ts: float | None) -> str:
    """Format a wall-clock epoch timestamp as HH:MM, or '' when missing."""
    if ts is None:
        return ""
    try:
        return time.strftime("%H:%M", time.localtime(float(ts)))
    except (ValueError, OSError, OverflowError):
        return ""


def short_folder_path(folder: str, windower_dir: str = "") -> str:
    """Display-friendly tail of an addon/plugin folder without exposing home paths."""
    if not folder:
        return "—"
    norm = os.path.normpath(folder)
    if windower_dir:
        try:
            rel = os.path.relpath(norm, os.path.normpath(windower_dir))
            if rel and not rel.startswith(".."):
                return "…\\" + rel.replace("/", "\\")
        except ValueError:
            pass
    parts = [p for p in norm.replace("/", "\\").split("\\") if p]
    if len(parts) >= 2:
        return "…\\" + "\\".join(parts[-2:])
    return parts[-1] if parts else "—"


def relative_settings_path(settings_file: str, folder: str = "") -> str:
    """Display-friendly settings path (e.g. data/settings.xml)."""
    if not settings_file:
        return "None yet"
    if folder:
        try:
            rel = os.path.relpath(settings_file, folder)
            if rel and not rel.startswith(".."):
                return rel.replace("\\", "/")
        except ValueError:
            pass
    return os.path.basename(settings_file)


def session_list_for_bridge(bridge) -> list[dict]:
    """Read online session info from a real GameBridge or minimal test double."""
    if bridge is None:
        return []
    if hasattr(bridge, "addon_session_info"):
        return list(bridge.addon_session_info() or [])
    rows = []
    if hasattr(bridge, "sessions"):
        for s in bridge.sessions() or ():
            char = str(s.get("character") or "").strip()
            if not char:
                continue
            rows.append({
                "session_id": s.get("session_id"),
                "character": char,
                "server": s.get("server"),
                "connected_at": s.get("connected_at"),
                "addon_state": dict(s.get("addon_state") or {}),
                "active": bool(s.get("active")),
            })
    if not rows and getattr(bridge, "connected", False):
        state = getattr(bridge, "state", None) or {}
        char = str(state.get("player_name") or "").strip()
        if char:
            rows.append({
                "session_id": None,
                "character": char,
                "server": state.get("server"),
                "connected_at": None,
                "addon_state": {},
                "active": True,
            })
    return rows


def character_loaded_entries(
    row: dict,
    sessions: list[dict],
    known_chars: list[str],
    store=None,
) -> list[dict]:
    """Build unified per-character rows (online first in session order, then offline alphabetically)."""
    name_lower = str(row.get("name") or "").lower()
    kind = row.get("kind") or "addons"
    is_addon = kind == "addons"
    is_nexus_bridge = is_addon and name_lower == windower.ADDON_NAME.lower()
    autoload = bool(row.get("autoload"))
    addon_key = f"windower.{name_lower}"

    entries = []
    seen = set()

    for s in sessions or ():
        char = str(s.get("character") or "").strip()
        if not char:
            continue
        cf = char.casefold()
        if cf in seen:
            continue
        seen.add(cf)

        addon_state = s.get("addon_state") or {}
        connected_at = s.get("connected_at")
        if is_nexus_bridge:
            checked = True
        elif store is not None and hasattr(store, "enabled"):
            checked = bool(store.enabled(addon_key, char, autoload))
        else:
            checked = autoload

        if is_nexus_bridge:
            hm = format_clock(connected_at)
            status = "confirmed"
            chip_kind = "live"
            ts = connected_at
            label = f"● Confirmed · {hm}" if hm else "● Confirmed"
        elif is_addon and name_lower in addon_state:
            raw = addon_state[name_lower]
            on, ts = raw if isinstance(raw, tuple) else (bool(raw), None)
            hm = format_clock(ts)
            if on:
                status = "nexus"
                chip_kind = "live"
                label = f"● By Nexus · {hm}" if hm else "● By Nexus"
            else:
                status = "nexus_off"
                chip_kind = None
                label = f"— Off (Nexus) · {hm}" if hm else "— Off (Nexus)"
        elif autoload:
            hm = format_clock(connected_at)
            status = "startup"
            chip_kind = "startup"
            ts = connected_at
            label = f"○ At startup · {hm}" if hm else "○ At startup"
        else:
            status = "off"
            chip_kind = None
            ts = None
            label = "Not tracked"

        entries.append({
            "character": char,
            "online": True,
            "server": s.get("server"),
            "checked": checked,
            "status": status,
            "label": label,
            "chip_kind": chip_kind,
            "timestamp": ts,
            "locked": is_nexus_bridge,
        })

    offline = []
    for char in known_chars or ():
        clean = str(char or "").strip()
        if not clean or clean.casefold() in seen:
            continue
        seen.add(clean.casefold())
        offline.append(clean)
    offline.sort(key=str.casefold)

    for char in offline:
        if is_nexus_bridge:
            checked = True
        elif store is not None and hasattr(store, "enabled"):
            checked = bool(store.enabled(addon_key, char, autoload))
        else:
            checked = autoload
        entries.append({
            "character": char,
            "online": False,
            "server": None,
            "checked": checked,
            "status": "offline",
            "label": "Offline",
            "chip_kind": None,
            "timestamp": None,
            "locked": is_nexus_bridge,
        })

    return entries


def table_chips(row: dict, sessions: list[dict]) -> list[tuple[str, str]]:
    """Return [(character_name, 'live' | 'startup'), ...] for online characters to draw in the Loaded column."""
    entries = character_loaded_entries(row, sessions, (), store=None)
    return [(e["character"], e["chip_kind"]) for e in entries if e["online"] and e["chip_kind"] in ("live", "startup")]


def chips_display_text(chips: list[tuple[str, str]]) -> str:
    if not chips:
        return "—"
    return "  ".join(f"{'●' if kind == 'live' else '○'} {name}" for name, kind in chips)


def chips_tooltip(row: dict, sessions: list[dict]) -> str:
    entries = [e for e in character_loaded_entries(row, sessions, (), store=None) if e["online"]]
    if not entries:
        return f"No characters online. {LEGEND_TEXT}."
    lines = []
    for e in entries:
        lines.append(f"{e['character']}: {e['label']}")
    lines.append(f"{LEGEND_TEXT}.")
    return "\n".join(lines)


# --- Table Delegates ---------------------------------------------------------

class AddonNameDelegate(QStyledItemDelegate):
    """Paints addon/plugin name with optional amber update dot and quiet gold Plugin badge."""

    def __init__(self, row_for_index, has_update, parent=None):
        super().__init__(parent)
        self._row_for_index = row_for_index
        self._has_update = has_update

    def paint(self, painter: QPainter, option, index) -> None:
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        row = self._row_for_index(index)
        if row is None:
            super().paint(painter, option, index)
            return

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        style = opt.widget.style() if opt.widget else None
        if style is not None:
            opt_bg = QStyleOptionViewItem(opt)
            opt_bg.text = ""
            style.drawControl(QStyle.CE_ItemViewItem, opt_bg, painter, opt.widget)

        rect = opt.rect.adjusted(10, 0, -8, 0)
        x = rect.left()
        cy = rect.center().y()

        if self._has_update(row):
            painter.setPen(Qt.NoPen)
            painter.setBrush(QColor(theme.WARNING))
            painter.drawEllipse(QRectF(x, cy - 3.5, 7, 7))
            x += 13

        is_plugin = row.get("kind") == "plugins"
        badge_w = 0
        badge_gap = 8
        badge_font = QFont(opt.font)
        badge_font.setPixelSize(max(theme.MIN_TEXT_PX, 11))
        badge_font.setWeight(QFont.Medium)
        if is_plugin:
            bfm = QFontMetrics(badge_font)
            badge_w = bfm.horizontalAdvance("Plugin") + 16

        name_font = QFont(opt.font)
        name_font.setWeight(QFont.DemiBold)
        painter.setFont(name_font)
        fm = QFontMetrics(name_font)
        name = str(row.get("name") or "")
        max_name_w = max(24, rect.right() - x - (badge_w + badge_gap if is_plugin else 0))
        elided = fm.elidedText(name, Qt.ElideRight, max_name_w)
        is_nexus = name == windower.ADDON_NAME and not is_plugin
        painter.setPen(QColor(theme.ACCENT if is_nexus else theme.TEXT))
        name_w = min(max_name_w, fm.horizontalAdvance(elided))
        painter.drawText(QRect(x, rect.top(), name_w + 2, rect.height()), Qt.AlignVCenter | Qt.AlignLeft, elided)
        x += name_w + badge_gap

        if is_plugin and x + badge_w <= rect.right() + 2:
            pill_h = 20
            pill_rect = QRectF(x, cy - pill_h / 2, badge_w, pill_h)
            painter.setPen(QPen(theme.tint(theme.GOLD, 105), 1))
            painter.setBrush(theme.tint(theme.GOLD, 24))
            painter.drawRoundedRect(pill_rect, pill_h / 2, pill_h / 2)
            painter.setFont(badge_font)
            painter.setPen(QColor(theme.GOLD))
            painter.drawText(pill_rect, Qt.AlignCenter, "Plugin")

        painter.restore()


class LoadedChipsDelegate(QStyledItemDelegate):
    """Paints compact character chips (● green for confirmed/Nexus, ○ neutral for startup, — when none)."""

    def __init__(self, row_for_index, chips_for_row, parent=None):
        super().__init__(parent)
        self._row_for_index = row_for_index
        self._chips_for_row = chips_for_row

    def paint(self, painter: QPainter, option, index) -> None:
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        row = self._row_for_index(index)
        if row is None:
            super().paint(painter, option, index)
            return

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        style = opt.widget.style() if opt.widget else None
        if style is not None:
            opt_bg = QStyleOptionViewItem(opt)
            opt_bg.text = ""
            style.drawControl(QStyle.CE_ItemViewItem, opt_bg, painter, opt.widget)

        rect = opt.rect.adjusted(10, 0, -8, 0)
        chips = self._chips_for_row(row)
        if not chips:
            painter.setFont(opt.font)
            painter.setPen(QColor(theme.FAINT))
            painter.drawText(rect, Qt.AlignVCenter | Qt.AlignLeft, "—")
            painter.restore()
            return

        chip_font = QFont(opt.font)
        chip_font.setPixelSize(theme.MIN_TEXT_PX)
        chip_font.setWeight(QFont.Medium)
        painter.setFont(chip_font)
        fm = QFontMetrics(chip_font)

        x = rect.left()
        cy = rect.center().y()
        chip_h = 22
        gap = 6
        total = len(chips)

        for idx, (char_name, kind) in enumerate(chips):
            remaining = total - idx
            text_w = fm.horizontalAdvance(char_name)
            chip_w = 10 + 7 + 5 + text_w + 10  # left pad + dot + gap + text + right pad
            reserve = 38 if remaining > 1 else 0
            if x + chip_w + reserve > rect.right() and idx > 0:
                more = f"+{remaining}"
                more_w = fm.horizontalAdvance(more) + 16
                mr = QRectF(x, cy - chip_h / 2, min(more_w, max(24, rect.right() - x)), chip_h)
                painter.setPen(QPen(QColor(theme.BORDER), 1))
                painter.setBrush(QColor(theme.SURFACE_2))
                painter.drawRoundedRect(mr, chip_h / 2, chip_h / 2)
                painter.setPen(QColor(theme.MUTED))
                painter.drawText(mr, Qt.AlignCenter, more)
                break

            draw_w = min(chip_w, max(36, rect.right() - x))
            cr = QRectF(x, cy - chip_h / 2, draw_w, chip_h)
            if kind == "live":
                painter.setPen(QPen(theme.tint(theme.SUCCESS, 110), 1))
                painter.setBrush(theme.tint(theme.SUCCESS, 30))
                painter.drawRoundedRect(cr, chip_h / 2, chip_h / 2)
                painter.setPen(Qt.NoPen)
                painter.setBrush(QColor(theme.SUCCESS))
                painter.drawEllipse(QRectF(x + 8, cy - 3.0, 6.0, 6.0))
                painter.setPen(QColor(theme.SUCCESS))
            else:
                painter.setPen(QPen(QColor(theme.CHIP_OUTLINE), 1))
                painter.setBrush(QColor(theme.SURFACE_2))
                painter.drawRoundedRect(cr, chip_h / 2, chip_h / 2)
                painter.setPen(QPen(QColor(theme.MUTED), 1.3))
                painter.setBrush(Qt.NoBrush)
                painter.drawEllipse(QRectF(x + 8, cy - 3.0, 6.0, 6.0))
                painter.setPen(QColor(theme.GHOST_TEXT))

            text_rect = QRectF(x + 19, cr.top(), max(8.0, draw_w - 26), chip_h)
            elided = fm.elidedText(char_name, Qt.ElideRight, int(text_rect.width()))
            painter.drawText(text_rect, Qt.AlignVCenter | Qt.AlignLeft, elided)
            x += int(draw_w) + gap

        painter.restore()


# --- One-line Table Footer Legend -------------------------------------------

class LoadedLegendBar(QFrame):
    """Compact one-line legend directly below the Windower Addons table."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("LoadedLegendBar")
        theme.set_style(self,
            f"QFrame#LoadedLegendBar {{ background: @SURFACE@; border: 1px solid @BORDER@; "
            f"border-radius: 8px; }}"
        )
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 6, 12, 6)
        lay.setSpacing(12)

        self.live_lbl = widgets.label("● Confirmed / loaded by Nexus", "Caption")
        theme.set_style(self.live_lbl,
            f"color: @MUTED@; font-size: {theme.MIN_TEXT_PX}px; background: transparent;"
        )
        # Keep the dot green via rich text while preserving clean readable plain meaning
        self.live_lbl.setTextFormat(Qt.RichText)
        theme.set_color_text(self.live_lbl,
            f'<span style="color:@SUCCESS@;">●</span> '
            f'<span style="color:@MUTED@;">Confirmed / loaded by Nexus</span>'
        )

        self.startup_lbl = widgets.label("○ Starts with game", "Caption")
        theme.set_style(self.startup_lbl,
            f"color: @MUTED@; font-size: {theme.MIN_TEXT_PX}px; background: transparent;"
        )

        self.caveat_lbl = widgets.label(f"· {LEGEND_TEXT}", "Caption")
        theme.set_style(self.caveat_lbl,
            f"color: @FAINT@; font-size: {theme.MIN_TEXT_PX}px; background: transparent;"
        )

        self.count_label = widgets.label("", "Caption")
        theme.set_style(self.count_label,
            f"color: @MUTED@; font-size: {theme.MIN_TEXT_PX}px; background: transparent;"
        )

        lay.addWidget(self.live_lbl)
        lay.addWidget(self.startup_lbl)
        lay.addWidget(self.caveat_lbl)
        lay.addStretch(1)
        lay.addWidget(self.count_label)

    def legend_plain_text(self) -> str:
        return f"● Confirmed / loaded by Nexus  ○ Starts with game  · {LEGEND_TEXT}"


# --- Right-Side Details Panel (Sets-style, Esc closes) ----------------------

class AddonDetailsPanel(QFrame):
    """Right-side inspector for a selected Windower addon or plugin (S60 Option C)."""

    close_requested = Signal()
    character_toggled = Signal(dict, str, bool)
    reload_ticked_requested = Signal(dict)
    reapply_boxes_requested = Signal(dict)
    plugin_action_requested = Signal(dict, str)
    toggle_autoload_requested = Signal(dict)
    update_requested = Signal(dict)
    open_folder_requested = Signal(dict)
    settings_saved = Signal(str)
    command_copied = Signal(str)
    treasury_lists_requested = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.row: dict | None = None
        self._update_info: dict | None = None
        self._gearinfo_patched = False
        self._replacement: str | None = None
        self._settings_loaded_key: tuple[str, str] | None = None
        self._commands_loaded_key: tuple[str, str, str] | None = None
        self._commands_rows: list[tuple[str, str]] = []
        self._commands_source: str = ""
        self._command_row_widgets: list[tuple[QFrame, str, str]] = []
        self._copied_btn: QPushButton | None = None
        self._copied_timer = QTimer(self)
        self._copied_timer.setSingleShot(True)
        self._copied_timer.timeout.connect(self._reset_copied_button)
        self.char_checkboxes: dict[str, QCheckBox] = {}
        self.char_status_labels: dict[str, QLabel] = {}
        self.settings_editor: AddonSettingsEditorWidget | None = None

        self.setObjectName("AddonDetailsPanel")
        self.setMinimumWidth(330)
        theme.set_style(self,
            f"QFrame#AddonDetailsPanel {{ background: @SURFACE@; border: 1px solid @BORDER@; "
            f"border-radius: 10px; }}"
        )

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 10, 14, 10)
        outer.setSpacing(8)

        # Header row: Name + Esc × button
        self.title_label = widgets.label("", "SectionTitle")
        self.title_label.setStyleSheet("font-size: 16px; font-weight: 600; background: transparent;")
        self.close_btn = widgets.button("Esc ×", "ghost", self.close_requested.emit, "Close details panel (Esc)")
        self.close_btn.setFixedHeight(26)
        theme.set_style(self.close_btn,
            f"QPushButton {{ background: @SURFACE_2@; border: 1px solid @BORDER@; border-radius: 6px; "
            f"padding: 2px 10px; font-size: {theme.MIN_TEXT_PX}px; color: @MUTED@; }} "
            f"QPushButton:hover {{ color: @TEXT@; border-color: @CONTROL_HOVER_BORDER@; }}"
        )
        outer.addLayout(widgets.hbox(self.title_label, None, self.close_btn))

        # Status/kind pills row
        pills_host = QWidget()
        pills_host.setObjectName("TransparentHost")
        pills_host.setStyleSheet("QWidget#TransparentHost { background: transparent; }")
        self._pills_flow = widgets.FlowLayout(pills_host, spacing=6)
        self.kind_pill = widgets.pill("Addon", "gold")
        self.update_pill = widgets.pill("Update available", "warning")
        self.update_pill.hide()
        self.editable_pill = widgets.pill("Editable", "")
        self.editable_pill.hide()
        self.extra_pill = widgets.pill("", "success")
        self.extra_pill.hide()
        for p in (self.kind_pill, self.update_pill, self.editable_pill, self.extra_pill):
            self._pills_flow.addWidget(p)
        outer.addWidget(pills_host)

        # Panel tabs: Overview | Settings (XML) | Commands
        self.tabs = QTabBar()
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        self.tabs.addTab("Overview")
        self.tabs.addTab("Settings (XML)")
        self.tabs.addTab("Commands")
        theme.set_style(self.tabs,
            f"QTabBar {{ border-bottom: 1px solid @BORDER@; background: transparent; }} "
            f"QTabBar::tab {{ background: transparent; border: none; border-bottom: 2px solid transparent; "
            f"border-radius: 0px; padding: 5px 12px; margin-right: 4px; color: @MUTED@; font-weight: 500; }} "
            f"QTabBar::tab:selected {{ color: @ACCENT@; border-bottom: 2px solid @ACCENT@; "
            f"background: transparent; font-weight: 600; }} "
            f"QTabBar::tab:hover:!selected:!disabled {{ color: @TEXT@; }} "
            f"QTabBar::tab:disabled {{ color: @DISABLED_TAB_TEXT@; }}"
        )
        self.tabs.currentChanged.connect(self._on_tab_changed)
        outer.addWidget(self.tabs)

        # Tab stack
        self.tab_stack = QStackedWidget()
        self.tab_stack.setObjectName("InspectorTabStack")
        self.tab_stack.setStyleSheet("QStackedWidget#InspectorTabStack { background: transparent; }")
        self.overview_page = self._build_overview_tab()
        self.settings_page = self._build_settings_tab()
        self.commands_page = self._build_commands_tab()
        self.tab_stack.addWidget(self.overview_page)
        self.tab_stack.addWidget(self.settings_page)
        self.tab_stack.addWidget(self.commands_page)
        outer.addWidget(self.tab_stack, 1)

    def _make_card(self) -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("InspectorCard")
        theme.set_style(card,
            f"QFrame#InspectorCard {{ background: @INSET_BG@; border: 1px solid @BORDER@; border-radius: 8px; }}"
        )
        lay = QVBoxLayout(card)
        lay.setContentsMargins(11, 8, 11, 9)
        lay.setSpacing(6)
        return card, lay

    def _build_overview_tab(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setObjectName("InspectorScroll")
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea#InspectorScroll { background: transparent; }")
        scroll.viewport().setAutoFillBackground(False)

        body = QWidget()
        body.setObjectName("InspectorBody")
        body.setStyleSheet("QWidget#InspectorBody { background: transparent; }")
        lay = QVBoxLayout(body)
        lay.setContentsMargins(0, 2, 2, 2)
        lay.setSpacing(8)

        self.desc_label = widgets.label("", "Caption", wrap=True)
        theme.set_style(self.desc_label, f"color: @MUTED@; font-size: 13px; background: transparent;")
        lay.addWidget(self.desc_label)

        # Card 1A: Addon Characters & Status
        self.chars_card, cl = self._make_card()
        hdr_left = widgets.label("CHARACTERS & STATUS", "Caption")
        theme.set_style(hdr_left, f"color: @MUTED@; font-weight: 600; letter-spacing: 0.4px; background: transparent;")
        hdr_right = widgets.label("TICK TO TOGGLE", "Caption")
        theme.set_style(hdr_right, f"color: @FAINT@; font-size: {theme.MIN_TEXT_PX}px; background: transparent;")
        cl.addLayout(widgets.hbox(hdr_left, None, hdr_right))

        self.char_rows_host = QWidget()
        self.char_rows_host.setObjectName("TransparentHost")
        self.char_rows_host.setStyleSheet("QWidget#TransparentHost { background: transparent; }")
        self.char_rows_layout = QVBoxLayout(self.char_rows_host)
        self.char_rows_layout.setContentsMargins(0, 1, 0, 1)
        self.char_rows_layout.setSpacing(4)
        cl.addWidget(self.char_rows_host)

        self.no_chars_label = widgets.label(
            "No characters detected yet. Log in once or scan inventory to see characters here.",
            "Caption", wrap=True,
        )
        theme.set_style(self.no_chars_label, f"color: @FAINT@; background: transparent;")
        cl.addWidget(self.no_chars_label)

        self.reload_ticked_btn = widgets.button(
            "Reload ticked",
            on_click=lambda: self.row and self.reload_ticked_requested.emit(self.row),
        )
        self.reapply_btn = widgets.button(
            "Re-apply boxes",
            on_click=lambda: self.row and self.reapply_boxes_requested.emit(self.row),
            tooltip="Sends load/unload commands right now to match your ticked boxes (zero background polling)",
        )
        cl.addLayout(widgets.hbox(self.reload_ticked_btn, self.reapply_btn, None, spacing=8))

        callout = QFrame()
        callout.setObjectName("SyncNote")
        theme.set_style(callout,
            f"QFrame#SyncNote {{ background: @SURFACE@; border: 1px solid @INFO_PANEL_BORDER@; border-radius: 6px; }}"
        )
        callout_lay = QVBoxLayout(callout)
        callout_lay.setContentsMargins(9, 6, 9, 6)
        self.sync_note_label = widgets.label(
            "Manual //lua commands aren't visible to Windower. Click Re-apply boxes anytime to sync game state "
            "to your ticks (zero polling).",
            "Caption", wrap=True,
        )
        theme.set_style(self.sync_note_label, f"color: @MUTED@; background: transparent;")
        callout_lay.addWidget(self.sync_note_label)
        cl.addWidget(callout)
        lay.addWidget(self.chars_card)

        # Card 1B: Plugin Live Controls (shown instead of Characters card for Plugins)
        self.plugin_card, pl = self._make_card()
        ph_left = widgets.label("LIVE PLUGIN CONTROLS", "Caption")
        theme.set_style(ph_left, f"color: @MUTED@; font-weight: 600; letter-spacing: 0.4px; background: transparent;")
        ph_right = widgets.label("ACTIVE WINDOW", "Caption")
        theme.set_style(ph_right, f"color: @FAINT@; font-size: {theme.MIN_TEXT_PX}px; background: transparent;")
        pl.addLayout(widgets.hbox(ph_left, None, ph_right))

        self.plugin_chars_host = QWidget()
        self.plugin_chars_host.setObjectName("TransparentHost")
        self.plugin_chars_host.setStyleSheet("QWidget#TransparentHost { background: transparent; }")
        self.plugin_chars_layout = QVBoxLayout(self.plugin_chars_host)
        self.plugin_chars_layout.setContentsMargins(0, 2, 0, 2)
        self.plugin_chars_layout.setSpacing(6)
        pl.addWidget(self.plugin_chars_host)

        self.plugin_load_btn = widgets.button(
            "Load",
            on_click=lambda: self.row and self.plugin_action_requested.emit(self.row, "load"),
        )
        self.plugin_unload_btn = widgets.button(
            "Unload",
            on_click=lambda: self.row and self.plugin_action_requested.emit(self.row, "unload"),
        )
        pl.addLayout(widgets.hbox(self.plugin_load_btn, self.plugin_unload_btn, None, spacing=8))

        self.plugin_note = widgets.label(
            "Plugins are DLLs loaded per Windower window. Startup is set in the Windower launcher profile.",
            "Caption", wrap=True,
        )
        theme.set_style(self.plugin_note, f"color: @MUTED@; background: transparent;")
        pl.addWidget(self.plugin_note)
        self.plugin_card.hide()
        lay.addWidget(self.plugin_card)

        # Card 2: Addon / Plugin Details
        self.details_card, dl = self._make_card()
        self.details_heading = widgets.label("ADDON DETAILS", "Caption")
        theme.set_style(self.details_heading,
            f"color: @MUTED@; font-weight: 600; letter-spacing: 0.4px; background: transparent;"
        )
        dl.addWidget(self.details_heading)

        # Row: Startup
        self.startup_value = widgets.label("—")
        self.startup_value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        theme.set_style(self.startup_value, "background: transparent;")
        self.startup_btn = widgets.button(
            "Start with game",
            on_click=lambda: self.row and self.toggle_autoload_requested.emit(self.row),
        )
        self.startup_row = self._detail_row("Startup", self.startup_value, self.startup_btn)
        dl.addWidget(self.startup_row)

        # Row: Settings
        self.settings_value = widgets.label("None yet")
        self.settings_value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        theme.set_style(self.settings_value, "background: transparent;")
        self.settings_edit_btn = widgets.button("Edit…", on_click=self.open_settings_tab)
        self.settings_row = self._detail_row("Settings", self.settings_value, self.settings_edit_btn)
        dl.addWidget(self.settings_row)

        # Row: Updates
        self.updates_value = widgets.label("Not checked")
        self.updates_value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.updates_value.setStyleSheet("background: transparent;")
        self.updates_btn = widgets.button(
            "Update",
            on_click=lambda: self.row and self.update_requested.emit(self.row),
        )
        self.updates_btn.hide()
        self.updates_row = self._detail_row("Updates", self.updates_value, self.updates_btn)
        dl.addWidget(self.updates_row)

        # Row: Folder
        self.folder_value = widgets.label("—")
        self.folder_value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        theme.set_style(self.folder_value, f"color: @MUTED@; background: transparent;")
        self.folder_open_btn = widgets.button(
            "Open",
            on_click=lambda: self.row and self.open_folder_requested.emit(self.row),
        )
        self.folder_row = self._detail_row("Folder", self.folder_value, self.folder_open_btn)
        dl.addWidget(self.folder_row)

        lay.addWidget(self.details_card)
        lay.addStretch(1)

        scroll.setWidget(body)
        return scroll

    @staticmethod
    def _detail_row(title: str, value_lbl: QLabel, action_btn: QPushButton) -> QWidget:
        w = QWidget()
        w.setObjectName("DetailRow")
        w.setStyleSheet("QWidget#DetailRow { background: transparent; }")
        h = QHBoxLayout(w)
        h.setContentsMargins(0, 1, 0, 1)
        h.setSpacing(8)
        key_lbl = widgets.label(title, "Caption")
        theme.set_style(key_lbl, f"color: @MUTED@; background: transparent;")
        key_lbl.setFixedWidth(64)
        value_lbl.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        h.addWidget(key_lbl)
        h.addWidget(value_lbl, 1)
        h.addWidget(action_btn)
        return w

    def _build_settings_tab(self) -> QWidget:
        host = QWidget()
        host.setObjectName("InspectorSettingsTab")
        host.setStyleSheet("QWidget#InspectorSettingsTab { background: transparent; }")
        self._settings_layout = QVBoxLayout(host)
        self._settings_layout.setContentsMargins(0, 4, 0, 0)
        self._settings_layout.setSpacing(8)
        self._settings_empty = widgets.label("", "Caption", wrap=True)
        self._settings_empty.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        theme.set_style(self._settings_empty, f"color: @MUTED@; background: transparent;")
        self._settings_layout.addWidget(self._settings_empty, 1)
        return host

    def _clear_settings_editor(self) -> None:
        if self.settings_editor is not None:
            self._settings_layout.removeWidget(self.settings_editor)
            self.settings_editor.deleteLater()
            self.settings_editor = None
        self._settings_loaded_key = None

    def _ensure_settings_editor(self) -> None:
        if self.row is None:
            self._clear_settings_editor()
            return
        row = self.row
        key = (row.get("name", "").lower(), row.get("settings_file") or "")
        if self._settings_loaded_key == key and (self.settings_editor is not None or not key[1]):
            return
        self._clear_settings_editor()
        self._settings_loaded_key = key

        if row.get("kind") == "plugins":
            self._settings_empty.setText("Plugins don't use XML settings files.")
            self._settings_empty.show()
            return
        if not row.get("settings_file"):
            self._settings_empty.setText(
                f"{row['name']} hasn't saved a settings file yet. Load it in game once, "
                "then its settings show up here."
            )
            self._settings_empty.show()
            return

        self._settings_empty.hide()
        editor = AddonSettingsEditorWidget(self.ctx, row, self.settings_page, embedded=True)
        editor.tree.setMinimumHeight(200)
        editor.tree.setMaximumHeight(16777215)
        editor.tree.setColumnWidth(0, 155)
        editor.tree.header().setStretchLastSection(True)
        editor.saved.connect(self.settings_saved.emit)
        editor.treasury_lists_requested.connect(self.treasury_lists_requested.emit)
        self.settings_editor = editor
        self._settings_layout.insertWidget(0, editor, 1)

    def _build_commands_tab(self) -> QWidget:
        host = QWidget()
        host.setObjectName("InspectorCommandsTab")
        host.setStyleSheet("QWidget#InspectorCommandsTab { background: transparent; }")
        lay = QVBoxLayout(host)
        lay.setContentsMargins(0, 4, 0, 0)
        lay.setSpacing(6)

        self.commands_filter = QLineEdit()
        self.commands_filter.setPlaceholderText("Filter commands…")
        self.commands_filter.setClearButtonEnabled(True)
        self.commands_filter.setAccessibleName("Filter addon commands")
        self.commands_filter.textChanged.connect(self._apply_commands_filter)
        self.commands_filter.hide()
        lay.addWidget(self.commands_filter)

        self.commands_scroll = QScrollArea()
        self.commands_scroll.setObjectName("CommandsScroll")
        self.commands_scroll.setFrameShape(QFrame.NoFrame)
        self.commands_scroll.setWidgetResizable(True)
        self.commands_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.commands_scroll.setStyleSheet("QScrollArea#CommandsScroll { background: transparent; }")
        self.commands_scroll.viewport().setAutoFillBackground(False)

        body = QWidget()
        body.setObjectName("CommandsBody")
        body.setStyleSheet("QWidget#CommandsBody { background: transparent; }")
        self._commands_list_layout = QVBoxLayout(body)
        self._commands_list_layout.setContentsMargins(0, 0, 2, 0)
        self._commands_list_layout.setSpacing(6)

        self.commands_empty_label = widgets.label("", "Caption", wrap=True)
        self.commands_empty_label.setTextFormat(Qt.PlainText)
        self.commands_empty_label.setOpenExternalLinks(False)
        self.commands_empty_label.setTextInteractionFlags(Qt.NoTextInteraction)
        self.commands_empty_label.setAlignment(Qt.AlignTop | Qt.AlignLeft)
        theme.set_style(self.commands_empty_label, "color: @MUTED@; padding: 6px 2px; background: transparent;")
        self._commands_list_layout.addWidget(self.commands_empty_label)

        self.commands_no_match_label = widgets.label("No commands match that filter.", "Caption", wrap=True)
        self.commands_no_match_label.setTextFormat(Qt.PlainText)
        self.commands_no_match_label.setOpenExternalLinks(False)
        self.commands_no_match_label.setTextInteractionFlags(Qt.NoTextInteraction)
        theme.set_style(self.commands_no_match_label, "color: @MUTED@; padding: 6px 2px; background: transparent;")
        self.commands_no_match_label.hide()
        self._commands_list_layout.addWidget(self.commands_no_match_label)

        self._commands_list_layout.addStretch(1)
        self.commands_scroll.setWidget(body)
        lay.addWidget(self.commands_scroll, 1)

        self.commands_source_label = widgets.label("", "Caption", wrap=True)
        self.commands_source_label.setTextFormat(Qt.PlainText)
        self.commands_source_label.setOpenExternalLinks(False)
        self.commands_source_label.setTextInteractionFlags(Qt.NoTextInteraction)
        theme.set_style(
            self.commands_source_label,
            f"color: @FAINT@; font-size: {theme.MIN_TEXT_PX}px; padding: 2px 2px 0 2px; background: transparent;",
        )
        self.commands_source_label.hide()
        lay.addWidget(self.commands_source_label)
        return host

    def hideEvent(self, event) -> None:
        self._copied_timer.stop()
        self._reset_copied_button()
        super().hideEvent(event)

    def _reset_copied_button(self) -> None:
        btn = self._copied_btn
        self._copied_btn = None
        if btn is not None:
            try:
                btn.setText("Copy")
            except RuntimeError:
                pass

    def _copy_command(self, cmd: str, btn: QPushButton) -> None:
        cb = QApplication.clipboard()
        if cb is not None:
            cb.setText(cmd)
        self._copied_timer.stop()
        self._reset_copied_button()
        btn.setText("Copied")
        self._copied_btn = btn
        self._copied_timer.start(1200)
        self.command_copied.emit(cmd)

    def _clear_commands_view(self) -> None:
        self._copied_timer.stop()
        self._reset_copied_button()
        for card, _cmd, _desc in self._command_row_widgets:
            self._commands_list_layout.removeWidget(card)
            card.hide()
            card.setParent(None)
            card.deleteLater()
        self._command_row_widgets.clear()
        self._commands_rows = []
        self._commands_source = ""
        self._commands_loaded_key = None
        b = self.commands_filter.blockSignals(True)
        self.commands_filter.clear()
        self.commands_filter.blockSignals(b)
        self.commands_filter.hide()
        self.commands_no_match_label.hide()
        self.commands_source_label.hide()

    def _make_command_row(self, cmd: str, desc: str) -> QFrame:
        card = QFrame()
        card.setObjectName("CommandRow")
        theme.set_style(
            card,
            "QFrame#CommandRow { background: @INSET_BG@; border: 1px solid @BORDER@; border-radius: 7px; }",
        )
        outer = QHBoxLayout(card)
        outer.setContentsMargins(10, 7, 8, 7)
        outer.setSpacing(8)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(2)

        cmd_lbl = QLabel()
        cmd_lbl.setObjectName("CommandText")
        cmd_lbl.setTextFormat(Qt.PlainText)
        cmd_lbl.setOpenExternalLinks(False)
        cmd_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
        cmd_lbl.setWordWrap(True)
        cmd_lbl.setText(cmd)
        theme.set_style(
            cmd_lbl,
            "color: @TEXT@; font-family: 'Cascadia Code', 'Consolas', monospace; "
            "font-size: 13px; font-weight: 600; background: transparent;",
        )
        text_col.addWidget(cmd_lbl)

        if desc:
            desc_lbl = QLabel()
            desc_lbl.setObjectName("CommandDesc")
            desc_lbl.setTextFormat(Qt.PlainText)
            desc_lbl.setOpenExternalLinks(False)
            desc_lbl.setTextInteractionFlags(Qt.TextSelectableByMouse)
            desc_lbl.setWordWrap(True)
            desc_lbl.setText(desc)
            theme.set_style(
                desc_lbl,
                f"color: @MUTED@; font-size: {theme.MIN_TEXT_PX}px; background: transparent;",
            )
            text_col.addWidget(desc_lbl)

        outer.addLayout(text_col, 1)

        copy_btn = widgets.button("Copy", "ghost", tooltip="Copy command to clipboard")
        copy_btn.setObjectName("CommandCopyBtn")
        copy_btn.setAccessibleName(f"Copy {cmd}")
        copy_btn.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        theme.set_style(
            copy_btn,
            "QPushButton { background: @GHOST_BG@; border: 1px solid @BORDER@; border-radius: 6px; "
            "padding: 3px 10px; color: @GHOST_TEXT@; } "
            "QPushButton:hover { background: @CONTROL_HOVER_BG@; border-color: @CONTROL_HOVER_BORDER@; color: @TEXT@; } "
            "QPushButton:focus { border-color: @ACCENT@; }",
        )
        copy_btn.clicked.connect(lambda _c=False, text=cmd, button=copy_btn: self._copy_command(text, button))
        outer.addWidget(copy_btn, 0, Qt.AlignTop)
        return card

    def _apply_commands_filter(self, needle: str) -> None:
        if not self._command_row_widgets:
            self.commands_no_match_label.hide()
            return
        q = (needle or "").strip().casefold()
        shown = 0
        for card, cmd, desc in self._command_row_widgets:
            match = (not q) or (q in cmd.casefold()) or (q in desc.casefold())
            card.setVisible(match)
            if match:
                shown += 1
        self.commands_no_match_label.setVisible(shown == 0)

    def _ensure_commands_loaded(self) -> None:
        if self.row is None:
            self._clear_commands_view()
            return
        row = self.row
        key = (
            str(row.get("kind") or "addons"),
            str(row.get("name") or "").lower(),
            str(row.get("folder") or ""),
        )
        if self._commands_loaded_key == key:
            return
        self._clear_commands_view()
        self._commands_loaded_key = key

        if row.get("kind") == "plugins":
            self.commands_empty_label.setText("Plugins don't have Windower addon commands.")
            self.commands_empty_label.show()
            return

        rows, source = addon_commands.commands_for(row)
        self._commands_rows = list(rows)
        self._commands_source = str(source or "")

        if not self._commands_rows:
            name = str(row.get("name") or "this addon")
            self.commands_empty_label.setText(
                f"No commands found for {name}. Try //help in game or open the addon folder."
            )
            self.commands_empty_label.show()
            self.commands_filter.hide()
            self.commands_source_label.hide()
            return

        self.commands_empty_label.hide()
        self.commands_no_match_label.hide()
        insert_at = 0
        for cmd, desc in self._commands_rows:
            card = self._make_command_row(str(cmd), str(desc or ""))
            self._commands_list_layout.insertWidget(insert_at, card)
            self._command_row_widgets.append((card, str(cmd), str(desc or "")))
            insert_at += 1

        self.commands_filter.setVisible(len(self._commands_rows) > 8)
        if self._commands_source:
            self.commands_source_label.setText(f"From {self._commands_source}")
            self.commands_source_label.show()
        else:
            self.commands_source_label.hide()

    def _on_tab_changed(self, index: int) -> None:
        self.tab_stack.setCurrentIndex(index)
        if index == 1:
            self._ensure_settings_editor()
        elif index == 2:
            self._ensure_commands_loaded()

    def open_overview_tab(self) -> None:
        self.tabs.setCurrentIndex(0)

    def open_settings_tab(self) -> None:
        self.tabs.setCurrentIndex(1)
        self._ensure_settings_editor()

    def open_commands_tab(self) -> None:
        self.tabs.setCurrentIndex(2)
        self._ensure_commands_loaded()

    def set_row(
        self,
        row: dict | None,
        *,
        update_info: dict | None = None,
        gearinfo_patched: bool = False,
        replacement: str | None = None,
        reset_tab: bool = False,
    ) -> None:
        prev_key = (
            self.row.get("kind") if self.row else None,
            self.row.get("name", "").lower() if self.row else None,
            self.row.get("settings_file") if self.row else None,
        )
        new_key = (
            row.get("kind") if row else None,
            row.get("name", "").lower() if row else None,
            row.get("settings_file") if row else None,
        )
        self.row = row
        self._update_info = update_info
        self._gearinfo_patched = gearinfo_patched
        self._replacement = replacement

        if row is None:
            self._clear_settings_editor()
            self._clear_commands_view()
            return

        if prev_key != new_key:
            self._clear_settings_editor()
            self._clear_commands_view()
        if reset_tab:
            self.tabs.setCurrentIndex(0)

        is_addon = row.get("kind") == "addons"
        is_nexus = is_addon and row["name"].lower() == windower.ADDON_NAME.lower()
        has_update = bool(update_info) and update_info.get("status") == "update_available"
        has_settings = bool(row.get("settings_file"))

        # Header & pills
        self.title_label.setText(row["name"])
        theme.set_style(self.title_label,
            f"font-size: 16px; font-weight: 600; color: {'@ACCENT@' if is_nexus else '@TEXT@'}; "
            f"background: transparent;"
        )
        self.kind_pill.setText("Addon" if is_addon else "Plugin")
        self.update_pill.setVisible(has_update)
        self.editable_pill.setVisible(is_addon and has_settings)
        if is_addon and row["name"].lower() == "gearinfo":
            self.extra_pill.setText("Haste fix on" if gearinfo_patched else "Original")
            widgets.set_tone(self.extra_pill, "success" if gearinfo_patched else "")
            self.extra_pill.show()
        else:
            self.extra_pill.hide()

        self.tabs.setTabEnabled(1, is_addon)
        self.tabs.setTabEnabled(2, is_addon)
        if not is_addon and self.tabs.currentIndex() in (1, 2):
            self.tabs.setCurrentIndex(0)

        # Description
        desc = row.get("description") or ("Windower addon." if is_addon else "Windower plugin.")
        self.desc_label.setText(desc)

        # Characters / Plugin block
        self.refresh_live_state()

        # Details card
        self.details_heading.setText("ADDON DETAILS" if is_addon else "PLUGIN DETAILS")
        sources = row.get("autoload_sources") or []
        self.startup_value.setText(", ".join(sources) if row.get("autoload") else "Off")
        theme.set_style(self.startup_value,
            f"color: {'@TEXT@' if row.get('autoload') else '@FAINT@'}; background: transparent;"
        )

        managed = [s for s in sources if s != "scripts/init.txt"]
        rep_active = bool(replacement) and bool(row.get("autoload"))
        partial = rep_active and row["name"].lower() in addon_replacements.PARTIAL
        if partial:
            self.startup_btn.setEnabled(False)
            self.startup_btn.setText("Keep addon")
            self.startup_btn.setToolTip("The Nexus tool covers part of what this addon does.")
        else:
            self.startup_btn.setEnabled(is_addon and (rep_active or not managed))
            if not is_addon:
                self.startup_btn.setText("In launcher")
            else:
                self.startup_btn.setText("Don't start" if row.get("autoload") else "Start with game")
            self.startup_btn.setToolTip(
                f"Stops {row['name']} from starting with the game. Keeps its files." if rep_active
                else "Managed by " + ", ".join(managed) + "; edit that source instead." if managed
                else "Edits scripts/init.txt (a backup is kept)" if is_addon
                else "Plugins are set in the Windower launcher profile"
            )

        self.settings_row.setVisible(is_addon)
        self.settings_value.setText(relative_settings_path(row.get("settings_file") or "", row.get("folder") or ""))
        theme.set_style(self.settings_value,
            f"color: {'@TEXT@' if has_settings else '@FAINT@'}; background: transparent;"
        )
        self.settings_edit_btn.setEnabled(has_settings)
        self.settings_edit_btn.setToolTip(
            "Open Settings (XML) tab" if has_settings else "This addon has no settings file yet."
        )

        self.updates_row.setVisible(is_addon)
        if not update_info:
            self.updates_value.setText("Not checked")
            theme.set_style(self.updates_value, f"color: @FAINT@; background: transparent;")
            self.updates_btn.hide()
        elif update_info["status"] == "update_available":
            n_files = len(update_info.get("changed") or ())
            self.updates_value.setText(f"{n_files} file{'s' if n_files != 1 else ''} changed")
            theme.set_style(self.updates_value, f"color: @WARNING@; font-weight: 500; background: transparent;")
            theme.set_style(self.updates_btn,
                f"QPushButton {{ background: @WARNING:0.14@; border: 1px solid @WARNING:0.55@; "
                f"color: @WARNING@; border-radius: 6px; padding: 4px 12px; font-weight: 600; }} "
                f"QPushButton:hover {{ background: @WARNING:0.24@; }}"
            )
            self.updates_btn.show()
        elif update_info["status"] == "up_to_date":
            self.updates_value.setText("Up to date")
            theme.set_style(self.updates_value, f"color: @SUCCESS@; background: transparent;")
            self.updates_btn.hide()
        elif update_info["status"] == "error":
            self.updates_value.setText("Check failed")
            theme.set_style(self.updates_value, f"color: @DANGER@; background: transparent;")
            self.updates_btn.hide()
        else:
            self.updates_value.setText("No source")
            theme.set_style(self.updates_value, f"color: @FAINT@; background: transparent;")
            self.updates_btn.hide()

        short_dir = short_folder_path(row.get("folder") or "", getattr(self.ctx, "windower_dir", ""))
        self.folder_value.setText(short_dir)
        self.folder_value.setToolTip(row.get("folder") or "")

        if self.tabs.currentIndex() == 1:
            self._ensure_settings_editor()
        elif self.tabs.currentIndex() == 2:
            self._ensure_commands_loaded()

    def refresh_live_state(self) -> None:
        """Rebuild the per-character checkboxes + live status pills and button states."""
        if self.row is None:
            return
        row = self.row
        is_addon = row.get("kind") == "addons"
        is_nexus = is_addon and row["name"].lower() == windower.ADDON_NAME.lower()
        bridge = getattr(self.ctx, "bridge", None)
        live = bool(getattr(bridge, "connected", False))
        sessions = session_list_for_bridge(bridge)
        addon_key = f"windower.{row['name'].lower()}"
        known = known_characters(self.ctx, addon_key)
        store = getattr(self.ctx, "addon_chars", None)
        entries = character_loaded_entries(row, sessions, known, store)

        self.chars_card.setVisible(is_addon)
        self.plugin_card.setVisible(not is_addon)
        for btn in (self.plugin_load_btn, self.plugin_unload_btn):
            btn.setVisible(not is_addon)
            btn.setEnabled((not is_addon) and live)
            btn.setToolTip("" if live else "Needs the game running with the Nexus addon loaded")

        # Clear existing character rows
        while self.char_rows_layout.count():
            item = self.char_rows_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        while self.plugin_chars_layout.count():
            item = self.plugin_chars_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.char_checkboxes.clear()
        self.char_status_labels.clear()

        if is_addon:
            self.no_chars_label.setVisible(not entries)
            self.char_rows_host.setVisible(bool(entries))
            for entry in entries:
                char = entry["character"]
                line = QWidget()
                line.setObjectName("CharRow")
                line.setStyleSheet("QWidget#CharRow { background: transparent; }")
                h = QHBoxLayout(line)
                h.setContentsMargins(0, 1, 0, 1)
                h.setSpacing(8)

                cb = QCheckBox(char)
                cb.setStyleSheet("background: transparent;")
                cb.setChecked(entry["checked"])
                if entry["locked"]:
                    cb.setEnabled(False)
                    cb.setToolTip("VanadielNexus is the bridge addon; use Setup or //lua reload vanadielnexus.")
                else:
                    cb.toggled.connect(lambda on, r=row, c=char: self.character_toggled.emit(r, c, bool(on)))
                h.addWidget(cb)
                h.addStretch(1)

                badge = self._status_badge(entry)
                h.addWidget(badge)
                self.char_rows_layout.addWidget(line)
                self.char_checkboxes[char] = cb
                self.char_status_labels[char] = badge

            self.reload_ticked_btn.setEnabled(live)
            self.reload_ticked_btn.setToolTip(
                "" if live else "Needs the game running with the Nexus addon loaded"
            )
            self.reapply_btn.setEnabled(live and not is_nexus)
            self.reapply_btn.setToolTip(
                "VanadielNexus is managed by Windower startup / Reload." if is_nexus
                else ("Sends load/unload commands right now to match your ticked boxes (zero polling)"
                      if live else "Needs the game running with the Nexus addon loaded")
            )
        else:
            online_entries = [e for e in entries if e["online"]]
            self.plugin_chars_host.setVisible(bool(online_entries))
            for entry in online_entries:
                char = entry["character"]
                line = QWidget()
                line.setObjectName("CharRow")
                line.setStyleSheet("QWidget#CharRow { background: transparent; }")
                h = QHBoxLayout(line)
                h.setContentsMargins(0, 1, 0, 1)
                h.setSpacing(8)
                name_lbl = widgets.label(char)
                name_lbl.setStyleSheet("background: transparent;")
                badge = self._status_badge(entry)
                h.addWidget(name_lbl)
                h.addStretch(1)
                h.addWidget(badge)
                self.plugin_chars_layout.addWidget(line)
                self.char_status_labels[char] = badge

            for btn in (self.plugin_load_btn, self.plugin_unload_btn):
                btn.setEnabled(live)
                btn.setToolTip("" if live else "Needs the game running with the Nexus addon loaded")

    @staticmethod
    def _status_badge(entry: dict) -> QLabel:
        status = entry["status"]
        lbl = QLabel(entry["label"])
        lbl.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        if status in ("confirmed", "nexus"):
            lbl.setProperty("pill", "true")
            widgets.set_tone(lbl, "success")
            lbl.setFixedHeight(24)
        elif status == "startup":
            lbl.setProperty("pill", "true")
            widgets.set_tone(lbl, "")
            lbl.setFixedHeight(24)
        elif status == "nexus_off":
            lbl.setProperty("pill", "true")
            widgets.set_tone(lbl, "")
            lbl.setFixedHeight(24)
            theme.set_style(lbl,
                f"color: @FAINT@; border: 1px solid @BORDER@; border-radius: 11px; "
                f"padding: 2px 10px; font-size: {theme.MIN_TEXT_PX}px; background: @SURFACE@;"
            )
        else:
            theme.set_style(lbl,
                f"color: @FAINT@; font-size: {theme.MIN_TEXT_PX}px; background: transparent; padding-right: 4px;"
            )
        return lbl
