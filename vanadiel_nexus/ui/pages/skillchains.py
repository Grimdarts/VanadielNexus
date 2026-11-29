"""Desktop Skillchain Calculator preview using confirmed weapon skills."""

from itertools import islice

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QCompleter, QDialog, QDialogButtonBox, QFormLayout, QFrame, QHBoxLayout, QHeaderView,
    QLineEdit, QListWidget, QListWidgetItem, QSpinBox, QStyle, QStyledItemDelegate, QTabWidget, QTreeWidget,
    QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ...core import item_res, skillchain_actions
from ...core.skillchain_party import AeonicAftermath, ExtraSelection, PartyCatalog, PartyMember
from ...core.skillchains import ChainStep, skillchain_outcomes, skillchain_routes
from .. import theme, widgets

_MAX_PARTY = 6
_MAX_ROUTES_PER_OUTCOME = 12

_ELEMENT_COLORS = {
    'Fire': '#F87171',
    'Ice': '#67E8F9',
    'Wind': '#4ADE80',
    'Earth': '#EAB308',
    'Lightning': '#C084FC',
    'Water': '#60A5FA',
    'Light': '#FDE68A',
    'Dark': '#A78BFA',
}

_SKILLCHAIN_COLORS = {
    'Radiance': '#FDE047',
    'Umbra': '#C084FC',
    'Light': '#FBBF24',
    'Double Light': '#FBBF24',
    'Darkness': '#A78BFA',
    'Double Darkness': '#A78BFA',
    'Fusion': '#FB923C',
    'Fragmentation': '#38BDF8',
    'Distortion': '#60A5FA',
    'Gravitation': '#D4A373',
    'Liquefaction': '#F87171',
    'Induration': '#67E8F9',
    'Detonation': '#4ADE80',
    'Scission': '#EAB308',
    'Impaction': '#C084FC',
    'Reverberation': '#60A5FA',
    'Transfixion': '#FDE68A',
    'Compression': '#A78BFA',
    'Opener': theme.MUTED,
}

_SKILLCHAIN_TIERS = {
    'Radiance': 'Lv. 4 Ultimate',
    'Umbra': 'Lv. 4 Ultimate',
    'Light': 'Lv. 3',
    'Double Light': 'Lv. 3',
    'Darkness': 'Lv. 3',
    'Double Darkness': 'Lv. 3',
    'Fusion': 'Lv. 2',
    'Fragmentation': 'Lv. 2',
    'Distortion': 'Lv. 2',
    'Gravitation': 'Lv. 2',
}

_ROW_KIND_ROLE = Qt.UserRole + 10
_OUTCOME_BURSTS = {
    name: ChainStep(None, name).burst_elements  # type: ignore[arg-type]
    for name in skillchain_outcomes()
}


class _PillDelegate(QStyledItemDelegate):
    """Paints color-coded Skillchain badges (col 2) and Magic Burst element pills (col 3)."""

    def sizeHint(self, option, index):
        base = super().sizeHint(option, index)
        kind = index.data(_ROW_KIND_ROLE)
        height = 36 if kind == 'group' else 32
        return QSize(base.width(), max(base.height(), height))

    def paint(self, painter: QPainter, option, index):
        col = index.column()
        text = (index.data(Qt.DisplayRole) or '').strip()
        kind = index.data(_ROW_KIND_ROLE)
        if col not in (2, 3) or not text:
            super().paint(painter, option, index)
            return

        # Let Qt paint row background / hover / selection cleanly without drawing raw text underneath.
        opt = type(option)(option)
        self.initStyleOption(opt, index)
        opt.text = ''
        style = opt.widget.style() if opt.widget else None
        if style:
            style.drawControl(QStyle.CE_ItemViewItem, opt, painter, opt.widget)

        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, True)
        font = QFont(opt.font)
        font.setPointSizeF(max(8.5, font.pointSizeF() - 0.5))
        font.setWeight(QFont.DemiBold if (col == 2 and text != 'Opener' and kind != 'group') else QFont.Medium)
        painter.setFont(font)
        fm = QFontMetrics(font)

        if col == 2:
            tokens = [(text, _SKILLCHAIN_COLORS.get(text, theme.MUTED))]
        else:
            tokens = [(part.strip(), _ELEMENT_COLORS.get(part.strip(), theme.MUTED))
                      for part in text.split(',') if part.strip()]

        x = float(opt.rect.left() + 8)
        pill_h = min(22.0, float(opt.rect.height() - 8))
        y = opt.rect.top() + (opt.rect.height() - pill_h) / 2.0
        right_limit = float(opt.rect.right() - 6)

        for label_text, hex_color in tokens:
            w = float(fm.horizontalAdvance(label_text) + 18)
            if x + w > right_limit and x > opt.rect.left() + 8:
                break
            rect = QRectF(x, y, min(w, right_limit - x), pill_h)
            color = QColor(hex_color)
            bg = QColor(color)
            bg.setAlpha(36 if label_text != 'Opener' else 22)
            border = QColor(color)
            border.setAlpha(130 if label_text != 'Opener' else 75)
            painter.setPen(QPen(border, 1.0))
            painter.setBrush(QBrush(bg))
            painter.drawRoundedRect(rect, 9.0, 9.0)
            painter.setPen(color)
            painter.drawText(rect, Qt.AlignCenter, label_text)
            x += w + 6.0

        painter.restore()


