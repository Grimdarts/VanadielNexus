"""Treasury list editor (embedded tab + dialog wrapper). Changes stay staged until reviewed and saved."""
import os
from pathlib import Path
from xml.etree.ElementTree import ParseError
from xml.parsers.expat import ExpatError

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QFrame, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QSizePolicy,
    QStackedWidget, QTabBar, QVBoxLayout, QWidget,
)

from ..core import item_res, treasury_rules, windower
from . import theme, widgets

FILE_ERRORS = (OSError, ValueError, ParseError, ExpatError)
UNKNOWN_ITEM_NOTE = "no item has this name"
NO_SETTINGS_TEXT = "Load Treasury in game once so it can create its settings file."


def _norm_dir(path: str | None) -> str:
    if not path:
        return ""
    return os.path.normcase(os.path.normpath(str(path)))


def _find_treasury_row(windower_dir: str | None) -> dict | None:
    if not windower_dir or not windower.is_windower_dir(windower_dir):
        return None
    for row in windower.list_addons(windower_dir):
        if str(row.get("name") or "").lower() == "treasury":
            return row
    return None


def describe_treasury_status(row: dict | None, bridge, windower_dir: str | None) -> dict:
    """Summarize Treasury's install/load state using addon_details_panel's shared session helpers."""
    if not windower_dir or not windower.is_windower_dir(windower_dir):
        return {
            "state": "not_installed",
            "pill": "Not installed",
            "tone": "",
            "detail": "Windower folder not found. These lists are off.",
            "action": "Choose your Windower folder in Settings to see Treasury.",
        }
    if row is None:
        return {
            "state": "not_installed",
            "pill": "Not installed",
            "tone": "",
            "detail": "Treasury is not installed in Windower. These lists are off.",
            "action": "Install the Treasury addon in Windower if you want automatic Pass, Lot, and Drop rules.",
        }

    from .addon_details_panel import character_loaded_entries, session_list_for_bridge

    sessions = session_list_for_bridge(bridge)
    entries = [e for e in character_loaded_entries(row, sessions, (), store=None) if e["online"]]
    autoload = bool(row.get("autoload"))
    sources = [s for s in (row.get("autoload_sources") or ()) if s]
    sources_text = ", ".join(sources)
    has_settings = treasury_rules.settings_path(windower_dir) is not None

    any_nexus_loaded = any(e["status"] == "nexus" for e in entries)
    any_startup_online = any(e["status"] == "startup" for e in entries)

    char_parts = []
    for entry in entries:
        who = entry["character"]
        st = entry["status"]
        if st == "nexus":
            char_parts.append(f"{who}: loaded by Nexus")
        elif st == "startup":
            char_parts.append(f"{who}: starts with the game")
        elif st == "nexus_off":
            char_parts.append(f"{who}: unloaded by Nexus (Nexus hasn't seen it load since)")
        else:
            char_parts.append(f"{who}: Nexus hasn't seen it load")

    if any_nexus_loaded or any_startup_online or autoload:
        pill = "Loaded" if any_nexus_loaded else "Starts with the game"
        detail_parts = []
        if autoload:
            if sources_text:
                detail_parts.append(f"Starts with the game ({sources_text}).")
            else:
                detail_parts.append("Starts with the game.")
        if char_parts:
            detail_parts.append(" · ".join(char_parts) + ".")
        detail_parts.append("Nexus can't see a manual //lua load.")
        action = (
            NO_SETTINGS_TEXT
            if not has_settings
            else "After saving changes, press Reload Treasury or type //lua reload treasury in game."
        )
        return {
            "state": "active",
            "pill": pill,
            "tone": "success",
            "detail": " ".join(detail_parts),
            "action": action,
        }

    # Installed, does not start with the game, and Nexus has not seen it load on any online character.
    detail_parts = ["Treasury is installed and doesn't start with the game."]
    if char_parts:
        detail_parts.append(" · ".join(char_parts) + ".")
    else:
        detail_parts.append("Nexus hasn't seen it load.")
    detail_parts.append("Nexus can't see a manual //lua load.")
    action = (
        NO_SETTINGS_TEXT
        if not has_settings
        else "You can edit these lists now; they take effect once Treasury is loaded in game."
    )
    return {
        "state": "installed_idle",
        "pill": "Installed · not seen loaded",
        "tone": "warning",
        "detail": " ".join(detail_parts),
        "action": action,
    }


class _RulesListWidget(QListWidget):
    """Rules list that removes selected entries on Delete for keyboard use."""

    delete_requested = Signal()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Delete and self.selectedItems():
            self.delete_requested.emit()
            event.accept()
            return
        super().keyPressEvent(event)


def open_treasury_editor(parent, ctx):
    path = treasury_rules.settings_path(ctx.windower_dir) if ctx.windower_dir else None
    if path is None:
        QMessageBox.information(parent, "Treasury lists", NO_SETTINGS_TEXT)
        return
    try:
        editor = TreasuryEditor(parent, ctx, path)
    except FILE_ERRORS as error:
        QMessageBox.warning(parent, "Treasury lists", f"Couldn't open Treasury's lists. {error}")
        return
    editor.exec()


