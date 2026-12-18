"""Inventory: every item across bags and characters, with stacks rolled up and scattered items flagged."""
import csv
import os
import time

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QMenu, QSpinBox, QStackedWidget, QTabWidget, QVBoxLayout, QWidget,
)

from ...core import item_res
from ...core.database import new_id
from ...core.inventory import ITEM_CATEGORIES, consolidate_inventory_items
from ...core.jsonfile import write_json
from ...core.planned_moves import BAG_IDS, BAGS, Move, owner_key
from .. import item_icons as ui_item_icons, theme, widgets
from ..equipment_details import TableItemDetails
from ..item_links import add_open_actions, open_item
from ..widgets import Column, DataTable
from .base import Page
from .inventory_moves import MoveCopyModel, PlannedMovesPanel, copy_key


def parse_inventory_csv(path: str) -> list:
    """Accepts 'Character,Bag,Item,Count[,Augments]' or 'Item,Count,Character,Bag[,Augments]' rows."""
    rows = []
    with open(path, "r", encoding="utf-8", errors="ignore", newline="") as f:
        for parts in csv.reader(f):
            parts = [p.strip() for p in parts]
            if len(parts) < 2 or not parts[0] or parts[0].lower() in ("name", "item", "character"):
                continue
            if parts[1].isdigit():
                rows.append({"name": parts[0], "count": int(parts[1]),
                             "character": parts[2] if len(parts) > 2 else "Imported",
                             "bag": parts[3] if len(parts) > 3 else "Imported",
                             "augments": parts[4] if len(parts) > 4 else ""})
            elif len(parts) >= 4 and parts[3].isdigit():
                rows.append({"character": parts[0], "bag": parts[1], "name": parts[2], "count": int(parts[3]),
                             "augments": parts[4] if len(parts) > 4 else ""})
    return rows


EXPORT_HEADER = ("Character", "Bag", "Item", "Count", "Augments")


def inventory_export_rows(raw: list, shown: list) -> list:
    """One row per character and bag for every item the table shows, in the order Import CSV reads back."""
    def key(row):
        return str(row.get("name", "")).strip().lower(), str(row.get("augments", "")).strip().lower()

    wanted = {key(row) for row in shown}
    rows = [[str(r.get("character", "")).strip(), str(r.get("bag", "")).strip(), str(r.get("name", "")).strip(),
             int(r.get("count", 1) or 1), str(r.get("augments", "")).strip()]
            for r in raw if str(r.get("name", "")).strip() and key(r) in wanted]
    return sorted(rows, key=lambda r: (r[0].casefold(), r[1].casefold(), r[2].casefold(), r[4]))


def write_inventory_csv(path: str, rows: list) -> None:
    # utf-8-sig so Excel shows accented item names correctly.
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f, lineterminator="\r\n")
        writer.writerow(EXPORT_HEADER)
        writer.writerows(rows)


