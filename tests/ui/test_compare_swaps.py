"""Compare swaps tab (DT2: D5–D7, D10, D14, D21, D22, D35, D37, D42, D44, R20). Fictional gear only."""
import os
from types import MappingProxyType

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

import pytest
from PySide6.QtCore import QObject, Signal

from vanadiel_nexus.core.equipment_analysis import name_index, observations
from vanadiel_nexus.core.equipment_effects import SourceSnapshot
from vanadiel_nexus.core.gearswap_reader import JobRead, Piece, SetRead
from vanadiel_nexus.core.item_res import Item
from vanadiel_nexus.core.swap_session import CopyRef, SwapSession
from vanadiel_nexus.ui.equipment_analyzer import (BEFORE_SWAPS, CONDITIONAL, COUNTED, HOW_TO, NOT_A_STAT, READING,
                                                  UNREAD, UNSURE_ROLE,
                                                  EquipmentAnalyzer)
from vanadiel_nexus.ui.equipment_details import equipment_service

SERVER, T0 = 28, 1000.0
INY_HEAD = ('DEF:101 HP+45 MP+50 STR+10 DEX+10\nVIT+18 INT+34 MND+33 CHR+32\nMagic Accuracy+44\n'
            'Evasion+33 Magic Evasion+114\n"Magic Def. Bonus"+8\nHaste+4% "Regen" potency +14%\n'
            'Magic Damage taken-5%\nSet: Enhances "Refresh" effect')
INY_BODY = ('DEF:129 HP+85 MP+90 STR+16 DEX+19\nVIT+24 AGI+23 INT+48 MND+43 CHR+42\nMagic Accuracy+46\n'
            'Evasion+38 Magic Evasion+120\n"Magic Def. Bonus"+11\nHaste+2% "Fast Cast"+14%\n'
            'Magic Damage taken-8%\nSet: Enhances "Refresh" effect')
INY_HANDS = ('DEF:88 HP+35 MP+40 STR+3 DEX+23\nVIT+28 AGI+9 INT+34 MND+47 CHR+32\nMagic Accuracy+43\n'
             'Evasion+19 Magic Evasion+77\n"Magic Def. Bonus"+5\nHaste+4% Magic skills +20\n'
             'Magic Damage taken-4%\nSet: Enhances "Refresh" effect')
INY_RING = 'DEF:6 Magic Accuracy+6\nMagic Evasion+12\nMagic Damage taken-2%\nSet: Enhances "Refresh" effect'
GEAR = {   # id: (name, description)
    90001: ('Plain Cap', 'STR+5 DEX+3'),
    90002: ('Bright Helm', 'STR+9\nMystery glow\nLatent effect: "Refresh"+1'),
    90003: ('Plain Robe', 'INT+4'),
    90004: ('Plain Ring', 'MND+2'),
    90005: ('Spare Cap', 'STR+7 DEX+3'),
    90006: ('Flame Cap', 'STR+6 DEX+3' + chr(10) + 'Additional effect: Fire damage'),
    90010: ('Test Sword', 'DEX+4'),
    90011: ('Test Dagger', 'AGI+2'),
    25577: ('Fictional Inyanga Head', INY_HEAD),
    25793: ('Fictional Inyanga Body', INY_BODY),
    25831: ('Fictional Inyanga Hands', INY_HANDS),
    26207: ('Fictional Inyanga Ring', INY_RING),
}


class Settings:
    def get(self, key, default=None):
        return default


class Context(QObject):
    windower_changed = Signal(str)
    inventory_changed = Signal()

    def __init__(self, root, owned, augments=None):
        super().__init__()
        self.windower_dir = str(root)
        self.settings = Settings()
        self.inventory_snapshot = {'Alice': [{'item_id': i, 'bag': 'Wardrobe 2', 'count': 1,
                                              'augments': (augments or {}).get(i, '')} for i in owned]}


