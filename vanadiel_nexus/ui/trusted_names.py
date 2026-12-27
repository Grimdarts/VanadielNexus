"""Trusted invite names editor for the In-Game Tools card."""
from PySide6.QtCore import QEvent, QStringListModel, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QCompleter, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QMenu, QSizePolicy, QStackedWidget, QVBoxLayout, QWidget,
)

from ..core import small_addons
from . import theme, widgets

VISIBLE_ROWS = 8


def _known_character_suggestions(ctx, existing_names: list[str]) -> list[str]:
    """Return the owner's known characters from inventory_snapshot, skipping Imported and already-listed names."""
    snapshot = getattr(ctx, "inventory_snapshot", None) or {}
    taken = {name.lower() for name in existing_names}
    seen: dict[str, str] = {}
    for raw_key in snapshot:
        if not isinstance(raw_key, str) or raw_key.startswith("Imported: "):
            continue
        clean = raw_key.strip()
        if not clean:
            continue
        lower = clean.lower()
        if lower in taken or lower in seen:
            continue
        seen[lower] = clean
    return sorted(seen.values(), key=str.casefold)


class _TrustedNamesList(QListWidget):
    """List widget that emits delete_requested when Delete is pressed on a selected name."""

    delete_requested = Signal()

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key_Delete and self.selectedItems():
            self.delete_requested.emit()
            event.accept()
            return
        super().keyPressEvent(event)