class InventoryPage(Page):
    title = "Inventory"
    key = "inventory"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.category = QComboBox()
        self.category.addItems(["All categories"] + [c if isinstance(c, str) else c[0] for c in ITEM_CATEGORIES])
        self.category.setMaximumWidth(280)
        self.character = QComboBox()
        self.character.setMaximumWidth(200)
        self.scattered = QCheckBox("Split across bags")
        self.toolbar = widgets.SearchToolbar("Search items, augments or bags…", flow=True)
        self.import_csv = widgets.button("Import CSV", "ghost", self._import_csv)
        self.export_csv = widgets.button("Export CSV", "ghost", self._export_csv)
        self.export_csv.setToolTip("Save the items shown to a spreadsheet file (one row per character and bag).")
        self.toolbar.add(self.category, self.character, self.scattered, self.import_csv, self.export_csv,
                         widgets.button("Refresh from game", on_click=self._refresh_from_game))

        self.runner = ctx.planned_moves
        self.move_owner = None
        self.tracked = {}
        self.table = DataTable([
            Column("Item", "name", 230, tone=lambda r: theme.WARNING if r.get("scattered") else None,
                   icon=self._row_icon),
            Column("Tracked", lambda r: self.tracked.get(r["name"].lower(), ""), 110,
                   tone=lambda r: theme.GOLD if r["name"].lower() in self.tracked else None),
            Column("Count", "total_count", 80, Qt.AlignRight),
            Column("Category", "category", 200),
            Column("Where", "locations_str", 320),
            Column("Augments", "augments", stretch=True),
        ], sort_column=0, name="inventory")
        self.table.setIconSize(QSize(24, 24))
        self.toolbar.text_changed.connect(self.table.proxy.set_needle)
        for w in (self.category, self.character):
            w.currentTextChanged.connect(self._apply_filters)
        self.scattered.toggled.connect(self._apply_filters)
        self.table.row_activated.connect(lambda row: open_item(self.ctx, row))
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._context_menu)

        self.empty = widgets.EmptyState(
            "No inventory yet",
            "Log in with the Nexus addon loaded and click Refresh from game, or import a CSV export.",
            widgets.button("Refresh from game", "primary", self._refresh_from_game))
        self.stack = QStackedWidget()
        self.stack.addWidget(self.table)
        self.stack.addWidget(self.empty)
        self.count = widgets.label("", "Caption")

        self.move_table = DataTable([
            Column("Item", "name", 230, icon=self._row_icon),
            Column("Count", "count", 70, Qt.AlignRight),
            Column("From bag", lambda row: BAGS[BAG_IDS[row["bag"]]], 144),
            Column("Augments", "augments", stretch=True),
        ], sort_column=0)
        self.move_table.setIconSize(QSize(24, 24))
        self.move_table.model_ = MoveCopyModel(self.move_table.model_.columns)
        self.move_table.proxy.setSourceModel(self.move_table.model_)
        self.toolbar.text_changed.connect(self.move_table.proxy.set_needle)
        self.toolbar.text_changed.connect(self._move_action_state)
        self.copy_view = QWidget()
        copy_layout = QVBoxLayout(self.copy_view)
        copy_layout.setContentsMargins(0, 0, 0, 0)
        self.move_hint = widgets.label("", "Caption")
        self.move_hint.setWordWrap(True)
        copy_layout.addWidget(self.move_hint)
        copy_layout.addWidget(self.move_table, 1)
        self.stack.addWidget(self.copy_view)

        self.select_moves = QCheckBox("Choose items to move")
        self.select_moves.toggled.connect(self._apply_filters)
        self.destination = QComboBox()
        self.destination.setAccessibleName("Destination bag")
        self.destination.addItem("Choose bag", None)
        for bag, name in BAGS.items():
            self.destination.addItem(name, bag)
        self.queue_moves = widgets.button("Move to…", "primary", self._queue_moves)
        self.move_table.model_.checked_changed.connect(self._move_action_state)
        self.destination.currentIndexChanged.connect(self._move_action_state)
        self.move_amount_label = widgets.label("How many", "Caption")
        self.move_amount = QSpinBox()
        self.move_amount.setAccessibleName("How many")
        self.move_amount_label.setBuddy(self.move_amount)
        self.amount_selection = None
        self.move_actions = QWidget()
        self.move_actions.setLayout(widgets.hbox(
            self.destination, self.move_amount_label, self.move_amount, self.queue_moves))
        self.item_actions = QWidget()
        self.item_details_btn = widgets.button("Item details", on_click=lambda: self.item_details.show(self.table))
        self.item_actions.setLayout(widgets.hbox(
            self.item_details_btn,
            widgets.button("Add to wishlist", on_click=self._to_wishlist),
            widgets.button("Open wiki ↗", "ghost", self._open_wiki),
        ))
        self.count.setWordWrap(True)

        items = QWidget()
        layout = QVBoxLayout(items)
        layout.setContentsMargins(0, 10, 0, 0)
        layout.addWidget(self.toolbar)
        layout.addWidget(self.stack, 1)
        layout.addLayout(widgets.hbox(self.select_moves, None, self.move_actions, self.item_actions))
        layout.addWidget(self.count)
        self.tabs = QTabWidget()
        self.tabs.setObjectName("InventoryTabs")
        self.tabs.setStyleSheet("QTabWidget#InventoryTabs::pane { border: none; background: transparent; }")
        self.tabs.addTab(items, "Inventory")
        self.planned = PlannedMovesPanel(self.runner, self._refresh_from_game)
        self.tabs.addTab(self.planned, "Planned moves")
        self.layout_.addWidget(self.tabs, 1)

        self.item_details = TableItemDetails(self, ctx, (self.table,), payload_builder=self._item_payload)
        self.runner.changed.connect(self._refresh_move_views)
        ctx.inventory_changed.connect(self.refresh)
        ctx.db_changed.connect(self.refresh)
        self.refresh()

    def _row_icon(self, row):
        windower_dir = self.ctx.windower_dir or ""
        if not windower_dir:
            return None
        item_id = row.get("item_id")
        if type(item_id) is not int:
            name = str(row.get("name") or "").strip()
            if not name:
                return None
            ids = item_res.by_name(windower_dir).get(name.casefold(), ())
            if not ids:
                return None
            item_id = ids[-1]
        return ui_item_icons.item_icon(windower_dir, item_id, size=24)

    def _item_payload(self, _table, row):
        if not row or not row.get("name"):
            return None
        name = str(row["name"]).strip()
        char = self.character.currentText()
        raw = self._raw if char in ("", "All characters") else [r for r in self._raw if r.get("character") == char]
        matches = [r for r in raw if str(r.get("name") or "").strip().casefold() == name.casefold()]
        aug = str(row.get("augments") or "").strip()
        preferred = next((r for r in matches if str(r.get("augments") or "").strip() == aug),
                         matches[0] if matches else None)
        item_id = (preferred or {}).get("item_id") or row.get("item_id")
        return {
            "item_id": item_id,
            "name": name,
            "observed": preferred,
            "observations": matches,
            "snapshot_available": bool(self._raw),
        }

    def refresh(self) -> None:
        raw = self.ctx.all_inventory()
        chars = sorted({r.get("character", "") for r in raw if r.get("character")})
        current = self.character.currentText()
        self.character.blockSignals(True)
        self.character.clear()
        self.character.addItems(["All characters"] + chars)
        self.character.setCurrentText(current if current in chars else "All characters")
        self.character.blockSignals(False)
        self._raw = raw
        self.tracked = self.ctx.tracked_names()
        self._apply_filters()

    def _apply_filters(self, *_args) -> None:
        char = self.character.currentText()
        raw = self._raw if char in ("", "All characters") else [r for r in self._raw if r.get("character") == char]
        rows = consolidate_inventory_items(raw)
        cat, only_split = self.category.currentText(), self.scattered.isChecked()
        self.table.proxy.set_predicate(lambda r: (cat == "All categories" or r.get("category") == cat)
                                       and (not only_split or r.get("scattered")))
        self.table.set_rows(rows)
        choosing = self.select_moves.isChecked()
        self.stack.setCurrentIndex(2 if choosing else 0 if self._raw else 1)
        self.scattered.setVisible(not choosing)
        self.import_csv.setVisible(not choosing)
        self.export_csv.setVisible(not choosing)
        self.item_actions.setVisible(not choosing)
        self.move_actions.setVisible(choosing)
        self._refresh_move_views()
        split = sum(1 for r in rows if r.get("scattered"))
        self.count.setVisible(not choosing)
        self.count.setText(f"{self.table.visible_count():,} items shown · {split} split across bags"
                           f"{self._updated_text(char)}")

    def _move_character(self):
        state = self.ctx.bridge.state
        name = self.character.currentText()
        if name in ("", "All characters"):
            name = state.get("player_name") or ""
            if not name:
                known = [self.character.itemText(i) for i in range(1, self.character.count())
                         if self.ctx.snapshot_server(self.character.itemText(i))]
                name = known[0] if len(known) == 1 else ""
        if name and name.casefold() == str(state.get("player_name", "")).casefold() and self.runner.active_owner:
            return name, self.runner.active_owner
        return name, owner_key(name, self.ctx.snapshot_server(name))

    def _refresh_move_views(self):
        name, owner = self._move_character()
        if self.move_owner != owner:
            self.move_table.model_.checked.clear()
        self.move_owner = owner
        if self.select_moves.isChecked():
            rows = self._raw
            state = self.ctx.bridge.state
            if (owner and owner == self.runner.active_owner and "inventory" in state):
                rows = state["inventory"]
            candidates = [row for row in rows if owner
                          and str(row.get("character", name)).casefold() == name.casefold()
                          and Move.from_inventory(row, 5 if BAG_IDS.get(row.get("bag")) == 0 else 0)]
            category = self.category.currentText()
            self.move_table.proxy.set_predicate(lambda row: category == "All categories"
                                                or row.get("category") == category)
            self.move_table.set_rows(candidates)
            if not name:
                hint = "Choose a character to plan moves."
            elif not candidates:
                hint = "Refresh from game to see which items you can move."
            else:
                hint = f"Tick items for {name}, then choose a destination bag."
            self.move_hint.setText(hint)
        self._move_action_state()
        self.planned.refresh(owner, name if owner else "")

    def _chosen_moves(self):
        destination = self.destination.currentData()
        if destination is None:
            return []
        model = self.move_table.model_
        rows = self._ticked_rows()
        count = None
        if len(rows) == 1 and model.key(rows[0])[-2] is not None:
            if not self.move_amount.hasAcceptableInput():
                return []
            count = self.move_amount.value()
        moves = (Move.from_inventory(row, destination, stack_index=model.key(row)[-1], count=count)
                 for row in rows)
        return [move for move in moves if move]

    def _ticked_rows(self):
        model = self.move_table.model_
        rows = (self.move_table._row_at(self.move_table.proxy.index(i, 0))
                for i in range(self.move_table.proxy.rowCount()))
        return [row for row in rows if model.key(row) in model.checked]

    def _move_action_state(self, *_args):
        rows = self._ticked_rows()
        selection = self.move_table.model_.key(rows[0]) if len(rows) == 1 else None
        stack_size = selection[-2] if selection else None
        show_amount = self.select_moves.isChecked() and stack_size is not None
        self.move_amount_label.setVisible(show_amount)
        self.move_amount.setVisible(show_amount)
        amount_selection = (self.move_owner, selection) if show_amount else None
        if amount_selection != self.amount_selection and show_amount:
            self.move_amount.setRange(1, stack_size)
            self.move_amount.setValue(stack_size)
        self.amount_selection = amount_selection
        # Stays lit when every ticked item is already in that bag, so the click can say so.
        self.queue_moves.setEnabled(bool(self.move_owner and self.move_owner != self.runner.owner
                                         and self.select_moves.isChecked()
                                         and self.destination.currentData() is not None
                                         and rows))

    def _queue_moves(self):
        if not self.move_owner or self.runner.owner == self.move_owner:
            return
        destination = self.destination.currentData()
        if destination is None:
            return
        model = self.move_table.model_
        same_bag = {model.key(row) for row in self._ticked_rows() if copy_key(row)[1] == destination}
        moves = self._chosen_moves()
        if not moves and not same_bag:
            self.status("Enter a count within the selected stack.")
            return
        model.checked.difference_update(same_bag)
        added = self.runner.store.add(self.move_owner, moves)
        model.checked.difference_update(move.selection for move in moves)
        self.runner.changed.emit()
        if added:
            self.tabs.setCurrentWidget(self.planned)
        parts = [f"Added {added} {'move' if added == 1 else 'moves'} to Planned moves." if added else ""]
        if same_bag:
            noun = "That item is" if len(same_bag) == 1 else f"{len(same_bag)} items are"
            parts.append(f"{noun} already in {BAGS[destination]}.")
        if not added and not same_bag:
            parts.append("Those moves are already planned.")
        self.status(" ".join(filter(None, parts)))

    def _updated_text(self, char: str) -> str:
        updated = {c.casefold(): t for c, t in (self.ctx.settings.get("inventory_updated") or {}).items()
                   if isinstance(t, (int, float))}
        single = char not in ("", "All characters")
        if single:
            chars = {char.casefold(): char}
        else:
            chars = {r["character"].casefold(): r["character"] for r in self.ctx.all_inventory()}
            chars.update((c.casefold(), c) for c in self.ctx.inventory_snapshot if not c.startswith("Imported: "))
        scanned = sorted((c for c in chars if c in updated), key=lambda c: (-updated[c], c))
        if not scanned:
            return " · from saved files (click Refresh from game to update)"

        now = time.time()
        groups = {}
        for c in scanned:
            mins = int(max(0, now - updated[c]) // 60)
            ago = "just now" if mins < 1 else f"{mins} min ago" if mins < 60 else (
                f"{mins // 60} h ago" if mins < 1440 else f"{mins // 1440} days ago")
            groups.setdefault(ago, []).append(chars[c])
        if single:
            return f" · updated from the game {ago}"
        parts = [f"{', '.join(names)} updated {age}" for age, names in groups.items()]
        if chars.keys() - updated.keys():
            parts.append("includes saved/imported characters")
        return " · " + " · ".join(parts)

    def _refresh_from_game(self) -> None:
        if not self.ctx.bridge.connected:
            self.status("Asking the game for your bags. If nothing happens, check the Nexus addon is loaded.")
        self.runner.refresh_bags()

    def _import_csv(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import inventory CSV", "", "CSV or text (*.csv *.txt)")
        if not path:
            return
        rows = parse_inventory_csv(path)
        if not rows:
            self.info("Nothing imported", "That file didn't have rows like Character, Bag, Item, Count.")
            return
        key = f"Imported: {os.path.basename(path)}"
        # Newest CSV wins per named character; retain other source rows.
        self.ctx.inventory_snapshot.pop(key, None)
        self.ctx.inventory_snapshot[key] = rows
        write_json(self.ctx._snapshot_path, self.ctx.inventory_snapshot)
        self.ctx.inventory_changed.emit()
        self.status(f"Imported {len(rows):,} rows from {os.path.basename(path)}.")

    def _shown_rows(self) -> list:
        proxy = self.table.proxy
        return [self.table._row_at(proxy.index(i, 0)) for i in range(proxy.rowCount())]

    def _export_rows(self) -> list:
        char = self.character.currentText()
        raw = self._raw if char in ("", "All characters") else [r for r in self._raw if r.get("character") == char]
        return inventory_export_rows(raw, self._shown_rows())

    def _export_csv(self) -> None:
        rows = self._export_rows()
        if not rows:
            self.info("Nothing to export", "No items are shown. Clear the search or filters and try again.")
            return
        stamp = time.strftime("%Y-%m-%d")
        path, _ = QFileDialog.getSaveFileName(self, "Export inventory", f"Nexus inventory {stamp}.csv",
                                              "CSV spreadsheet (*.csv)")
        if not path:
            return
        try:
            write_inventory_csv(path, rows)
        except OSError as error:
            self.info("Couldn't save the file", f"{os.path.basename(path)}: {error.strerror or error}")
            return
        self.status(f"Saved {len(rows):,} rows to {os.path.basename(path)}.")

    def _to_wishlist(self) -> None:
        row = self.table.selected_row()
        if row is None:
            return
        self.ctx.db.data["wishlist"].append({"id": new_id("wl"), "name": row["name"], "job": self.ctx.job or "All",
                                             "slot": "", "detectedFrom": "Inventory",
                                             **self.ctx.db.data["catalog_db"].get(row["name"], {})})
        self.ctx.save_db()
        self.status(f"Added {row['name']} to your wishlist.")

    def _open_wiki(self) -> None:
        open_item(self.ctx, self.table.selected_row())

    def _context_menu(self, pos) -> None:
        if self.table.selected_row() is None:
            return
        menu = QMenu(self)
        menu.addAction("Item details (Alt+I)", lambda: self.item_details.show(self.table))
        menu.addAction("Add to wishlist", self._to_wishlist)
        add_open_actions(menu, self.ctx, self.table.selected_row())
        menu.exec(self.table.viewport().mapToGlobal(pos))