class _MemberDialog(QDialog):
    def __init__(self, parent, catalog, jobs, member, in_sortie):
        super().__init__(parent)
        self.setWindowTitle('Party member')
        self.catalog = catalog
        self.in_sortie = in_sortie
        self.member = None
        self.name = QLineEdit(member.name if member else '')
        self.job = QComboBox()
        for abbreviation, (job_id, name) in sorted(jobs.items()):
            if job_id:
                self.job.addItem(f'{abbreviation} · {name}', job_id)
        self.job.setCurrentIndex(self.job.findData(member.job_id) if member else -1)
        self.level = QSpinBox()
        self.level.setRange(1, 99)
        self.level.setValue(member.level if member else 99)
        self.main = QComboBox()
        self.ranged = QComboBox()
        for combo in (self.main, self.ranged):
            combo.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
            combo.setMinimumContentsLength(24)
            combo.setEditable(True)
            combo.setInsertPolicy(QComboBox.NoInsert)
            combo.completer().setCompletionMode(QCompleter.PopupCompletion)
            combo.completer().setFilterMode(Qt.MatchContains)
            combo.lineEdit().setPlaceholderText('Type to find a weapon')
        self.aftermath = QComboBox()
        self.aftermath.setAccessibleName('Aeonic aftermath active before the opener')
        self.aftermath.setToolTip('Choose aftermath already active when the first weaponskill begins.')
        self.skills = QListWidget()
        self.skills.setAccessibleName('Available weapon skills')
        weapon_panel = QWidget()
        weapon_layout = QVBoxLayout(weapon_panel)
        weapon_layout.addWidget(widgets.label('Check the weaponskills this player can use with these weapons.', 'Caption', wrap=True))
        weapon_layout.addWidget(self.skills)

        self.extra_panel = QWidget()
        self.extra_form = QFormLayout(self.extra_panel)
        self.pet = QComboBox()
        self.rapid = QCheckBox()
        self.charges = QSpinBox()
        self.extra_notice = widgets.label('', 'Caption', wrap=True)
        self.extra_list = QListWidget()
        self.extra_list.setAccessibleName('Available spells or pet actions')
        self.extra_form.addRow('Pet', self.pet)
        self.extra_form.addRow('Active ability', self.rapid)
        self.extra_form.addRow('Charges available', self.charges)
        self.extra_form.addRow(self.extra_notice)
        self.extra_form.addRow(self.extra_list)
        self.tabs = QTabWidget()
        self.tabs.addTab(weapon_panel, 'Weapon skills')
        self.tabs.addTab(self.extra_panel, 'Spells and pets')
        self.notice = widgets.label('', 'Caption', wrap=True)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)

        form = self.form = QFormLayout(self)
        form.addRow('Name', self.name)
        form.addRow('Job', self.job)
        form.addRow('Level', self.level)
        form.addRow('Main hand', self.main)
        form.addRow('Ranged', self.ranged)
        form.addRow('Aeonic aftermath', self.aftermath)
        form.addRow(self.tabs)
        form.addRow(self.notice)
        form.addRow(buttons)

        self._reload_weapons(member.weapon_ids if member else ())
        self._reload_aftermath(member.aftermath if member else None)
        self._reload_skills(member.confirmed_skill_ids if member else ())
        self._reload_extra(member.extra if member else None)
        if member and member.extra and not member.confirmed_skill_ids:
            self.tabs.setCurrentIndex(1)
        self.job.currentIndexChanged.connect(self._handle_job)
        self.level.valueChanged.connect(self._handle_level)
        self.pet.currentIndexChanged.connect(self._handle_pet)
        self.main.currentIndexChanged.connect(self._handle_weapon)
        self.ranged.currentIndexChanged.connect(self._handle_weapon)
        self.resize(540, 590)

    def _weapon_ids(self):
        return tuple(combo.currentData() for combo in (self.main, self.ranged) if combo.currentData() is not None)

    def _reload_weapons(self, selection):
        for combo, slot in ((self.main, 'main'), (self.ranged, 'range')):
            previous = combo.blockSignals(True)
            combo.clear()
            combo.addItem('None')
            job_id = self.job.currentData()
            if job_id is not None:
                weapons = self.catalog.weapons_for(job_id, self.level.value(), slot)
                # LC-32: Deduplicate same-named weapons that have identical skillchain capabilities so players
                # don't see raw item IDs (e.g. "Fomalhaut · ID 21485"). Prefer Aeonic/Prime-granting copies.
                by_name: dict[str, list] = {}
                for item in weapons:
                    by_name.setdefault(item.en, []).append(item)
                deduped = []
                for name, group in by_name.items():
                    seen_caps = {}
                    for item in group:
                        aeonic = self.catalog.aeonic_grants.get(item.id)
                        prime = self.catalog.prime_grants.get(item.id)
                        cap = (item.skill, aeonic, prime)
                        if cap not in seen_caps or item.id in selection:
                            seen_caps[cap] = item
                    chosen = list(seen_caps.values())
                    if len(chosen) == 1:
                        deduped.append((name, chosen[0]))
                    else:
                        # Prefer granting variant first, then label in plain words rather than raw IDs.
                        chosen.sort(key=lambda it: (
                            0 if it.id in self.catalog.aeonic_grants else
                            1 if it.id in self.catalog.prime_grants else 2,
                            it.id,
                        ))
                        for idx, item in enumerate(chosen):
                            if item.id in self.catalog.aeonic_grants:
                                tag = 'Aeonic'
                            elif item.id in self.catalog.prime_grants:
                                _sid, sortie_only = self.catalog.prime_grants[item.id]
                                tag = 'Prime · Sortie' if sortie_only else 'Prime'
                            else:
                                tag = f'Variant {idx + 1}' if idx > 0 else 'Standard'
                            deduped.append((f'{name} ({tag})', item))
                deduped.sort(key=lambda pair: pair[0].casefold())
                for label, item in deduped:
                    combo.addItem(label, item.id)
                    if item.id in selection:
                        combo.setCurrentIndex(combo.count() - 1)
            combo.blockSignals(previous)

    def _reload_aftermath(self, selection):
        self.aftermath.clear()
        self.aftermath.addItem('None before opener')
        for weapon_id in self._weapon_ids():
            skill_id = self.catalog.aeonic_grants.get(weapon_id)
            if skill_id is None:
                continue
            weapon = self.catalog.weapons[weapon_id].en
            skill = self.catalog.skills[skill_id].name
            for level in (1, 2, 3):
                offer = AeonicAftermath(weapon_id, level)
                self.aftermath.addItem(f'{weapon} · Level {level} from {skill}', offer)
                if offer == selection:
                    self.aftermath.setCurrentIndex(self.aftermath.count() - 1)
        self.form.setRowVisible(self.aftermath, self.aftermath.count() > 1)

    def _reload_skills(self, selection=()):
        self.skills.clear()
        for skill in self.catalog.skill_candidates(self._weapon_ids(), in_sortie=self.in_sortie):
            row = QListWidgetItem(skill.name)
            row.setData(Qt.UserRole, skill.id)
            row.setCheckState(Qt.Checked if skill.id in selection else Qt.Unchecked)
            self.skills.addItem(row)
        self.notice.clear()

    @staticmethod
    def _checked_ids(list_widget):
        return tuple(
            row.data(Qt.UserRole)
            for index in range(list_widget.count())
            if (row := list_widget.item(index)).checkState() == Qt.Checked
        )

    def _extra_selection(self):
        return ExtraSelection(self._checked_ids(self.extra_list), self.pet.currentText() if self.pet.currentIndex() > 0 else '',
                              self.rapid.isChecked(), self.charges.value())

    def _reload_extra(self, selection=None):
        job_id = self.job.currentData()
        kind = skillchain_actions.action_kind(job_id)
        self.tabs.setTabEnabled(1, bool(kind))
        self.tabs.setTabText(1, kind or 'Spells and pets')

        pets = skillchain_actions.pet_options(job_id)
        old = self.pet.blockSignals(True)
        self.pet.clear()
        self.pet.addItem('Choose an avatar' if job_id == skillchain_actions.SMN else 'Choose an automaton frame')
        self.pet.addItems(pets)
        if selection and selection.pet in pets:
            self.pet.setCurrentText(selection.pet)
        self.pet.blockSignals(old)
        self.extra_form.setRowVisible(self.pet, bool(pets))

        mode = {skillchain_actions.BLU: 'Azure Lore', skillchain_actions.SMN: 'Astral Conduit'}.get(job_id)
        mode_available = bool(mode) and (job_id != skillchain_actions.SMN or self.level.value() >= 96)
        self.rapid.setText(mode or '')
        self.rapid.setChecked(bool(selection and selection.rapid and mode_available))
        self.extra_form.setRowVisible(self.rapid, mode_available)

        show_charges = job_id in (skillchain_actions.BST, skillchain_actions.SCH)
        maximum = 3 if job_id == skillchain_actions.BST else (5 if self.level.value() >= 90 else 4)
        self.charges.setRange(1, maximum)
        self.charges.setValue(selection.charges if selection else (3 if job_id == skillchain_actions.BST else 2))
        self.extra_form.setRowVisible(self.charges, show_charges)

        hints = {
            skillchain_actions.SCH: 'Confirm the spells you know. Each spell uses one Immanence charge.',
            skillchain_actions.BLU: 'Confirm the spells you can cast. Chain Affinity covers one spell per route. Select Azure Lore for repeated casts.',
            skillchain_actions.SMN: 'Confirm the pacts your active avatar can use. Select Astral Conduit to plan repeated pacts.',
            skillchain_actions.BST: 'Check only Ready moves from the same active pet. Set the charges available before the opener.',
            skillchain_actions.PUP: 'Check the moves your automaton can use with its current head, frame, and skill.',
        }
        self.extra_notice.setText(hints.get(job_id, ''))
        self._populate_extra(selection.action_ids if selection else ())

    def _populate_extra(self, selected):
        self.extra_list.clear()
        pet = self.pet.currentText() if self.pet.currentIndex() > 0 else ''
        for action in self.catalog.extra_candidates(self.job.currentData(), self.level.value(), pet):
            label = f'{action.name} · {action.cost} charges' if action.cost > 1 else action.name
            row = QListWidgetItem(label)
            row.setData(Qt.UserRole, action.id)
            row.setCheckState(Qt.Checked if action.id in selected else Qt.Unchecked)
            self.extra_list.addItem(row)

    def _handle_pet(self):
        self._populate_extra(())

    def _handle_job(self):
        self._reload_weapons(())
        self._handle_weapon()
        self._reload_extra()

    def _handle_level(self):
        self._reload_weapons(self._weapon_ids())
        self._handle_weapon()
        self._reload_extra(self._extra_selection())

    def _handle_weapon(self):
        self._reload_aftermath(self.aftermath.currentData())
        self._reload_skills()

    def _save(self):
        job_id = self.job.currentData()
        if job_id is None:
            self.notice.setText('Choose a job.')
            return
        for combo in (self.main, self.ranged):
            if combo.currentText().strip() == '':
                combo.setCurrentIndex(0)
        if any(combo.currentText() != combo.itemText(combo.currentIndex()) for combo in (self.main, self.ranged)):
            self.notice.setText('Select the weapon from the matching results.')
            return
        extra = self._extra_selection()
        member = PartyMember(
            self.name.text().strip(), job_id, self.level.value(), self._weapon_ids(),
            self._checked_ids(self.skills), self.aftermath.currentData(), extra if extra.action_ids else None,
        )
        try:
            self.catalog.actions(member, in_sortie=self.in_sortie)
        except ValueError as error:
            self.notice.setText(str(error))
            return
        self.member = member
        self.accept()


