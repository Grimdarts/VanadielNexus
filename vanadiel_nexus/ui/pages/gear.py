"""Gear: JSE armor by job, REMA weapons, and progress goals (checkpoints)."""
import re

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QGridLayout, QMenu, QSplitter, QStackedWidget, QTabBar, QWidget

from ...core import jse_armor, jse_upgrades, materials as mats, prema_weapons
from ...core.database import new_id
from ...core.equipment_matching import identity
from ...core.jobs import ALL_FFXI_JOBS
from ...core.wiki import SITES
from .. import theme, widgets
from ..item_links import add_open_actions, open_item
from ..equipment_details import TableItemDetails
from ..forms import Field, FormDialog
from ..guide_panel import GuidePanel
from ..widgets import Column, DataTable
from .base import Page

JOBS = [j for j in ALL_FFXI_JOBS if j != "All"]
JSE_SETS = ["AF", "Relic", "Empyrean"]
JSE_TIERS = ["NQ", "+1", "+2", "+3", "+4"]


def jse_max_tier(set_name) -> str:
    """Artifact and Relic armor go to +4; Empyrean armor stops at +3."""
    return "+3" if str(set_name or "").strip().lower().startswith("emp") else "+4"


def jse_at_max(row) -> bool:
    return str(row.get("tier", "")).strip() == jse_max_tier(row.get("set"))


def _next_jse_name(row) -> str:
    stage = row.get("next_stage")  # S14: the real next item, from the upgrade guide
    if stage:
        return stage["result"]["name"]
    tier = row.get("tier")
    if tier not in JSE_TIERS[:-1] or jse_at_max(row):
        return row["name"]
    base = row.get("base_name") or row["name"].removesuffix(f" {tier}")
    return f"{base} {JSE_TIERS[JSE_TIERS.index(tier) + 1]}"


def _stage_level(text) -> int | None:
    """The weapon level a stage names ('Level 99', 'iLvl 119 III' -> 99, 119); None when it names none."""
    match = re.search(r"\b(75|80|85|90|95|99|119)\b", str(text or ""))
    return int(match.group(1)) if match else None


def _pct(row) -> float:
    try:
        return float(row.get("progressPct") or 0)
    except (TypeError, ValueError):
        return 0.0


def _goal_pct(cp) -> float:
    if cp.get("_mat_pct") is not None:
        return cp["_mat_pct"]
    target = cp.get("target") or 0
    return 100.0 * (cp.get("current") or 0) / target if target else 0.0


