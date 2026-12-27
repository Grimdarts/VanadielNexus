"""Desktop Skillchain Calculator preview using confirmed weapon skills."""

from concurrent.futures import ThreadPoolExecutor
from itertools import islice
from threading import Event

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QTimer
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetrics, QIntValidator, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QCompleter, QDialog, QDialogButtonBox, QFormLayout, QFrame,
    QHBoxLayout, QInputDialog, QLabel, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QScrollArea, QSizePolicy, QSpinBox, QTabWidget,
    QVBoxLayout, QWidget,
)

from ...core import item_res, skillchain_actions
from ...core.skillchain_party import AeonicAftermath, ExtraSelection, PartyCatalog, PartyMember
from ...core.skillchain_store import SavedParty, SkillchainStore
from ...core.skillchains import (
    ChainStep, consecutive_ws_members, route_chat_line, route_member_counts, skillchain_outcomes, skillchain_routes,
)
from .. import theme, widgets

_MAX_PARTY = 6
_MAX_ROUTES_PER_OUTCOME = 12
_SEARCH_POOL = ThreadPoolExecutor(max_workers=1, thread_name_prefix='skillchain')
_REPEAT_ACCENTS = ('@ACCENT@', '@GOLD@', '@SUCCESS@')


def _find_routes(actions, outcomes, cancelled, **filters):
    results = {}
    for outcome in outcomes:
        if cancelled.is_set():
            break
        matching = skillchain_routes(actions, target=outcome, cancelled=cancelled.is_set, **filters)
        results[outcome] = list(islice(matching, _MAX_ROUTES_PER_OUTCOME + 1))
    return results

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
    'Opener': '@MUTED@',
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
    if hex_color.startswith("@"):
        return f"{hex_color[:-1]}:{alpha:.2f}@"
    c = QColor(hex_color)
    return f'rgba({c.red()}, {c.green()}, {c.blue()}, {alpha:.2f})'


class _ElementPill(QLabel):
    """Skillchain / element badge that keeps fixed game colors legible on light themes via a dark backing."""

    def __init__(self, text: str, hex_color: str, *, bold: bool = True, compact: bool = False):
        super().__init__(text)
        self._hex_color = hex_color
        self._bold = bold
        self._compact = compact
        self.setTextFormat(Qt.PlainText)
        self.setAlignment(Qt.AlignCenter)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self._refresh_theme()

    def _refresh_theme(self) -> None:
        pad = '1px 6px' if self._compact else '2px 10px'
        radius = '6px' if self._compact else '10px'
        weight = 600 if self._bold else 500
        if not theme.is_dark() and not self._hex_color.startswith("@"):
            theme.set_style(self,
                f'QLabel {{ color: {self._hex_color}; background: @TEXT@; '
                f'border: 1px solid {self._hex_color}; border-radius: {radius}; '
                f'padding: {pad}; font-size: 12px; font-weight: {weight}; }}'
            )
        else:
            theme.set_style(self,
                f'QLabel {{ color: {self._hex_color}; background: {_rgba(self._hex_color, 0.14)}; '
                f'border: 1px solid {_rgba(self._hex_color, 0.52)}; border-radius: {radius}; '
                f'padding: {pad}; font-size: 12px; font-weight: {weight}; }}'
            )


def _make_pill(text: str, hex_color: str, *, bold: bool = True, compact: bool = False) -> QLabel:
    return _ElementPill(text, hex_color, bold=bold, compact=compact)


class _ArrowLine(QWidget):
    """Compact horizontal arrow drawn cleanly with QPainter."""

    def __init__(self, *, compact: bool = False, parent=None):
        super().__init__(parent)
        self._compact = compact
        self.setMinimumSize(28 if compact else 46, 14)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def sizeHint(self) -> QSize:
        return QSize(34 if self._compact else 54, 14)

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

    def __init__(self, result_name: str, *, compact: bool = False, parent=None):
        super().__init__(parent)
        self.result_name = result_name
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0 if compact else 2, 0, 0 if compact else 2, 0)
        lay.setSpacing(3)
        lay.setAlignment(Qt.AlignCenter)
        color = _SKILLCHAIN_COLORS.get(result_name, '@MUTED@')
        self.pill = _make_pill(result_name, color, compact=compact)
        self.arrow = _ArrowLine(compact=compact)
        lay.addWidget(self.pill, 0, Qt.AlignHCenter)
        lay.addWidget(self.arrow)
        if not compact:
            self.setMinimumWidth(66)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)