class TrustedNamesWidget(QWidget):
    """List + add-box editor for setting 'invite_names' (comma-separated string, order & spelling kept)."""

    changed = Signal(str)

    def __init__(self, ctx, on_save, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self._on_save = on_save
        self._names: list[str] = small_addons.invite_name_list(ctx.settings.get("invite_names"))

        self.setObjectName("TrustedNamesSection")
        theme.set_style(self, "QWidget#TrustedNamesSection { border-bottom: 1px solid @SUBTLE_BORDER@; background: transparent; }")

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 10, 0, 12)
        outer.setSpacing(6)

        # Header row: title on left, "7 of 40" count on right
        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(10)
        self.title_label = widgets.label("Allowed invite names")
        self.title_label.setStyleSheet("font-weight: 500; background: transparent;")
        self.count_label = widgets.label("", "Caption")
        self.count_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        theme.set_style(self.count_label, "color: @MUTED@; background: transparent;")
        header.addWidget(self.title_label)
        header.addStretch(1)
        header.addWidget(self.count_label)
        outer.addLayout(header)

        # List / empty state stack (~8 rows tall before scrolling)
        self.list_stack = QStackedWidget()
        self.list_stack.setObjectName("TrustedNamesStack")
        self.list_stack.setStyleSheet("QStackedWidget#TrustedNamesStack { background: transparent; }")

        self.empty_frame = QFrame()
        self.empty_frame.setObjectName("TrustedNamesEmpty")
        theme.set_style(
            self.empty_frame,
            "QFrame#TrustedNamesEmpty { background: @INSET_BG@; border: 1px solid @BORDER@; border-radius: 8px; }",
        )
        empty_lay = QVBoxLayout(self.empty_frame)
        empty_lay.setContentsMargins(14, 14, 14, 14)
        self.empty_label = widgets.label("Nobody is trusted yet.", "Caption", wrap=True)
        self.empty_label.setAlignment(Qt.AlignCenter)
        theme.set_style(self.empty_label, "color: @MUTED@; background: transparent;")
        empty_lay.addStretch(1)
        empty_lay.addWidget(self.empty_label)
        empty_lay.addStretch(1)

        self.name_list = _TrustedNamesList()
        self.name_list.setObjectName("TrustedNamesList")
        self.name_list.setAccessibleName("Allowed invite names")
        self.name_list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.name_list.setUniformItemSizes(True)
        self.name_list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.name_list.customContextMenuRequested.connect(self._open_context_menu)
        self.name_list.delete_requested.connect(self._remove_selected)
        theme.set_style(
            self.name_list,
            "QListWidget#TrustedNamesList { background: @INSET_BG@; border: 1px solid @BORDER@; "
            "border-radius: 8px; padding: 4px; outline: none; } "
            "QListWidget#TrustedNamesList:focus { border-color: @ACCENT@; } "
            "QListWidget#TrustedNamesList::item { padding: 4px 10px; border-radius: 4px; color: @TEXT@; } "
            "QListWidget#TrustedNamesList::item:hover { background: @SURFACE_2@; } "
            "QListWidget#TrustedNamesList::item:selected { background: @ROW_SELECTION_WASH@; color: @TEXT@; }",
        )

        self.list_stack.addWidget(self.empty_frame)
        self.list_stack.addWidget(self.name_list)
        outer.addWidget(self.list_stack)

        # Add box + Save button
        add_row = QHBoxLayout()
        add_row.setContentsMargins(0, 2, 0, 0)
        add_row.setSpacing(8)
        self.input_box = QLineEdit()
        self.input_box.setAccessibleName("Add a trusted player name")
        self.input_box.setPlaceholderText("Add a character name")
        self.input_box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self._suggestion_model = QStringListModel(self)
        self.completer = QCompleter(self._suggestion_model, self)
        self.completer.setCaseSensitivity(Qt.CaseInsensitive)
        self.completer.setFilterMode(Qt.MatchContains)
        self.completer.setCompletionMode(QCompleter.PopupCompletion)
        self.input_box.setCompleter(self.completer)
        self.input_box.returnPressed.connect(self._on_enter)
        self.input_box.textEdited.connect(self._clear_problem)

        self.save_btn = widgets.button("Save", on_click=self._add_name)
        self.save_btn.setAccessibleName("Save trusted name")
        add_row.addWidget(self.input_box, 1)
        add_row.addWidget(self.save_btn)
        outer.addLayout(add_row)

        # Plain-word refusal under the box
        self.problem_label = widgets.label("", "Caption", wrap=True)
        self.problem_label.setTextFormat(Qt.PlainText)
        theme.set_style(self.problem_label, "color: @DANGER@; background: transparent;")
        self.problem_label.hide()
        outer.addWidget(self.problem_label)

        # Short hint line covering right-click / Delete removal and spelling caveat
        self.hint_label = widgets.label(
            "Right-click a name or press Delete to remove it. "
            "Nexus can't check that a player exists, so check the spelling.",
            "Caption",
            wrap=True,
        )
        theme.set_style(self.hint_label, "color: @MUTED@; background: transparent;")
        outer.addWidget(self.hint_label)

        inv_sig = getattr(ctx, "inventory_changed", None)
        if inv_sig is not None and hasattr(inv_sig, "connect"):
            inv_sig.connect(self.refresh_suggestions)

        self._update_list_height()
        self._render_names()
        self.refresh_suggestions()

    def names(self) -> list[str]:
        return list(self._names)

    def suggestions(self) -> list[str]:
        return list(self._suggestion_model.stringList())

    def refresh(self) -> None:
        """Reload from settings without ever writing, and refresh suggestions."""
        latest = small_addons.invite_name_list(self.ctx.settings.get("invite_names"))
        if latest != self._names:
            self._names = latest
            self._render_names()
        self.refresh_suggestions()

    def refresh_suggestions(self) -> None:
        self._suggestion_model.setStringList(_known_character_suggestions(self.ctx, self._names))

    def changeEvent(self, event) -> None:
        super().changeEvent(event)
        if event.type() in (QEvent.FontChange, QEvent.StyleChange):
            self._update_list_height()

    def _update_list_height(self) -> None:
        if not hasattr(self, "list_stack"):
            return
        row_h = max(28, self.fontMetrics().height() + 10)
        height = row_h * VISIBLE_ROWS + 12
        self.list_stack.setFixedHeight(height)

    def _render_names(self) -> None:
        self.name_list.clear()
        for name in self._names:
            self.name_list.addItem(name)
        self.list_stack.setCurrentIndex(1 if self._names else 0)
        self.count_label.setText(f"{len(self._names)} of {small_addons.INVITE_NAMES_MOST}")

    def _clear_problem(self, *_args) -> None:
        if not self.problem_label.isHidden():
            self.problem_label.clear()
            self.problem_label.hide()

    def _commit(self) -> None:
        value = ",".join(self._names)
        if self._on_save is not None:
            self._on_save("invite_names", value)
        self.changed.emit(value)

    def _on_enter(self) -> None:
        # Enter reaches the box before a highlighted suggestion does, so take the suggestion, not the typed part.
        popup = self.completer.popup()
        if popup.isVisible() and popup.currentIndex().isValid():
            # The completer writes the suggestion into the box after this key, so add it, and clear the box, after that.
            name = popup.currentIndex().data()
            QTimer.singleShot(0, self, lambda: self._add_suggestion(name))
            return
        self._add_name()

    def _add_suggestion(self, name: str) -> None:
        self.input_box.setText(name)
        self._add_name()

    def _add_name(self) -> None:
        name = self.input_box.text().strip()
        problem = small_addons.invite_name_problem(self._names, name)
        if problem:
            self.problem_label.setText(problem)
            self.problem_label.show()
            self.input_box.setFocus()
            return
        self._clear_problem()
        self._names.append(name)
        self._commit()
        self._render_names()
        self.refresh_suggestions()
        self.input_box.clear()
        self.input_box.setFocus()
        if self.name_list.count() > 0:
            last = self.name_list.item(self.name_list.count() - 1)
            self.name_list.scrollToItem(last, QAbstractItemView.PositionAtBottom)

    def _remove_at(self, row: int) -> None:
        if not (0 <= row < len(self._names)):
            return
        self._names.pop(row)
        self._clear_problem()
        self._commit()
        self._render_names()
        self.refresh_suggestions()
        if self.name_list.count() > 0:
            self.name_list.setCurrentRow(min(row, self.name_list.count() - 1))

    def _remove_selected(self) -> None:
        items = self.name_list.selectedItems()
        if not items:
            return
        self._remove_at(self.name_list.row(items[0]))

    def _open_context_menu(self, pos) -> None:
        item = self.name_list.itemAt(pos)
        if item is None:
            return
        row = self.name_list.row(item)
        self.name_list.setCurrentRow(row)
        menu = QMenu(self)
        menu.addAction(f"Remove {item.text()}", lambda r=row: self._remove_at(r))
        menu.exec(self.name_list.viewport().mapToGlobal(pos))
