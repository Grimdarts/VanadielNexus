"""Wishlist: gear you want, where it drops and what it costs. Catalog names autocomplete and prefill."""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QInputDialog, QMenu, QSplitter

from ...core import gear_guides, item_res, materials
from ...core.database import new_id
from ...core.jobs import ALL_FFXI_JOBS
from ...core.wiki import parse_wiki_url_or_name
from .. import theme, widgets
from ..item_links import add_open_actions, open_item
from ..forms import Field, FormDialog
from ..guide_panel import GuidePanel
from ..widgets import Column, DataTable
from .base import Page

JOBS = [j for j in ALL_FFXI_JOBS if j != "All"]

FIELDS = [
    Field("name", "Item", required=True, placeholder="Start typing to search the catalog"),
    Field("job", "Job", "choice", JOBS + ["All"]),
    Field("slot", "Slot"),
    Field("sourceType", "Source", placeholder="e.g. Omen, Sortie, Odyssey"),
    Field("zone", "Zone"),
    Field("obtainHow", "How to get it", "long"),
    Field("costOrPop", "Cost / pop item"),
    Field("materials", "Materials / pop items", "materials"),
    Field("wikiUrl", "Wiki link"),
    Field("pinned", "Pin to top", "bool"),
]


class WishlistPage(Page):
    title = "Wishlist"
    key = "wishlist"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.job_combo = QComboBox()
        self.job_combo.addItems(["All jobs"] + JOBS)
        self.job_combo.currentTextChanged.connect(lambda t: (ctx.set_job("" if t == "All jobs" else t), self.refresh()))
        self.source_combo = QComboBox()
        self.source_combo.setMaximumWidth(220)
        self.source_combo.currentTextChanged.connect(lambda _t: self._apply_source())
        self.toolbar = widgets.SearchToolbar("Search wishlist…")
        self.toolbar.add(self.job_combo, self.source_combo,
                         widgets.button("Import from wiki link", on_click=self._import_link),
                         widgets.button("Add item", "primary", self._add))

        self.owned = {}
        self._have = {}  # id(row) -> Have text, worked out once per refresh
        self._have_character = None
        self.table = DataTable([
            Column("Item", "name", 220, tone=lambda r: theme.ACCENT if r.get("pinned") else None),
            Column("Have", self._ownership, fit_contents=True,
                   tone=lambda r: theme.SUCCESS if self._ownership(r) == 'Owned' else theme.WARNING),
            Column("Job", "job", fit_contents=True), Column("Slot", "slot", fit_contents=True),
            Column("Source", "sourceType", fit_contents=True), Column("Zone", "zone", fit_contents=True), Column("How to get it", gear_guides.wishlist_obtain_how, stretch=True),
        ], name="wishlist")
        self.toolbar.text_changed.connect(self.table.proxy.set_needle)
        self.table.row_activated.connect(lambda _r: self._edit())
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._context_menu)
        self.table.selectionModel().selectionChanged.connect(self._show_detail)

        self.guide = GuidePanel(ctx, on_edit=self._edit_materials)
        split = widgets.Splitter(Qt.Horizontal)
        split.addWidget(self.table)
        split.addWidget(self.guide)
        split.setStretchFactor(0, 1)
        split.setSizes([900, 320])
        split.setChildrenCollapsible(False)
        self.count = widgets.label("", "Caption")

        self.layout_.addWidget(self.toolbar)
        self.layout_.addWidget(split, 1)
        self.layout_.addLayout(widgets.hbox(
            self.count, None,
            widgets.button("Edit", on_click=self._edit),
            widgets.button("Track as goal", on_click=self._track_as_goal,
                           tooltip="Add to JSE & PREMA → Goals so its materials show up with your other progress"),
            widgets.button("Open wiki ↗", "ghost", self._open_wiki),
            widgets.button("Got it!", on_click=self._obtained, tooltip="Remove from the wishlist because you have it"),
            widgets.button("Remove", "danger", self._remove),
        ))
        ctx.db_changed.connect(self.refresh)
        ctx.inventory_changed.connect(self.refresh)
        ctx.job_changed.connect(self._sync_job)
        self._sync_job(ctx.job)

    @property
    def items(self):
        return self.ctx.db.data["wishlist"]

    def _guide_character(self) -> str:
        """Same order as Guide upgrades: the character logged in now, then the last one picked there.
        '' (no character known yet) compares against every character's bags."""
        return self.ctx.bridge.state.get('player_name', '') or self.ctx.settings.get('guide_character') or ''

    def _ownership(self, row):
        # The Have column asks on every repaint; refresh() works each row out once.
        cached = self._have.get(id(row))
        return cached if cached is not None else self._compute_ownership(row, self.ctx.all_inventory())

    def _compute_ownership(self, row, inventory) -> str:
        if row.get('guideTarget'):
            return gear_guides.equipment_status(row['guideTarget'], inventory, self._guide_character())[0]
        # S9: hand-added items read the same as guide items (Owned / Missing / Other character / Upgrade)
        name = str(row.get('name') or '').strip()
        if not name:
            return ''
        target = {'name': name, **({'item_id': row['item_id']} if isinstance(row.get('item_id'), int) else {})}
        return gear_guides.equipment_status(target, inventory, self._guide_character())[0]

    def on_shown(self) -> None:
        if self._have_character != self._guide_character():  # e.g. a different pick on Guide upgrades
            self.refresh()

    def _sync_job(self, job: str) -> None:
        self.job_combo.blockSignals(True)
        self.job_combo.setCurrentText(job if job in JOBS else "All jobs")
        self.job_combo.blockSignals(False)
        self.refresh()

    def refresh(self) -> None:
        job = "" if self.job_combo.currentText() == "All jobs" else self.job_combo.currentText()
        rows = [w for w in self.items if not job or w.get("job") in (job, "All", "", None)]
        inventory = self.ctx.all_inventory()
        self.owned = materials.inventory_totals(inventory)
        self._have_character = self._guide_character()
        self._have = {id(row): self._compute_ownership(row, inventory) for row in rows}
        rows.sort(key=lambda w: (not w.get("pinned"), str(w.get("name", "")).lower()))
        sources = sorted({w.get("sourceType", "") for w in rows if w.get("sourceType")}, key=str.lower)
        current = self.source_combo.currentText()
        self.source_combo.blockSignals(True)
        self.source_combo.clear()
        self.source_combo.addItems(["All sources"] + sources)
        self.source_combo.setCurrentText(current if current in sources else "All sources")
        self.source_combo.blockSignals(False)
        self.table.set_rows(rows)
        self._apply_source()

    def _apply_source(self) -> None:
        src = self.source_combo.currentText()
        self.table.proxy.set_predicate(None if src in ("", "All sources") else (lambda w: w.get("sourceType") == src))
        have = sum(1 for r in self.table.model_.rows if self._ownership(r) == 'Owned')
        self.count.setText(f"{self.table.visible_count()} wanted" +
                           (f" · {have} already in your bags (click Got it! to clear them)" if have else ""))
        self._show_detail()

    def _show_detail(self, *_args) -> None:
        row = self.table.selected_row()
        self.guide.show_row({**row, "obtainHow": gear_guides.wishlist_obtain_how(row)} if row else None)

    def _edit_materials(self) -> None:
        row = self.table.selected_row()
        if row is None:
            return
        values = FormDialog.ask(self, f"Materials for {row.get('name')}",
                                [Field("materials", "Materials / pop items", "materials")], row)
        if values is not None:
            row["materials"] = values["materials"]
            self.ctx.save_db()

    def _track_as_goal(self) -> None:
        row = self.table.selected_row()
        if row is None:
            return
        goals = self.ctx.db.data["checkpoints"]
        if any(g.get("fromWishlist") == row.get("id") for g in goals):
            self.status(f"{row.get('name')} is already on your Goals.")
            return
        goals.append({"id": new_id("cp"), "job": row.get("job") or "All", "category": row.get("sourceType", ""),
                      "title": row.get("name", ""), "current": 0, "target": 1, "unit": "obtained",
                      "note": gear_guides.wishlist_obtain_how(row), "wikiUrl": row.get("wikiUrl", ""),
                      "materials": row.get("materials", []), "fromWishlist": row.get("id"), "pinned": True})
        self.ctx.save_db()
        self.status(f"{row.get('name')} added to JSE & PREMA → Goals.")

    def _catalog_prefill(self, name: str) -> dict:
        """Your own catalog entry if you have one, else the slot from the game's item data."""
        saved = self.ctx.db.data["catalog_db"].get(name)
        if saved:
            return dict(saved)
        if not self.ctx.windower_dir:
            return {}
        ids = item_res.by_name(self.ctx.windower_dir).get(name.casefold())  # wiki links lose capitals
        item = item_res.items(self.ctx.windower_dir).get(ids[0]) if ids else None
        return {"name": item.en, "slot": item_res.slot_label(item)} if item else {}

    def _suggestions(self) -> list:
        """Item names to autocomplete: every piece of equipment in Windower's res/items.lua, plus your catalog."""
        names = set(self.ctx.db.data["catalog_db"])
        if self.ctx.windower_dir:
            names.update(item_res.equipment_names(self.ctx.windower_dir))
        return list(names)

    def _add(self, prefill=None) -> None:
        values = FormDialog.ask(self, "Add to wishlist", FIELDS,
                                {"job": self.ctx.job or "All", **(prefill or {})},
                                completions=self._suggestions(),
                                on_complete=self._catalog_prefill)
        if values:
            values["id"] = new_id("wl")
            self.items.append(values)
            self.ctx.save_db()
            self.status(f"Added {values['name']} to your wishlist.")

    def _import_link(self) -> None:
        text, ok = QInputDialog.getText(self, "Import from wiki link",
                                        "Paste a BG-Wiki, FFXIAH or FFXIclopedia link (or an item name):")
        if not ok or not text.strip():
            return
        parsed = parse_wiki_url_or_name(text.strip())
        name = " ".join(w if w.isupper() else w.capitalize() for w in parsed.get("name", "").split())
        if not name:
            self.info("Couldn't read that link", "Paste a link to an item page, or type the item's name.")
            return
        self._add({"name": name, "wikiUrl": parsed.get("wikiUrl", ""), **self._catalog_prefill(name)})

    def _edit(self) -> None:
        row = self.table.selected_row()
        if row is None:
            return
        values = FormDialog.ask(self, "Edit wishlist item", FIELDS,
                                {**row, "obtainHow": gear_guides.wishlist_obtain_how(row)})
        if values:
            row.update(values)
            self.ctx.save_db()

    def _remove_row(self, row, message: str) -> None:
        self.items.remove(row)
        self.ctx.save_db()
        self.status(message)

    def _obtained(self) -> None:
        row = self.table.selected_row()
        if row is not None:
            self._remove_row(row, f"Nice! {row.get('name')} marked as obtained.")

    def _remove(self) -> None:
        row = self.table.selected_row()
        if row is not None and self.confirm("Remove from wishlist", f"Remove {row.get('name')} from your wishlist?"):
            self._remove_row(row, f"Removed {row.get('name')}.")

    def _open_wiki(self) -> None:
        open_item(self.ctx, self.table.selected_row())

    def _context_menu(self, pos) -> None:
        if self.table.selected_row() is None:
            return
        menu = QMenu(self)
        menu.addAction("Edit", self._edit)
        menu.addAction("Edit materials", self._edit_materials)
        menu.addAction("Track as goal", self._track_as_goal)
        add_open_actions(menu, self.ctx, self.table.selected_row())
        menu.addAction("Got it!", self._obtained)
        menu.addSeparator()
        menu.addAction("Remove", self._remove)
        menu.exec(self.table.viewport().mapToGlobal(pos))