class TreasuryPanel(QWidget):
    """In-page Treasury lists editor. Loads XML and item names lazily on first open (no timers)."""

    unsaved_changed = Signal(bool)

    def __init__(
        self,
        ctx,
        parent=None,
        *,
        path: Path | None = None,
        show_status_card: bool = True,
        preview_fn=None,
        confirm_fn=None,
    ):
        super().__init__(parent)
        self.ctx = ctx
        self._explicit_path = Path(path) if path is not None else None
        self._show_status_card = show_status_card
        self._preview_hook = preview_fn
        self._confirm_hook = confirm_fn

        self.rules: treasury_rules.RulesFile | None = None
        self.names: treasury_rules.ItemNames = treasury_rules.ItemNames({})
        self.reload_ready = False
        self._loaded = False
        self._loaded_windower_dir = ""
        self._addon_row: dict | None = None
        self._addon_row_known = False
        self._last_unsaved = False
        self._disk_changed = False

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 4, 0, 0)
        outer.setSpacing(10)

        # --- Top status & context card (plain words; NEVER load/unload/startup buttons) ---
        self.status_card = QFrame()
        self.status_card.setObjectName("Panel")
        sc_lay = QVBoxLayout(self.status_card)
        sc_lay.setContentsMargins(14, 10, 14, 10)
        sc_lay.setSpacing(6)

        self.intro_label = widgets.label(
            "These lists belong to the Treasury addon and do nothing without it. "
            "Loot Pop-ups don't need Treasury.",
            wrap=True,
        )
        self.intro_label.setTextFormat(Qt.PlainText)
        sc_lay.addWidget(self.intro_label)

        status_row = QHBoxLayout()
        status_row.setContentsMargins(0, 0, 0, 0)
        status_row.setSpacing(10)
        self.status_pill = widgets.pill("Checking…", "")
        self.status_label = widgets.label("", "Caption", wrap=True)
        self.status_label.setTextFormat(Qt.PlainText)
        theme.set_style(self.status_label, "color: @TEXT@; background: transparent;")
        status_row.addWidget(self.status_pill, 0, Qt.AlignTop)
        status_row.addWidget(self.status_label, 1)
        sc_lay.addLayout(status_row)

        self.status_action_label = widgets.label("", "Caption", wrap=True)
        self.status_action_label.setTextFormat(Qt.PlainText)
        theme.set_style(self.status_action_label, "color: @MUTED@; background: transparent;")
        sc_lay.addWidget(self.status_action_label)

        outer.addWidget(self.status_card)
        self.status_card.setVisible(show_status_card)  # after it has a parent, or it flashes as a window

        # --- Body stack: 0 = unavailable / no settings message, 1 = editor ---
        self.body_stack = QStackedWidget()
        self.body_stack.setObjectName("TreasuryBodyStack")
        self.body_stack.setStyleSheet("QStackedWidget#TreasuryBodyStack { background: transparent; }")

        empty_host = QFrame()
        empty_host.setObjectName("Panel")
        eh_lay = QVBoxLayout(empty_host)
        eh_lay.setContentsMargins(20, 24, 20, 24)
        self.empty_label = widgets.label("", wrap=True)
        self.empty_label.setTextFormat(Qt.PlainText)
        self.empty_label.setAlignment(Qt.AlignCenter)
        theme.set_style(self.empty_label, "color: @MUTED@; background: transparent;")
        eh_lay.addStretch(1)
        eh_lay.addWidget(self.empty_label)
        eh_lay.addStretch(2)
        self.body_stack.addWidget(empty_host)

        editor_host = QWidget()
        editor_host.setObjectName("TreasuryEditorBody")
        editor_host.setStyleSheet("QWidget#TreasuryEditorBody { background: transparent; }")
        ed = QVBoxLayout(editor_host)
        ed.setContentsMargins(0, 0, 0, 0)
        ed.setSpacing(8)

        # Scope picker + unsaved badge + Pass / Lot / Drop sub-tabs
        controls_row = QHBoxLayout()
        controls_row.setContentsMargins(0, 0, 0, 0)
        controls_row.setSpacing(10)
        scope_lbl = widgets.label("Apply rules to")
        self.scope = QComboBox()
        self.scope.setAccessibleName("Apply rules to")
        self.scope.setMinimumWidth(190)
        self.tabs = QTabBar()
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        self.tabs.setUsesScrollButtons(False)
        for kind in treasury_rules.LISTS:
            self.tabs.addTab(kind)
        self.unsaved_pill = widgets.pill("Unsaved changes", "warning")
        self.unsaved_pill.hide()
        controls_row.addWidget(scope_lbl)
        controls_row.addWidget(self.scope)
        controls_row.addSpacing(6)
        controls_row.addWidget(self.tabs)
        controls_row.addStretch(1)
        controls_row.addWidget(self.unsaved_pill)
        ed.addLayout(controls_row)

        self.scope_hint = widgets.label("", "Caption", wrap=True)
        self.scope_hint.setTextFormat(Qt.PlainText)
        ed.addWidget(self.scope_hint)

        # Disk-changed notice (shown when file changed on disk while edits are unsaved)
        self.disk_notice = QFrame()
        self.disk_notice.setObjectName("TreasuryDiskNotice")
        theme.set_style(
            self.disk_notice,
            "QFrame#TreasuryDiskNotice { background: @WARNING_WASH@; border: 1px solid @WARNING_BORDER@; "
            "border-radius: 8px; }",
        )
        dn_lay = QHBoxLayout(self.disk_notice)
        dn_lay.setContentsMargins(12, 8, 12, 8)
        dn_lay.setSpacing(10)
        self.disk_notice_label = widgets.label(
            "Treasury's settings file changed on disk. Your unsaved changes are kept; "
            "review them or discard them to load the updated file.",
            "Caption",
            wrap=True,
        )
        self.disk_notice_label.setTextFormat(Qt.PlainText)
        theme.set_style(self.disk_notice_label, "color: @WARNING@; background: transparent;")
        dn_lay.addWidget(self.disk_notice_label, 1)
        self.disk_notice.hide()
        ed.addWidget(self.disk_notice)

        # Main two-column list + game-item search
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)

        left_hdr = QHBoxLayout()
        left_hdr.setContentsMargins(0, 0, 0, 0)
        left_hdr.setSpacing(8)
        self.current_list_title = widgets.label("Current list")
        self.current_list_title.setStyleSheet("font-weight: 600; background: transparent;")
        self.unknown_count_label = widgets.label("", "Caption")
        self.unknown_count_label.setTextFormat(Qt.PlainText)
        theme.set_style(self.unknown_count_label, "color: @WARNING@; background: transparent;")
        self.unknown_count_label.hide()
        left_hdr.addWidget(self.current_list_title)
        left_hdr.addStretch(1)
        left_hdr.addWidget(self.unknown_count_label)
        grid.addLayout(left_hdr, 0, 0)

        self.search = QLineEdit()
        self.search.setAccessibleName("Search for items")
        self.search.setPlaceholderText("Search game items, such as storage slip or crystals")
        self.search.setClearButtonEnabled(True)
        grid.addWidget(self.search, 0, 1)

        list_style = (
            "QListWidget { background: @INSET_BG@; border: 1px solid @BORDER@; border-radius: 8px; "
            "padding: 4px; outline: none; } "
            "QListWidget:focus { border-color: @ACCENT@; } "
            "QListWidget::item { padding: 4px 8px; border-radius: 4px; } "
            "QListWidget::item:hover { background: @SURFACE_2@; } "
            "QListWidget::item:selected { background: @ROW_SELECTION_WASH@; color: @TEXT@; }"
        )
        self.rules_list = _RulesListWidget()
        self.rules_list.setAccessibleName("Current list")
        self.rules_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.rules_list.setMinimumHeight(110)
        self.rules_list.delete_requested.connect(self._remove)
        theme.set_style(self.rules_list, list_style)

        self.results = QListWidget()
        self.results.setAccessibleName("Matching items")
        self.results.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.results.setMinimumHeight(110)
        self.results.itemDoubleClicked.connect(lambda _item: self._add())
        theme.set_style(self.results, list_style)

        grid.addWidget(self.rules_list, 1, 0)
        grid.addWidget(self.results, 1, 1)

        self.remove_btn = widgets.button("Remove selected", on_click=self._remove)
        self.add_btn = widgets.button("Add selected", on_click=self._add)
        grid.addWidget(self.remove_btn, 2, 0)
        grid.addWidget(self.add_btn, 2, 1)

        self.search_hint = widgets.label(
            "Item names come only from Windower's item list. Typing only searches; select matching items to add.",
            "Caption",
            wrap=True,
        )
        self.search_hint.setTextFormat(Qt.PlainText)
        grid.addWidget(self.search_hint, 3, 1)
        ed.addLayout(grid, 1)

        # Drop list info card (AutoDrop readout — SHOW ONLY, NO SWITCH + treasure pool pass note + matches)
        self.drop_card = QFrame()
        self.drop_card.setObjectName("TreasuryDropCard")
        drop_lay = QVBoxLayout(self.drop_card)
        drop_lay.setContentsMargins(12, 9, 12, 9)
        drop_lay.setSpacing(4)

        self.autodrop_label = widgets.label("", wrap=True)
        self.autodrop_label.setTextFormat(Qt.PlainText)
        drop_lay.addWidget(self.autodrop_label)

        self.autodrop_inherited_label = widgets.label("Uses Everyone's AutoDrop setting.", "Caption", wrap=True)
        self.autodrop_inherited_label.setTextFormat(Qt.PlainText)
        self.autodrop_inherited_label.hide()
        drop_lay.addWidget(self.autodrop_inherited_label)

        self.drop_pool_note = widgets.label(
            "Treasury also passes on every Drop item in the treasure pool, even with AutoDrop off, "
            "unless it is on the Lot list too.",
            "Caption",
            wrap=True,
        )
        self.drop_pool_note.setTextFormat(Qt.PlainText)
        drop_lay.addWidget(self.drop_pool_note)

        self.drop_notice = widgets.label("", "Caption", wrap=True)
        self.drop_notice.setTextFormat(Qt.PlainText)
        drop_lay.addWidget(self.drop_notice)

        self.drop_card.hide()
        ed.addWidget(self.drop_card)

        self.feedback = QLabel()
        self.feedback.setTextFormat(Qt.PlainText)
        self.feedback.setWordWrap(True)
        self.feedback.hide()
        ed.addWidget(self.feedback)

        footer = QHBoxLayout()
        footer.setContentsMargins(0, 2, 0, 0)
        footer.setSpacing(8)
        self.discard_btn = widgets.button("Discard changes", "ghost", on_click=self._confirm_and_discard)
        self.reload_button = widgets.button("Reload Treasury", on_click=self._reload)
        self.review_button = widgets.button("Review changes…", "primary", on_click=self._review)
        footer.addWidget(self.discard_btn)
        footer.addStretch(1)
        footer.addWidget(self.reload_button)
        footer.addWidget(self.review_button)
        ed.addLayout(footer)

        self.body_stack.addWidget(editor_host)
        outer.addWidget(self.body_stack, 1)

        # Connections
        self.scope.currentIndexChanged.connect(self._refresh)
        self.tabs.currentChanged.connect(self._refresh)
        self.search.textChanged.connect(self._search)
        self.rules_list.itemSelectionChanged.connect(self._sync_action_buttons)
        self.results.itemSelectionChanged.connect(self._sync_action_buttons)

        bridge = getattr(ctx, "bridge", None)
        if bridge is not None:
            for sig_name in ("sessions_changed", "addon_state_changed", "connection_changed"):
                sig = getattr(bridge, sig_name, None)
                if sig is not None and hasattr(sig, "connect"):
                    sig.connect(self._on_live_state_changed)
        windower_sig = getattr(ctx, "windower_changed", None)
        if windower_sig is not None and hasattr(windower_sig, "connect"):
            windower_sig.connect(self.on_windower_changed)

        if self._explicit_path is not None:
            self._load_explicit_path(self._explicit_path)

    def _set_feedback(self, text: str) -> None:
        self.feedback.setText(text)
        self.feedback.setVisible(bool(text))

    # --- Theme refresh ------------------------------------------------------

    def _refresh_theme(self) -> None:
        if self._loaded and self.rules is not None:
            self._refresh()

    # --- Status updates (follows live signals without loading rules/items) ---

    def set_addon_row(self, row: dict | None) -> None:
        self._addon_row = row
        self._addon_row_known = True
        self.refresh_status()

    def refresh_status(self, *, rescan: bool = False) -> None:
        wd = getattr(self.ctx, "windower_dir", None)
        if rescan or not self._addon_row_known:
            self._addon_row = _find_treasury_row(wd)
            self._addon_row_known = True
        info = describe_treasury_status(self._addon_row, getattr(self.ctx, "bridge", None), wd)
        self._status_state = info["state"]
        self.status_pill.setText(info["pill"])
        widgets.set_tone(self.status_pill, info["tone"])
        self.status_label.setText(info["detail"])
        self.status_action_label.setText(info["action"])
        self._sync_reload_enabled()

    def _on_live_state_changed(self, *_args) -> None:
        self.refresh_status()

    def on_windower_changed(self, new_path: str = "", addon_row: dict | None = None, *, row_known: bool = False) -> None:
        wd = new_path if new_path else getattr(self.ctx, "windower_dir", "")
        if row_known:
            self._addon_row = addon_row
            self._addon_row_known = True
        else:
            self._addon_row = _find_treasury_row(wd)
            self._addon_row_known = True
        self.refresh_status()

        if self._explicit_path is not None:
            return
        if self._loaded and _norm_dir(wd) == _norm_dir(self._loaded_windower_dir):
            if self.isVisible():
                self.check_disk_changes()
            return

        # Different Windower folder: reset loaded state so it stays lazy until shown.
        self._loaded = False
        self._loaded_windower_dir = ""
        self.rules = None
        self.names = treasury_rules.ItemNames({})
        self.reload_ready = False
        self._disk_changed = False
        self.disk_notice.hide()
        self._set_feedback("")
        self._emit_unsaved_if_changed()
        if self.isVisible():
            self.on_shown()

    # --- Lazy loading & disk change detection (no timers) -------------------

    def _load_explicit_path(self, path: Path) -> None:
        self.rules = treasury_rules.RulesFile(path)
        wd = getattr(self.ctx, "windower_dir", None)
        self.names = treasury_rules.ItemNames(item_res.all_items(wd) if wd else {})
        self._loaded = True
        self._loaded_windower_dir = wd or ""
        self._populate_scopes()
        self.body_stack.setCurrentIndex(1)
        self._refresh()
        self._update_missing_items_feedback()

    def on_shown(self) -> None:
        """Called when the Treasury tab becomes visible. Loads lazily on first open; checks disk after."""
        self.refresh_status(rescan=True)
        if not self._loaded:
            self._load_from_windower()
        else:
            self.check_disk_changes()

    def _load_from_windower(self) -> None:
        wd = getattr(self.ctx, "windower_dir", None)
        self._loaded = True
        self._loaded_windower_dir = wd or ""
        self.reload_ready = False
        self._disk_changed = False
        self.disk_notice.hide()
        self._set_feedback("")

        if not wd or not windower.is_windower_dir(wd) or self._addon_row is None:
            self.rules = None
            self.names = treasury_rules.ItemNames({})
            self.empty_label.setText(
                "Treasury is not installed in Windower. These lists are off."
                if wd and windower.is_windower_dir(wd)
                else "Choose your Windower folder in Settings to edit Treasury lists."
            )
            self.body_stack.setCurrentIndex(0)
            self._emit_unsaved_if_changed()
            return

        path = treasury_rules.settings_path(wd)
        if path is None:
            self.rules = None
            self.names = treasury_rules.ItemNames({})
            self.empty_label.setText(NO_SETTINGS_TEXT)
            self.body_stack.setCurrentIndex(0)
            self._emit_unsaved_if_changed()
            return

        self.names = treasury_rules.ItemNames(item_res.all_items(wd))
        self._load_rules_file(path)

    def _load_rules_file(self, path: Path) -> None:
        try:
            self.rules = treasury_rules.RulesFile(path)
        except FILE_ERRORS as error:
            self.rules = None
            self.empty_label.setText(f"Couldn't open Treasury's lists. {error}")
            self.body_stack.setCurrentIndex(0)
            self._emit_unsaved_if_changed()
            return
        self._disk_changed = False
        self.disk_notice.hide()
        self._populate_scopes()
        self.body_stack.setCurrentIndex(1)
        self._refresh()
        self._update_missing_items_feedback()

    def _update_missing_items_feedback(self) -> None:
        if not self.names.items:
            self.search_hint.setText("Nexus couldn't find the Windower item list. You can still remove existing rules.")
            if not self.feedback.text():
                self._set_feedback("Nexus couldn't find the Windower item list. You can remove existing rules.")
        else:
            self.search_hint.setText(
                "Item names come only from Windower's item list. Typing only searches; select matching items to add."
            )

    def _populate_scopes(self, preserve_scope: str | None = None) -> None:
        if self.rules is None:
            return
        wanted = preserve_scope or self.scope.currentData() or "global"
        blocked = self.scope.blockSignals(True)
        self.scope.clear()
        self.scope.addItem("Everyone (default)", "global")
        snapshot = getattr(self.ctx, "inventory_snapshot", None) or {}
        characters = {
            key: (label.capitalize() if label.islower() else label)
            for key, label in self.rules.labels.items()
        }
        for name in snapshot:
            if isinstance(name, str) and treasury_rules.SCOPE.fullmatch(name):
                characters[name.lower()] = name
        for key in sorted(characters.keys() - {"global"}):
            self.scope.addItem(characters[key], key)
        idx = self.scope.findData(wanted)
        self.scope.setCurrentIndex(idx if idx >= 0 else 0)
        self.scope.blockSignals(blocked)

    def check_disk_changes(self) -> None:
        """Reload if the settings file changed on disk and nothing is unsaved; keep edits and warn if unsaved."""
        if not self._loaded or self._explicit_path is not None:
            return
        wd = getattr(self.ctx, "windower_dir", None)
        if not wd or not windower.is_windower_dir(wd) or self._addon_row is None:
            if not self.has_unsaved_changes():
                self._load_from_windower()
            return

        path = treasury_rules.settings_path(wd)
        if self.rules is None:
            if path is not None:
                if not self.names.items:
                    self.names = treasury_rules.ItemNames(item_res.all_items(wd))
                self._load_rules_file(path)
            return

        changed = False
        if path is None or _norm_dir(str(path)) != _norm_dir(str(self.rules.path)):
            changed = True
        else:
            try:
                changed = path.read_bytes() != self.rules.original
            except OSError:
                changed = True

        if not changed:
            self._disk_changed = False
            self.disk_notice.hide()
            return

        if not self.has_unsaved_changes():
            self.reload_ready = False
            prev_scope = self.scope.currentData()
            if path is None:
                self._load_from_windower()
            else:
                self._load_rules_file(path)
                self._populate_scopes(preserve_scope=prev_scope)
                self._refresh()
        else:
            self._disk_changed = True
            self.disk_notice.show()

    # --- Unsaved state & discard confirmation -------------------------------

    def has_unsaved_changes(self) -> bool:
        return bool(self.rules is not None and self.rules.changes)

    def unsaved_change_count(self) -> int:
        return len(self.rules.changes) if self.rules is not None else 0

    def discard_changes(self) -> None:
        if self.rules is None:
            return
        prev_scope = self.scope.currentData()
        path = self.rules.path
        self.rules.changes.clear()
        self.reload_ready = False
        self._disk_changed = False
        self.disk_notice.hide()
        self._set_feedback("")
        if path.is_file():
            self._load_rules_file(path)
            self._populate_scopes(preserve_scope=prev_scope)
            self._refresh()
        else:
            self._load_from_windower()
        self._emit_unsaved_if_changed()

    def _confirm_and_discard(self) -> None:
        if self.confirm_discard(discard=True):
            self._set_feedback("Discarded unsaved Treasury list changes.")

    def confirm_discard(self, discard: bool = True) -> bool:
        """Ask before unsaved Treasury lists are lost. Keep editing is the default."""
        if not self.has_unsaved_changes():
            return True
        n = self.unsaved_change_count()
        box = QMessageBox(self)
        box.setWindowTitle("Treasury lists not saved")
        box.setIcon(QMessageBox.NoIcon)
        box.setText(
            "1 Treasury list has unsaved changes. Discard them?"
            if n == 1
            else f"{n} Treasury lists have unsaved changes. Discard them?"
        )
        discard_btn = box.addButton("Discard", QMessageBox.DestructiveRole)
        keep = box.addButton("Keep editing", QMessageBox.RejectRole)
        box.setDefaultButton(keep)
        theme.fit_buttons(box)
        box.show()
        theme.title_bar(box)
        box.exec()
        if box.clickedButton() is not discard_btn:
            return False
        if discard:
            self.discard_changes()
        return True

    def _emit_unsaved_if_changed(self) -> None:
        dirty = self.has_unsaved_changes()
        self.unsaved_pill.setVisible(dirty)
        self.discard_btn.setEnabled(dirty)
        if dirty != self._last_unsaved:
            self._last_unsaved = dirty
            self.unsaved_changed.emit(dirty)

    # --- Editor logic -------------------------------------------------------

    def _selection(self):
        return self.scope.currentData() or "global", treasury_rules.LISTS[self.tabs.currentIndex()]

    def _sync_reload_enabled(self) -> None:
        connected = bool(getattr(getattr(self.ctx, "bridge", None), "connected", False))
        active_ok = (not self._show_status_card) or (getattr(self, "_status_state", "") == "active")
        can_reload = self.rules is not None and self.reload_ready and not self.rules.changes and connected and active_ok
        self.reload_button.setEnabled(can_reload)
        if self._show_status_card and not active_ok:
            self.reload_button.setToolTip(
                "Reload Treasury is disabled because Nexus hasn't seen Treasury load. "
                "Type //lua reload treasury in game if it is already loaded."
            )
        else:
            self.reload_button.setToolTip("")

    def _sync_action_buttons(self) -> None:
        self.remove_btn.setEnabled(bool(self.rules_list.selectedItems()))
        self.add_btn.setEnabled(bool(self.results.selectedItems()))

    def _refresh(self, *_args) -> None:
        if self.rules is None:
            self._emit_unsaved_if_changed()
            return
        scope, kind = self._selection()

        # Update sub-tab labels with counts (and dot when unsaved changes exist on that list)
        for idx, list_kind in enumerate(treasury_rules.LISTS):
            count = len(self.rules.values(scope, list_kind))
            dirty_mark = " •" if (scope, list_kind) in self.rules.changes else ""
            self.tabs.setTabText(idx, f"{list_kind} ({count}){dirty_mark}")

        self.rules_list.clear()
        rules = self.rules.values(scope, kind)
        unknowns = set(self.names.unknown(rules))
        warn_color = QColor(theme.WARNING)
        for name in rules:
            is_unknown = name in unknowns
            text = f"{name} — {UNKNOWN_ITEM_NOTE}" if is_unknown else name
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, name)
            item.setData(Qt.UserRole + 1, is_unknown)
            if is_unknown:
                item.setForeground(warn_color)
                item.setToolTip(
                    "No item has this name, so Treasury ignores it. Select it and click Remove selected to clean it up."
                )
            self.rules_list.addItem(item)

        if unknowns:
            n_unk = len(unknowns)
            self.unknown_count_label.setText(
                f"{n_unk} unknown item{'s' if n_unk != 1 else ''} ({UNKNOWN_ITEM_NOTE})"
            )
            self.unknown_count_label.show()
        else:
            self.unknown_count_label.hide()

        inherited = (
            scope != "global"
            and kind not in self.rules.scopes.get(scope, {})
            and (scope, kind) not in self.rules.changes
        )
        self.scope_hint.setText(
            "This list uses the default until you edit it."
            if inherited
            else "A character's own list takes the place of this default."
            if scope == "global"
            else "This character's own list takes the place of the default."
        )

        if kind == "Drop":
            who = "Everyone" if scope == "global" else self.scope_label(scope)
            ad_on = self.rules.auto_drop(scope)
            if ad_on:
                self.autodrop_label.setText(f"AutoDrop is on for {who}: Treasury throws these away")
                theme.set_style(
                    self.drop_card,
                    "QFrame#TreasuryDropCard { background: @WARNING_WASH@; border: 1px solid @WARNING_BORDER@; "
                    "border-radius: 8px; }",
                )
                theme.set_style(self.autodrop_label, "color: @WARNING@; font-weight: 600; background: transparent;")
            else:
                self.autodrop_label.setText(f"AutoDrop is off for {who}")
                theme.set_style(
                    self.drop_card,
                    "QFrame#TreasuryDropCard { background: @SURFACE_2@; border: 1px solid @BORDER@; "
                    "border-radius: 8px; }",
                )
                theme.set_style(self.autodrop_label, "color: @TEXT@; font-weight: 600; background: transparent;")

            ad_inherited = scope != "global" and scope not in self.rules._auto_drop
            self.autodrop_inherited_label.setVisible(ad_inherited)

            owned, wanted = self._matches(rules)
            if owned or wanted:
                self.drop_notice.setText(
                    f"Matches {len(owned)} saved bag entries and {len(wanted)} Wishlist items. "
                    "Open Review changes to see names."
                )
                details = [*(f"Owned: {item}" for item in owned), *(f"Wishlist: {item}" for item in wanted)]
                self.drop_notice.setToolTip("\n".join(details))
                self.drop_notice.show()
            else:
                self.drop_notice.setText("")
                self.drop_notice.setToolTip("")
                self.drop_notice.hide()

        self.drop_card.setVisible(kind == "Drop")
        self.review_button.setEnabled(bool(self.rules.changes) or (kind == "Drop" and bool(rules)))
        self._sync_reload_enabled()
        self._sync_action_buttons()
        self._emit_unsaved_if_changed()

    def _search(self, value: str) -> None:
        self.results.clear()
        self.results.addItems(self.names.search(value))
        self._sync_action_buttons()

    def _add(self) -> None:
        if self.rules is None:
            return
        scope, kind = self._selection()
        selected = [entry.text() for entry in self.results.selectedItems()]
        if not selected:
            return
        rules = self.rules.values(scope, kind)
        existing = {name.lower() for name in rules}
        self.rules.set_values(scope, kind, (*rules, *(name for name in selected if name.lower() not in existing)))
        self._refresh()

    def _remove(self) -> None:
        if self.rules is None:
            return
        scope, kind = self._selection()
        selected = {entry.data(Qt.UserRole) or entry.text() for entry in self.rules_list.selectedItems()}
        if selected:
            self.rules.set_values(
                scope, kind, tuple(name for name in self.rules.values(scope, kind) if name not in selected)
            )
            self._refresh()

    def _matches(self, rules):
        inventory = self.ctx.all_inventory() if hasattr(self.ctx, "all_inventory") else []
        snapshots = getattr(self.ctx, "server_snapshots", None)
        if snapshots is not None:
            for character, server, _ in snapshots.scans():
                if server != self.ctx.snapshot_server(character):
                    scan = snapshots.get(character, server)
                    inventory.extend({**row, "character": character} for row in scan.items)
        db = getattr(self.ctx, "db", None)
        wishlist = (getattr(db, "data", None) or {}).get("wishlist", [])
        return self.names.matches(rules, inventory, wishlist)

    def _warnings(self):
        if self.rules is None:
            return [], []
        scopes = {*self.rules.scopes, *(scope for scope, _ in self.rules.changes)}
        all_rules = set()
        for scope in scopes:
            all_rules.update(self.rules.values(scope, "Drop"))
        return self._matches(all_rules)

    @staticmethod
    def _message(owned, wishlist):
        return "\n".join([*(f"Owned — {item}" for item in owned), *(f"Wishlist — {item}" for item in wishlist)])

    def _run_preview(self, text: str) -> bool:
        if self._preview_hook is not None:
            return self._preview_hook(text)
        return self._show_preview(text)

    def _run_confirm(self, title: str, text: str, details: str, confirm: str) -> bool:
        if self._confirm_hook is not None:
            return self._confirm_hook(title, text, details, confirm)
        return self._confirm(title, text, details, confirm)

    def _review(self) -> None:
        if self.rules is None:
            return
        try:
            self.rules.render()
        except FILE_ERRORS as error:
            self._set_feedback(str(error))
            return
        details = []
        new_drop = []
        for scope, kind, adds, removes in self.rules.differences():
            label = "Everyone (default)" if scope == "global" else self.rules.labels.get(scope, self.scope_label(scope))
            details.extend((
                f"{label} · {kind}",
                *(f"Add {name}" for name in adds),
                *(f"Remove {name}" for name in removes),
                "",
            ))
            if kind == "Drop":
                new_drop.extend(adds)
        warnings = self._warnings()
        if any(warnings):
            details.extend((
                "These Drop rules match items in a saved bag or on a Wishlist.",
                self._message(*warnings),
                "",
            ))
        details.append("Nexus will keep a backup." if self.rules.changes else "There are no changes to save.")
        if not self._run_preview("\n".join(details)):
            return
        owned, wanted = self._matches(new_drop)
        if (owned or wanted) and not self._run_confirm(
            "Save these Drop rules?",
            "Treasury can throw away these items when AutoDrop is on.",
            self._message(owned, wanted),
            "Save Drop rules",
        ):
            return
        if (owned, wanted) != self._matches(new_drop) or warnings != self._warnings():
            self._set_feedback("Your saved inventory or Wishlist changed. Review the changes again.")
            return
        try:
            backup = self.rules.save()
            self.rules = treasury_rules.RulesFile(self.rules.path)
        except FILE_ERRORS as error:
            self._set_feedback(str(error))
            return
        self.reload_ready = True
        self._disk_changed = False
        self.disk_notice.hide()
        self._set_feedback(f"Saved Treasury’s lists. Backup kept as {backup.name}.")
        self._refresh()

    def scope_label(self, scope: str) -> str:
        index = self.scope.findData(scope)
        return self.scope.itemText(index) if index >= 0 else scope

    def _show_preview(self, text: str) -> bool:
        preview = QDialog(self)
        preview.setWindowTitle("Review Treasury changes")
        preview.resize(650, 430)
        layout = QVBoxLayout(preview)
        body = QPlainTextEdit(text)
        body.setReadOnly(True)
        layout.addWidget(body)
        has_changes = bool(self.rules and self.rules.changes)
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel if has_changes else QDialogButtonBox.Close)
        buttons.rejected.connect(preview.reject)
        if has_changes:
            save = buttons.addButton("Save lists", QDialogButtonBox.AcceptRole)
            save.clicked.connect(preview.accept)
        layout.addWidget(buttons)
        buttons.button(QDialogButtonBox.Cancel if has_changes else QDialogButtonBox.Close).setDefault(True)
        theme.title_bar(preview)
        return preview.exec() == QDialog.Accepted

    def _confirm(self, title: str, text: str, details: str, confirm: str) -> bool:
        box = QMessageBox(QMessageBox.Warning, title, text, QMessageBox.Cancel, self)
        box.setDetailedText(details)
        proceed = box.addButton(confirm, QMessageBox.AcceptRole)
        box.setDefaultButton(QMessageBox.Cancel)
        theme.fit_buttons(box)
        theme.title_bar(box)
        box.exec()
        return box.clickedButton() is proceed

    def _reload(self) -> None:
        if (
            self.rules is None
            or not self.reload_ready
            or self.rules.changes
            or not getattr(getattr(self.ctx, "bridge", None), "connected", False)
        ):
            return
        owned, wanted = self._warnings()
        if (owned or wanted) and not self._run_confirm(
            "Reload Treasury?",
            "If AutoDrop is on, Treasury can throw away matching items as soon as it reloads.",
            self._message(owned, wanted),
            "Reload Treasury",
        ):
            return
        try:
            self.rules.check_current()
        except FILE_ERRORS as error:
            self._set_feedback(str(error))
            return
        if (owned, wanted) != self._warnings():
            self._set_feedback("Your saved inventory or Wishlist changed. Review the Drop list and try again.")
            return
        from .addon_details_panel import character_loaded_entries, session_list_for_bridge

        command = f"CMD|{treasury_rules.RELOAD_COMMAND}"
        sessions = session_list_for_bridge(self.ctx.bridge)
        if not sessions or not hasattr(self.ctx.bridge, "send_to"):  # an addon older than multibox
            self.ctx.bridge.send(command)
            self._set_feedback("Asked the game to reload Treasury.")
            return
        # Every online character that has it, so none keeps the old lists. Never one where it isn't running.
        row = self._addon_row or {"name": "Treasury", "kind": "addons"}
        sent = [entry["character"] for entry in character_loaded_entries(row, sessions, (), store=None)
                if entry["online"] and entry["status"] in ("nexus", "startup")
                and self.ctx.bridge.send_to(entry["character"], entry["server"], command)]
        self._set_feedback(f"Asked the game to reload Treasury on {', '.join(sent)}." if sent
                           else "Nexus hasn't seen Treasury load on anyone online, so nothing was reloaded.")


