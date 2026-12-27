"""Saved players' buff gear section for the Stats Overlay card."""
from __future__ import annotations

import math
import re

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLineEdit, QPushButton,
    QScrollArea, QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)

from ..core import buff_casters
from . import theme, widgets
from .framework_dialogs import _guard_wheel
from .stats_bag_overlays import AddonUpdateNote, addon_needs_buff_casters_update

_NAME_RE = re.compile(r"^[A-Za-z]{1,16}$")
_NUM_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)$")
_INT_RE = re.compile(r"^\d+$")
_CUSTOM_SENTINEL = "__custom__"
_FILTER_THRESHOLD = 6

_FIELD_LIMITS = {
    "geomancy": 10,
    "song": 8,
    "roll": 8,
}

_HASTE_FIELDS = (
    ("geo", "Geo-Haste"),
    ("victory", "Victory March"),
    ("advancing", "Advancing March"),
    ("honor", "Honor March"),
)
_HASTE_KEYS = frozenset(k for k, _lbl in _HASTE_FIELDS)


def _format_pct(value: float, *, exact: bool = False) -> str:
    if exact:
        return f"{value:g}%"
    return f"{value:.1f}%"


def _gear_tag(field: str, bonus: int) -> str | None:
    if bonus <= 0:
        return None
    for label, val in buff_casters.gear_choices(field):
        if val == bonus:
            return label
    return None


def summarize_entry(entry: dict) -> str:
    """Short player-facing summary for one saved caster row, using strengths() only."""
    clean = buff_casters.clean_entry(entry)
    if not clean:
        return "No buff gear set"
    s = buff_casters.strengths(clean)
    exact_haste = clean.get("haste", {})
    parts: list[str] = []

    geo_val = clean.get("geomancy")
    if "geo" in s:
        tag = _gear_tag("geomancy", geo_val) if geo_val is not None else None
        is_exact = "geo" in exact_haste
        pct = _format_pct(s["geo"], exact=is_exact)
        suffix = " (exact)" if is_exact else ""
        if tag:
            parts.append(f"{tag}, Geo-Haste {pct}{suffix}")
        elif geo_val is not None:
            parts.append(f"Geomancy +{geo_val}, Geo-Haste {pct}{suffix}")
        else:
            parts.append(f"Geo-Haste {pct}{suffix}")

    song_val = clean.get("song")
    march_keys = [k for k in ("victory", "advancing", "honor") if k in s]
    if song_val is not None:
        m_bits = [f"Song +{song_val}"]
        if "victory" in s:
            ex = " (exact)" if "victory" in exact_haste else ""
            m_bits.append(f"Victory {_format_pct(s['victory'], exact=('victory' in exact_haste))}{ex}")
        if "honor" in s:
            ex = " (exact)" if "honor" in exact_haste else ""
            m_bits.append(f"Honor {_format_pct(s['honor'], exact=('honor' in exact_haste))}{ex}")
        if "advancing" in exact_haste and "advancing" in s:
            m_bits.append(f"Advancing {_format_pct(s['advancing'], exact=True)} (exact)")
        parts.append(", ".join(m_bits))
    elif march_keys:
        labels = {"victory": "Victory", "advancing": "Advancing", "honor": "Honor"}
        m_bits = [f"{labels[k]} {_format_pct(s[k], exact=True)} (exact)" for k in march_keys]
        parts.append(", ".join(m_bits))

    roll_val = clean.get("roll")
    if roll_val is not None and "samurai" in s and "blitzer" in s:
        parts.append(f"Roll +{roll_val}, Samurai +{s['samurai']} STP, Blitzer +{s['blitzer']}%")

    return " · ".join(parts) if parts else "No buff gear set"


def format_strength_preview(entry: dict) -> str:
    """Plain-English result line from buff_casters.strengths() — no math in the UI."""
    clean = buff_casters.clean_entry(entry)
    if not clean:
        return ""
    s = buff_casters.strengths(clean)
    exact_haste = clean.get("haste", {})
    bits: list[str] = []
    if "geo" in s:
        is_ex = "geo" in exact_haste
        bits.append(f"Geo-Haste {_format_pct(s['geo'], exact=is_ex)}{' (exact)' if is_ex else ''}")
    if "slow" in s:
        bits.append(f"Geo-Slow +{_format_pct(s['slow'])} delay")
    for key, label in (("victory", "Victory March"), ("advancing", "Advancing March"), ("honor", "Honor March")):
        if key in s:
            is_ex = key in exact_haste
            bits.append(f"{label} {_format_pct(s[key], exact=is_ex)}{' (exact)' if is_ex else ''}")
    if "samurai" in s:
        bits.append(f"Samurai Roll +{s['samurai']} STP")
    if "blitzer" in s:
        bits.append(f"Blitzer's Roll +{s['blitzer']}%")
    return "  ·  ".join(bits)


def validate_name(raw: str) -> tuple[str | None, str | None]:
    """Validate character name (1-16 ASCII letters after trimming). Returns (cleaned, error)."""
    cleaned = (raw or "").strip()
    if not cleaned:
        return None, "Enter a character name."
    if len(cleaned) > 16:
        return None, "Character names can be at most 16 letters."
    if not _NAME_RE.fullmatch(cleaned):
        return None, "Use 1 to 16 English letters (A–Z) with no spaces or symbols."
    return cleaned, None


def validate_whole(raw: str, limit: int, label: str) -> tuple[int | None, str | None]:
    """Validate optional whole number in [0, limit]. Empty string means untouched (None)."""
    txt = (raw or "").strip()
    if not txt:
        return None, None
    if not _INT_RE.fullmatch(txt):
        return None, f"{label} must be a whole number from 0 to {limit}."
    val = int(txt)
    if not (0 <= val <= limit):
        return None, f"{label} must be a whole number from 0 to {limit}."
    return val, None


