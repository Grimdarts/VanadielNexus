"""Desktop Skillchain Calculator preview using confirmed weapon skills."""

from itertools import islice

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QCompleter, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLineEdit,
    QListWidget, QListWidgetItem, QSpinBox, QTabWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from ...core import item_res, skillchain_actions
from ...core.skillchain_party import AeonicAftermath, ExtraSelection, PartyCatalog, PartyMember
from ...core.skillchains import skillchain_outcomes, skillchain_routes
from .. import widgets

_MAX_PARTY = 6
_MAX_ROUTES_PER_OUTCOME = 12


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
                names = {}
                for item in weapons:
                    names[item.en] = names.get(item.en, 0) + 1
                for item in weapons:
                    label = f'{item.en} · ID {item.id}' if names[item.en] > 1 else item.en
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
        party_header = QHBoxLayout()
        party_header.addWidget(widgets.label('Party', 'SectionTitle'))
        party_header.addStretch()
        self.sortie = QCheckBox('Plan for Sortie')
        self.sortie.toggled.connect(self._clear_results)
        party_header.addWidget(self.sortie)
        layout.addLayout(party_header)
        self.party = QListWidget()
        self.party.setMaximumHeight(138)
        self.party.itemDoubleClicked.connect(self._edit)
        self.party.currentRowChanged.connect(self._update_buttons)
        layout.addWidget(self.party)
        actions = QHBoxLayout()
        self.add_member = widgets.button('Add member', on_click=self._add)
        self.edit_member = widgets.button('Edit', on_click=self._edit)
        self.remove_member = widgets.button('Remove', on_click=self._remove)
        for button in (self.add_member, self.edit_member, self.remove_member):
            actions.addWidget(button)
        actions.addStretch()
        layout.addLayout(actions)

        toolbar = QHBoxLayout()
        self.goal = QComboBox()
        self.goal.addItem('Explore all results')
        for outcome in skillchain_outcomes():
            self.goal.addItem(outcome, outcome)
        self.steps = QSpinBox()
        self.steps.setRange(2, 6)
        self.steps.setValue(3)
        self.goal.setAccessibleName('Final skillchain')
        self.steps.setAccessibleName('Maximum actions')
        self.goal.currentIndexChanged.connect(self._clear_results)
        self.steps.valueChanged.connect(self._clear_results)
        toolbar.addWidget(self.goal)
        toolbar.addWidget(widgets.label('Maximum actions'))
        toolbar.addWidget(self.steps)
        toolbar.addStretch()
        self.search_button = widgets.button('Find routes', 'primary', self._search)
        toolbar.addWidget(self.search_button)
        layout.addLayout(toolbar)
        self.notice = widgets.label('', 'Caption', wrap=True)
        layout.addWidget(self.notice)
        self.results = QTreeWidget()
        self.results.setHeaderLabels(['Route', 'Player and action', 'Skillchain', 'Magic burst'])
        self.results.setColumnWidth(0, 155)
        self.results.setColumnWidth(1, 302)
        self.results.setColumnWidth(2, 115)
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
        self.add_member.setEnabled(len(self.members) < _MAX_PARTY)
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
        for outcome in outcomes:
            matching = skillchain_routes(actions, max_steps=self.steps.value(), target=outcome, shortest_first=True)
            routes = list(islice(matching, _MAX_ROUTES_PER_OUTCOME + 1))
            if not routes:
                continue
            group = QTreeWidgetItem(self.results, [outcome])
            capped |= len(routes) > _MAX_ROUTES_PER_OUTCOME
            for index, route in enumerate(routes[:_MAX_ROUTES_PER_OUTCOME], 1):
                entry = QTreeWidgetItem(group, [f'Route {index} · {len(route)} actions'])
                for number, step in enumerate(route, 1):
                    label = f'{step.action.member} · {step.action.name}'
                    if step.action.kind != 'Weapon skill':
                        label += f' ({step.action.kind})'
                    QTreeWidgetItem(entry, [
                        str(number), label,
                        step.result or 'Opener', ', '.join(step.burst_elements),
                    ])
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
