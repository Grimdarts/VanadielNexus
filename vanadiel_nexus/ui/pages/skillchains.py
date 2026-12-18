"""Desktop Skillchain Calculator preview using confirmed weapon skills."""

from itertools import islice

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QCompleter, QDialog, QDialogButtonBox, QFormLayout, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QListWidget, QListWidgetItem, QScrollArea, QSizePolicy, QSpinBox, QTabWidget,
    QVBoxLayout, QWidget,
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
    'Radiance': 'Lv. 4',
    'Umbra': 'Lv. 4',
    'Light': 'Lv. 3',
    'Double Light': 'Lv. 3',
    'Darkness': 'Lv. 3',
    'Double Darkness': 'Lv. 3',
    'Fusion': 'Lv. 2',
    'Fragmentation': 'Lv. 2',
    'Distortion': 'Lv. 2',
    'Gravitation': 'Lv. 2',
}
_TIER_RANK = {'Lv. 4': 0, 'Lv. 3': 1, 'Lv. 2': 2, 'Lv. 1': 3}

_OUTCOME_BURSTS = {
    name: ChainStep(None, name).burst_elements  # type: ignore[arg-type]
    for name in skillchain_outcomes()
}


def _rgba(hex_color: str, alpha: float) -> str:
    c = QColor(hex_color)
    return f'rgba({c.red()}, {c.green()}, {c.blue()}, {alpha:.2f})'


def _make_pill(text: str, hex_color: str, *, bold: bool = True, compact: bool = False) -> QLabel:
    lbl = QLabel(text)
    lbl.setTextFormat(Qt.PlainText)
    lbl.setAlignment(Qt.AlignCenter)
    lbl.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
    pad = '2px 7px' if compact else '2px 10px'
    radius = '6px' if compact else '10px'
    weight = 600 if bold else 500
    lbl.setStyleSheet(
        f'QLabel {{ color: {hex_color}; background: {_rgba(hex_color, 0.14)}; '
        f'border: 1px solid {_rgba(hex_color, 0.52)}; border-radius: {radius}; '
        f'padding: {pad}; font-size: 12px; font-weight: {weight}; }}'
    )
    return lbl