class _StepCard(QFrame):
    """One action card in a horizontal skillchain lane."""

    def __init__(
        self, step_num: int, step: ChainStep, job_abbr: str = '',
        *, repeat_color: str = '', compact: bool = False, parent=None,
    ):
        super().__init__(parent)
        self.step_num = step_num
        self.step = step
        self.repeat_color = repeat_color
        self.setObjectName('SkillchainStepCard')
        accent_rule = f'border-left: 3px solid {repeat_color}; ' if repeat_color else ''
        theme.set_style(self,
            f'QFrame#SkillchainStepCard {{ background: @SURFACE@; border: 1px solid @BORDER@; '
            f'{accent_rule}border-radius: 8px; }}'
        )
        if not compact:
            self.setMinimumWidth(124)
        self.setSizePolicy(QSizePolicy.Fixed if compact else QSizePolicy.Preferred, QSizePolicy.Fixed)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(7 if compact else 10, 5 if compact else 7, 7 if compact else 10, 5 if compact else 7)
        lay.setSpacing(2)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        top.setSpacing(5 if compact else 6)
        step_prefix = f'#{step_num}' if compact else f'Step {step_num}'
        self.meta_label = widgets.label(f'{step_prefix} · {step.action.member}', 'Caption')
        self.meta_label.setTextFormat(Qt.PlainText)
        theme.set_style(self.meta_label, f'color: @MUTED@; background: transparent;')
        top.addWidget(self.meta_label)
        top.addStretch(1)
        if job_abbr:
            self.job_label = widgets.label(job_abbr, 'Caption')
            self.job_label.setTextFormat(Qt.PlainText)
            theme.set_style(self.job_label, f'color: @FAINT@; font-weight: 600; background: transparent;')
            top.addWidget(self.job_label)
        else:
            self.job_label = None
        lay.addLayout(top)

        action_text = step.action.name
        if step.action.kind != 'Weapon skill':
            action_text = f'{action_text} ({step.action.kind})'
        self.action_label = QLabel(action_text)
        self.action_label.setTextFormat(Qt.PlainText)
        theme.set_style(self.action_label, f'color: @TEXT@; font-weight: 600; background: transparent;')
        lay.addWidget(self.action_label)


