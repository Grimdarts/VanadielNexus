"""The upgrade guide shown beside Gear and Wishlist tables: next step, where to go, and a materials
checklist counted live from your inventory."""
import html

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor
from PySide6.QtWidgets import QFrame, QHBoxLayout, QMenu, QProgressBar, QScrollArea, QVBoxLayout, QWidget

from ..core import materials
from . import theme, widgets
from .item_links import add_open_actions, open_item


class GuidePanel(QFrame):
    def __init__(self, ctx, on_edit=None):
        super().__init__()
        self.ctx = ctx
        self.on_edit = on_edit
        self.row = None
        self.setObjectName("Panel")
        self.setMinimumWidth(280)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 14, 16, 14)
        outer.setSpacing(10)

        self.title = widgets.label("Upgrade guide", "SectionTitle", wrap=True)
        self.subtitle = widgets.label("Select an item to see what it needs.", "Caption", wrap=True)
        outer.addWidget(self.title)
        outer.addWidget(self.subtitle)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.bar_label = widgets.label("", "Caption", wrap=True)
        outer.addWidget(self.bar)
        outer.addWidget(self.bar_label)

        self.body = QWidget()
        self.body_lay = QVBoxLayout(self.body)
        self.body_lay.setContentsMargins(0, 0, 0, 0)
        self.body_lay.setSpacing(8)
        scroll = QScrollArea()
        scroll.setWidget(self.body)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setStyleSheet("background: transparent;")
        self.body.setStyleSheet("background: transparent;")
        outer.addWidget(scroll, 1)

        self.edit_btn = widgets.button("Edit materials", on_click=lambda: self.on_edit and self.on_edit())
        self.wiki_btn = widgets.button("Wiki ↗", "ghost", self._open_wiki)
        # S14: the BG-Wiki page the upgrade stage was read from
        self.source_btn = widgets.button("Guide page ↗", "ghost", self._open_source,
                                         tooltip="Open the BG-Wiki page this upgrade step comes from")
        outer.addLayout(widgets.hbox(self.edit_btn, None, self.source_btn, self.wiki_btn))
        ctx.inventory_changed.connect(lambda: self.show_row(self.row))
        self.show_row(None)

    def _clear(self) -> None:
        while self.body_lay.count():
            item = self.body_lay.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def _section(self, title: str, text: str) -> None:
        if not text:
            return
        self.body_lay.addWidget(widgets.label(title, "Caption"))
        lab = widgets.label(text, wrap=True)
        lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.body_lay.addWidget(lab)

    def show_row(self, row) -> None:
        self.row = row
        self._clear()
        has = row is not None
        for w in (self.bar, self.bar_label, self.edit_btn, self.wiki_btn):
            w.setVisible(has)
        stage = row.get("next_stage") if has else None
        self.source_btn.setVisible(bool(stage and str(stage.get("source", "")).startswith("http")))
        if not has:
            self.title.setText("Upgrade guide")
            self.subtitle.setText("Select an item to see its next step and the materials it still needs.")
            self.body_lay.addStretch(1)
            return

        name = row.get("name") or row.get("title", "")
        self.title.setText(name)
        bits = [row.get("job"), row.get("set") or row.get("type") or row.get("category"),
                row.get("tier") or row.get("stage"), row.get("slot")]
        self.subtitle.setText(" · ".join(str(b) for b in bits if b))

        if "next_stage" in row:  # S14: a JSE piece; the steps come from the upgrade guide
            self._jse_sections(row)
        else:
            self._section("Next step", row.get("mats") or row.get("detail") or row.get("note") or "")
            self._section("Where", " · ".join(x for x in (row.get("sourceType"), row.get("zone")) if x))
            self._section("How to get it", row.get("obtainHow", ""))
            self._section("Cost / pop item", row.get("costOrPop", ""))

        counted = materials.with_counts(row.get("materials"), materials.inventory_totals(self.ctx.all_inventory()))
        if counted:
            self.body_lay.addWidget(widgets.label("Materials (counted from your bags)", "Caption"))
            for m in counted:
                line = QHBoxLayout()
                mark = widgets.label("✓" if m["done"] else "•")
                theme.set_style(mark, f"color: {'@SUCCESS@' if m['done'] else '@FAINT@'}; font-weight: 600;")
                mark.setFixedWidth(14)
                name_l = self._material_link(m)
                count = widgets.label(f"{min(m['have'], 9_999_999):,} / {m['need']:,}")
                theme.set_style(count, f"color: {'@SUCCESS@' if m['done'] else '@TEXT@'};")
                line.addWidget(mark)
                line.addWidget(name_l, 1)
                line.addWidget(count)
                holder = QWidget()
                holder.setLayout(line)
                line.setContentsMargins(0, 0, 0, 0)
                self.body_lay.addWidget(holder)
            pct = materials.progress(counted)
            self.bar.setValue(int(pct))
            done = sum(1 for m in counted if m["done"])
            self.bar_label.setText(f"{pct:.0f}% of materials in your bags · {done} of {len(counted)} ready")
            self.edit_btn.setText("Edit materials")
            self.edit_btn.setVisible(not stage)  # guide materials aren't typed by the player
        elif row.get("at_top") or stage:
            self.bar.setVisible(False)
            self.bar_label.setText("Nothing left to upgrade." if row.get("at_top") else "This step needs no materials.")
            self.edit_btn.setVisible(False)
        else:
            pct = self._row_pct(row)
            self.bar.setValue(int(pct))
            self.bar.setVisible(pct > 0)
            self.bar_label.setText("No materials listed yet. Add them and the app counts them from your bags.")
            self.edit_btn.setText("Add materials")
        self.body_lay.addStretch(1)

    def _jse_sections(self, row) -> None:
        stage = row.get("next_stage")
        if row.get("at_top"):
            self._section("Next step", "Fully upgraded. Nothing left to do for this piece.")
        elif stage:
            result = stage["result"]["name"]
            heading = {"obtain": "Get", "reforge": "Reforge to", "upgrade": "Upgrade to"}.get(stage.get("step"), "")
            self._section("Next step", f"{heading} {result}".strip())
            self._section("How", stage.get("how", ""))
            self._section("Where", stage.get("where", ""))
            self._section("You need first", stage.get("condition", ""))
            self._section("Also costs", " · ".join(stage.get("costs") or ()))
            self._section("Good to know", stage.get("note", ""))
            if stage.get("check"):
                warn = widgets.label("Not fully confirmed yet: check the guide page before you go.", "Caption",
                                     wrap=True)
                theme.set_style(warn, f"color: @WARNING@;")
                self.body_lay.addWidget(warn)
            others = [f"{s['result']['name']}" + (f" · {s['where']}" if s.get("where") else "")
                      for s in row.get("alternatives") or ()]
            self._section("Or instead", "\n".join(others))
        self._section("Your notes", row.get("mats", ""))

    def _material_link(self, material: dict):
        """S14: a material is clickable like gear and Inventory items: where you have it, and its wiki pages."""
        lab = widgets.label("", wrap=True)
        lab.setTextFormat(Qt.RichText)
        theme.set_color_text(lab, f'<a href="#" style="color: @ACCENT@; text-decoration: none;">'
                                  f'{html.escape(str(material["name"]))}</a>')
        lab.setTextInteractionFlags(Qt.LinksAccessibleByMouse | Qt.LinksAccessibleByKeyboard)
        lab.setCursor(Qt.PointingHandCursor)
        lab.setToolTip("Where you have it, and its wiki pages")
        lab.linkActivated.connect(lambda _href, m=material: self._material_menu(m).popup(QCursor.pos()))
        return lab

    def _material_menu(self, material: dict) -> QMenu:
        menu = QMenu(self)
        name = str(material.get("name", "")).strip()
        key = name.lower()
        item_id = material.get("item_id")
        places = {}
        for row in self.ctx.all_inventory():
            same = ((isinstance(item_id, int) and row.get("item_id") == item_id)
                    or str(row.get("name", "")).strip().lower() == key)
            if same:
                where = " · ".join(x for x in (row.get("character"), row.get("bag")) if x) or "Unknown bag"
                places[where] = places.get(where, 0) + int(row.get("count") or 0)
        if places:
            for where, count in sorted(places.items()):
                menu.addAction(f"{count:,} in {where}").setEnabled(False)
        else:
            menu.addAction("You don't have any in your scanned bags").setEnabled(False)
        menu.addSeparator()
        add_open_actions(menu, self.ctx, {"name": name, "item_id": item_id})
        return menu

    def _open_source(self) -> None:
        stage = (self.row or {}).get("next_stage") or {}
        if str(stage.get("source", "")).startswith("http"):
            self.ctx.open_url(stage["source"])

    @staticmethod
    def _row_pct(row) -> float:
        if row.get("target"):
            return 100.0 * (row.get("current") or 0) / row["target"]
        try:
            return float(row.get("progressPct") or 0)
        except (TypeError, ValueError):
            return 0.0

    def _open_wiki(self) -> None:
        open_item(self.ctx, self.row)