class SkillchainsPage(QWidget):
    key = 'skillchains'
    title = 'Skillchain Calculator'

    def __init__(self, ctx):
        super().__init__()
        self.members = []
        self.catalog = None
        self.jobs = {}
        self._windower_dir = ctx.windower_dir

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 16, 24, 16)
        layout.setSpacing(12)

        # --- Party Card ---
        party_card = QFrame()
        party_card.setObjectName('Card')
        party_box = QVBoxLayout(party_card)
        party_box.setContentsMargins(16, 12, 16, 12)
        party_box.setSpacing(10)

        party_header = QHBoxLayout()
        party_header.setSpacing(10)
        party_header.addWidget(widgets.label('Party', 'SectionTitle'))
        self.party_count = widgets.pill('0 / 6')
        party_header.addWidget(self.party_count)
        party_header.addStretch()
        self.sortie = QCheckBox('Plan for Sortie')
        self.sortie.toggled.connect(self._clear_results)
        party_header.addWidget(self.sortie)
        self.add_member = widgets.button('Add member', on_click=self._add)
        self.edit_member = widgets.button('Edit', on_click=self._edit)
        self.remove_member = widgets.button('Remove', 'danger', on_click=self._remove)
        for button in (self.add_member, self.edit_member, self.remove_member):
            party_header.addWidget(button)
        party_box.addLayout(party_header)

        self.party_empty = widgets.label(
            'No party members yet. Click Add member to choose a job, weapons, and confirmed weapon skills.',
            'Caption', wrap=True,
        )
        self.party_empty.setContentsMargins(4, 6, 4, 6)
        party_box.addWidget(self.party_empty)

        self.party = QListWidget()
        self.party.setMaximumHeight(148)
        self.party.setAlternatingRowColors(False)
        self.party.setStyleSheet(
            f'QListWidget {{ background: transparent; border: none; outline: none; }}'
            f'QListWidget::item {{ padding: 6px 10px; border-radius: 6px; margin: 1px 0; }}'
            f'QListWidget::item:hover {{ background: {theme.SURFACE_2}; }}'
            f'QListWidget::item:selected {{ background: rgba(34, 211, 238, 0.14); color: {theme.TEXT}; '
            f'border-left: 3px solid {theme.ACCENT}; }}'
        )
        self.party.itemDoubleClicked.connect(self._edit)
        self.party.currentRowChanged.connect(self._update_buttons)
        party_box.addWidget(self.party)
        layout.addWidget(party_card)

        # --- Route Controls Bar ---
        controls_panel = QFrame()
        controls_panel.setObjectName('Panel')
        toolbar = QHBoxLayout(controls_panel)
        toolbar.setContentsMargins(16, 10, 16, 10)
        toolbar.setSpacing(12)
        self.goal = QComboBox()
        self.goal.setMinimumWidth(190)
        self.goal.addItem('Explore all results')
        for outcome in skillchain_outcomes():
            self.goal.addItem(outcome, outcome)
        self.steps = QSpinBox()
        self.steps.setRange(2, 6)
        self.steps.setValue(3)
        self.steps.setMinimumWidth(64)
        self.goal.setAccessibleName('Final skillchain')
        self.steps.setAccessibleName('Maximum actions')
        self.goal.currentIndexChanged.connect(self._clear_results)
        self.steps.valueChanged.connect(self._clear_results)
        toolbar.addWidget(widgets.label('Target', 'Caption'))
        toolbar.addWidget(self.goal)
        toolbar.addSpacing(8)
        toolbar.addWidget(widgets.label('Maximum actions', 'Caption'))
        toolbar.addWidget(self.steps)
        toolbar.addStretch()
        self.search_button = widgets.button('Find routes', 'primary', self._search)
        toolbar.addWidget(self.search_button)
        layout.addWidget(controls_panel)

        # --- Results Header & Tree ---
        self.notice = widgets.label('', 'Caption', wrap=True)
        self.expand_routes_btn = widgets.button('Expand all', 'ghost', lambda: self.results.expandAll())
        self.collapse_routes_btn = widgets.button('Collapse all', 'ghost', lambda: self.results.collapseAll())
        results_bar = QHBoxLayout()
        results_bar.setSpacing(8)
        results_bar.addWidget(self.notice, 1)
        results_bar.addWidget(self.expand_routes_btn)
        results_bar.addWidget(self.collapse_routes_btn)
        layout.addLayout(results_bar)

        self.results = QTreeWidget()
        self.results.setHeaderLabels(['Route', 'Player and action', 'Skillchain', 'Magic burst'])
        self.results.setAlternatingRowColors(True)
        self.results.setIndentation(20)
        self.results.setAnimated(True)
        self.results.setUniformRowHeights(False)
        self.results.setItemDelegate(_PillDelegate(self.results))
        hdr = self.results.header()
        hdr.setSectionResizeMode(QHeaderView.Interactive)
        hdr.setStretchLastSection(True)
        self.results.setColumnWidth(0, 220)
        self.results.setColumnWidth(1, 340)
        self.results.setColumnWidth(2, 150)
        layout.addWidget(self.results, 1)

        ctx.windower_changed.connect(self._set_windower)
        self._update_buttons()
        self._clear_results()

    def on_shown(self) -> None:
        if not self._windower_dir:
            self.notice.setText('Set the Windower folder to load jobs and action data.')

    def _set_windower(self, path):
        self._windower_dir = path
        self.catalog = None
        self.members.clear()
        self.party.clear()
        self._update_buttons()
        self._clear_results()

    def _update_buttons(self):
        selected = self.party.currentRow() >= 0
        count = len(self.members)
        self.party_count.setText(f'{count} / {_MAX_PARTY}')
        widgets.set_tone(self.party_count, 'accent' if count else '')
        self.party_empty.setVisible(count == 0)
        self.party.setVisible(count > 0)
        if count > 0:
            self.party.setFixedHeight(min(156, count * 36 + 6))
        self.add_member.setEnabled(count < _MAX_PARTY)
        self.edit_member.setEnabled(selected)
        self.remove_member.setEnabled(selected)
        self.search_button.setEnabled(bool(self.members))

    def _add(self):
        self._edit_member_at(-1)

    def _edit(self):
        row = self.party.currentRow()
        if row >= 0:
            self._edit_member_at(row)

    def _edit_member_at(self, index):
        if self.catalog is None:
            self.catalog = PartyCatalog(self._windower_dir)
            self.jobs = item_res.jobs(self._windower_dir)
        if not self.jobs:
            self.notice.setText('Set the Windower folder to load jobs and action data.')
            return
        existing = self.members[index] if index >= 0 else None
        dialog = _MemberDialog(self, self.catalog, self.jobs, existing, self.sortie.isChecked())
        if dialog.exec() != QDialog.Accepted:
            return
        member = dialog.member
        if any(i != index and other.name.casefold() == member.name.casefold() for i, other in enumerate(self.members)):
            self.notice.setText('Each party member needs a distinct name.')
            return
        job = next(abbr for abbr, (job_id, _) in self.jobs.items() if job_id == member.job_id)
        sources = [self.catalog.weapons[weapon_id].en for weapon_id in member.weapon_ids]
        if member.extra:
            sources.append(member.extra.pet or skillchain_actions.action_kind(member.job_id))
        count = len(member.confirmed_skill_ids) + (len(member.extra.action_ids) if member.extra else 0)
        summary = f'{member.name} · {job} · {" + ".join(sources)} · {count} {"action" if count == 1 else "actions"}'
        if member.aftermath:
            summary += f' · Aeonic aftermath Lv. {member.aftermath.level}'
        if index < 0:
            self.members.append(member)
            self.party.addItem(summary)
            self.party.setCurrentRow(len(self.members) - 1)
        else:
            self.members[index] = member
            self.party.item(index).setText(summary)
        self._update_buttons()
        self._clear_results()

    def _remove(self):
        index = self.party.currentRow()
        if index >= 0:
            self.members.pop(index)
            self.party.takeItem(index)
            self._update_buttons()
            self._clear_results()

    def _clear_results(self):
        self.results.clear()
        self.notice.setText('Add a party member to start.' if not self.members else
                            'Routes assume players can meet TP and timing requirements.')

    def _search(self):
        self._clear_results()
        try:
            actions = tuple(
                action for member in self.members
                for action in self.catalog.actions(member, in_sortie=self.sortie.isChecked())
            )
        except ValueError as error:
            self.notice.setText(f'{error} Edit the party member to update their actions.')
            return
        target = self.goal.currentData()
        if target in ('Radiance', 'Umbra') and not any(action.aeonic_aftermath for action in actions):
            self.notice.setText('Choose active Aeonic aftermath and a weaponskill for that weapon.')
            return
        outcomes = (target,) if target else skillchain_outcomes()
        capped = False
        bold_font = QFont(self.results.font())
        bold_font.setWeight(QFont.DemiBold)
        muted_brush = QBrush(QColor(theme.MUTED))
        for outcome in outcomes:
            matching = skillchain_routes(actions, max_steps=self.steps.value(), target=outcome, shortest_first=True)
            routes = list(islice(matching, _MAX_ROUTES_PER_OUTCOME + 1))
            if not routes:
                continue
            shown = routes[:_MAX_ROUTES_PER_OUTCOME]
            has_more = len(routes) > _MAX_ROUTES_PER_OUTCOME
            capped |= has_more
            route_word = 'route' if len(shown) == 1 and not has_more else 'routes'
            count_label = f'{len(shown)}+ {route_word}' if has_more else f'{len(shown)} {route_word}'
            tier = _SKILLCHAIN_TIERS.get(outcome, 'Lv. 1')
            burst_text = ', '.join(_OUTCOME_BURSTS.get(outcome, ()))

            group = QTreeWidgetItem(self.results, [outcome, f'{count_label} · {tier}', outcome, burst_text])
            group.setFont(0, bold_font)
            group.setForeground(0, QBrush(QColor(_SKILLCHAIN_COLORS.get(outcome, theme.TEXT))))
            group.setForeground(1, muted_brush)
            for col in range(4):
                group.setData(col, _ROW_KIND_ROLE, 'group')

            for index, route in enumerate(shown, 1):
                flow = ' → '.join(step.action.name for step in route)
                final_step = route[-1]
                entry = QTreeWidgetItem(group, [
                    f'Route {index} · {len(route)} actions',
                    flow,
                    final_step.result or '',
                    ', '.join(final_step.burst_elements),
                ])
                entry.setFont(0, bold_font)
                for col in range(4):
                    entry.setData(col, _ROW_KIND_ROLE, 'route')
                for number, step in enumerate(route, 1):
                    label = f'{step.action.member} · {step.action.name}'
                    if step.action.kind != 'Weapon skill':
                        label += f' ({step.action.kind})'
                    step_item = QTreeWidgetItem(entry, [
                        f'Step {number}', label,
                        step.result or 'Opener', ', '.join(step.burst_elements),
                    ])
                    step_item.setForeground(0, muted_brush)
                    for col in range(4):
                        step_item.setData(col, _ROW_KIND_ROLE, 'step')
            group.setExpanded(target is not None)
            if target:
                group.child(0).setExpanded(True)
        if not self.results.topLevelItemCount():
            self.notice.setText('No routes found. Try a higher action limit or check the selected actions and charges.')
        elif capped:
            self.notice.setText(f'Showing the first {_MAX_ROUTES_PER_OUTCOME} routes per result, shortest first.')


if __name__ == '__main__':
    import argparse
    from PySide6.QtCore import QObject, Signal
    from PySide6.QtWidgets import QApplication
    from .. import theme

    class _PreviewContext(QObject):
        windower_changed = Signal(str)

    parser = argparse.ArgumentParser(description='Open the offline Skillchain Calculator preview.')
    parser.add_argument('windower_dir')
    context = _PreviewContext()
    context.windower_dir = parser.parse_args().windower_dir
    app = QApplication([])
    theme.apply(app)
    page = SkillchainsPage(context)
    page.setWindowTitle(page.title)
    page.resize(900, 630)
    page.show()
    raise SystemExit(app.exec())