class _HorizontalStripScroll(QScrollArea):
    """Horizontal-only scroll container that lets vertical wheel scrolling reach the page."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setStyleSheet('QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }')
        self.horizontalScrollBar().rangeChanged.connect(lambda _a, _b: self.updateGeometry())

    def sizeHint(self) -> QSize:
        w = self.widget()
        if w is None:
            return super().sizeHint()
        h = w.sizeHint().height()
        if self.horizontalScrollBar().maximum() > 0:
            h += self.horizontalScrollBar().sizeHint().height() + 2
        return QSize(w.sizeHint().width(), h)

    def minimumSizeHint(self) -> QSize:
        w = self.widget()
        if w is None:
            return super().minimumSizeHint()
        h = w.sizeHint().height()
        if self.horizontalScrollBar().maximum() > 0:
            h += self.horizontalScrollBar().sizeHint().height() + 2
        return QSize(0, h)

    def wheelEvent(self, event):
        if event.angleDelta().x() == 0 and not (event.modifiers() & Qt.ShiftModifier):
            event.ignore()
            return
        super().wheelEvent(event)


class _RouteLane(QFrame):
    """One complete skillchain route laid out left to right: steps → connectors | outcome + bursts."""

    def __init__(self, route: tuple[ChainStep, ...], job_by_member: dict[str, str], parent=None):
        super().__init__(parent)
        self.route = route
        self.step_cards: list[_StepCard] = []
        self.connectors: list[_ArrowConnector] = []
        self.repeat_pills: list[QLabel] = []
        self.tp_note: QLabel | None = None
        self.setObjectName('SkillchainRouteLane')
        theme.set_style(self,
            f'QFrame#SkillchainRouteLane {{ background: @INSET_BG@; border: 1px solid @SUBTLE_BORDER@; border-radius: 8px; }}'
        )
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        repeats = route_member_counts(route)
        repeat_colors = {
            member: _REPEAT_ACCENTS[idx % len(_REPEAT_ACCENTS)]
            for idx, (member, _count) in enumerate(repeats)
        }
        consec_ws = consecutive_ws_members(route)
        long_route = len(route) >= 4

        final_step = route[-1]
        outcome = final_step.result or ''
        tier = _SKILLCHAIN_TIERS.get(outcome, 'Lv. 1')
        outcome_color = _SKILLCHAIN_COLORS.get(outcome, '@TEXT@')
        self.outcome_pill = _make_pill(f'{outcome} ({tier})' if outcome else 'Opener', outcome_color)
        self.burst_pills: list[QLabel] = [
            _make_pill(element, _ELEMENT_COLORS.get(element, '@MUTED@'), bold=False, compact=True)
            for element in final_step.burst_elements
        ]

        for member, count in repeats:
            pill = _make_pill(f'{member} ×{count}', repeat_colors[member], bold=True, compact=True)
            pill.setToolTip(f'{member} takes {count} steps in this route.')
            self.repeat_pills.append(pill)

        if consec_ws:
            names = ', '.join(consec_ws)
            verb = 'does' if len(consec_ws) == 1 else 'do'
            self.tp_note = widgets.label(f'{names} {verb} 2+ weaponskills in a row — needs TP for each', 'Caption')
            self.tp_note.setTextFormat(Qt.PlainText)
            theme.set_style(self.tp_note, f'color: @WARNING@; background: transparent;')

        self.chat_line = route_chat_line(route)
        self.copy_btn = widgets.button('Copy', 'ghost', self._copy, f'Copy this route for party chat:\n{self.chat_line}')
        self.copy_btn.setAccessibleName('Copy route for party chat')
        self._copied_timer = QTimer(self, singleShot=True, interval=1500)
        self._copied_timer.timeout.connect(lambda: self.copy_btn.setText('Copy'))

        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 8, 10, 8)
        outer.setSpacing(6)

        if long_route:
            # 4–6 steps: give the left-to-right step strip the full width so 5+ steps fit cleanly at 1280px,
            # and place repeat markers, TP note, and final outcome + Magic Burst on a tidy footer row.
            strip_host = QWidget()
            strip_host.setStyleSheet('background: transparent;')
            strip_row = QHBoxLayout(strip_host)
            strip_row.setContentsMargins(0, 0, 0, 0)
            strip_row.setSpacing(3)
            for idx, step in enumerate(route):
                if idx > 0 and step.result:
                    conn = _ArrowConnector(step.result, compact=True)
                    self.connectors.append(conn)
                    strip_row.addWidget(conn, 0, Qt.AlignVCenter)
                card = _StepCard(
                    idx + 1, step, job_by_member.get(step.action.member, ''),
                    repeat_color=repeat_colors.get(step.action.member, ''), compact=True,
                )
                self.step_cards.append(card)
                strip_row.addWidget(card, 0, Qt.AlignVCenter)
            strip_row.addStretch(1)
            strip_host.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Fixed)

            self.strip_scroll = _HorizontalStripScroll()
            self.strip_scroll.setWidget(strip_host)
            outer.addWidget(self.strip_scroll)

            footer = QHBoxLayout()
            footer.setContentsMargins(0, 2, 0, 0)
            footer.setSpacing(8)
            for pill in self.repeat_pills:
                footer.addWidget(pill, 0, Qt.AlignVCenter)
            if self.tp_note is not None:
                footer.addWidget(self.tp_note, 0, Qt.AlignVCenter)
            footer.addStretch(1)
            footer.addWidget(self.outcome_pill, 0, Qt.AlignVCenter)
            for epill in self.burst_pills:
                footer.addWidget(epill, 0, Qt.AlignVCenter)
            footer.addWidget(self.copy_btn, 0, Qt.AlignVCenter)
            outer.addLayout(footer)
        else:
            # 2–3 steps: single left-to-right row (steps -> connectors | outcome + bursts), plus optional meta strip.
            self.strip_scroll = None
            row = QHBoxLayout()
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(8)
            for idx, step in enumerate(route):
                if idx > 0 and step.result:
                    conn = _ArrowConnector(step.result)
                    self.connectors.append(conn)
                    row.addWidget(conn, 0, Qt.AlignVCenter)
                card = _StepCard(
                    idx + 1, step, job_by_member.get(step.action.member, ''),
                    repeat_color=repeat_colors.get(step.action.member, ''),
                )
                self.step_cards.append(card)
                row.addWidget(card, 0, Qt.AlignVCenter)

            row.addStretch(1)

            divider = QFrame()
            divider.setFixedWidth(1)
            theme.set_style(divider, f'background: @BORDER@; border: none;')
            row.addWidget(divider)

            outcome_col = QVBoxLayout()
            outcome_col.setContentsMargins(4, 0, 0, 0)
            outcome_col.setSpacing(5)
            outcome_col.setAlignment(Qt.AlignVCenter | Qt.AlignRight)
            outcome_col.addWidget(self.outcome_pill, 0, Qt.AlignRight)

            burst_row = QHBoxLayout()
            burst_row.setContentsMargins(0, 0, 0, 0)
            burst_row.setSpacing(4)
            burst_row.addStretch(1)
            for epill in self.burst_pills:
                burst_row.addWidget(epill)
            outcome_col.addLayout(burst_row)
            row.addLayout(outcome_col)
            row.addWidget(self.copy_btn, 0, Qt.AlignVCenter)
            outer.addLayout(row)

            if self.repeat_pills or self.tp_note is not None:
                meta_row = QHBoxLayout()
                meta_row.setContentsMargins(0, 0, 0, 0)
                meta_row.setSpacing(8)
                for pill in self.repeat_pills:
                    meta_row.addWidget(pill, 0, Qt.AlignVCenter)
                if self.tp_note is not None:
                    meta_row.addWidget(self.tp_note, 0, Qt.AlignVCenter)
                meta_row.addStretch(1)
                outer.addLayout(meta_row)


    def _copy(self) -> None:
        QApplication.clipboard().setText(self.chat_line)
        self.copy_btn.setText('Copied')
        self._copied_timer.start()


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
        self.outcome_badge = _make_pill(f'{outcome} · {tier}', _SKILLCHAIN_COLORS.get(outcome, '@TEXT@'))
        header.addWidget(self.outcome_badge)

        burst_text = ', '.join(burst_elements)
        meta = f'{count_label} found · Magic Burst: {burst_text}' if burst_text else f'{count_label} found'
        self.summary_label = widgets.label(meta, 'Caption', wrap=True)
        header.addWidget(self.summary_label, 1)

        self.toggle_btn = widgets.button('Collapse ▾' if expanded else 'Expand ▸', on_click=self.toggle)
        header.addWidget(self.toggle_btn)
        outer.addLayout(header)

        self.routes_box = QWidget(self)
        self._routes_layout = QVBoxLayout(self.routes_box)
        self._routes_layout.setContentsMargins(0, 0, 0, 0)
        self._routes_layout.setSpacing(8)
        self._routes = routes
        self._job_by_member = job_by_member
        outer.addWidget(self.routes_box)
        self.set_expanded(expanded)

    def is_expanded(self) -> bool:
        return self._expanded

    def set_expanded(self, expanded: bool) -> None:
        self._expanded = bool(expanded)
        if expanded and self._routes:
            for route in self._routes:
                lane = _RouteLane(route, self._job_by_member, parent=self.routes_box)
                self.lanes.append(lane)
                self._routes_layout.addWidget(lane)
            self._routes = []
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
        self.max_steps = QLineEdit(str(member.max_steps) if (member and member.max_steps is not None) else '')
        self.max_steps.setPlaceholderText('No limit')
        self.max_steps.setValidator(QIntValidator(1, 6, self))
        self.max_steps.setMaximumWidth(110)
        self.max_steps.setAccessibleName('Most steps in a route')
        self.max_steps.setToolTip('Maximum steps this member can take in one route. Leave blank for no limit.')
        max_steps_row = QWidget()
        max_steps_lay = QHBoxLayout(max_steps_row)
        max_steps_lay.setContentsMargins(0, 0, 0, 0)
        max_steps_lay.setSpacing(8)
        max_steps_lay.addWidget(self.max_steps)
        max_steps_lay.addWidget(widgets.label('Leave blank for no limit (1–6)', 'Caption'))
        max_steps_lay.addStretch(1)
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
        form.addRow('Most steps', max_steps_row)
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
        raw_limit = self.max_steps.text().strip()
        max_steps = None
        if raw_limit:
            if not raw_limit.isdigit() or not 1 <= int(raw_limit) <= 6:
                self.notice.setText('Most steps must be between 1 and 6, or left blank for no limit.')
                return
            max_steps = int(raw_limit)
        extra = self._extra_selection()
        member = PartyMember(
            self.name.text().strip(), job_id, self.level.value(), self._weapon_ids(),
            self._checked_ids(self.skills), self.aftermath.currentData(),
            extra if extra.action_ids else None, max_steps=max_steps,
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
        self.store = SkillchainStore(getattr(ctx, 'data_dir', ''))
        self._restored = False   # the last party comes back the first time the page is shown
        self._restoring = False
        self._party_name = ''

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
        self.sortie.toggled.connect(self._sortie_changed)
        party_header.addWidget(self.sortie)
        self.add_member = widgets.button('Add member', on_click=self._add)
        self.edit_member = widgets.button('Edit', on_click=self._edit)
        self.remove_member = widgets.button('Remove', 'danger', on_click=self._remove)
        for button in (self.add_member, self.edit_member, self.remove_member):
            party_header.addWidget(button)
        party_box.addLayout(party_header)

        saved_row = QHBoxLayout()
        saved_row.setSpacing(8)
        self.saved_parties = QComboBox()
        self.saved_parties.setMinimumWidth(200)
        self.saved_parties.setAccessibleName('Saved parties')
        self.saved_parties.setToolTip('Load a party you saved. It replaces the party below.')
        self.saved_parties.activated.connect(self._load_saved)
        self.save_party_btn = widgets.button('Save party…', on_click=self._save_party)
        self.delete_party_btn = widgets.button('Delete saved', 'ghost', self._delete_saved)
        saved_row.addWidget(widgets.label('Saved parties', 'Caption'))
        for item in (self.saved_parties, self.save_party_btn, self.delete_party_btn):
            saved_row.addWidget(item)
        saved_row.addStretch()
        party_box.addLayout(saved_row)

        self.party_empty = widgets.label(
            'No party members yet. Click Add member to choose a job, weapons, and confirmed weapon skills.',
            'Caption', wrap=True,
        )
        self.party_empty.setContentsMargins(4, 6, 4, 6)
        party_box.addWidget(self.party_empty)

        self.party = QListWidget()
        self.party.setMaximumHeight(148)
        self.party.setAlternatingRowColors(False)
        theme.set_style(self.party,
            f'QListWidget {{ background: transparent; border: none; outline: none; }}'
            f'QListWidget::item {{ padding: 6px 10px; border-radius: 6px; margin: 1px 0; }}'
            f'QListWidget::item:hover {{ background: @SURFACE_2@; }}'
            f'QListWidget::item:selected {{ background: @ACCENT:0.14@; color: @TEXT@; '
            f'border-left: 3px solid @ACCENT@; }}'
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
        controls_box.setSpacing(8)
        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(12)

        filters_host = QWidget()
        filters_flow = widgets.FlowLayout(filters_host, spacing=10)

        def _group(*items, spacing=6):
            box = QWidget()
            row = QHBoxLayout(box)
            row.setContentsMargins(0, 0, 0, 0)
            row.setSpacing(spacing)
            for item in items:
                row.addWidget(item)
            return box

        self.goal = QComboBox()
        self.goal.setMinimumWidth(175)
        self.goal.addItem('Explore all results')
        for outcome in skillchain_outcomes():
            self.goal.addItem(outcome, outcome)
        self.steps = QSpinBox()
        self.steps.setRange(2, 6)
        self.steps.setValue(3)
        self.steps.setMinimumWidth(60)
        self.length_mode = QComboBox()
        self.length_mode.setMinimumWidth(144)
        self.length_mode.addItem('Up to 3 steps', 'up_to')
        self.length_mode.addItem('Exactly 3 steps', 'exact')
        self.sort_order = QComboBox()
        self.sort_order.setMinimumWidth(134)
        self.sort_order.addItem('Shortest first', 'shortest')
        self.sort_order.addItem('Longest first', 'longest')

        self.goal.setAccessibleName('Final skillchain')
        self.steps.setAccessibleName('Maximum actions')
        self.length_mode.setAccessibleName('Chain length mode')
        self.sort_order.setAccessibleName('Route sort order')
        self.burst = QComboBox()
        self.burst.setAccessibleName('Magic Burst element')
        self.burst.setToolTip('Show only skillchains your mages can Magic Burst with this element.')
        self.burst.addItem('Any element')
        for element in _ELEMENT_COLORS:
            self.burst.addItem(element, element)
        self.opener = QComboBox()
        self.opener.setAccessibleName('Who opens')
        self.opener.setToolTip('The player who takes the first step.')
        self.closer = QComboBox()
        self.closer.setAccessibleName('Who closes')
        self.closer.setToolTip('The player who takes the last step.')
        for combo in (self.opener, self.closer):
            combo.setMinimumWidth(130)
            combo.addItem('Anyone')
            combo.currentIndexChanged.connect(self._settings_changed)
        self.burst.currentIndexChanged.connect(self._settings_changed)
        self.goal.currentIndexChanged.connect(self._settings_changed)
        self.steps.valueChanged.connect(self._on_steps_changed)
        self.length_mode.currentIndexChanged.connect(self._settings_changed)
        self.sort_order.currentIndexChanged.connect(self._settings_changed)

        filters_flow.addWidget(_group(widgets.label('Target', 'Caption'), self.goal))
        filters_flow.addWidget(_group(widgets.label('Steps', 'Caption'), self.steps, self.length_mode))
        filters_flow.addWidget(_group(widgets.label('Sort', 'Caption'), self.sort_order))
        filters_flow.addWidget(_group(widgets.label('Magic Burst', 'Caption'), self.burst))
        toolbar.addWidget(filters_host, 1)
        self.search_button = widgets.button('Find routes', 'primary', self._search)
        toolbar.addWidget(self.search_button, 0, Qt.AlignTop | Qt.AlignRight)
        controls_box.addLayout(toolbar)

        options_host = QWidget()
        options_flow = widgets.FlowLayout(options_host, spacing=16)
        self.everyone = QCheckBox('Everyone takes part')
        self.everyone.setAccessibleName('Everyone takes part')
        self.everyone.setToolTip('Keep only routes where every party member in the list performs at least one step.')
        self.everyone.toggled.connect(self._settings_changed)
        self.no_back_to_back = QCheckBox('No back-to-back turns')
        self.no_back_to_back.setAccessibleName('No back-to-back turns')
        self.no_back_to_back.setToolTip(
            'Keep only routes where no player does two steps in a row, so everyone gets time to build TP.'
        )
        self.no_back_to_back.toggled.connect(self._settings_changed)
        self.rest = QComboBox()
        self.rest.setAccessibleName('Rest between turns')
        self.rest.setToolTip('How many steps other players take before someone goes again.\n'
                             'Resting 2 steps needs 3 or more players for chains longer than 2 steps.')
        self.rest.addItem('Rest 1 step', 1)
        self.rest.addItem('Rest 2 steps', 2)
        self.rest.setEnabled(False)
        self.no_back_to_back.toggled.connect(self.rest.setEnabled)
        self.rest.currentIndexChanged.connect(self._settings_changed)
        options_flow.addWidget(_group(self.everyone, _group(self.no_back_to_back, self.rest), spacing=16))
        options_flow.addWidget(_group(widgets.label('Opens', 'Caption'), self.opener))
        options_flow.addWidget(_group(widgets.label('Closes', 'Caption'), self.closer))
        controls_box.addWidget(options_host)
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
        self._pending_search = None
        self._search_timer = QTimer(self, interval=15)
        self._search_timer.timeout.connect(self._finish_search)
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
        self._refresh_saved()
        self._update_buttons()
        self._clear_results()

    def on_shown(self) -> None:
        if not self._windower_dir:
            self.notice.setText('Set the Windower folder to load jobs and action data.')
        elif not self._restored:
            QTimer.singleShot(0, self._restore)   # reading the game data can take a second; show the page first

    # --- remembered party and settings -----------------------------------
    def _restore(self) -> None:
        if self._restored or not self._windower_dir:
            return
        self._restored = True
        if self.members:
            return
        self._restoring = True
        try:
            self._show_party(self.store.current)
            self._apply_settings(self.store.settings)
        finally:
            self._restoring = False
        self._refresh_saved()
        self._clear_results()

    def _load_catalog(self) -> bool:
        if self.catalog is None:
            self.catalog = PartyCatalog(self._windower_dir)
        if not self.jobs:
            self.jobs = item_res.jobs(self._windower_dir)
        return bool(self.jobs)

    def _show_party(self, party: SavedParty) -> None:
        was_restoring, self._restoring = self._restoring, True
        try:
            self.members = list(party.members)
            self.party.clear()
            if self.members:
                self._load_catalog()
            for member in self.members:
                self.party.addItem(self._summary(member))
            self.sortie.setChecked(party.sortie)
            self._refresh_roles()
        finally:
            self._restoring = was_restoring
        self._update_buttons()

    def _combos(self):
        return {'target': self.goal, 'length': self.length_mode, 'sort': self.sort_order, 'burst': self.burst,
                'opener': self.opener, 'closer': self.closer, 'rest': self.rest}

    def _apply_settings(self, saved: dict) -> None:
        steps = saved.get('steps')
        if isinstance(steps, int) and not isinstance(steps, bool):
            self.steps.setValue(steps)
        for key, combo in self._combos().items():
            value = saved.get(key)
            index = combo.findData(value) if isinstance(value, (str, int)) else -1
            if index >= 0:
                combo.setCurrentIndex(index)
        self.everyone.setChecked(saved.get('everyone') is True)
        self.no_back_to_back.setChecked(saved.get('no_back_to_back') is True)

    def _remember(self) -> None:
        if self._restoring or not self._restored:
            return
        settings = {key: combo.currentData() for key, combo in self._combos().items()}
        settings |= {'steps': self.steps.value(), 'everyone': self.everyone.isChecked(),
                     'no_back_to_back': self.no_back_to_back.isChecked()}
        self._try_save(lambda: self.store.remember(self._current_party(), settings))

    def _try_save(self, save) -> bool:
        try:
            save()
        except OSError as error:
            self.notice.setText(f'Could not save your party. {error}')
            return False
        return True

    def _settings_changed(self, *_args) -> None:
        self._clear_results()
        self._remember()

    def _sortie_changed(self, *_args) -> None:
        self._refresh_saved()   # Sortie is saved with a party, so changing it changes the party
        self._settings_changed()

    def _party_changed(self, renamed: dict[str, str] | None = None) -> None:
        self._refresh_roles(renamed)
        self._refresh_saved()
        self._update_buttons()
        self._settings_changed()

    def _refresh_roles(self, renamed: dict[str, str] | None = None) -> None:
        """Offer the current players as opener and closer, keeping the choice while that player is in the party."""
        names = [m.name.strip() for m in self.members]
        for combo in (self.opener, self.closer):
            chosen = combo.currentData()
            chosen = (renamed or {}).get(chosen, chosen)
            blocked = combo.blockSignals(True)
            combo.clear()
            combo.addItem('Anyone')
            for name in names:
                combo.addItem(name, name)
            combo.setCurrentIndex(names.index(chosen) + 1 if chosen in names else 0)
            combo.blockSignals(blocked)

    # --- saved parties ----------------------------------------------------
    def _current_party(self) -> SavedParty:
        return SavedParty(tuple(self.members), self.sortie.isChecked())

    def _refresh_saved(self) -> None:
        """The list names the saved party on screen, or none once it has been changed."""
        current = self._current_party()
        matches = [name for name, party in self.store.saved.items() if party == current]
        if matches:
            self._party_name = self._party_name if self._party_name in matches else matches[0]
        self.saved_parties.clear()
        self.saved_parties.addItem('Choose a saved party' if self.store.saved else 'None saved yet')
        for name in sorted(self.store.saved, key=str.casefold):
            self.saved_parties.addItem(name, name)
        self.saved_parties.setCurrentIndex(self.saved_parties.findData(self._party_name) if matches else 0)
        self.saved_parties.setEnabled(bool(self.store.saved))
        self.save_party_btn.setEnabled(bool(self.members) and not matches)
        self.delete_party_btn.setEnabled(bool(matches))

    def _load_saved(self, _index: int = 0) -> None:
        name = self.saved_parties.currentData()
        party = self.store.saved.get(name)
        if party is None or party == self._current_party():
            self._refresh_saved()
            return
        if not self._windower_dir:
            self.notice.setText('Set the Windower folder to load jobs and action data.')
            self._refresh_saved()
            return
        if self.members and self._current_party() not in self.store.saved.values() and QMessageBox.question(
            self, 'Load saved party', f'Replace the current party with "{name}"? The current party isn\'t saved.',
        ) != QMessageBox.Yes:
            self._refresh_saved()
            return
        self._party_name = name
        self._show_party(party)
        self._party_changed()

    def _save_party(self) -> None:
        name, accepted = QInputDialog.getText(self, 'Save party', 'Name for this party:', text=self._party_name)
        if not accepted or not name.strip():
            return
        existing = self.store.find(name)
        if existing is not None and QMessageBox.question(
            self, 'Save party', f'Replace the saved party "{existing}"?',
        ) != QMessageBox.Yes:
            return
        if self._try_save(lambda: self.store.save_party(name, self._current_party())):
            self._party_name = name.strip()
        self._refresh_saved()

    def _delete_saved(self) -> None:
        name = self.saved_parties.currentData()
        if name is None or QMessageBox.question(
            self, 'Delete saved party', f'Delete the saved party "{name}"? The players stay in the list below.',
        ) != QMessageBox.Yes:
            return
        self._try_save(lambda: self.store.remove_party(name))
        self._party_name = ''
        self._refresh_saved()

    def _set_windower(self, path):
        self._windower_dir = path
        self.catalog = None
        self.jobs = {}
        self.members.clear()
        self.party.clear()
        self._restored = False
        self._refresh_roles()
        self._refresh_saved()
        self._update_buttons()
        self._clear_results()
        if self.isVisible():
            self.on_shown()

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
        if not self._load_catalog():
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
        summary = self._summary(member)
        if index < 0:
            self.members.append(member)
            self.party.addItem(summary)
            self.party.setCurrentRow(len(self.members) - 1)
        else:
            self.members[index] = member
            self.party.item(index).setText(summary)
        self._party_changed({existing.name.strip(): member.name.strip()} if existing else None)

    def _summary(self, member: PartyMember) -> str:
        job = next((abbr for abbr, (job_id, _) in self.jobs.items() if job_id == member.job_id), '?')
        weapons = self.catalog.weapons
        sources = [weapons[weapon_id].en if weapon_id in weapons else 'Unknown weapon' for weapon_id in member.weapon_ids]
        if member.extra:
            sources.append(member.extra.pet or skillchain_actions.action_kind(member.job_id))
        count = len(member.confirmed_skill_ids) + (len(member.extra.action_ids) if member.extra else 0)
        summary = f'{member.name} · {job} · {" + ".join(sources)} · {count} {"action" if count == 1 else "actions"}'
        if member.aftermath:
            summary += f' · Aeonic aftermath Lv. {member.aftermath.level}'
        if member.max_steps is not None:
            step_word = 'step' if member.max_steps == 1 else 'steps'
            summary += f' · Max {member.max_steps} {step_word}'
        return summary

    def _remove(self):
        index = self.party.currentRow()
        if index >= 0:
            self.members.pop(index)
            self.party.takeItem(index)
            self._party_changed()

    def _on_steps_changed(self, value: int) -> None:
        self.length_mode.setItemText(0, f'Up to {value} steps')
        self.length_mode.setItemText(1, f'Exactly {value} steps')
        self._settings_changed()

    def _set_all_expanded(self, expanded: bool) -> None:
        for card in self.outcome_cards:
            card.set_expanded(expanded)

    def _clear_results(self):
        self._cancel_search()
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

    def _active_filters(self) -> list[str]:
        """The filters that are on, in the words the page uses."""
        filters = [box.text() for box in (self.everyone, self.no_back_to_back) if box.isChecked()]
        for word, combo in (('Magic Burst', self.burst), ('Opens', self.opener), ('Closes', self.closer)):
            if combo.currentData():
                filters.append(f'{word}: {combo.currentText()}')
        return filters

    def _member_jobs(self) -> dict[str, str]:
        if not self.jobs and self._windower_dir:
            self.jobs = item_res.jobs(self._windower_dir)
        by_id = {job_id: abbr for abbr, (job_id, _name) in self.jobs.items() if job_id}
        return {m.name: by_id.get(m.job_id, '') for m in self.members}

    def _cancel_search(self):
        self._search_timer.stop()
        if self._pending_search is not None:
            future, cancelled, *_ = self._pending_search
            cancelled.set()
            future.cancel()
            self._pending_search = None

    def closeEvent(self, event):
        if self._pending_search is not None:
            self._clear_results()
        super().closeEvent(event)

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
        burst = self.burst.currentData()
        if target and burst and burst not in _OUTCOME_BURSTS.get(target, ()):
            self.notice.setText(f'{target} doesn\'t burst {burst}. Choose another target or Magic Burst element.')
            return
        if target in ('Radiance', 'Umbra') and not any(action.aeonic_aftermath for action in actions):
            self.notice.setText('Choose active Aeonic aftermath and a weaponskill for that weapon.')
            return
        outcomes = (target,) if target else tuple(
            sorted((o for o in skillchain_outcomes() if not burst or burst in _OUTCOME_BURSTS.get(o, ())),
                   key=lambda o: _TIER_RANK.get(_SKILLCHAIN_TIERS.get(o, 'Lv. 1'), 3))
        )
        max_steps = self.steps.value()
        exact_only = self.length_mode.currentData() == 'exact'
        min_steps = max_steps if exact_only else 2
        longest_first = self.sort_order.currentData() == 'longest'
        shortest_first = not longest_first
        required_members = tuple(m.name.strip() for m in self.members) if self.everyone.isChecked() else None
        rest_steps = self.rest.currentData() if self.no_back_to_back.isChecked() else 0
        member_limits = {m.name.strip(): m.max_steps for m in self.members if m.max_steps is not None} or None

        self.notice.setText('Calculating...')
        cancelled = Event()
        future = _SEARCH_POOL.submit(
            _find_routes, actions, outcomes, cancelled,
            max_steps=max_steps, min_steps=min_steps, shortest_first=shortest_first,
            longest_first=longest_first, required_members=required_members, member_limits=member_limits,
            rest_steps=rest_steps, opener=self.opener.currentData(), closer=self.closer.currentData(),
        )
        self._pending_search = (
            future, cancelled, target, max_steps, exact_only, longest_first, required_members, rest_steps,
            self._member_jobs(),
        )
        self._search_timer.start()

    def _finish_search(self):
        if self._pending_search is None:
            return
        (future, _, target, max_steps, exact_only, longest_first, required_members, rest_steps,
         job_by_member) = self._pending_search
        if not future.done():
            return
        self._search_timer.stop()
        self._pending_search = None
        try:
            results = future.result()
        except Exception as error:
            self.notice.setText(f'Could not calculate routes. {error}')
            return

        self.notice.setText('Routes assume players can meet TP and timing requirements.')
        capped = False
        for outcome, routes in results.items():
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
                parent=self.results_host,
            )
            self.outcome_cards.append(card)
            self.results_layout.insertWidget(self.results_layout.count() - 1, card)
        has_results = bool(self.outcome_cards)
        self.expand_routes_btn.setEnabled(has_results)
        self.collapse_routes_btn.setEnabled(has_results)
        if not has_results:
            if required_members and len(required_members) > max_steps:
                self.notice.setText(
                    f'No routes found. Everyone takes part needs at least {len(required_members)} steps '
                    f'for {len(required_members)} party members.'
                )
            elif rest_steps and len(self.members) == 1:
                self.notice.setText(
                    'No routes found. No back-to-back turns needs at least 2 party members, '
                    'because a single player would have to do every step.'
                )
            elif rest_steps == 2 and len(self.members) == 2 and exact_only and max_steps > 2:
                self.notice.setText('No routes found. Rest 2 steps needs at least 3 party members for this many steps.')
            else:
                filters = self._active_filters()
                loosen = f'turn off a filter ({", ".join(filters)})' if filters else 'relax party filters'
                self.notice.setText(
                    f'No routes found. Try more steps, {loosen}, or check the selected actions and charges.'
                )
        elif capped:
            if exact_only:
                self.notice.setText(f'Showing the first {_MAX_ROUTES_PER_OUTCOME} routes per result (exact {max_steps} steps).')
            else:
                order_label = 'longest first' if longest_first else 'shortest first'
                self.notice.setText(f'Showing the first {_MAX_ROUTES_PER_OUTCOME} routes per result, {order_label}.')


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