def validate_exact_haste(raw: str, label: str) -> tuple[int | float | None, str | None]:
    """Validate optional exact haste percentage in [0, 100]. Empty string means untouched (None)."""
    txt = (raw or "").strip()
    if not txt:
        return None, None
    if not _NUM_RE.fullmatch(txt):
        return None, f"{label} must be a number from 0 to 100."
    try:
        val = float(txt)
    except ValueError:
        return None, f"{label} must be a number from 0 to 100."
    if not math.isfinite(val) or not (0.0 <= val <= 100.0):
        return None, f"{label} must be a number from 0 to 100."
    if val.is_integer() and "." not in txt:
        return int(val), None
    return val, None


def connected_character_names(bridge) -> list[str]:
    """Return online character names from bridge.sessions() (falling back to single-session state)."""
    if bridge is None:
        return []
    names: list[str] = []
    seen: set[str] = set()
    sessions_fn = getattr(bridge, "sessions", None)
    if callable(sessions_fn):
        for s in sessions_fn() or ():
            ch = (s.get("character") or "").strip() if isinstance(s, dict) else ""
            if ch and ch.casefold() not in seen:
                seen.add(ch.casefold())
                names.append(ch)
    if not names and getattr(bridge, "connected", False):
        state = getattr(bridge, "state", None) or {}
        ch = (state.get("player_name") or "").strip()
        if ch:
            names.append(ch)
    return names


class _SavedPlayerRow(QFrame):
    """One row in the Saved players list with inline Edit and one-step confirm Remove."""

    edit_requested = Signal(str)
    remove_confirmed = Signal(str)
    confirm_toggled = Signal(str, bool)

    def __init__(self, display_name: str, summary: str, *, active_edit: bool = False, parent=None):
        super().__init__(parent)
        self.display_name = display_name
        self._confirming = False
        self.setObjectName("SavedPlayerRow")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 7, 10, 7)
        lay.setSpacing(10)

        text_col = QVBoxLayout()
        text_col.setContentsMargins(0, 0, 0, 0)
        text_col.setSpacing(2)

        self.name_lbl = widgets.label(display_name)
        self.name_lbl.setStyleSheet("font-weight: 600; background: transparent;")
        self.summary_lbl = widgets.label(summary, "Caption", wrap=True)
        theme.set_style(self.summary_lbl, "color: @MUTED@; background: transparent;")
        text_col.addWidget(self.name_lbl)
        text_col.addWidget(self.summary_lbl)
        lay.addLayout(text_col, 1)

        self.edit_btn = widgets.button("Edit", "ghost", on_click=lambda: self.edit_requested.emit(self.display_name))
        self.edit_btn.setAccessibleName(f"Edit {display_name}")

        self.remove_btn = widgets.button("Remove", "ghost", on_click=self._begin_confirm)
        self.remove_btn.setAccessibleName(f"Remove {display_name}")

        self.confirm_lbl = widgets.label(f"Remove {display_name}?", "Caption")
        theme.set_style(self.confirm_lbl, "color: @DANGER@; font-weight: 600; background: transparent;")
        self.confirm_btn = widgets.button(
            "Confirm remove", "danger", on_click=lambda: self.remove_confirmed.emit(self.display_name),
        )
        self.confirm_btn.setAccessibleName(f"Confirm remove {display_name}")
        self.cancel_confirm_btn = widgets.button("Cancel", "ghost", on_click=self.cancel_confirm)
        self.cancel_confirm_btn.setAccessibleName(f"Cancel removing {display_name}")

        lay.addWidget(self.edit_btn, 0, Qt.AlignVCenter)
        lay.addWidget(self.remove_btn, 0, Qt.AlignVCenter)
        lay.addWidget(self.confirm_lbl, 0, Qt.AlignVCenter)
        lay.addWidget(self.confirm_btn, 0, Qt.AlignVCenter)
        lay.addWidget(self.cancel_confirm_btn, 0, Qt.AlignVCenter)

        self._active_edit = active_edit
        self._sync_confirm_ui()

    def _begin_confirm(self) -> None:
        self._confirming = True
        self._sync_confirm_ui()
        self.confirm_toggled.emit(self.display_name, True)
        self.confirm_btn.setFocus(Qt.OtherFocusReason)

    def cancel_confirm(self) -> None:
        if not self._confirming:
            return
        self._confirming = False
        self._sync_confirm_ui()
        self.confirm_toggled.emit(self.display_name, False)

    def _sync_confirm_ui(self) -> None:
        self.edit_btn.setVisible(not self._confirming)
        self.remove_btn.setVisible(not self._confirming)
        self.confirm_lbl.setVisible(self._confirming)
        self.confirm_btn.setVisible(self._confirming)
        self.cancel_confirm_btn.setVisible(self._confirming)
        if self._active_edit:
            theme.set_style(
                self,
                "QFrame#SavedPlayerRow { background: @SELECTED_WASH@; border: 1px solid @ACCENT_BORDER@; "
                "border-radius: 6px; }",
            )
        else:
            theme.set_style(
                self,
                "QFrame#SavedPlayerRow { background: @SURFACE_2@; border: 1px solid @SUBTLE_BORDER@; "
                "border-radius: 6px; }",
            )

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape and self._confirming:
            self.cancel_confirm()
            self.remove_btn.setFocus(Qt.OtherFocusReason)
            return
        super().keyPressEvent(event)