class GearPage(Page):
    title = "JSE & PREMA"   # AF/Relic/Empyrean armour and Relic/Mythic/Empyrean/Aeonic weapons (LC-10)
    key = "gear"

    def __init__(self, ctx):
        super().__init__(ctx)
        self.tabs = QTabBar()
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        for name in ("JSE armor", "Weapons", "Goals"):
            self.tabs.addTab(name)
        self.tabs.currentChanged.connect(self._switch)

        self.job_combo = QComboBox()
        self.job_combo.addItems(["All jobs"] + JOBS)
        self.job_combo.currentTextChanged.connect(self._job_picked)

        self.toolbar = widgets.SearchToolbar("Search gear…")
        self.more = widgets.button("⋯ More", "ghost")
        self.more_menu = QMenu(self)
        self.more.setMenu(self.more_menu)
        self.add_btn = widgets.button("Add", "primary", self._add)
        self.toolbar.add(self.job_combo, self.more, self.add_btn)

        self.cards = QWidget()
        self.cards_grid = QGridLayout(self.cards)
        self.cards_grid.setContentsMargins(0, 0, 0, 0)
        self.cards_grid.setSpacing(12)

        gold = lambda r: theme.GOLD if r.get("ready") or jse_at_max(r) else None  # noqa: E731
        self.jse = DataTable([
            Column("Job", "job", fit_contents=True), Column("Set", "set", fit_contents=True),
            Column("Slot", "slot", fit_contents=True),
            Column("Item", "name", 240, tone=gold), Column("Tier", "tier", 95),
            Column("Where", "location", 120, fit="Wardrobe 8"), Column("Next step", lambda r: r.get("next_step") or r.get("mats") or "", stretch=True),
        ], name="gear-jse")
        self.weapons = DataTable([
            Column("Weapon", "name", 160, tone=lambda r: theme.GOLD if _pct(r) >= 100 else None),
            Column("Type", "type", 100), Column("Job", "job", 90), Column("Stage", "stage", 260),
            Column("Progress", lambda r: int(_pct(r)) if r.get("progressPct") not in (None, "") else "", 90,
                   Qt.AlignRight),
            Column("Details", "detail", stretch=True),
        ], name="gear-weapons")
        self.goals = DataTable([
            Column("Goal", "title", 280, tone=lambda r: theme.GOLD if _goal_pct(r) >= 100 else None),
            Column("Job", "job", 60), Column("Category", "category", 180),
            Column("Progress", lambda r: f"{r['_mat_pct']:.0f}% of materials" if r.get("_mat_pct") is not None
                   else f"{r.get('current', 0):,} / {r.get('target', 0):,} {r.get('unit', '')}", 200, Qt.AlignRight),
            Column("Note", "note", stretch=True),
        ], name="gear-goals")
        self.stack = QStackedWidget()
        self.guide = GuidePanel(ctx, on_edit=self._edit_materials)
        self.split = widgets.Splitter(Qt.Horizontal)
        self.split.addWidget(self.stack)
        self.split.addWidget(self.guide)
        self.split.setStretchFactor(0, 1)
        self.split.setSizes([900, 320])
        self.split.setChildrenCollapsible(False)
        for t in (self.jse, self.weapons, self.goals):
            self.stack.addWidget(t)
            t.selectionModel().selectionChanged.connect(lambda *_a: self._show_guide())
            self.toolbar.text_changed.connect(t.proxy.set_needle)
            t.row_activated.connect(lambda _row: self._edit())
            t.setContextMenuPolicy(Qt.CustomContextMenu)
            t.customContextMenuRequested.connect(self._context_menu)

        self.count = widgets.label("", "Caption")
        self.edit_btn = widgets.button("Edit", on_click=self._edit)
        self.minus_btn = widgets.button("−1", on_click=lambda: self._step_goal(-1), tooltip="Goal progress −1")
        self.plus_btn = widgets.button("+1", on_click=lambda: self._step_goal(1), tooltip="Goal progress +1")
        self.wiki_btn = widgets.button("Open wiki ↗", "ghost", lambda: self._open_wiki())
        self.remove_btn = widgets.button("Remove", "danger", self._remove)
        self.item_details = TableItemDetails(self, ctx, (self.jse, self.weapons),
                                             payload_builder=self._item_payload)
        self.item_details_btn = widgets.button('Item details', on_click=lambda: self.item_details.show(self._table()))

        self.layout_.addLayout(widgets.hbox(self.tabs, None))
        self.layout_.addWidget(self.cards)
        self.layout_.addWidget(self.toolbar)
        # S11: where the JSE tiers come from (the scan), or how to get them
        self.jse_source = widgets.label("", "Caption")
        self.jse_source.setWordWrap(True)
        self.layout_.addWidget(self.jse_source)
        self.layout_.addWidget(self.split, 1)
        self.layout_.addLayout(widgets.hbox(self.count, None, self.minus_btn, self.plus_btn, self.edit_btn,
                                            self.item_details_btn, self.wiki_btn, self.remove_btn))

        self._jse_character = None
        ctx.db_changed.connect(self.refresh)
        ctx.inventory_changed.connect(self.refresh)
        ctx.job_changed.connect(self._sync_job)
        self._sync_job(ctx.job)
        self._switch(0)

    # --- data -------------------------------------------------------------
    def on_shown(self):
        self.item_details.activate()
        if self._jse_character != self._character():  # e.g. a different pick on Guide upgrades
            self.refresh()

    @property
    def db(self):
        return self.ctx.db.data

    def _job(self) -> str:
        j = self.job_combo.currentText()
        return "" if j == "All jobs" else j

    def _sync_job(self, job: str) -> None:
        self.job_combo.blockSignals(True)
        self.job_combo.setCurrentText(job if job in JOBS else "All jobs")
        self.job_combo.blockSignals(False)
        self.refresh()

    def _job_picked(self, text: str) -> None:
        self.ctx.set_job("" if text == "All jobs" else text)
        self.refresh()

    def _character(self) -> str:
        """Same order as Guide upgrades and the Wishlist: the character logged in now, then the last one picked
        there. '' (no character known yet) reads every character's bags."""
        return self.ctx.bridge.state.get("player_name", "") or self.ctx.settings.get("guide_character") or ""

    def _typed_rows(self):
        """The hand-typed jse_by_job records (kept as they are, so an older app version still reads them)."""
        rows = []
        for job, items in self.db["jse_by_job"].items():
            for it in items:
                it.setdefault("job", job)
                rows.append(it)
        return rows

    def _jse_rows(self, job: str = ""):
        """S11: every piece of every job (or one job), tier and bag read from the scan, plus the player's notes.

        Notes live in jse_notes by piece; a hand-typed record for the same piece (set + slot) lends its notes until
        the player edits them here. Typed records that name no piece stay as their own rows."""
        notes = self._jse_notes()
        typed = {}
        extra = []
        for record in self._typed_rows():
            key = jse_armor.match_old_record(record.get("job"), record)
            if key:
                typed.setdefault(key, record)
            else:
                extra.append(record)
        inventory = self.ctx.all_inventory()
        self._jse_character = self._character()
        by_id = jse_upgrades.owned_by_id(inventory, self._jse_character)
        rows = []
        for one in [job] if job else jse_armor.JOBS:
            for row in jse_armor.rows(one, inventory, self._jse_character):
                note = notes.get(row["id"]) or typed.get(row["id"]) or {}
                row["mats"] = note.get("mats", "")   # S14: the player's own notes; the next step comes from the guide
                jse_upgrades.apply(row, by_id)
                if row["next_stage"]:
                    row["materials"] = jse_upgrades.materials(row["next_stage"])
                elif note.get("materials"):
                    row["materials"] = note["materials"]
                row["from_game"] = True
                rows.append(row)
        return rows + [r for r in extra if not job or r.get("job") == job]

    def _apply_inventory_counts(self, jse_rows=()) -> None:
        """Goals set to count an item take 'current' from your bags; material lists get a % for display."""
        totals = mats.inventory_totals(self.ctx.all_inventory())
        changed = False
        for cp in self.db["checkpoints"]:
            cur = mats.goal_current_from_inventory(cp, totals)
            if cur is not None and cur != cp.get("current"):
                cp["current"] = cur
                changed = True
        for row in list(jse_rows) + self.db["checkpoints"]:
            row.pop("_mat_pct", None)
            if row.get("materials"):
                row["_mat_pct"] = mats.progress(mats.with_counts(row["materials"], totals))
        if changed:
            self.ctx.db.save()  # quiet save: the tables are about to refresh anyway

    def _weapon_rows(self, job: str = ""):
        """S11 (Jason's call, CLAUDE-20261208-01): weapons you own at any stage, read from the scan, plus the ones
        you added to plan for. A saved record with the same name lends its notes to the owned weapon."""
        records = {}
        for record in self.db["rema_weapons"]:
            records.setdefault(identity(record.get("name")), record)
        rows, seen = [], set()
        for weapon in prema_weapons.owned(self.ctx.all_inventory(), self._character()):
            if job and job not in weapon["jobs"]:
                continue
            record = records.get(identity(weapon["name"]))
            noted = str((record or {}).get("stage") or "").strip()
            # Your own words ("iLvl 119 III") say more than the game's "Item level 119", unless they name a
            # different level than the one in your bags (an old plan for 119 on a level 99 weapon).
            shown = noted if noted and _stage_level(noted) in (None, _stage_level(weapon["stage"])) else weapon["stage"]
            row = {**(record or {}), **weapon, "job": prema_weapons.job_label(weapon), "_record": record,
                   "noted_stage": noted, "stage": f"Owned · {shown}", "from_game": True,
                   "owned": True}
            seen.add(identity(weapon["name"]))
            rows.append(row)
        for record in self.db["rema_weapons"]:
            key = identity(record.get("name"))
            if key in seen:
                continue
            known = prema_weapons.find(record.get("name") or "")
            jobs = known["jobs"] if known else [record.get("job")]
            if job and job not in jobs and record.get("job") not in (job, "All", "", None):
                continue
            noted = str(record.get("stage") or "").strip()
            rows.append({**record, "_record": record, "owned": False, "noted_stage": noted,
                         "item_id": known["stages"][-1][0] if known else record.get("item_id"),
                         "stage": f"Not owned · {noted}" if noted else "Not owned"})
        return rows

    def refresh(self) -> None:
        job = self._job()
        jse_rows = self._jse_rows(job)
        weapon_rows = self._weapon_rows(job)
        self._apply_inventory_counts(jse_rows + weapon_rows)
        match = lambda r: not job or r.get("job") in (job, "All", "", None)  # noqa: E731
        self.jse.set_rows(jse_rows)
        self._show_jse_source()
        self.weapons.set_rows(weapon_rows)
        self.goals.set_rows([r for r in self.db["checkpoints"] if match(r)])
        self._build_cards()
        self._update_footer()
        self._show_guide()

    def _show_guide(self) -> None:
        self.guide.show_row(self._table().selected_row())

    def _edit_materials(self) -> None:
        row = self._table().selected_row()
        if row is None:
            return
        if row.get("from_game") and row.get("next_stage"):
            self.status("These materials come from the upgrade guide for the next stage. Use Edit for your own notes.")
            return
        values = FormDialog.ask(self, f"Materials for {row.get('name') or row.get('title')}",
                                [Field("materials", "Materials needed", "materials")], row)
        if values is not None:
            row["materials"] = values["materials"]
            if self._table() is self.weapons:
                self._weapon_record(row)["materials"] = values["materials"]
            elif row.get("from_game"):
                self._note(row)["materials"] = values["materials"]
            self.ctx.save_db()

    def _weapon_record(self, row) -> dict:
        record = row.get("_record")
        if record is None:
            record = {"id": new_id("rema"), "name": row["name"], "type": row.get("type", ""),
                      "job": (row.get("jobs") or [""])[0], "stage": ""}
            self.db["rema_weapons"].append(record)
        return record

    def _jse_notes(self) -> dict:
        """jse_notes: {piece key: {mats, materials}}. Kept here, not in core/database.py, which stays exactly as
        older app versions wrote it (tests pin it); an older version simply leaves this key alone."""
        notes = self.db.get("jse_notes")
        if not isinstance(notes, dict):
            notes = self.db["jse_notes"] = {}
        return notes

    def _note(self, row) -> dict:
        """The player's own notes for one game piece, starting from a matching hand-typed record's."""
        notes = self._jse_notes()
        if row["id"] not in notes:
            own = [] if row.get("next_stage") else row.get("materials", [])  # guide materials aren't the player's
            notes[row["id"]] = {"mats": row.get("mats", ""), "materials": own}
        return notes[row["id"]]

    def _show_jse_source(self) -> None:
        snapshot = self.ctx.inventory_snapshot or {}
        scanned = [k for k, v in snapshot.items() if not k.startswith("Imported: ") and isinstance(v, list)]
        character = self._jse_character
        if not scanned:
            text = "Scan your inventory in game (//vn scan) to see which tier of each piece you have."
        elif character and not any(k.casefold() == character.casefold() for k in scanned):
            text = f"No inventory scan for {character} yet: log in on {character} and type //vn scan."
        elif character:
            text = f"Tiers come from {character}'s last inventory scan."
        else:
            text = "Tiers come from your last inventory scans (all characters)."
        if self.tabs.currentIndex() == 1:
            text = text.replace("which tier of each piece you have", "which weapons you have").replace(
                "Tiers come from", "Owned weapons come from") + " Press Add weapon to plan one you don't have yet."
        self.jse_source.setText(text)

    def _build_cards(self) -> None:
        while self.cards_grid.count():
            self.cards_grid.takeAt(0).widget().deleteLater()
        idx, job = self.tabs.currentIndex(), self._job()
        cards = []
        if idx == 0 and job:
            for s in JSE_SETS:
                items = [r for r in self.jse.model_.rows if str(r.get("set", "")).lower().startswith(s.lower()[:3])]
                if items:
                    done = sum(1 for r in items if jse_at_max(r))
                    nxt = next((_next_jse_name(r) for r in items if not jse_at_max(r)), None)
                    cards.append(widgets.ProgressCard(f"{job} {s}", f"{done} / {len(items)} at {jse_max_tier(s)}",
                                                      100 * done / len(items), f"Next: {nxt}" if nxt else "Complete"))
        elif idx == 1:
            tracked = [w for w in self.weapons.model_.rows if w.get("progressPct") not in (None, "")]
            for w in sorted(tracked, key=_pct)[:3]:
                cards.append(widgets.ProgressCard(f"{w.get('name')} · {w.get('type', '')}",
                                                  w.get("noted_stage") or w.get("stage", ""),
                                                  _pct(w), w.get("detail", "")))
        elif idx == 2:
            pinned = [c for c in self.goals.model_.rows if c.get("pinned")] or self.goals.model_.rows
            for c in pinned[:3]:
                cards.append(widgets.ProgressCard(c.get("title", ""), f"{c.get('current', 0):,} / {c.get('target', 0):,}",
                                                  _goal_pct(c), c.get("unit", "")))
        for i, card in enumerate(cards):
            self.cards_grid.addWidget(card, 0, i)
        self.cards.setVisible(bool(cards))

    def _switch(self, idx: int) -> None:
        self.stack.setCurrentIndex(idx)
        if hasattr(self, "_jse_character") and self._jse_character is not None:
            self._show_jse_source()
        self.add_btn.setText(["", "Add weapon", "Add goal"][idx])
        self.add_btn.setVisible(idx != 0)  # S11: every JSE piece is listed already
        self.jse_source.setVisible(idx in (0, 1))
        self.minus_btn.setVisible(idx == 2)
        self.plus_btn.setVisible(idx == 2)
        self.more_menu.clear()
        for key, label in SITES:
            self.more_menu.addAction(f"Open on {label} ↗", lambda key=key: self._open_wiki(key))
        self._build_cards()
        self._update_footer()
        self._show_guide()

    def _table(self) -> DataTable:
        return self.stack.currentWidget()

    def _item_payload(self, table, row):
        if table is self.goals or not row or not (row.get("item_id") or row.get("name")):
            return None
        name = str(row.get("name") or "").strip()
        item_id = row.get("item_id")
        service = self.item_details.service
        candidate_ids = set()
        if isinstance(item_id, int):
            candidate_ids.add(item_id)
        if service.source and name:
            candidate_ids.update(service.names.get(identity(name), ()))
        name_key = identity(name)

        def matches(inv_row):
            if candidate_ids and inv_row.get("item_id") in candidate_ids:
                return True
            return bool(name_key) and identity(inv_row.get("name")) == name_key

        snapshot = self.ctx.inventory_snapshot or {}
        real_chars = {k: v for k, v in snapshot.items() if not k.startswith("Imported: ") and isinstance(v, list)}
        snapshot_available = bool(real_chars)
        active = self.ctx.bridge.state.get("player_name", "")
        active_key = next((k for k in real_chars if active and k.casefold() == active.casefold()), "")

        copies = []
        other_char = None
        if active_key:
            copies = [r for r in real_chars[active_key] if matches(r)]
            if not copies:
                for ch, rows in real_chars.items():
                    if ch == active_key:
                        continue
                    hit = next((r for r in rows if matches(r)), None)
                    if hit is not None:
                        other_char = (ch, hit.get("bag", ""))
                        break
        else:
            for ch, rows in real_chars.items():
                copies.extend(r for r in rows if matches(r))

        notes = []
        if table is self.weapons:
            stage = str(row.get("stage") or "").strip()
            pct = int(_pct(row))
            if stage:
                notes.append(("info", f"Stage: {stage} · {pct}%"))
            detail = str(row.get("detail") or "").strip()
            if detail:
                notes.append(("info", f"Next: {detail}"))
        elif table is self.jse:
            tier = str(row.get("tier") or "").strip()
            mats_text = str(row.get("next_step") or row.get("mats") or "").strip()
            parts = []
            if row.get("from_game"):
                parts.append(f"Best you own: {tier}" if row.get("owned") else "You don't have any tier of this yet")
            elif tier:
                parts.append(f"Tracker: {tier}")
            if mats_text:
                parts.append(f"Next: {mats_text}")
            if parts:
                notes.append(("info", " · ".join(parts)))

        return {
            "item_id": item_id,
            "name": name,
            "tier_hint": str(row.get("stage") or row.get("tier") or ""),
            "wikiUrl": row.get("wikiUrl", ""),
            "observed": copies[0] if copies else None,
            "observations": copies,
            "other_character": other_char,
            "snapshot_available": snapshot_available,
            "notes": notes,
        }

    def _update_footer(self) -> None:
        t = self._table()
        self.item_details_btn.setVisible(t in self.item_details.tables)
        if t is self.jse:
            owned = sum(1 for r in t.model_.rows if r.get("owned"))
            self.count.setText(f"{t.visible_count()} shown · {owned} owned")
        else:
            self.count.setText(f"{t.visible_count()} shown")

    # --- actions ----------------------------------------------------------
    def _fields(self):
        job = self._job() or "BLU"
        idx = self.tabs.currentIndex()
        if idx == 0:
            return [Field("job", "Job", "choice", JOBS), Field("set", "Set", "combo", JSE_SETS),
                    Field("slot", "Slot", "combo", ["Head", "Body", "Hands", "Legs", "Feet"]),
                    Field("name", "Item", required=True), Field("tier", "Tier", "combo", JSE_TIERS),
                    Field("location", "Where it is"), Field("mats", "Next step", "long"),
                    Field("materials", "Materials needed", "materials")], {"job": job}
        if idx == 1:
            return [Field("name", "Weapon", required=True),
                    Field("type", "Type", "combo", ["Relic", "Mythic", "Empyrean", "Aeonic", "Ergon", "Prime"]),
                    Field("job", "Job", "choice", JOBS + ["All"]), Field("stage", "Stage"),
                    Field("progressPct", "Progress %", "int"), Field("detail", "Next step", "long"),
                    Field("materials", "Materials needed", "materials"), Field("rp", "Notes")], {"job": job}
        return [Field("title", "Goal", required=True), Field("job", "Job", "choice", JOBS + ["All"]),
                Field("category", "Category"), Field("current", "Current", "int"), Field("target", "Target", "int"),
                Field("unit", "Unit", placeholder="e.g. Alexandrite"),
                Field("autoCount", "Count the unit from my bags", "bool"), Field("note", "Note", "long"),
                Field("materials", "Materials needed", "materials"),
                Field("wikiUrl", "Wiki link"), Field("pinned", "Pin to top", "bool")], {"job": job, "target": 1}

    def _collection(self, idx=None):
        return [None, self.db["rema_weapons"], self.db["checkpoints"]][self.tabs.currentIndex() if idx is None else idx]

    def _add_weapon(self) -> None:
        """S11: pick a weapon this job can use from the game's list; it stays on the tab as a plan."""
        job = self._job()
        have = {identity(r.get("name")) for r in self.weapons.model_.rows}
        choices = [w for w in prema_weapons.for_job(job) if identity(w["name"]) not in have]
        if not choices:
            self.status("Every weapon this job can use is on the list already.")
            return
        labels = {f"{w['name']} ({w['type']}, {prema_weapons.job_label(w)})": w for w in choices}
        values = FormDialog.ask(self, "Add weapon", [Field("pick", "Weapon", "choice", list(labels)),
                                                     Field("detail", "Next step", "long")], {})
        if not values:
            return
        weapon = labels[values["pick"]]
        self.db["rema_weapons"].append({"id": new_id("rema"), "name": weapon["name"], "type": weapon["type"],
                                        "job": job if job in weapon["jobs"] else weapon["jobs"][0],
                                        "stage": "", "detail": values.get("detail", "")})
        self.ctx.save_db()
        self.status(f"Added {weapon['name']}.")

    def _add(self) -> None:
        if self.tabs.currentIndex() == 1:
            self._add_weapon()
            return
        fields, defaults = self._fields()
        values = FormDialog.ask(self, self.add_btn.text(), fields, defaults)
        if not values:
            return
        idx = self.tabs.currentIndex()
        if idx == 0:
            values["id"] = new_id("jse")
            self.db["jse_by_job"].setdefault(values["job"], []).append(values)
        else:
            values["id"] = new_id(["", "rema", "cp"][idx])
            self._collection().append(values)
        self.ctx.save_db()
        self.status(f"Added {values.get('name') or values.get('title')}.")

    def _edit(self) -> None:
        row = self._table().selected_row()
        if row is None:
            return
        if row.get("from_game") and self.tabs.currentIndex() == 0:  # S11: armour tier and bag come from the scan
            fields = [Field("mats", "Your notes", "long")]
            if not row.get("next_stage"):  # S14: a piece's materials come from the upgrade guide while it has a stage
                fields.append(Field("materials", "Materials needed", "materials"))
            values = FormDialog.ask(self, f"Notes for {row['base_name']}", fields, row)
            if values:
                note = self._note(row)
                note["mats"] = values["mats"]
                if "materials" in values:
                    note["materials"] = values["materials"]
                self.ctx.save_db()
            return
        if self.tabs.currentIndex() == 1:  # S11: the weapon and its stage come from the game; notes are yours
            values = FormDialog.ask(self, f"Notes for {row['name']}", [
                Field("detail", "Next step", "long"), Field("progressPct", "Progress %", "int"),
                Field("materials", "Materials needed", "materials"), Field("rp", "Notes")], row)
            if values:
                self._weapon_record(row).update(values)
                self.ctx.save_db()
            return
        fields, _ = self._fields()
        values = FormDialog.ask(self, "Edit", fields, row)
        if not values:
            return
        if self.tabs.currentIndex() == 0 and values.get("job") != row.get("job"):
            self.db["jse_by_job"].get(row.get("job"), []).remove(row)
            self.db["jse_by_job"].setdefault(values["job"], []).append(row)
        row.update(values)
        self.ctx.save_db()

    def _remove(self) -> None:
        row = self._table().selected_row()
        if row is None:
            return
        name = row.get("name") or row.get("title") or "this item"
        if self._table() is self.weapons:
            record = row.get("_record")
            if record is None:
                self.status(f"You own {name}, so it stays on the list.")
                return
            question = (f"Clear your notes on {name}? You own it, so it stays on the list." if row.get("owned")
                        else f"Remove {name} from your weapons?")
            if self.confirm("Remove from tracker", question):
                self.db["rema_weapons"].remove(record)
                self.ctx.save_db()
                self.status(f"Removed {name}." if not row.get("owned") else f"Cleared your notes on {name}.")
            return
        if row.get("from_game"):
            self.status("This piece comes from the game's item list, so it can't be removed. Edit clears its notes.")
            return
        if not self.confirm("Remove from tracker", f"Remove {name} from your tracker?"):
            return
        if self.tabs.currentIndex() == 0:
            self.db["jse_by_job"].get(row.get("job"), []).remove(row)
        else:
            self._collection().remove(row)
        self.ctx.save_db()
        self.status(f"Removed {name}.")

    def _step_goal(self, delta: int) -> None:
        row = self.goals.selected_row()
        if row is None:
            return
        row["current"] = max(0, int(row.get("current") or 0) + delta)
        self.ctx.save_db()

    def _open_wiki(self, site: str = "") -> None:
        open_item(self.ctx, self._table().selected_row(), site)

    def _context_menu(self, pos) -> None:
        if self._table().selected_row() is None:
            return
        menu = QMenu(self)
        if self._table() in self.item_details.tables:
            menu.addAction('Item details (Alt+I)', lambda: self.item_details.show(self._table()))
        menu.addAction("Edit", self._edit)
        menu.addAction("Edit materials", self._edit_materials)
        add_open_actions(menu, self.ctx, self._table().selected_row())
        menu.addSeparator()
        menu.addAction("Remove", self._remove)
        menu.exec(self._table().viewport().mapToGlobal(pos))