class TreasuryEditor(QDialog):
    """Dialog wrapper around TreasuryPanel, kept for standalone callers and tests."""

    def __init__(self, parent, ctx, path):
        super().__init__(parent)
        self.ctx = ctx
        self.setWindowTitle("Treasury lists")
        self.resize(780, 580)
        outer = QVBoxLayout(self)

        self.panel = TreasuryPanel(
            ctx,
            self,
            path=path,
            show_status_card=False,
            preview_fn=lambda text: self._show_preview(text),
            confirm_fn=lambda *args: self._confirm(*args),
        )
        outer.addWidget(self.panel, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

        # Compatibility aliases
        self.scope = self.panel.scope
        self.tabs = self.panel.tabs
        self.scope_hint = self.panel.scope_hint
        self.search = self.panel.search
        self.rules_list = self.panel.rules_list
        self.results = self.panel.results
        self.drop_notice = self.panel.drop_notice
        self.feedback = self.panel.feedback
        self.reload_button = self.panel.reload_button
        self.review_button = self.panel.review_button

    @property
    def rules(self):
        return self.panel.rules

    @rules.setter
    def rules(self, value):
        self.panel.rules = value

    @property
    def names(self):
        return self.panel.names

    @property
    def reload_ready(self):
        return self.panel.reload_ready

    @reload_ready.setter
    def reload_ready(self, value):
        self.panel.reload_ready = value

    def _add(self):
        self.panel._add()

    def _remove(self):
        self.panel._remove()

    def _review(self):
        self.panel._review()

    def _reload(self):
        self.panel._reload()

    def _show_preview(self, text):
        return self.panel._show_preview(text)

    def _confirm(self, title, text, details, confirm):
        return self.panel._confirm(title, text, details, confirm)

    def showEvent(self, event):
        theme.title_bar(self)
        super().showEvent(event)