class Swaps:
    """One fictional character, one set 'sets.a' (and optionally 'sets.b'), and a swap session on 'sets.a'."""

    def __init__(self, qtbot, root, pieces, job='RDM', sub='', other=None, owned=None, augments=None):
        self.ctx = Context(root, GEAR if owned is None else owned, augments)
        self.service = equipment_service(self.ctx)
        items = {i: Item(i, name, slots=0xffff, jobs=0xffffff) for i, (name, _d) in GEAR.items()}
        self.service.source = SourceSnapshot(str(root), (), 'fictional', MappingProxyType(items),
                                             MappingProxyType({i: d for i, (_n, d) in GEAR.items()}),
                                             hand_types={90010: 'one_handed', 90011: 'one_handed'})
        self.service.names = name_index(self.service.source.items)
        self.service.bags = ({'id': 10, 'en': 'Wardrobe 2', 'equippable': True},)

        def set_read(name, slots):
            return SetRead('sets.' + name, [name], {slot: Piece(slot, slot, GEAR[i][0]) for slot, i in slots.items()})
        sets = [set_read('a', pieces)] + ([set_read('b', other)] if other else [])
        self.read = JobRead('Alice', job, sub, 'fictional.lua', False, {}, sets=sets)
        self.widget = EquipmentAnalyzer(self.ctx)
        qtbot.addWidget(self.widget)
        self.inventory = observations(self.ctx.inventory_snapshot, 'Alice', self.service.bags)[0]
        self.widget.set_selection(self.read, 'sets.a')
        self.session = self.new_session()
        self.widget.set_selection(self.read, 'sets.a', self.session)

    def new_session(self):
        return SwapSession(self.widget.selections['sets.a'], 'Alice', SERVER, T0, self.inventory)

    def stage(self, slot, item_id, planned=False):
        pin = None
        if not planned:
            row = next(r for r in self.inventory if r['item_id'] == item_id)
            pin = CopyRef.from_row(row, 'Alice', SERVER, T0)
        self.session.stage(slot, item_id, GEAR[item_id][0], pin)
        self.widget.recalculate()

    def counted(self):
        return {row.text(0): [row.text(c) for c in (1, 2, 3)] for row in self.widget.rows(COUNTED)}

    def lines(self, title):
        return [row.text(0) for row in self.widget.rows(title)]

    def unsure(self, stat):
        """Which of Now/After/Change are shown muted: unread text could still change them (I-32 option 4)."""
        row = next(r for r in self.widget.rows(COUNTED) if r.text(0) == stat)
        return [bool(row.data(column, UNSURE_ROLE)) for column in (1, 2, 3)]

    def swap_lines(self, stat):
        row = next(r for r in self.widget.rows(COUNTED) if r.text(0) == stat)
        return [(row.child(i).text(0).split('  ', 1)[1], row.child(i).text(3)) for i in range(row.childCount())]


@pytest.fixture
def swaps(qtbot, tmp_path):
    made = []

    def make(pieces, **kw):
        made.append(Swaps(qtbot, tmp_path / str(len(made)), pieces, **kw))
        return made[-1]
    yield make
    for one in made:
        one.service.close()


def test_empty_tally_shows_how_to_and_the_sets_own_totals(swaps):
    s = swaps({'head': 90001, 'body': 90003})
    assert s.widget.status.text() == HOW_TO
    assert s.counted() == {'STR': ['5', '', ''], 'DEX': ['3', '', ''], 'INT': ['4', '', '']}   # Now column only
    assert s.widget.chips == {} and s.widget.chip_row.isHidden()
    assert s.widget.section(CONDITIONAL) is None and s.widget.section(UNREAD) is None   # empty sections left out
    assert s.widget.section(NOT_A_STAT) is None and not s.widget.unread_note.isVisibleTo(s.widget)
    assert s.unsure('STR') == [False, False, False]
    assert s.widget.baseline.currentText() == BEFORE_SWAPS
    assert s.widget.summary() == (0, 0, 0)


def test_staged_owned_piece_is_counted_with_unknowns_and_conditions_kept_apart(swaps):
    s = swaps({'head': 90001, 'body': 90003})
    s.stage('head', 90002)          # owned, and in neither set's Lua (R20)
    counted = s.counted()
    # I-32 option 4: no "*"; numbers the unread line could still change are muted, and nothing read is 0.
    assert counted['STR'] == ['5', '9', '+4'] and s.unsure('STR') == [False, True, True]
    assert counted['DEX'] == ['3', '0', '−3'] and s.unsure('DEX') == [False, True, True]
    assert counted['INT'] == ['4', '4', '0'] and s.unsure('INT') == [False, True, True]
    assert 'Refresh' not in counted                     # a conditional effect is never in the totals
    assert s.lines(CONDITIONAL) == ['+ "Refresh"+1 · Latent effect · Bright Helm']
    assert s.lines(UNREAD) == ['Mystery glow · Unrecognised description text · Bright Helm · swapping in']
    assert s.widget.unread_note.isVisibleTo(s.widget)
    assert s.widget.unread_note.text().startswith("1 line couldn't be read")
    assert s.swap_lines('STR') == [('Head: Plain Cap → Bright Helm', '+4')]
    assert s.widget.status.text() == '1 swap staged · not saved'
    assert s.widget.summary() == (1, 2, 0)


