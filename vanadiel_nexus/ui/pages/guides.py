"""Guide sets compared with real inventory, with provenance and uncertain augments visible.

Sets are picked in three short steps: Purpose (what GearSwap would use it for) → Set → Version (gear tier).
"""
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QButtonGroup, QComboBox, QMenu, QPushButton, QWidget
from ...core import gear_guides
from ...core.set_manager import SLOT_LABELS
from ..forms import Field, FormDialog
from .. import widgets, theme
from ..item_links import add_open_actions, open_item
from ..equipment_details import TableItemDetails
from ..widgets import Column, DataTable
from ..guide_revisions import RevisionGuideMixin
from .base import Page


class GuidesPage(RevisionGuideMixin, Page):
    title = 'Guide Upgrades'
    key = 'guides'

    def on_shown(self):
        self.item_details.activate()

    def __init__(self, ctx, *, catalog=None, workspace=None, items=None, bags=None):
        super().__init__(ctx)
        self._init_workspace(workspace, items, bags)
        self.catalog_error = None
        try:
            # Explicit catalog injection is a prepared-candidate seam for offline
            # integration tests; bundled catalogs always pass the real loader.
            self.catalog = catalog if catalog is not None else gear_guides.load_catalog(windower_dir=ctx.windower_dir)
        except (OSError, ValueError) as error:
            self.catalog_error = str(error)
            message = widgets.label(f'Guide catalog unavailable: {error}', 'Caption')
            message.setWordWrap(True)
            self.layout_.addWidget(message)
            # Retained personal snapshots remain inspectable even when the
            # bundled catalog is unusable. New mutations fail closed.
            self.catalog = {'schema_version': 2, 'sets': [], 'revisions': [], 'sources': []}
        self.is_v2 = self.catalog['schema_version'] == 2
        self.tree = {}
        self._sets_shown = []  # the chosen target's sets, best version first (one per version button)
        self.current_set = None
        self.job_combo = QComboBox()
        jobs = sorted({j for s in self.catalog['sets'] for j in s['jobs']}) if self.is_v2 else [g['job'] for g in self.catalog['guides']]
        self.job_combo.addItems(jobs)
        self.purpose_combo = QComboBox()
        self.purpose_combo.setMinimumContentsLength(16)
        self.target_combo = QComboBox()
        self.target_combo.setMinimumWidth(220)
        self.target_combo.setMaximumWidth(460)
        self.target_combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.target_combo.setMinimumContentsLength(24)
        self.character_combo = QComboBox()
        self.character_combo.setMaximumWidth(180)
        self.toolbar = widgets.SearchToolbar('Search guide equipment…', below=True)
        # Under the search box, in the owner's order: Character, Job, Type of set, Set (S40 P11).
        self.toolbar.add(self.character_combo, self.job_combo, self.purpose_combo, self.target_combo)
        self.versions = QWidget()
        self.versions_row = widgets.FlowLayout(self.versions)
        self.versions_row.addWidget(widgets.label('Version', 'Caption'))
        self.version_group = QButtonGroup(self)
        self.version_group.setExclusive(True)
        self.version_group.idClicked.connect(self._version_picked)
        self.purpose_help = widgets.label('', 'Caption')
        self.purpose_help.setWordWrap(True)
        self.table = DataTable([
            Column('Item', 'name', 220), Column('Status', 'status', 150,
                tone=lambda r: theme.SUCCESS if r['status'] in ('Owned', 'Ready') else theme.WARNING),
            Column('Slot', 'slot', 75), Column('Needs', 'requirement', stretch=True),
            Column('Inventory check', self._inventory_detail, 280)], name='guide_upgrades')
        self.toolbar.text_changed.connect(self.table.proxy.set_needle)
        self.table.row_activated.connect(lambda row: open_item(self.ctx, row) if row.get('item_id') else None)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        self.item_details = TableItemDetails(self, ctx, (self.table,), payload_builder=self._item_payload)
        self.table.customContextMenuRequested.connect(self._context_menu)
        self.note = widgets.label('', 'Caption')
        self.note.setWordWrap(True)
        self.layout_.addWidget(self.toolbar)
        self.layout_.addWidget(self.versions)
        self.layout_.addWidget(self.purpose_help)
        self._revision_controls()
        self.layout_.addWidget(self.table, 1)
        self.layout_.addWidget(self.note)
        actions = widgets.FlowLayout()
        self.track_button = widgets.button('Track this set', 'primary', self._track)
        self.wishlist_button = widgets.button('Add to Wishlist', on_click=self._track_selected_item)
        self.source_button = widgets.button('Open equipment set ↗', on_click=self._open_set)
        self.edit_button = widgets.button('Set augment target…', on_click=self._requirements)
        self.item_details_btn = widgets.button('Item details', on_click=lambda: self.item_details.show(self.table))
        self.compare_button = widgets.button('Compare in Sets', on_click=self._compare_in_sets)
        self.fill_button = widgets.button('Fill GearSwap set…', on_click=self._fill_gearswap,
                                          tooltip='Write the pieces of this guide set you own into one of your Nexus '
                                                  'GearSwap sets. You see every change before anything is saved.')
        if not self.is_v2:   # showing a widget before it has a parent flashes it as its own window: only ever hide here
            self.fill_button.hide()
        self.job_source_button = widgets.button('Open job guide ↗', on_click=self._open_guide)
        self.job_source_button.setVisible(not self.is_v2)
        for button in (self.track_button, self.wishlist_button, self.source_button, self.edit_button, self.item_details_btn, self.compare_button,
                       self.fill_button,
                       self.job_source_button,
                       self.reload_workspace, self.recover_workspace):
            actions.addWidget(button)
        self.layout_.addLayout(actions)
        self.table.selectionModel().selectionChanged.connect(lambda *_: self._update_item_actions())
        ctx.db_changed.connect(self._wishlist_changed)
        self.job_combo.currentTextChanged.connect(self._sets)
        self.purpose_combo.currentIndexChanged.connect(self._targets)
        self.target_combo.currentIndexChanged.connect(self._versions)
        self.character_combo.currentTextChanged.connect(self._character_picked)
        ctx.inventory_changed.connect(self._characters)
        ctx.job_changed.connect(self._job)
        self._characters()
        self._job(ctx.job)
        self._sets()

    def _job(self, job):
        if job in [self.job_combo.itemText(i) for i in range(self.job_combo.count())]:
            self.job_combo.setCurrentText(job)

    def _characters(self):
        current = self.character_combo.currentText()
        self.character_combo.blockSignals(True)
        self.character_combo.clear()
        saved = self.workspace.data or self.workspace.recovery or {}
        names = sorted(({row.get('character', '') for row in self.ctx.all_inventory()} |
                        {key for key in self.ctx.inventory_snapshot if not key.startswith('Imported: ')} |
                        {t['character_key'] for t in saved.get('targets', [])}) - {''})
        self.character_combo.addItems(names or ['No inventory snapshot'])
        preferred = self.ctx.bridge.state.get('player_name', '') or self.ctx.settings.get('guide_character') or ''
        self.character_combo.setCurrentText(current if current in names else preferred if preferred in names else names[0] if names else 'No inventory snapshot')
        self.character_combo.blockSignals(False)
        self.refresh()

    def _character_picked(self, character):
        self._browse_revision()
        if character and character!='No inventory snapshot':
            self.ctx.settings.set('guide_character', character)
        self.refresh()

    # --- Purpose → Set → Version -------------------------------------------
    def _job_picks(self) -> dict:
        """This job's saved picks: {"purpose", "target", "versions": {target: set id}}; tolerates a hand-edited file."""
        picks = self.ctx.settings.get('guide_picks')
        job = picks.get(self.job_combo.currentText()) if isinstance(picks, dict) else None
        return job if isinstance(job, dict) else {}

    def _pick(self, key):
        return self._job_picks().get(key)

    def _remember(self, version_picked: bool = False):
        """Saves the shown purpose and set; the version only when the player clicked one (never a default)."""
        entry = self.current_set
        if not entry:
            return
        job = dict(self._job_picks())
        job['purpose'], job['target'] = self.purpose_combo.currentData(), self.target_combo.currentData()
        if version_picked:
            versions = job.get('versions') if isinstance(job.get('versions'), dict) else {}
            job['versions'] = {**versions, job['target']: entry['id']}
        picks = self.ctx.settings.get('guide_picks')
        self.ctx.settings.set('guide_picks', {**(picks if isinstance(picks, dict) else {}),
                                              self.job_combo.currentText(): job})

    def _merged_set(self):
        """The chosen set with the player's saved augment targets applied to its items."""
        row = self.current_set
        if not row:
            return None
        overrides = self.ctx.db.data.get('guide_requirements', {})
        job = self.job_combo.currentText()
        return {**row, 'items': [{**item, **overrides.get(f"{job}-{row['id']}-{item['item_id']}", {})}
                                 for item in row['items']]}

    @staticmethod
    def _fill(combo, items, wanted):
        """items: [(text, data)]; selects wanted when present, otherwise the first item."""
        combo.blockSignals(True)
        combo.clear()
        for text, data in items:
            combo.addItem(text, data)
        combo.setCurrentIndex(max(0, combo.findData(wanted)))
        combo.blockSignals(False)

    def _sets(self, *_):
        self._browse_revision()
        self.tree = (gear_guides.revision_tree if self.is_v2 else gear_guides.picker_tree)(self.catalog, self.job_combo.currentText())
        self._fill(self.purpose_combo, [(f'{purpose} ({sum(len(v) for v in targets.values())})', purpose)
                                        for purpose, targets in self.tree.items()], self._pick('purpose'))
        self._targets()

    def _targets(self, *_):
        self._browse_revision()
        targets = self.tree.get(self.purpose_combo.currentData(), {})
        self._fill(self.target_combo, [(gear_guides.display_set_name(entries[0]['group']['target'] if self.is_v2 else target), target)
                                       for target, entries in targets.items()], self._pick('target'))
        # The open list is as wide as its longest name, so no set name is cut off in the middle (S40 P12).
        metrics = self.target_combo.view().fontMetrics()
        widest = max((metrics.horizontalAdvance(self.target_combo.itemText(i)) for i in range(self.target_combo.count())), default=0)
        self.target_combo.view().setTextElideMode(Qt.ElideNone)
        self.target_combo.view().setMinimumWidth(widest + 48)
        self.purpose_help.setText(gear_guides.PURPOSES.get(self.purpose_combo.currentData(), ''))
        self._versions()

    def _versions(self, *_):
        self._browse_revision()
        sets = self.tree.get(self.purpose_combo.currentData(), {}).get(self.target_combo.currentData(), [])
        for button in self.version_group.buttons():
            self.version_group.removeButton(button)
            self.versions_row.removeWidget(button)
            button.deleteLater()
        saved = self._pick('versions') if isinstance(self._pick('versions'), dict) else {}
        wanted = next((i for i, e in enumerate(sets) if e['id'] == saved.get(self.target_combo.currentData())), 0)
        if len(sets) > 1:
            for i, entry in enumerate(sets):
                button = QPushButton(entry.get('equipment_version') or entry.get('version') or 'Standard')
                button.setProperty('pill', True)
                button.setCheckable(True)
                button.setCursor(Qt.PointingHandCursor)
                button.setToolTip(entry['label'])
                self.version_group.addButton(button, i)
                self.versions_row.addWidget(button)
            self.version_group.button(wanted).setChecked(True)
        self.versions.setVisible(len(sets) > 1)
        self._sets_shown = sets
        self.current_set = sets[wanted] if sets else None
        # Opening a conceptual set shows the user's retained snapshot. Choosing
        # an alternative version explicitly returns to catalog browsing.
        saved_target = self._matching_target()
        if saved_target:
            self.view_target_id = saved_target['id']
            retained = next((i for i, r in enumerate(sets) if r['id'] == saved_target['revision_id']), None)
            if retained is not None:
                self.current_set = sets[retained]
            self.version_group.setExclusive(False)
            for button in self.version_group.buttons():
                button.setChecked(self.version_group.id(button) == retained)
            self.version_group.setExclusive(True)
        self.refresh()
        self._remember()

    def _version_picked(self, index):
        self._browse_revision()
        self.current_set = self._sets_shown[index]
        self.refresh()
        self._remember(version_picked=True)

    # -------------------------------------------------------------------------
    def refresh(self, *_):
        if self._refresh_revision():
            self._update_item_actions()
            return
        row = self._merged_set()
        character = self.character_combo.currentText()
        rows = gear_guides.set_rows(row, self.ctx.all_inventory(), character) if row else []
        self.table.set_rows(rows)
        owned = sum(r['status'] == 'Owned' for r in rows)
        missing = sum(r['status'] == 'Missing' for r in rows)
        unavailable = len(self.catalog.get('unavailable_sets', []))
        self.note.setText((f"Guide note: {row['note']}\n" if row and row.get('note') else '')
            + f"{owned} verified owned · {missing} missing · {len(rows)-owned-missing} need checking. "
            f"Guide snapshot: {self.catalog['reviewed_on']}. Inventory is a saved snapshot until refreshed in game. "
            f"{unavailable} linked sets unavailable at collection. "
            + (f"Guide title: \"{row['label']}\". Source: "
               + next(src['guide_url'] for src in row['sources'] if src['job'] == self.job_combo.currentText())
               if row else ''))
        self._update_item_actions()

    # --- Compare in Sets (D25, D47) -------------------------------------------
    @staticmethod
    def _row_slot(row) -> str:
        """The Sets slot key for a guide row ('head', 'ring1'), or '' when it names no single slot."""
        slot = row.get('canonical_slot') or row.get('slot') or ''
        if slot in SLOT_LABELS:
            return slot
        by_label = {label.casefold(): key for key, label in SLOT_LABELS.items()}
        return by_label.get(str(slot).casefold(), '')

    def _comparable(self, row) -> bool:
        return bool(row and row.get('item_id') and row.get('state', 'selected') == 'selected' and self._row_slot(row))

    def _update_item_actions(self) -> None:
        row = self.table.selected_row()
        self.wishlist_button.setVisible(self._can_track_item(row))
        text, enabled = self._wishlist_action(row)
        self.wishlist_button.setText(text)
        self.wishlist_button.setEnabled(enabled)
        ok = self._comparable(row)
        self.compare_button.setEnabled(ok)
        self.compare_button.setToolTip(
            'Try this piece in one of your GearSwap sets. Nothing is staged until you press Swap in.' if ok else
            'Pick a piece with a slot in the list first.')

    def _compare_in_sets(self) -> None:
        row = self.table.selected_row()
        compare = getattr(self.window(), 'compare_in_sets', None)
        if not self._comparable(row) or compare is None:
            return
        character = self.character_combo.currentText()
        if character == 'No inventory snapshot':
            character = ''
        compare(character, self.job_combo.currentText(), self._row_slot(row), row['item_id'], row['name'])

    def _fill_gearswap(self) -> None:
        fill = getattr(self.window(), 'fill_from_guide', None)
        group = (self.current_set or {}).get('group') or {}
        if fill is None or not group.get('id'):
            return
        character = self.character_combo.currentText()
        if character == 'No inventory snapshot':
            character = ''
        fill(character, self.job_combo.currentText(), group['id'])

    def _item_payload(self, _table, row):
        if not row or row.get('state', 'selected') != 'selected' or not row.get('item_id'):
            return None
        item_id = row['item_id']
        character = self.character_combo.currentText()
        if character == 'No inventory snapshot':
            character = ''
        snapshot = self.ctx.inventory_snapshot or {}
        real_chars = {k: v for k, v in snapshot.items() if not k.startswith('Imported: ') and isinstance(v, list)}
        char_key = next((k for k in real_chars if character and k.casefold() == character.casefold()), '')
        snapshot_available = bool(char_key)
        copies = [r for r in real_chars.get(char_key, ()) if r.get('item_id') == item_id]
        other_char = None
        if not copies:
            for ch, rows in real_chars.items():
                if ch == char_key:
                    continue
                hit = next((r for r in rows if r.get('item_id') == item_id), None)
                if hit is not None:
                    other_char = (ch, hit.get('bag', ''))
                    break

        reqs = row.get('requirements') or {}
        notes = []
        status = str(row.get('status') or '')
        detail = str(row.get('detail') or '').strip()
        if status not in ('Owned', 'Ready', 'Missing') and detail:
            notes.append(('warning', detail))
        elif status == 'Missing' and detail and not detail.casefold().startswith('not found'):
            notes.append(('info', detail))

        return {
            'item_id': item_id,
            'name': row.get('name', ''),
            'wikiUrl': row.get('wikiUrl', ''),
            'observed': copies[0] if copies else None,
            'observations': copies,
            'other_character': other_char,
            'snapshot_available': snapshot_available,
            'target_augments': reqs.get('augments'),
            'target_rank': reqs.get('rank'),
            'target_path': reqs.get('path'),
            'notes': notes,
        }

    def _context_menu(self, pos):
        index = self.table.indexAt(pos)
        if not index.isValid():
            return
        self.table.selectRow(index.row())
        row = self.table.selected_row()
        menu = QMenu(self)
        if self._item_payload(self.table, row) is not None:
            menu.addAction('Item details (Alt+I)', lambda: self.item_details.show(self.table))
        if row.get('item_id'):
            add_open_actions(menu, self.ctx, row)
        menu.addAction('Compare in Sets', self._compare_in_sets).setEnabled(self.compare_button.isEnabled())
        if self._can_track_item(row):
            text, enabled = self._wishlist_action(row)
            menu.addAction(text, self._track_selected_item).setEnabled(enabled)
        menu.addSeparator()
        action = menu.addAction(self.edit_button.text(), self._requirements)
        action.setEnabled(self.edit_button.isEnabled() and row.get('state', 'selected') == 'selected')
        menu.exec(self.table.viewport().mapToGlobal(pos))

    def _can_track_item(self, row):
        return bool(row and row.get('item_id') and row.get('state', 'selected') == 'selected'
                    and self.job_combo.currentText())

    def _wishlist_action(self, row):
        if not self._can_track_item(row):
            return 'Add to Wishlist', False
        if gear_guides.is_item_wishlisted(self.ctx.db.data, row, self.job_combo.currentText()):
            return 'On Wishlist', False
        return 'Add to Wishlist', True

    def _inventory_detail(self, row):
        detail = row['detail']
        if self._wishlist_action(row)[0] == 'On Wishlist':
            return f'On Wishlist · {detail}'
        return detail

    def _wishlist_changed(self):
        self._update_item_actions()
        model = self.table.model_
        if model.rowCount():
            column = model.columnCount() - 1
            model.dataChanged.emit(model.index(0, column), model.index(model.rowCount() - 1, column))

    def _track_selected_item(self):
        row = self.table.selected_row()
        if not self._wishlist_action(row)[1]:
            return
        target = {key: value for key, value in row.items()
                  if key not in ('status', 'detail', 'requirement')}
        equipment_set = self.current_set
        revision, _, _ = self._revision_context()
        if revision is not None:
            sources = self._revision_sources()
            equipment_set = {'id': revision['id'], 'url': sources[0]['url'] if sources else ''}
            target['requirement_note'] = gear_guides.requirement_text(target.get('requirements') or {})
        db = self.ctx.db.data
        if not equipment_set or not gear_guides.track_item(db, equipment_set, target, self.job_combo.currentText()):
            return
        try:
            self.ctx.save_db()
        except OSError:
            db['wishlist'].pop()
            self.action_status('Could not save your Wishlist. Try again.')
            return
        self.status(f"{target['name']} added to Wishlist.")

    def _track(self):
        if self._track_revision():
            return
        row = self._merged_set()  # carries augment targets set before tracking into the wishlist
        if row:
            count = gear_guides.track_set(self.ctx.db.data, row, self.job_combo.currentText())
            self.ctx.save_db()
            self.status(f'{count} guide targets added to Wishlist; existing goals preserved.')

    def _requirements(self):
        if self._edit_revision():
            return
        row=self.table.selected_row()
        equipment_set=self.current_set
        if not row or not equipment_set:
            return
        current=row.get('requirements', {})
        values=FormDialog.ask(self, f"Augment target: {row['name']}", [
            Field('path','Required path','choice',['Unknown / any','A','B','C','D']),
            Field('rank','Minimum rank (0 = unspecified)','int'),
            Field('augments','Required augment text, one per line','long'),
        ], {'path':current.get('path','Unknown / any'),'rank':current.get('rank',0),
            'augments':'\n'.join(current.get('augments',[]))})
        if values is None:
            return
        requirements={}
        if values['path']!='Unknown / any': requirements['path']=values['path']
        if values['rank']>0: requirements['rank']=values['rank']
        augs=[line.strip() for line in values['augments'].splitlines() if line.strip()]
        if augs: requirements['augments']=augs
        override={'requirements':requirements,'augmentable':True,
                  'requirement_note':'Player target: '+str(requirements or 'augment details still unspecified')}
        key=f"{self.job_combo.currentText()}-{equipment_set['id']}-{row['item_id']}"
        self.ctx.db.data.setdefault('guide_requirements',{})[key]=override
        for target in self.ctx.db.data['wishlist']:
            if target.get('guideSet')==equipment_set['id'] and target.get('guideItemId')==row['item_id'] and target.get('job')==self.job_combo.currentText():
                if 'guideTarget' in target:
                    target['obtainHow'] = gear_guides.wishlist_obtain_how(target)
                    target['guideTarget'].update(override)
        self.ctx.save_db()
        self.refresh()

    def _open_set(self):
        if self._open_revision_sources():
            return
        if self.current_set:
            self.ctx.open_url(self.current_set['url'])

    def _open_guide(self):
        if self._revision_context()[0] is not None:
            self._open_revision_sources()
            return
        guide = next(g for g in self.catalog['guides'] if g['job'] == self.job_combo.currentText())
        self.ctx.open_url(guide['url'])