class _ArrowLine(QWidget):
    """Compact horizontal arrow drawn cleanly with QPainter."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(46, 14)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def sizeHint(self) -> QSize:
        return QSize(54, 14)

    def paintEvent(self, _event) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        y = self.height() / 2.0
        left = 2.0
        right = float(self.width() - 3)
        color = QColor(theme.MUTED)
        p.setPen(QPen(color, 1.5))
        p.drawLine(QPointF(left, y), QPointF(right - 5.0, y))
        head = QPolygonF([
            QPointF(right, y),
            QPointF(right - 6.0, y - 4.0),
            QPointF(right - 6.0, y + 4.0),
        ])
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(color))
        p.drawPolygon(head)


class _ArrowConnector(QWidget):
    """Intermediate skillchain pill stacked over a left-to-right arrow."""

    def __init__(self, result_name: str, parent=None):
        super().__init__(parent)
        self.result_name = result_name
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 0, 2, 0)
        lay.setSpacing(3)
        lay.setAlignment(Qt.AlignCenter)
        color = _SKILLCHAIN_COLORS.get(result_name, theme.MUTED)
        self.pill = _make_pill(result_name, color)
        self.arrow = _ArrowLine()
        lay.addWidget(self.pill, 0, Qt.AlignHCenter)
        lay.addWidget(self.arrow)
        self.setMinimumWidth(66)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Preferred)


class _StepCard(QFrame):
    """One action card in a horizontal skillchain lane."""

    def __init__(self, step_num: int, step: ChainStep, job_abbr: str = '', parent=None):
        super().__init__(parent)
        self.step_num = step_num
        self.step = step
        self.setObjectName('SkillchainStepCard')
        self.setStyleSheet(
            f'QFrame#SkillchainStepCard {{ background: {theme.SURFACE}; border: 1px solid {theme.BORDER}; '
            f'border-radius: 8px; }}'
        )
        self.setMinimumWidth(132)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 7, 10, 7)
        lay.setSpacing(2)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(8)
        self.meta_label = widgets.label(f'Step {step_num} · {step.action.member}', 'Caption')
        self.meta_label.setTextFormat(Qt.PlainText)
        self.meta_label.setStyleSheet(f'color: {theme.MUTED}; background: transparent;')
        top.addWidget(self.meta_label)
        top.addStretch(1)
        if job_abbr:
            self.job_label = widgets.label(job_abbr, 'Caption')
            self.job_label.setTextFormat(Qt.PlainText)
            self.job_label.setStyleSheet(f'color: {theme.FAINT}; font-weight: 600; background: transparent;')
            top.addWidget(self.job_label)
        else:
            self.job_label = None
        lay.addLayout(top)

        action_text = step.action.name
        if step.action.kind != 'Weapon skill':
            action_text = f'{action_text} ({step.action.kind})'
        self.action_label = QLabel(action_text)
        self.action_label.setTextFormat(Qt.PlainText)
        self.action_label.setStyleSheet(f'color: {theme.TEXT}; font-weight: 600; background: transparent;')
        lay.addWidget(self.action_label)


class _RouteLane(QFrame):
    """One complete skillchain route laid out left to right: steps → connectors | outcome + bursts."""

    def __init__(self, route: tuple[ChainStep, ...], job_by_member: dict[str, str], parent=None):
        super().__init__(parent)
        self.route = route
        self.step_cards: list[_StepCard] = []
        self.connectors: list[_ArrowConnector] = []
        self.setObjectName('SkillchainRouteLane')
        self.setStyleSheet(
            f'QFrame#SkillchainRouteLane {{ background: #0E1528; border: 1px solid #1C2640; border-radius: 8px; }}'
        )
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        row = QHBoxLayout(self)
        row.setContentsMargins(10, 8, 10, 8)
        row.setSpacing(8)

        # Left-to-right step sequence: Step 1 -> (SC) -> Step 2 -> (SC) -> Step 3 ...
        for idx, step in enumerate(route):
            if idx > 0 and step.result:
                conn = _ArrowConnector(step.result)
                self.connectors.append(conn)
                row.addWidget(conn, 0, Qt.AlignVCenter)
            card = _StepCard(idx + 1, step, job_by_member.get(step.action.member, ''))
            self.step_cards.append(card)
            row.addWidget(card, 0, Qt.AlignVCenter)

        row.addStretch(1)

        # Subtle vertical divider separating the chain from the final outcome + Magic Burst pills
        divider = QFrame()
        divider.setFixedWidth(1)
        divider.setStyleSheet(f'background: {theme.BORDER}; border: none;')
        row.addWidget(divider)

        # Right-hand outcome + Magic Burst elements column
        final_step = route[-1]
        outcome = final_step.result or ''
        tier = _SKILLCHAIN_TIERS.get(outcome, 'Lv. 1')
        outcome_color = _SKILLCHAIN_COLORS.get(outcome, theme.TEXT)

        outcome_col = QVBoxLayout()
        outcome_col.setContentsMargins(4, 0, 0, 0)
        outcome_col.setSpacing(5)
        outcome_col.setAlignment(Qt.AlignVCenter | Qt.AlignRight)

        self.outcome_pill = _make_pill(f'{outcome} ({tier})' if outcome else 'Opener', outcome_color)
        outcome_col.addWidget(self.outcome_pill, 0, Qt.AlignRight)

        burst_row = QHBoxLayout()
        burst_row.setContentsMargins(0, 0, 0, 0)
        burst_row.setSpacing(4)
        burst_row.addStretch(1)
        self.burst_pills: list[QLabel] = []
        for element in final_step.burst_elements:
            epill = _make_pill(element, _ELEMENT_COLORS.get(element, theme.MUTED), bold=False, compact=True)
            self.burst_pills.append(epill)
            burst_row.addWidget(epill)
        outcome_col.addLayout(burst_row)
        row.addLayout(outcome_col)


class _OutcomeGroupCard(QFrame):
    """Collapsible outcome card (e.g. Radiance · Lv. 4) holding left-to-right route lanes."""

    def __init__(self, outcome: str, tier: str, count_label: str, burst_elements: tuple[str, ...],
                 routes: list[tuple[ChainStep, ...]], job_by_member: dict[str, str],
                 *, expanded: bool = True, parent=None):
        super().__init__(parent)
        self.outcome = outcome
        self.tier = tier
        self.burst_elements = burst_elements
        self.lanes: list[_RouteLane] = []
        self._expanded = expanded
        self.setObjectName('Card')

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 12, 14, 12)
        outer.setSpacing(10)

        header = QHBoxLayout()
        header.setContentsMargins(0, 0, 0, 0)
        header.setSpacing(10)
        self.outcome_badge = _make_pill(f'{outcome} · {tier}', _SKILLCHAIN_COLORS.get(outcome, theme.TEXT))
        header.addWidget(self.outcome_badge)

        burst_text = ', '.join(burst_elements)
        meta = f'{count_label} found · Magic Burst: {burst_text}' if burst_text else f'{count_label} found'
        self.summary_label = widgets.label(meta, 'Caption', wrap=True)
        header.addWidget(self.summary_label, 1)

        self.toggle_btn = widgets.button('Collapse ▾' if expanded else 'Expand ▸', on_click=self.toggle)
        header.addWidget(self.toggle_btn)
        outer.addLayout(header)

        self.routes_box = QWidget()
        routes_lay = QVBoxLayout(self.routes_box)
        routes_lay.setContentsMargins(0, 0, 0, 0)
        routes_lay.setSpacing(8)
        for route in routes:
            lane = _RouteLane(route, job_by_member)
            self.lanes.append(lane)
            routes_lay.addWidget(lane)
        self.routes_box.setVisible(expanded)
        outer.addWidget(self.routes_box)

    def is_expanded(self) -> bool:
        return self._expanded

    def set_expanded(self, expanded: bool) -> None:
        self._expanded = bool(expanded)
        self.routes_box.setVisible(self._expanded)
        self.toggle_btn.setText('Collapse ▾' if self._expanded else 'Expand ▸')

    def toggle(self) -> None:
        self.set_expanded(not self._expanded)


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
        controls_box = QVBoxLayout(controls_panel)
        controls_box.setContentsMargins(16, 10, 16, 10)
        controls_box.setSpacing(6)
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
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
        toolbar.addWidget(widgets.label('Max steps', 'Caption'))
        toolbar.addWidget(self.steps)
        toolbar.addStretch()
        self.search_button = widgets.button('Find routes', 'primary', self._search)
        toolbar.addWidget(self.search_button)
        controls_box.addLayout(toolbar)
        self.direction_hint = widgets.label(
            'Sequence reads left to right: Opener → Intermediate skillchain → Closer → Magic Burst elements.',
            'Caption', wrap=True,
        )
        controls_box.addWidget(self.direction_hint)
        layout.addWidget(controls_panel)

        # --- Results Header & Left-to-Right Lanes ---
        self.notice = widgets.label('', 'Caption', wrap=True)
        self.expand_routes_btn = widgets.button('Expand all', 'ghost', lambda: self._set_all_expanded(True))
        self.collapse_routes_btn = widgets.button('Collapse all', 'ghost', lambda: self._set_all_expanded(False))
        results_bar = QHBoxLayout()
        results_bar.setSpacing(8)
        results_bar.addWidget(self.notice, 1)
        results_bar.addWidget(self.expand_routes_btn)
        results_bar.addWidget(self.collapse_routes_btn)
        layout.addLayout(results_bar)

        self.outcome_cards: list[_OutcomeGroupCard] = []
        self.results_host = QWidget()
        self.results_layout = QVBoxLayout(self.results_host)
        self.results_layout.setContentsMargins(0, 0, 4, 0)
        self.results_layout.setSpacing(10)
        self.results_layout.addStretch(1)
        self.results_scroll = QScrollArea()
        self.results_scroll.setWidget(self.results_host)
        self.results_scroll.setWidgetResizable(True)
        self.results_scroll.setFrameShape(QFrame.NoFrame)
        self.results_scroll.setStyleSheet('QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }')
        layout.addWidget(self.results_scroll, 1)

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

    def _set_all_expanded(self, expanded: bool) -> None:
        for card in self.outcome_cards:
            card.set_expanded(expanded)

    def _clear_results(self):
        while self.results_layout.count() > 1:
            item = self.results_layout.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.deleteLater()
        self.outcome_cards.clear()
        self.expand_routes_btn.setEnabled(False)
        self.collapse_routes_btn.setEnabled(False)
        self.notice.setText('Add a party member to start.' if not self.members else
                            'Routes assume players can meet TP and timing requirements.')

    def _member_jobs(self) -> dict[str, str]:
        if not self.jobs and self._windower_dir:
            self.jobs = item_res.jobs(self._windower_dir)
        by_id = {job_id: abbr for abbr, (job_id, _name) in self.jobs.items() if job_id}
        return {m.name: by_id.get(m.job_id, '') for m in self.members}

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
        outcomes = (target,) if target else tuple(
            sorted(skillchain_outcomes(), key=lambda o: _TIER_RANK.get(_SKILLCHAIN_TIERS.get(o, 'Lv. 1'), 3))
        )
        capped = False
        job_by_member = self._member_jobs()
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
            burst_elements = _OUTCOME_BURSTS.get(outcome, ())

            expanded = target is not None or len(self.outcome_cards) < 2
            card = _OutcomeGroupCard(
                outcome, tier, count_label, burst_elements, shown, job_by_member, expanded=expanded,
            )
            self.outcome_cards.append(card)
            self.results_layout.insertWidget(self.results_layout.count() - 1, card)
        has_results = bool(self.outcome_cards)
        self.expand_routes_btn.setEnabled(has_results)
        self.collapse_routes_btn.setEnabled(has_results)
        if not has_results:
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