def test_chip_remove_takes_out_one_swap_and_undo_brings_it_back(qtbot, swaps):
    s = swaps({'head': 90001, 'body': 90003, 'ring1': 90004})
    s.stage('head', 90005)
    s.stage('ring1', 26207)
    assert list(s.widget.chips) == ['head', 'ring1']
    assert s.widget.chips['head'][0].text() == 'Head: Plain Cap → Spare Cap'
    with qtbot.waitSignal(s.widget.swaps_changed):
        s.widget.chips['head'][1].click()
    assert list(s.session.swaps) == ['ring1'] and list(s.widget.chips) == ['ring1']
    assert s.counted()['STR'] == ['5', '5', '0']
    s.session.undo()
    s.widget.recalculate()
    assert list(s.widget.chips) == ['head', 'ring1'] and s.counted()['STR'][2] == '+2'


def test_selecting_a_chip_highlights_only_the_rows_that_swap_changed(swaps):
    s = swaps({'head': 90001, 'body': 90003, 'ring1': 90004})
    s.stage('head', 90005)
    assert s.widget.highlighted() == []
    s.widget.chips['head'][0].click()
    assert s.widget.highlighted() == ['STR'] and s.widget.chips['head'][0].isChecked()
    s.widget.chips['head'][0].click()
    assert s.widget.highlighted() == [] and not s.widget.chips['head'][0].isChecked()


def test_dual_wield_is_known_for_nin_sub_and_asked_otherwise(swaps):
    weapons = {'main': 90010, 'sub': 90011, 'head': 90001}
    nin = swaps(weapons, sub='NIN')
    assert nin.widget.dual.isHidden() and nin.counted()['DEX'][0] == '7' and nin.counted()['AGI'][0] == '2'
    whm = swaps(weapons, sub='WHM')
    assert not whm.widget.dual.isHidden() and not whm.widget.dual.isChecked()
    assert whm.counted()['DEX'][0] == '3' and 'AGI' not in whm.counted()
    assert whm.lines(UNREAD) == ['Main · not counted: dual wield is unconfirmed',
                                 'Sub · not counted: dual wield is unconfirmed']
    whm.widget.dual.click()
    assert whm.session.dual_wield and whm.counted()['DEX'][0] == '7' and whm.widget.section(UNREAD) is None
    whm.widget.set_selection(whm.read, 'sets.a', whm.new_session())
    assert not whm.widget.dual.isChecked()               # another session starts unticked
    whm.widget.set_selection(whm.read, 'sets.a', whm.session)
    assert whm.widget.dual.isChecked() and whm.counted()['DEX'][0] == '7'   # the tick stays with its session


def test_whole_set_bonus_names_every_swap_that_changed_the_piece_count(swaps):
    s = swaps({'head': 25577, 'hands': 25831, 'body': 90003, 'ring1': 90004})
    assert s.counted()['Refresh'][0].startswith('1')
    s.stage('body', 25793)
    assert ('Whole set · Inyanga set bonus: +1 → +2 (Body)', '+1') in s.swap_lines('Refresh')
    s.stage('ring1', 26207)
    assert ('Whole set · Inyanga set bonus: +1 → +3 (Body, Ring 1)', '+2') in s.swap_lines('Refresh')
    s.widget.chips['ring1'][0].click()
    assert 'Refresh' in s.widget.highlighted()           # either chip lights the whole-set row's stat
    s.widget.chips['body'][1].click()                    # ✕ on Body
    assert ('Whole set · Inyanga set bonus: +1 → +2 (Ring 1)', '+1') in s.swap_lines('Refresh')


def test_compare_against_another_set_changes_only_the_now_column(swaps):
    s = swaps({'head': 90001, 'body': 90003}, other={'head': 90005})
    s.stage('head', 90002)
    before = s.counted()
    assert before['STR'][:2] == ['5', '9']      # default: this set before swaps
    s.widget.baseline.setCurrentIndex(s.widget.baseline.findData('sets.b'))
    after = s.counted()
    assert after['STR'][0] == '7' and after['STR'][1] == before['STR'][1]     # Now = the other set
    assert after['INT'][:2] == ['0', '4']       # the other set has no body piece: a verified zero
    assert s.unsure('INT')[:2] == [False, True]
    assert s.widget.baseline.findData('sets.a') == -1    # a set isn't offered against itself by name