class SavedBuffCastersSection(QFrame):
    """Saved players' buff gear section embedded in the Stats Overlay card."""

    casters_changed = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self._editing_original_key: str | None = None
        self._editing_original_entry: dict | None = None
        self._row_widgets: dict[str, _SavedPlayerRow] = {}
        self._duplicate_target: str | None = None
        self._syncing_form = False

        self.setObjectName("SavedBuffCastersSection")
        theme.set_style(
            self,
            "QFrame#SavedBuffCastersSection { background: @SURFACE@; border: 1px solid @BORDER@; border-radius: 8px; }",
        )

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(10)

        # Header row: title + count + Add button
        hdr_title = widgets.label("Saved players")
        hdr_title.setStyleSheet("font-weight: 600; background: transparent;")
        self.count_lbl = widgets.label("", "Caption")
        theme.set_style(self.count_lbl, "color: @MUTED@; background: transparent;")
        self.add_btn = widgets.button("Add player", "", on_click=self.open_add)
        self.add_btn.setAccessibleName("Add saved player")
        outer.addLayout(widgets.hbox(hdr_title, self.count_lbl, None, self.add_btn))

        # Limits in one or two plain lines
        self.limits_lbl = widgets.label(
            "Save another player's Geomancer, Bard, or Corsair gear once so the overlay estimates their buffs. "
            "Applies only when the overlay knows who cast the buff; Entrust, Bolster, Soul Voice, Marcato, "
            "Crooked Cards, and similar abilities aren't counted.",
            "Caption", wrap=True,
        )
        theme.set_style(self.limits_lbl, "color: @MUTED@; background: transparent;")
        outer.addWidget(self.limits_lbl)

        # Protocol update note (only shown when connected addon lacks buff_casters_protocol)
        self.update_note = AddonUpdateNote(
            "Update the VanadielNexus addon in game to use saved players' buff gear.",
            check=addon_needs_buff_casters_update,
        )
        outer.addWidget(self.update_note)

        # Filter bar (shown automatically once the list is long)
        self.filter_row = QWidget()
        self.filter_row.setStyleSheet("background: transparent;")
        fl = QHBoxLayout(self.filter_row)
        fl.setContentsMargins(0, 0, 0, 0)
        fl.setSpacing(8)
        self.filter_edit = QLineEdit()
        self.filter_edit.setAccessibleName("Filter saved players")
        self.filter_edit.setPlaceholderText("Filter saved players by name or gear…")
        self.filter_edit.setClearButtonEnabled(True)
        self.filter_edit.textChanged.connect(lambda _t: self._rebuild_list())
        self.filter_count_lbl = widgets.label("", "Caption")
        theme.set_style(self.filter_count_lbl, "color: @MUTED@; background: transparent;")
        fl.addWidget(self.filter_edit, 1)
        fl.addWidget(self.filter_count_lbl, 0)
        self.filter_row.hide()
        outer.addWidget(self.filter_row)

        # Empty state line
        self.empty_lbl = widgets.label(
            "No saved players yet. Add a Geomancer, Bard, or Corsair you play with so you don't have to set their gear every time.",
            "Caption", wrap=True,
        )
        theme.set_style(self.empty_lbl, "color: @FAINT@; background: transparent;")
        outer.addWidget(self.empty_lbl)

        # Scrollable list of saved players (handles 1..60+ cleanly)
        self.list_scroll = QScrollArea()
        self.list_scroll.setFrameShape(QFrame.NoFrame)
        self.list_scroll.setWidgetResizable(True)
        self.list_scroll.setMaximumHeight(260)
        self.list_scroll.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }")
        self._list_host = QWidget()
        self._list_host.setStyleSheet("background: transparent;")
        self._list_layout = QVBoxLayout(self._list_host)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.setSpacing(6)
        self.list_scroll.setWidget(self._list_host)
        outer.addWidget(self.list_scroll)

        # Inline Add / Edit panel
        self.editor_frame = self._build_editor()
        self.editor_frame.hide()
        outer.addWidget(self.editor_frame)

        self.refresh()

    # --- Editor construction ------------------------------------------------

    def _build_editor(self) -> QFrame:
        frame = QFrame()
        frame.setObjectName("SavedPlayerEditor")
        theme.set_style(
            frame,
            "QFrame#SavedPlayerEditor { background: @INSET_BG@; border: 1px solid @BORDER@; border-radius: 8px; }",
        )
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(10)

        self.editor_title = widgets.label("Add saved player")
        self.editor_title.setStyleSheet("font-weight: 600; background: transparent;")
        self.editor_status = widgets.label("", "Caption", wrap=True)
        theme.set_style(self.editor_status, "color: @ACCENT@; background: transparent;")
        self.editor_status.hide()
        lay.addLayout(widgets.hbox(self.editor_title, None, self.editor_status))

        # 1. Character name (editable combo offering connected characters)
        name_box = QVBoxLayout()
        name_box.setContentsMargins(0, 0, 0, 0)
        name_box.setSpacing(4)
        name_row = QHBoxLayout()
        name_row.setContentsMargins(0, 0, 0, 0)
        name_row.setSpacing(8)
        name_lbl = widgets.label("Character name")
        name_lbl.setMinimumWidth(116)
        name_lbl.setStyleSheet("background: transparent;")
        self.name_combo = _guard_wheel(QComboBox())
        self.name_combo.setEditable(True)
        self.name_combo.setInsertPolicy(QComboBox.NoInsert)
        self.name_combo.setAccessibleName("Character name")
        self.name_combo.setMinimumWidth(200)
        self.name_combo.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        if self.name_combo.lineEdit() is not None:
            self.name_combo.lineEdit().setPlaceholderText("Type a name or pick a connected character")
            self.name_combo.lineEdit().textChanged.connect(self._on_name_text_changed)
            self.name_combo.lineEdit().returnPressed.connect(self._on_name_return_pressed)
        self.name_combo.activated.connect(self._on_name_combo_activated)

        self.open_existing_btn = widgets.button("Open saved entry", "ghost", on_click=self._open_duplicate_target)
        self.open_existing_btn.hide()

        name_row.addWidget(name_lbl)
        name_row.addWidget(self.name_combo, 1)
        name_row.addWidget(self.open_existing_btn, 0)
        name_box.addLayout(name_row)

        self.name_error = widgets.label("", "Caption", wrap=True)
        theme.set_style(self.name_error, "color: @DANGER@; background: transparent;")
        self.name_error.hide()
        name_box.addWidget(self.name_error)
        lay.addLayout(name_box)

        # 2. Geomancer (highest single piece, 0-10)
        geo_frame, self.geo_combo, self.geo_edit, self.geo_error = self._build_single_gear_part(
            "Geomancer",
            "Highest Geomancy+ piece only (0–10). Leave blank if not set.",
            "geomancy",
            "Geomancy+",
        )
        lay.addWidget(geo_frame)

        # 3. Bard (additive song checkboxes + editable total, 0-8)
        bard_frame = self._build_bard_part()
        lay.addWidget(bard_frame)

        # 4. Corsair (highest single piece, 0-8)
        cor_frame, self.roll_combo, self.roll_edit, self.roll_error = self._build_single_gear_part(
            "Corsair",
            "Highest Phantom Roll+ piece only (0–8). Leave blank if not set.",
            "roll",
            "Roll+",
        )
        lay.addWidget(cor_frame)

        # 5. Exact haste disclosure ("Set exact haste")
        exact_wrap = QVBoxLayout()
        exact_wrap.setContentsMargins(0, 2, 0, 0)
        exact_wrap.setSpacing(6)

        exact_hdr = QHBoxLayout()
        exact_hdr.setContentsMargins(0, 0, 0, 0)
        exact_hdr.setSpacing(8)
        self.exact_toggle = QToolButton()
        self.exact_toggle.setText("▸ Set exact haste")
        self.exact_toggle.setCheckable(True)
        self.exact_toggle.setAutoRaise(True)
        self.exact_toggle.setCursor(Qt.PointingHandCursor)
        self.exact_toggle.setAccessibleName("Set exact haste")
        theme.set_style(
            self.exact_toggle,
            "QToolButton { color: @ACCENT@; font-weight: 600; background: transparent; border: none; padding: 2px 4px; }"
            "QToolButton:hover, QToolButton:focus { color: @TEXT@; }",
        )
        self.exact_toggle.toggled.connect(self._on_exact_toggled)
        self.exact_badge = widgets.label("", "Caption")
        theme.set_style(self.exact_badge, "color: @MUTED@; background: transparent;")
        exact_hdr.addWidget(self.exact_toggle)
        exact_hdr.addWidget(self.exact_badge)
        exact_hdr.addStretch(1)
        exact_wrap.addLayout(exact_hdr)

        self.exact_panel = QFrame()
        self.exact_panel.setObjectName("ExactHastePanel")
        theme.set_style(
            self.exact_panel,
            "QFrame#ExactHastePanel { background: @SURFACE@; border: 1px solid @SUBTLE_BORDER@; border-radius: 6px; }",
        )
        ep_lay = QVBoxLayout(self.exact_panel)
        ep_lay.setContentsMargins(10, 8, 10, 8)
        ep_lay.setSpacing(8)

        exact_note = widgets.label(
            "Exact percentages (0 to 100%) win over the gear numbers above. Leave blank to use gear.",
            "Caption", wrap=True,
        )
        theme.set_style(exact_note, "color: @MUTED@; background: transparent;")
        ep_lay.addWidget(exact_note)

        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(8)
        self.exact_edits: dict[str, QLineEdit] = {}
        self.exact_errors: dict[str, QWidget] = {}
        for idx, (hkey, hlabel) in enumerate(_HASTE_FIELDS):
            col = idx % 2
            row = idx // 2
            cell = QVBoxLayout()
            cell.setContentsMargins(0, 0, 0, 0)
            cell.setSpacing(3)
            field_row = QHBoxLayout()
            field_row.setContentsMargins(0, 0, 0, 0)
            field_row.setSpacing(8)
            lbl = widgets.label(f"{hlabel} (%)", "Caption")
            lbl.setStyleSheet("background: transparent;")
            edit = QLineEdit()
            edit.setAccessibleName(f"{hlabel} exact percent")
            edit.setPlaceholderText("From gear")
            edit.setMinimumWidth(108)
            edit.setMaximumWidth(136)
            edit.textChanged.connect(self._on_form_changed)
            field_row.addWidget(lbl, 1)
            field_row.addWidget(edit, 0)
            cell.addLayout(field_row)
            err = widgets.label("", "Caption", wrap=True)
            theme.set_style(err, "color: @DANGER@; background: transparent;")
            err.hide()
            cell.addWidget(err)
            grid.addLayout(cell, row, col)
            self.exact_edits[hkey] = edit
            self.exact_errors[hkey] = err
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        ep_lay.addLayout(grid)
        self.exact_panel.hide()
        exact_wrap.addWidget(self.exact_panel)
        lay.addLayout(exact_wrap)

        # 6. Result line (live strengths() preview)
        self.result_box = QFrame()
        self.result_box.setObjectName("SavedPlayerResult")
        theme.set_style(
            self.result_box,
            "QFrame#SavedPlayerResult { background: @SURFACE@; border: 1px solid @ACCENT_BORDER@; border-radius: 6px; }",
        )
        rl = QVBoxLayout(self.result_box)
        rl.setContentsMargins(10, 8, 10, 8)
        rl.setSpacing(2)
        res_hdr = widgets.label("Overlay will use", "Caption")
        theme.set_style(res_hdr, "color: @MUTED@; font-weight: 600; background: transparent;")
        self.result_lbl = widgets.label("", wrap=True)
        self.result_lbl.setStyleSheet("background: transparent;")
        self.result_note = widgets.label("Haste preview is before the 43.75% magic haste cap.", "Caption", wrap=True)
        theme.set_style(self.result_note, "color: @FAINT@; background: transparent;")
        rl.addWidget(res_hdr)
        rl.addWidget(self.result_lbl)
        rl.addWidget(self.result_note)
        lay.addWidget(self.result_box)

        # Form-level error (e.g. nothing filled in)
        self.form_error = widgets.label("", "Caption", wrap=True)
        theme.set_style(self.form_error, "color: @DANGER@; background: transparent;")
        self.form_error.hide()
        lay.addWidget(self.form_error)

        # Footer buttons
        self.save_btn = widgets.button("Save player", "primary", on_click=self._on_save_clicked)
        self.cancel_btn = widgets.button("Cancel", "ghost", on_click=self.close_editor)
        lay.addLayout(widgets.hbox(None, self.cancel_btn, self.save_btn))
        return frame

    def _build_single_gear_part(self, title: str, subtitle: str, field: str, num_label: str):
        box = QFrame()
        box.setObjectName("SavedPlayerPart")
        theme.set_style(
            box,
            "QFrame#SavedPlayerPart { background: @SURFACE@; border: 1px solid @SUBTLE_BORDER@; border-radius: 6px; }",
        )
        lay = QVBoxLayout(box)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(6)

        t_lbl = widgets.label(title)
        t_lbl.setStyleSheet("font-weight: 600; background: transparent;")
        s_lbl = widgets.label(subtitle, "Caption", wrap=True)
        theme.set_style(s_lbl, "color: @MUTED@; background: transparent;")
        lay.addWidget(t_lbl)
        lay.addWidget(s_lbl)

        combo = _guard_wheel(QComboBox())
        combo.setAccessibleName(f"{title} gear")
        combo.addItem("Not set", None)
        for label, bonus in buff_casters.gear_choices(field):
            combo.addItem(f"{label} (+{bonus})", bonus)
        combo.addItem("Custom number", _CUSTOM_SENTINEL)
        combo.setMinimumWidth(190)

        edit = QLineEdit()
        edit.setAccessibleName(f"{num_label} value")
        edit.setPlaceholderText("Not set")
        edit.setMinimumWidth(98)
        edit.setMaximumWidth(116)
        edit.setAlignment(Qt.AlignRight)

        err = widgets.label("", "Caption", wrap=True)
        theme.set_style(err, "color: @DANGER@; background: transparent;")
        err.hide()

        combo.currentIndexChanged.connect(lambda _i, f=field, c=combo, e=edit: self._on_single_combo_changed(f, c, e))
        edit.textChanged.connect(lambda _t, f=field, c=combo, e=edit: self._on_single_edit_changed(f, c, e))

        val_lbl = widgets.label(num_label, "Caption")
        val_lbl.setStyleSheet("background: transparent;")
        row = QHBoxLayout()
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(8)
        row.addWidget(combo, 1)
        row.addWidget(val_lbl, 0)
        row.addWidget(edit, 0)
        lay.addLayout(row)
        lay.addWidget(err)
        return box, combo, edit, err

    def _build_bard_part(self) -> QFrame:
        box = QFrame()
        box.setObjectName("SavedPlayerPart")
        theme.set_style(
            box,
            "QFrame#SavedPlayerPart { background: @SURFACE@; border: 1px solid @SUBTLE_BORDER@; border-radius: 6px; }",
        )
        lay = QVBoxLayout(box)
        lay.setContentsMargins(10, 8, 10, 8)
        lay.setSpacing(6)

        t_lbl = widgets.label("Bard")
        t_lbl.setStyleSheet("font-weight: 600; background: transparent;")
        s_lbl = widgets.label(
            "March+ and All Songs+ add up (0–8; Honor March caps at +4). Leave blank if not set.",
            "Caption", wrap=True,
        )
        theme.set_style(s_lbl, "color: @MUTED@; background: transparent;")
        lay.addWidget(t_lbl)
        lay.addWidget(s_lbl)

        pieces_host = QWidget()
        pieces_host.setStyleSheet("background: transparent;")
        pieces_host.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
        flow = widgets.FlowLayout(pieces_host, spacing=10)
        self.song_checks: list[tuple[QCheckBox, str, int]] = []
        for label, bonus in buff_casters.gear_choices("song"):
            cb = QCheckBox(f"{label} (+{bonus})")
            cb.setAccessibleName(f"Bard {label} plus {bonus}")
            cb.setStyleSheet("background: transparent;")
            cb.toggled.connect(lambda checked, b=bonus, c=cb: self._on_song_check_toggled(c, b, checked))
            flow.addWidget(cb)
            self.song_checks.append((cb, label, bonus))
        lay.addWidget(pieces_host)

        total_lbl = widgets.label("Song+ total", "Caption")
        total_lbl.setStyleSheet("background: transparent;")
        self.song_edit = QLineEdit()
        self.song_edit.setAccessibleName("Song+ total")
        self.song_edit.setPlaceholderText("Not set")
        self.song_edit.setMinimumWidth(98)
        self.song_edit.setMaximumWidth(116)
        self.song_edit.setAlignment(Qt.AlignRight)
        self.song_edit.textChanged.connect(self._on_song_edit_changed)

        self.song_error = widgets.label("", "Caption", wrap=True)
        theme.set_style(self.song_error, "color: @DANGER@; background: transparent;")
        self.song_error.hide()

        tot_row = QHBoxLayout()
        tot_row.setContentsMargins(0, 2, 0, 0)
        tot_row.setSpacing(8)
        tot_row.addWidget(total_lbl)
        tot_row.addWidget(self.song_edit)
        tot_row.addStretch(1)
        lay.addLayout(tot_row)
        lay.addWidget(self.song_error)
        return box

    # --- Raw settings helpers -----------------------------------------------

    def _raw_mapping(self) -> dict:
        raw = self.ctx.settings.get("buff_casters")
        return dict(raw) if isinstance(raw, dict) else {}

    def _saved_rows(self) -> list[tuple[str, dict]]:
        """Deduplicated display rows [(display_name, entry_dict)] sorted alphabetically."""
        raw = self._raw_mapping()
        by_lower: dict[str, tuple[str, dict]] = {}
        for key, entry in raw.items():
            if not isinstance(key, str) or not isinstance(entry, dict):
                continue
            cleaned = key.strip()
            if _NAME_RE.fullmatch(cleaned):
                by_lower[cleaned.casefold()] = (cleaned, entry)
        return sorted(by_lower.values(), key=lambda kv: kv[0].casefold())

    def _find_saved_by_name(self, name: str) -> tuple[str, dict] | None:
        target = (name or "").strip().casefold()
        if not target:
            return None
        for disp, entry in self._saved_rows():
            if disp.casefold() == target:
                return disp, entry
        return None

    def _commit_mapping(self, fresh_rows: dict) -> None:
        # Always write a fresh dict so GameBridge._apply_buff_casters notices the change.
        self.ctx.settings.set("buff_casters", dict(fresh_rows))
        sync_fn = getattr(self.ctx, "sync_small_addons", None)
        if callable(sync_fn):
            sync_fn()
        self.refresh()
        self.casters_changed.emit()

    # --- Public refresh & bridge sync ---------------------------------------

    def sync_bridge(self, bridge=None) -> None:
        br = self.ctx.bridge if bridge is None else bridge
        self.update_note.sync_bridge(br)
        self._refresh_connected_names(br)

    def _refresh_connected_names(self, bridge) -> None:
        names = connected_character_names(bridge)
        current_text = self.name_combo.currentText()
        b = self.name_combo.blockSignals(True)
        le = self.name_combo.lineEdit()
        le_b = le.blockSignals(True) if le is not None else False
        self.name_combo.clear()
        for ch in names:
            self.name_combo.addItem(ch, ch)
        self.name_combo.setCurrentText(current_text)
        if le is not None:
            le.blockSignals(le_b)
        self.name_combo.blockSignals(b)

    def refresh(self) -> None:
        self.sync_bridge(self.ctx.bridge)
        self._rebuild_list()

    def _rebuild_list(self) -> None:
        rows = self._saved_rows()
        total = len(rows)
        self.count_lbl.setText("" if total == 0 else f"({total} saved)")

        long_list = total >= _FILTER_THRESHOLD
        self.filter_row.setVisible(long_list)
        if not long_list and self.filter_edit.text():
            b = self.filter_edit.blockSignals(True)
            self.filter_edit.clear()
            self.filter_edit.blockSignals(b)

        needle = self.filter_edit.text().strip().casefold() if long_list else ""
        filtered: list[tuple[str, dict, str]] = []
        for disp, entry in rows:
            summary = summarize_entry(entry)
            if needle and needle not in disp.casefold() and needle not in summary.casefold():
                continue
            filtered.append((disp, entry, summary))

        if long_list:
            self.filter_count_lbl.setText(
                f"{len(filtered)} of {total}" if needle else f"{total} players"
            )

        while self._list_layout.count():
            item = self._list_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        self._row_widgets.clear()

        if total == 0:
            self.empty_lbl.setText(
                "No saved players yet. Add a Geomancer, Bard, or Corsair you play with "
                "so you don't have to set their gear every time."
            )
            self.empty_lbl.show()
            self.list_scroll.hide()
            return

        if not filtered:
            self.empty_lbl.setText("No saved players match that filter.")
            self.empty_lbl.show()
            self.list_scroll.hide()
            return

        self.empty_lbl.hide()
        self.list_scroll.show()
        editing_cf = self._editing_original_key.casefold() if self._editing_original_key else None
        for disp, _entry, summary in filtered:
            row_w = _SavedPlayerRow(
                disp, summary, active_edit=(editing_cf is not None and disp.casefold() == editing_cf),
                parent=self._list_host,
            )
            row_w.edit_requested.connect(self.open_edit)
            row_w.remove_confirmed.connect(self._remove_player)
            row_w.confirm_toggled.connect(self._on_row_confirm_toggled)
            self._list_layout.addWidget(row_w)
            self._row_widgets[disp.casefold()] = row_w
        self._list_layout.addStretch(1)

        # Fit compact height for short lists; cap at 260px so 60 rows scroll cleanly
        visible_rows = len(filtered)
        if visible_rows <= 5:
            self.list_scroll.setMinimumHeight(0)
            self.list_scroll.setMaximumHeight(max(64, visible_rows * 58 + 10))
        else:
            self.list_scroll.setMinimumHeight(180)
            self.list_scroll.setMaximumHeight(260)

    def _on_row_confirm_toggled(self, name: str, active: bool) -> None:
        if not active:
            return
        for cf, row_w in self._row_widgets.items():
            if cf != name.casefold():
                row_w.cancel_confirm()

    # --- Open / Close Add & Edit --------------------------------------------

    def open_add(self) -> None:
        self._editing_original_key = None
        self._editing_original_entry = None
        self._duplicate_target = None
        self.editor_title.setText("Add saved player")
        self.editor_status.hide()
        self._populate_form("", {})
        self.editor_frame.show()
        self._rebuild_list()
        self.name_combo.setFocus(Qt.OtherFocusReason)
        if self.name_combo.lineEdit() is not None:
            self.name_combo.lineEdit().selectAll()

    def open_edit(self, display_name: str, *, notice: str = "") -> None:
        found = self._find_saved_by_name(display_name)
        if found is None:
            return
        saved_name, entry = found
        self._editing_original_key = saved_name
        self._editing_original_entry = dict(entry)
        self._duplicate_target = None
        self.editor_title.setText(f"Edit {saved_name}")
        if notice:
            self.editor_status.setText(notice)
            self.editor_status.show()
        else:
            self.editor_status.hide()
        self._populate_form(saved_name, entry)
        self.editor_frame.show()
        self._rebuild_list()
        self.geo_combo.setFocus(Qt.OtherFocusReason)

    def close_editor(self) -> None:
        self._editing_original_key = None
        self._editing_original_entry = None
        self._duplicate_target = None
        self.editor_frame.hide()
        self.editor_status.hide()
        self._rebuild_list()

    def _populate_form(self, name: str, entry: dict) -> None:
        self._syncing_form = True
        try:
            self._refresh_connected_names(self.ctx.bridge)
            self.name_combo.setCurrentText(name)
            clean = buff_casters.clean_entry(entry)

            # Geomancer
            geo = clean.get("geomancy")
            self.geo_edit.setText("" if geo is None else str(geo))
            self._sync_single_combo_to_value(self.geo_combo, geo)

            # Bard
            song = clean.get("song")
            self.song_edit.setText("" if song is None else str(song))
            for cb, _lbl, bonus in self.song_checks:
                cb.setChecked(song == 0 and bonus == 0)

            # Corsair
            roll = clean.get("roll")
            self.roll_edit.setText("" if roll is None else str(roll))
            self._sync_single_combo_to_value(self.roll_combo, roll)

            # Exact haste
            haste = clean.get("haste", {})
            for hkey, edit in self.exact_edits.items():
                val = haste.get(hkey)
                edit.setText("" if val is None else f"{val:g}")
            has_exact = bool(haste)
            self.exact_toggle.setChecked(has_exact)
            self.exact_panel.setVisible(has_exact)
            self.exact_toggle.setText("▾ Set exact haste" if has_exact else "▸ Set exact haste")
        finally:
            self._syncing_form = False

        self._clear_errors()
        self._update_preview_and_validation(show_empty_name_error=False)

    def _clear_errors(self) -> None:
        for lbl in (self.name_error, self.geo_error, self.song_error, self.roll_error, self.form_error):
            lbl.clear()
            lbl.hide()
        for lbl in self.exact_errors.values():
            lbl.clear()
            lbl.hide()
        self.open_existing_btn.hide()

    # --- Form synchronization -----------------------------------------------

    def _sync_single_combo_to_value(self, combo: QComboBox, value: int | None) -> None:
        b = combo.blockSignals(True)
        try:
            if value is None:
                combo.setCurrentIndex(0)
                return
            if combo.currentData() == value:
                return
            idx = combo.findData(value)
            if idx >= 0:
                combo.setCurrentIndex(idx)
            else:
                custom_idx = combo.findData(_CUSTOM_SENTINEL)
                if custom_idx >= 0:
                    combo.setCurrentIndex(custom_idx)
        finally:
            combo.blockSignals(b)

    def _on_single_combo_changed(self, _field: str, combo: QComboBox, edit: QLineEdit) -> None:
        if self._syncing_form:
            return
        data = combo.currentData()
        if data == _CUSTOM_SENTINEL:
            edit.setFocus(Qt.OtherFocusReason)
            edit.selectAll()
            return
        self._syncing_form = True
        try:
            edit.setText("" if data is None else str(data))
        finally:
            self._syncing_form = False
        self._on_form_changed()

    def _on_single_edit_changed(self, field: str, combo: QComboBox, edit: QLineEdit) -> None:
        if self._syncing_form:
            return
        val, err = validate_whole(edit.text(), _FIELD_LIMITS[field], field.title())
        if err is not None:
            b = combo.blockSignals(True)
            custom_idx = combo.findData(_CUSTOM_SENTINEL)
            if custom_idx >= 0:
                combo.setCurrentIndex(custom_idx)
            combo.blockSignals(b)
        else:
            self._sync_single_combo_to_value(combo, val)
        self._on_form_changed()

    def _on_song_check_toggled(self, source_cb: QCheckBox, bonus: int, checked: bool) -> None:
        if self._syncing_form:
            return
        self._syncing_form = True
        try:
            if bonus == 0:
                if checked:
                    for cb, _lbl, b in self.song_checks:
                        if b > 0:
                            cb.setChecked(False)
                    self.song_edit.setText("0")
                else:
                    if not any(cb.isChecked() for cb, _lbl, b in self.song_checks if b > 0):
                        self.song_edit.setText("")
            else:
                if checked:
                    for cb, _lbl, b in self.song_checks:
                        if b == 0:
                            cb.setChecked(False)
                checked_pos = [b for cb, _lbl, b in self.song_checks if b > 0 and cb.isChecked()]
                if checked_pos:
                    self.song_edit.setText(str(sum(checked_pos)))
                else:
                    self.song_edit.setText("")
        finally:
            self._syncing_form = False
        self._on_form_changed()

    def _on_song_edit_changed(self, _text: str) -> None:
        if self._syncing_form:
            return
        self._syncing_form = True
        try:
            txt = self.song_edit.text().strip()
            if not txt:
                for cb, _lbl, _b in self.song_checks:
                    cb.setChecked(False)
            elif txt == "0":
                for cb, _lbl, b in self.song_checks:
                    cb.setChecked(b == 0)
            else:
                val, err = validate_whole(txt, _FIELD_LIMITS["song"], "Song+")
                checked_sum = sum(b for cb, _lbl, b in self.song_checks if b > 0 and cb.isChecked())
                if err is not None or val != checked_sum:
                    for cb, _lbl, _b in self.song_checks:
                        cb.setChecked(False)
        finally:
            self._syncing_form = False
        self._on_form_changed()

    def _on_exact_toggled(self, checked: bool) -> None:
        self.exact_panel.setVisible(checked)
        self.exact_toggle.setText("▾ Set exact haste" if checked else "▸ Set exact haste")

    def _on_name_combo_activated(self, _idx: int) -> None:
        if self._syncing_form:
            return
        picked = self.name_combo.currentText().strip()
        if self._editing_original_key is None:
            existing = self._find_saved_by_name(picked)
            if existing is not None:
                self.open_edit(existing[0], notice=f"Opened saved entry for {existing[0]}.")
                return
        self._on_form_changed()

    def _on_name_text_changed(self, _text: str) -> None:
        if self._syncing_form:
            return
        self._on_form_changed()

    def _on_name_return_pressed(self) -> None:
        if self._duplicate_target is not None:
            self._open_duplicate_target()

    def _open_duplicate_target(self) -> None:
        target = self._duplicate_target
        if target is not None:
            self.open_edit(target, notice=f"Opened saved entry for {target}.")

    def _on_form_changed(self) -> None:
        if self._syncing_form:
            return
        self.form_error.hide()
        self._update_preview_and_validation(show_empty_name_error=False)

    # --- Live validation & strengths() preview ------------------------------

    def _collect_form(self, *, show_empty_name_error: bool) -> tuple[str | None, dict, list[tuple[QWidget, str]]]:
        """Parse every field, show inline field errors, and return (valid_name, candidate_entry, errors)."""
        errors: list[tuple[QWidget, str]] = []
        raw_name = self.name_combo.currentText()
        cleaned_name, name_err = validate_name(raw_name)
        self._duplicate_target = None

        if name_err is not None:
            if raw_name.strip() or show_empty_name_error:
                self.name_error.setText(name_err)
                self.name_error.show()
                errors.append((self.name_combo, name_err))
            else:
                self.name_error.hide()
            self.open_existing_btn.hide()
        else:
            existing = self._find_saved_by_name(cleaned_name)
            same_as_editing = (
                existing is not None
                and self._editing_original_key is not None
                and existing[0].casefold() == self._editing_original_key.casefold()
            )
            if existing is not None and not same_as_editing:
                self._duplicate_target = existing[0]
                self.open_existing_btn.setText(f"Open {existing[0]}")
                self.open_existing_btn.show()
                self.name_error.setText(f"{existing[0]} is already saved — open it to edit instead of adding a second entry.")
                self.name_error.show()
            else:
                self.name_error.hide()
                self.open_existing_btn.hide()

        candidate: dict = {}

        geo_val, geo_err = validate_whole(self.geo_edit.text(), _FIELD_LIMITS["geomancy"], "Geomancy+")
        if geo_err:
            self.geo_error.setText(geo_err)
            self.geo_error.show()
            errors.append((self.geo_edit, geo_err))
        else:
            self.geo_error.hide()
            if geo_val is not None:
                candidate["geomancy"] = geo_val

        song_val, song_err = validate_whole(self.song_edit.text(), _FIELD_LIMITS["song"], "Song+")
        if song_err:
            self.song_error.setText(song_err)
            self.song_error.show()
            errors.append((self.song_edit, song_err))
        else:
            self.song_error.hide()
            if song_val is not None:
                candidate["song"] = song_val

        roll_val, roll_err = validate_whole(self.roll_edit.text(), _FIELD_LIMITS["roll"], "Roll+")
        if roll_err:
            self.roll_error.setText(roll_err)
            self.roll_error.show()
            errors.append((self.roll_edit, roll_err))
        else:
            self.roll_error.hide()
            if roll_val is not None:
                candidate["roll"] = roll_val

        exact: dict = {}
        exact_count = 0
        for hkey, hlabel in _HASTE_FIELDS:
            edit = self.exact_edits[hkey]
            err_lbl = self.exact_errors[hkey]
            val, err = validate_exact_haste(edit.text(), hlabel)
            if err:
                err_lbl.setText(err)
                err_lbl.show()
                errors.append((edit, err))
            else:
                err_lbl.hide()
                if val is not None:
                    exact[hkey] = val
                    exact_count += 1
        if exact:
            candidate["haste"] = exact

        self.exact_badge.setText(f"{exact_count} set" if exact_count else "")
        return cleaned_name, candidate, errors

    def _update_preview_and_validation(self, *, show_empty_name_error: bool) -> tuple[str | None, dict, list[tuple[QWidget, str]]]:
        cleaned_name, candidate, errors = self._collect_form(show_empty_name_error=show_empty_name_error)
        preview = format_strength_preview(candidate)
        if preview:
            self.result_lbl.setText(preview)
            theme.set_style(self.result_lbl, "color: @TEXT@; font-weight: 500; background: transparent;")
            has_haste = any(k in buff_casters.strengths(candidate) for k in ("geo", "victory", "advancing", "honor"))
            self.result_note.setVisible(has_haste)
        else:
            self.result_lbl.setText("Fill in Geomancer, Bard, Corsair, or exact haste to see what the overlay will use.")
            theme.set_style(self.result_lbl, "color: @FAINT@; background: transparent;")
            self.result_note.hide()
        return cleaned_name, candidate, errors

    # --- Save & Remove ------------------------------------------------------

    def _on_save_clicked(self) -> None:
        cleaned_name, candidate, errors = self._update_preview_and_validation(show_empty_name_error=True)

        # In Add mode, a name that is already saved opens that entry instead of making a second one.
        if self._duplicate_target is not None:
            if self._editing_original_key is None:
                self.open_edit(self._duplicate_target, notice=f"Opened saved entry for {self._duplicate_target}.")
                return
            # In Edit mode renaming to a different existing player: do not duplicate or overwrite
            self.name_combo.setFocus(Qt.OtherFocusReason)
            return

        if errors:
            errors[0][0].setFocus(Qt.OtherFocusReason)
            return

        if not cleaned_name:
            self.name_combo.setFocus(Qt.OtherFocusReason)
            return

        if not buff_casters.clean_entry(candidate):
            self.form_error.setText("Fill in at least one gear bonus or exact haste percentage before saving.")
            self.form_error.show()
            return

        self.form_error.hide()

        # Build updated entry preserving any unknown fields from the original row
        updated_entry = dict(self._editing_original_entry) if isinstance(self._editing_original_entry, dict) else {}
        for field in ("geomancy", "song", "roll"):
            if field in candidate:
                updated_entry[field] = candidate[field]
            else:
                updated_entry.pop(field, None)

        orig_haste = updated_entry.get("haste")
        unknown_haste = (
            {k: v for k, v in orig_haste.items() if k not in _HASTE_KEYS}
            if isinstance(orig_haste, dict) else {}
        )
        new_haste = {**unknown_haste, **candidate.get("haste", {})}
        if new_haste:
            updated_entry["haste"] = new_haste
        else:
            updated_entry.pop("haste", None)

        # Build a brand-new mapping leaving every other player untouched
        raw = self._raw_mapping()
        fresh: dict = {}
        replace_cf = (self._editing_original_key or cleaned_name).casefold()
        replaced = False
        for key, value in raw.items():
            if isinstance(key, str) and key.strip().casefold() == replace_cf:
                if not replaced:
                    fresh[cleaned_name] = updated_entry
                    replaced = True
                continue
            fresh[key] = value
        if not replaced:
            fresh[cleaned_name] = updated_entry

        self._editing_original_key = None
        self._editing_original_entry = None
        self._duplicate_target = None
        self.editor_frame.hide()
        self.editor_status.hide()
        self._commit_mapping(fresh)

    def _remove_player(self, display_name: str) -> None:
        target_cf = display_name.strip().casefold()
        raw = self._raw_mapping()
        fresh = {
            key: value for key, value in raw.items()
            if not (isinstance(key, str) and key.strip().casefold() == target_cf)
        }
        if self._editing_original_key and self._editing_original_key.casefold() == target_cf:
            self._editing_original_key = None
            self._editing_original_entry = None
            self.editor_frame.hide()
        self._commit_mapping(fresh)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Escape and not self.editor_frame.isHidden():
            self.close_editor()
            return
        super().keyPressEvent(event)
