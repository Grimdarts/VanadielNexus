"""Treasury list editor. Changes are staged until the player reviews and saves them."""
from xml.etree.ElementTree import ParseError
from xml.parsers.expat import ExpatError

from PySide6.QtWidgets import (
    QAbstractItemView, QComboBox, QDialog, QDialogButtonBox, QGridLayout, QLabel, QLineEdit, QListWidget,
    QMessageBox, QPlainTextEdit, QTabBar, QVBoxLayout,
)

from ..core import item_res, treasury_rules
from . import widgets

FILE_ERRORS = (OSError, ValueError, ParseError, ExpatError)


def open_treasury_editor(parent, ctx):
    path = treasury_rules.settings_path(ctx.windower_dir) if ctx.windower_dir else None
    if path is None:
        QMessageBox.information(parent, "Treasury lists",
                                "Load Treasury in game once so it can create its settings file.")
        return
    try:
        editor = TreasuryEditor(parent, ctx, path)
    except FILE_ERRORS as error:
        QMessageBox.warning(parent, "Treasury lists", f"Couldn't open Treasury's lists. {error}")
        return
    editor.exec()


class TreasuryEditor(QDialog):
    def __init__(self, parent, ctx, path):
        super().__init__(parent)
        self.ctx = ctx
        self.rules = treasury_rules.RulesFile(path)
        self.names = treasury_rules.ItemNames(item_res.all_items(ctx.windower_dir))
        self.setWindowTitle("Treasury lists")
        self.resize(760, 550)
        outer = QVBoxLayout(self)

        header = QGridLayout()
        header.addWidget(widgets.label("Apply rules to"), 0, 0)
        self.scope = QComboBox()
        self.scope.setAccessibleName("Apply rules to")
        self.scope.addItem("Everyone (default)", "global")
        characters = {name.lower(): name for name in ctx.inventory_snapshot
                      if treasury_rules.SCOPE.fullmatch(name)}
        characters.update(self.rules.labels)
        for key in sorted(characters.keys() - {"global"}):
            self.scope.addItem(characters[key], key)
        header.addWidget(self.scope, 0, 1)
        outer.addLayout(header)

        self.tabs = QTabBar()
        for kind in treasury_rules.LISTS:
            self.tabs.addTab(kind)
        outer.addWidget(self.tabs)
        self.scope_hint = widgets.label("", "Caption", wrap=True)
        outer.addWidget(self.scope_hint)

        grid = QGridLayout()
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        grid.addWidget(widgets.label("Current list"), 0, 0)
        self.search = QLineEdit()
        self.search.setAccessibleName("Search for items")
        self.search.setPlaceholderText("Search items, such as storage slip")
        grid.addWidget(self.search, 0, 1)
        self.rules_list = QListWidget()
        self.rules_list.setAccessibleName("Current list")
        self.results = QListWidget()
        self.results.setAccessibleName("Matching items")
        for column, standard_list in enumerate((self.rules_list, self.results)):
            standard_list.setSelectionMode(QAbstractItemView.ExtendedSelection)
            grid.addWidget(standard_list, 1, column)
        grid.addWidget(widgets.button("Remove selected", on_click=self._remove), 2, 0)
        grid.addWidget(widgets.button("Add selected", on_click=self._add), 2, 1)
        outer.addLayout(grid, 1)

        self.drop_notice = widgets.label("", "Caption", wrap=True)
        outer.addWidget(self.drop_notice)
        self.feedback = QLabel()
        self.feedback.setWordWrap(True)
        outer.addWidget(self.feedback)
        outer.addWidget(widgets.label("After saving, press Reload Treasury or type //lua reload treasury in game.",
                                      "Caption", wrap=True))

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        self.reload_button = widgets.button("Reload Treasury", on_click=self._reload)
        buttons.addButton(self.reload_button, QDialogButtonBox.ActionRole)
        self.review_button = widgets.button("Review changes…", "primary", on_click=self._review)
        buttons.addButton(self.review_button, QDialogButtonBox.ActionRole)
        outer.addWidget(buttons)

        self.reload_ready = False
        self.scope.currentIndexChanged.connect(self._refresh)
        self.tabs.currentChanged.connect(self._refresh)
        self.search.textChanged.connect(self._search)
        self._refresh()
        if not self.names.items:
            self.feedback.setText("Nexus couldn't find the Windower item list. You can remove existing rules.")

    def _selection(self):
        return self.scope.currentData(), treasury_rules.LISTS[self.tabs.currentIndex()]

    def _refresh(self, *_):
        scope, kind = self._selection()
        self.rules_list.clear()
        rules = self.rules.values(scope, kind)
        self.rules_list.addItems(rules)
        inherited = (scope != "global" and kind not in self.rules.scopes.get(scope, {})
                     and (scope, kind) not in self.rules.changes)
        self.scope_hint.setText("This list uses the default until you edit it." if inherited else
                                "A character's own list takes the place of this default." if scope == "global" else "")
        if kind == "Drop":
            owned, wanted = self._matches(rules)
            self.drop_notice.setText("Treasury can throw away items on this list when AutoDrop is on."
                                     + (f" Matches {len(owned)} saved bag entries and {len(wanted)} Wishlist items."
                                        if owned or wanted else ""))
            details = [*(f"Owned: {item}" for item in owned), *(f"Wishlist: {item}" for item in wanted)]
            self.drop_notice.setToolTip("\n".join(details))
            self.drop_notice.setText(self.drop_notice.text() + (" Open Review changes to see names." if details else ""))
        self.drop_notice.setVisible(kind == "Drop")
        self.review_button.setEnabled(bool(self.rules.changes) or (kind == "Drop" and bool(rules)))
        self.reload_button.setEnabled(self.reload_ready and not self.rules.changes and self.ctx.bridge.connected)

    def _search(self, value):
        self.results.clear()
        self.results.addItems(self.names.search(value))

    def _add(self):
        scope, kind = self._selection()
        selected = [entry.text() for entry in self.results.selectedItems()]
        if not selected:
            return
        rules = self.rules.values(scope, kind)
        existing = {name.lower() for name in rules}
        self.rules.set_values(scope, kind, (*rules, *(name for name in selected if name.lower() not in existing)))
        self._refresh()

    def _remove(self):
        scope, kind = self._selection()
        selected = {entry.text() for entry in self.rules_list.selectedItems()}
        if selected:
            self.rules.set_values(scope, kind, tuple(name for name in self.rules.values(scope, kind)
                                                     if name not in selected))
            self._refresh()

    def _matches(self, rules):
        inventory = self.ctx.all_inventory()
        snapshots = getattr(self.ctx, "server_snapshots", None)
        if snapshots is not None:
            for character, server, _ in snapshots.scans():
                if server != self.ctx.snapshot_server(character):
                    scan = snapshots.get(character, server)
                    inventory.extend({**row, "character": character} for row in scan.items)
        return self.names.matches(rules, inventory, self.ctx.db.data["wishlist"])

    def _warnings(self):
        scopes = {*self.rules.scopes, *(scope for scope, _ in self.rules.changes)}
        all_rules = set()
        for scope in scopes:
            all_rules.update(self.rules.values(scope, "Drop"))
        return self._matches(all_rules)

    @staticmethod
    def _message(owned, wishlist):
        return "\n".join([*(f"Owned — {item}" for item in owned), *(f"Wishlist — {item}" for item in wishlist)])

    def _review(self):
        try:
            self.rules.render()
        except FILE_ERRORS as error:
            self.feedback.setText(str(error))
            return
        details = []
        new_drop = []
        for scope, kind, adds, removes in self.rules.differences():
            label = "Everyone (default)" if scope == "global" else self.rules.labels.get(scope, self.scope_label(scope))
            details.extend((f"{label} · {kind}", *(f"Add {name}" for name in adds),
                            *(f"Remove {name}" for name in removes), ""))
            if kind == "Drop":
                new_drop.extend(adds)
        warnings = self._warnings()
        if any(warnings):
            details.extend(("These Drop rules match items in a saved bag or on a Wishlist.",
                            self._message(*warnings), ""))
        details.append("Nexus will keep a backup." if self.rules.changes else "There are no changes to save.")
        if not self._show_preview("\n".join(details)):
            return
        owned, wanted = self._matches(new_drop)
        if (owned or wanted) and not self._confirm(
                "Save these Drop rules?",
                "Treasury can throw away these items when AutoDrop is on.", self._message(owned, wanted),
                "Save Drop rules"):
            return
        if (owned, wanted) != self._matches(new_drop) or warnings != self._warnings():
            self.feedback.setText("Your saved inventory or Wishlist changed. Review the changes again.")
            return
        try:
            backup = self.rules.save()
            self.rules = treasury_rules.RulesFile(self.rules.path)
        except FILE_ERRORS as error:
            self.feedback.setText(str(error))
            return
        self.reload_ready = True
        self.feedback.setText(f"Saved Treasury’s lists. Backup kept as {backup.name}.")
        self._refresh()

    def scope_label(self, scope):
        index = self.scope.findData(scope)
        return self.scope.itemText(index) if index >= 0 else scope

    def _show_preview(self, text):
        preview = QDialog(self)
        preview.setWindowTitle("Review Treasury changes")
        preview.resize(650, 430)
        layout = QVBoxLayout(preview)
        body = QPlainTextEdit(text)
        body.setReadOnly(True)
        layout.addWidget(body)
        buttons = QDialogButtonBox(QDialogButtonBox.Cancel if self.rules.changes else QDialogButtonBox.Close)
        buttons.rejected.connect(preview.reject)
        if self.rules.changes:
            save = buttons.addButton("Save lists", QDialogButtonBox.AcceptRole)
            save.clicked.connect(preview.accept)
        layout.addWidget(buttons)
        buttons.button(QDialogButtonBox.Cancel if self.rules.changes else QDialogButtonBox.Close).setDefault(True)
        return preview.exec() == QDialog.Accepted

    def _confirm(self, title, text, details, confirm):
        box = QMessageBox(QMessageBox.Warning, title, text, QMessageBox.Cancel, self)
        box.setDetailedText(details)
        proceed = box.addButton(confirm, QMessageBox.AcceptRole)
        box.setDefaultButton(QMessageBox.Cancel)
        box.exec()
        return box.clickedButton() is proceed

    def _reload(self):
        if not self.reload_ready or self.rules.changes or not self.ctx.bridge.connected:
            return
        owned, wanted = self._warnings()
        if (owned or wanted) and not self._confirm(
                "Reload Treasury?",
                "If AutoDrop is on, Treasury can throw away matching items as soon as it reloads.",
                self._message(owned, wanted), "Reload Treasury"):
            return
        try:
            self.rules.check_current()
        except FILE_ERRORS as error:
            self.feedback.setText(str(error))
            return
        if (owned, wanted) != self._warnings():
            self.feedback.setText("Your saved inventory or Wishlist changed. Review the Drop list and try again.")
            return
        self.ctx.bridge.send(f"CMD|{treasury_rules.RELOAD_COMMAND}")
        self.feedback.setText("Asked the game to reload Treasury.")