def test_planned_swap_counts_base_stats_and_says_so(swaps):
    s = swaps({'head': 90001}, owned={90001: GEAR[90001]})
    s.stage('head', 90005, planned=True)                 # not owned: planning only
    assert s.widget.status.text() == '1 swap staged · not saved · includes 1 planned (base stats, augments unknown)'
    assert s.counted()['STR'] == ['5', '7', '+2']
    assert s.widget.chips['head'][0].text() == 'Head: Plain Cap → Spare Cap (planned)'


def test_loading_keeps_the_last_tally_dimmed(swaps):
    s = swaps({'head': 90001, 'body': 90003})
    s.stage('head', 90005)
    source, names, bags = s.service.source, s.service.names, s.service.bags
    s.service.preparation.loading = True
    s.service._loading(True)
    assert s.widget.loading and s.widget.status.text() == READING
    assert not s.widget.table.isEnabled() and 'STR' in s.counted() and list(s.widget.chips) == ['head']
    s.service.preparation.loading = False
    s.service.source, s.service.names, s.service.bags = source, names, bags
    s.service.changed.emit()
    assert not s.widget.loading and s.widget.table.isEnabled() and s.counted()['STR'][2] == '+2'


def test_an_owned_augment_counts_and_the_trace_still_builds(swaps):
    """2026-11-18: an augmented owned piece made Compare swaps say "Couldn't work out the totals:
    'augment.reader.v1'" because the How-stats-were-counted trace could not find the augment rule."""
    s = swaps({'head': 90001, 'body': 90003}, augments={90005: 'STR+2, Accuracy+6'})
    s.stage('head', 90005)
    assert not s.widget.status.text().startswith("Couldn't work out")
    counted = s.counted()
    assert counted['STR'] == ['5', '9', '+4']           # 7 base + 2 from the augment
    assert counted['Accuracy'] == ['0', '6', '+6']
    assert 'augment.reader.v1' in s.widget.trace.toPlainText()


def test_a_totals_failure_stands_out_in_plain_words_with_the_reason_behind_details(swaps, monkeypatch):
    """I-31: the failure is a warning strip in plain words, not the small status line; the raw reason is
    only in the tooltip and behind Show details. It goes away once the totals work again."""
    s = swaps({'head': 90001, 'body': 90003})
    real = s.service.cache.evaluate

    def broken(*args, **kwargs):
        raise KeyError('augment.reader.v1')
    monkeypatch.setattr(s.service.cache, 'evaluate', broken)
    s.widget.recalculate()
    problem = s.widget.problem
    assert problem.isVisibleTo(s.widget) and problem.property('tone') == 'warning'
    assert problem.text().startswith("Couldn't work out the totals")
    assert 'augment.reader.v1' not in problem.text() and 'augment.reader.v1' not in s.widget.status.text()
    assert 'augment.reader.v1' in problem.toolTip()
    assert problem.objectName() == 'SectionTitle'      # 16px semibold, not the 14px status line
    assert s.widget.problem_details.isHidden()
    s.widget.problem_details_btn.click()
    assert s.widget.problem_details.isVisibleTo(s.widget)
    assert 'augment.reader.v1' in s.widget.problem_details.text()
    monkeypatch.setattr(s.service.cache, 'evaluate', real)
    s.widget.recalculate()
    assert problem.isHidden() and s.widget.problem_details.isHidden() and s.widget.problem_details_btn.isHidden()
    assert s.widget.status.text() == HOW_TO


def test_lines_that_change_no_stat_are_listed_apart_and_leave_totals_sure(swaps):
    """I-32 option 2: an on-hit effect is understood, listed under Not a counted stat (folded away), and never
    makes a total unsure or adds to the Couldn't read note."""
    s = swaps({'head': 90001, 'body': 90003})
    s.stage('head', 90006)
    assert s.counted()['STR'] == ['5', '6', '+1'] and s.unsure('STR') == [False, False, False]
    assert s.lines(NOT_A_STAT) == ['Additional effect: Fire damage · On-hit or use effect (not a counted stat) · '
                                   'Flame Cap · swapping in']
    assert not s.widget.section(NOT_A_STAT).isExpanded()
    assert s.widget.section(UNREAD) is None and not s.widget.unread_note.isVisibleTo(s.widget)
