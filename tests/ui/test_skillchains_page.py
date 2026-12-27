"""UI tests for the polished Skillchain Calculator page (LC-31..LC-35, S55..S57)."""
from threading import Event

from PySide6.QtCore import QEvent, QObject, Signal, QTimer
from PySide6.QtWidgets import QWidget

from vanadiel_nexus.core.skillchain_party import PartyCatalog, PartyMember
from vanadiel_nexus.core.skillchain_store import SavedParty
from vanadiel_nexus.core.skillchains import ChainStep, PartyAction
from vanadiel_nexus.ui.pages import skillchains
from vanadiel_nexus.ui.pages.skillchains import (
    SkillchainsPage, _ELEMENT_COLORS, _MemberDialog, _RouteLane, _SKILLCHAIN_COLORS,
)


class _StubCtx(QObject):
    windower_changed = Signal(str)

    def __init__(self, windower_dir: str):
        super().__init__()
        self.windower_dir = windower_dir


def _seed_windower(tmp_path):
    res = tmp_path / 'res'
    res.mkdir()
    (res / 'jobs.lua').write_text(
        '[5] = {id=5,en="Red Mage",ens="RDM"},\n'
        '[17] = {id=17,en="Corsair",ens="COR"},\n',
        encoding='utf-8',
    )
    (res / 'weapon_skills.lua').write_text(
        '[42] = {id=42,en="Savage Blade",prefix="/weaponskill",skill=3,skillchain_a="Fragmentation",skillchain_b="Scission"},\n'
        '[221] = {id=221,en="Last Stand",prefix="/weaponskill",skill=26,skillchain_a="Fusion",skillchain_b="Reverberation"},\n',
        encoding='utf-8',
    )
    (res / 'items.lua').write_text(
        '[21621] = {id=21621,en="Naegling",category="Weapon",skill=3,jobs=32,level=99,slots=3},\n'
        '[21485] = {id=21485,en="Fomalhaut",category="Weapon",skill=26,jobs=131072,level=99,slots=4},\n',
        encoding='utf-8',
    )
    return str(tmp_path)


def test_skillchains_page_shows_flow_summary_and_color_tokens(qtbot, qapp, tmp_path):
    windower = _seed_windower(tmp_path)
    page = SkillchainsPage(_StubCtx(windower))
    qtbot.addWidget(page)
    page.show()

    assert page.party_count.text() == '0 / 6'
    assert page.party_empty.isVisibleTo(page)
    assert not page.party.isVisibleTo(page)

    page.catalog = PartyCatalog(windower)
    page.members = [
        PartyMember('BangBang', 17, 99, (21485,), (221,)),
        PartyMember('Savage-Rawr', 5, 99, (21621,), (42,)),
    ]
    page.party.addItem('BangBang · COR · Fomalhaut · 1 action')
    page.party.addItem('Savage-Rawr · RDM · Naegling · 1 action')
    page._update_buttons()

    assert page.party_count.text() == '2 / 6'
    assert not page.party_empty.isVisibleTo(page)
    assert page.party.isVisibleTo(page)

    page.steps.setValue(2)
    shown_windows = []

    class WindowProbe(QObject):
        def eventFilter(self, obj, event):
            if event.type() == QEvent.Type.Show and isinstance(obj, QWidget) and obj.isWindow():
                shown_windows.append(obj)
            return False

    probe = WindowProbe()
    qapp.installEventFilter(probe)
    try:
        page._search()
        qtbot.waitUntil(lambda: page._pending_search is None)
    finally:
        qapp.removeEventFilter(probe)
    assert not shown_windows
    assert len(page.outcome_cards) >= 1
    light_card = next(c for c in page.outcome_cards if c.outcome == 'Light')
    assert light_card.tier == 'Lv. 3'
    assert 'Lv. 3' in light_card.outcome_badge.text()
    assert 'Fire, Wind, Lightning, Light' in light_card.summary_label.text()
    assert light_card.is_expanded()

    lane = light_card.lanes[0]
    assert len(lane.step_cards) == 2
    assert len(lane.connectors) == 1
    assert lane.connectors[0].result_name == 'Light'
    assert 'Step 1' in lane.step_cards[0].meta_label.text()
    assert 'Step 2' in lane.step_cards[1].meta_label.text()
    assert lane.outcome_pill.text() == 'Light (Lv. 3)'
    assert [p.text() for p in lane.burst_pills] == ['Fire', 'Wind', 'Lightning', 'Light']

    # P14: sequence reads strictly left to right on screen (Step 1 -> connector -> Step 2 -> outcome)
    page.resize(1280, 800)
    qtbot.wait(30)
    x_step1 = lane.step_cards[0].geometry().x()
    x_conn = lane.connectors[0].geometry().x()
    x_step2 = lane.step_cards[1].geometry().x()
    x_out = lane.outcome_pill.geometry().x()
    assert x_step1 < x_conn < x_step2 < x_out

    # Collapse / Expand all controls toggle every outcome card cleanly
    page.collapse_routes_btn.click()
    assert not light_card.is_expanded()
    page.expand_routes_btn.click()
    assert light_card.is_expanded()

    assert 'Light' in _SKILLCHAIN_COLORS
    for element in ('Fire', 'Ice', 'Wind', 'Earth', 'Lightning', 'Water', 'Light', 'Dark'):
        assert element in _ELEMENT_COLORS


def _seed_longer_party_windower(tmp_path):
    res = tmp_path / 'res'
    res.mkdir()
    (res / 'jobs.lua').write_text(
        '[1] = {id=1,en="Warrior",ens="WAR"},\n'
        '[5] = {id=5,en="Red Mage",ens="RDM"},\n'
        '[12] = {id=12,en="Samurai",ens="SAM"},\n'
        '[17] = {id=17,en="Corsair",ens="COR"},\n',
        encoding='utf-8',
    )
    (res / 'weapon_skills.lua').write_text(
        '[34] = {id=34,en="Red Lotus Blade",prefix="/weaponskill",skill=3,skillchain_a="Liquefaction",skillchain_b="Detonation"},\n'
        '[35] = {id=35,en="Flat Blade",prefix="/weaponskill",skill=3,skillchain_a="Impaction"},\n'
        '[42] = {id=42,en="Savage Blade",prefix="/weaponskill",skill=3,skillchain_a="Fragmentation",skillchain_b="Scission"},\n'
        '[148] = {id=148,en="Tachi: Jinpu",prefix="/weaponskill",skill=10,skillchain_a="Scission",skillchain_b="Detonation"},\n'
        '[155] = {id=155,en="Tachi: Shoha",prefix="/weaponskill",skill=10,skillchain_a="Fragmentation",skillchain_b="Compression"},\n'
        '[156] = {id=156,en="Tachi: Fudo",prefix="/weaponskill",skill=10,skillchain_a="Light",skillchain_b="Distortion"},\n'
        '[221] = {id=221,en="Last Stand",prefix="/weaponskill",skill=26,skillchain_a="Fusion",skillchain_b="Reverberation"},\n',
        encoding='utf-8',
    )
    (res / 'items.lua').write_text(
        '[21621] = {id=21621,en="Naegling",category="Weapon",skill=3,jobs=65535,level=99,slots=3},\n'
        '[21954] = {id=21954,en="Masamune",category="Weapon",skill=10,jobs=4096,level=99,slots=1},\n'
        '[21485] = {id=21485,en="Fomalhaut",category="Weapon",skill=26,jobs=131072,level=99,slots=4},\n',
        encoding='utf-8',
    )
    return str(tmp_path)


def test_search_is_responsive_and_replaces_or_cancels_pending_work(qtbot, tmp_path, monkeypatch):
    windower = _seed_windower(tmp_path)
    page = SkillchainsPage(_StubCtx(windower))
    qtbot.addWidget(page)
    page.show()
    page.catalog = PartyCatalog(windower)
    page.members = [
        PartyMember('Aster', 17, 99, (21485,), (221,)),
        PartyMember('Birch', 5, 99, (21621,), (42,)),
    ]
    real_search = skillchains._find_routes
    started, cancelled_search = Event(), Event()

    def slow_search(actions, outcomes, cancelled, **filters):
        started.set()
        if cancelled.wait(3):
            cancelled_search.set()
        return {}

    monkeypatch.setattr(skillchains, '_find_routes', slow_search)
    page._search()
    assert page.notice.text() == 'Calculating...'
    qtbot.waitUntil(started.is_set)
    ticks = []
    QTimer.singleShot(0, lambda: ticks.append(True))
    qtbot.waitUntil(lambda: bool(ticks))
    assert page.notice.text() == 'Calculating...'

    monkeypatch.setattr(skillchains, '_find_routes', real_search)
    page._search()
    qtbot.waitUntil(cancelled_search.is_set)
    qtbot.waitUntil(lambda: page._pending_search is None)
    assert any(card.outcome == 'Light' for card in page.outcome_cards)

    started.clear()
    cancelled_search.clear()
    monkeypatch.setattr(skillchains, '_find_routes', slow_search)
    page._search()
    qtbot.waitUntil(started.is_set)
    page.close()
    qtbot.waitUntil(cancelled_search.is_set)
    assert page._pending_search is None and not page.outcome_cards


def test_exact_length_longest_first_and_everyone_takes_part_controls(qtbot, tmp_path):
    windower = _seed_longer_party_windower(tmp_path)
    page = SkillchainsPage(_StubCtx(windower))
    qtbot.addWidget(page)
    page.show()

    page.catalog = PartyCatalog(windower)
    page.members = [
        PartyMember('Vanguard', 1, 99, (21621,), (34, 35, 42)),
        PartyMember('Marksman', 17, 99, (21485,), (221,)),
        PartyMember('Blade', 12, 99, (21954,), (148, 155, 156)),
    ]
    for m in page.members:
        page.party.addItem(m.name)
    page._update_buttons()

    # Step count updates the Up to / Exactly labels dynamically
    page.steps.setValue(5)
    assert page.length_mode.itemText(0) == 'Up to 5 steps'
    assert page.length_mode.itemText(1) == 'Exactly 5 steps'

    # Up to 5 steps + Longest first -> longest chains appear before short 2-step ones
    page.goal.setCurrentIndex(page.goal.findData('Light'))
    page.length_mode.setCurrentIndex(page.length_mode.findData('up_to'))
    page.sort_order.setCurrentIndex(page.sort_order.findData('longest'))
    page._search()
    qtbot.waitUntil(lambda: page._pending_search is None)
    assert len(page.outcome_cards) == 1
    lanes = page.outcome_cards[0].lanes
    assert lanes and len(lanes[0].route) == 5
    lengths = [len(lane.route) for lane in lanes]
    assert lengths == sorted(lengths, reverse=True)

    # Exactly 5 steps + Everyone takes part -> every lane has length 5 and includes all 3 members
    page.length_mode.setCurrentIndex(page.length_mode.findData('exact'))
    page.everyone.setChecked(True)
    page._search()
    qtbot.waitUntil(lambda: page._pending_search is None)
    assert len(page.outcome_cards) == 1
    exact_lanes = page.outcome_cards[0].lanes
    assert exact_lanes
    for lane in exact_lanes:
        assert len(lane.route) == 5
        assert {s.action.member for s in lane.route} == {'Vanguard', 'Marksman', 'Blade'}
        assert lane.repeat_pills  # 5 steps with 3 members guarantees at least one repeat pill

    # Left-to-right ordering still holds on 5-step lanes
    page.resize(1280, 800)
    qtbot.wait(30)
    xs = [c.geometry().x() for c in exact_lanes[0].step_cards]
    assert xs == sorted(xs) and len(set(xs)) == 5

    # Everyone takes part with 3 members and only 2 steps shows a plain explanation
    page.steps.setValue(2)
    page.length_mode.setCurrentIndex(page.length_mode.findData('up_to'))
    page._search()
    qtbot.waitUntil(lambda: page._pending_search is None)
    assert not page.outcome_cards
    assert 'Everyone takes part' in page.notice.text()
    assert '3 steps' in page.notice.text()


def test_repeat_member_marker_and_consecutive_ws_tp_note(qtbot):
    v = PartyAction('Vanguard', 'Savage Blade', ('Fragmentation', 'Scission'))
    m = PartyAction('Marksman', 'Last Stand', ('Fusion', 'Reverberation'))
    b = PartyAction('Blade', 'Tachi: Fudo', ('Light', 'Distortion'))
    sp1 = PartyAction('Scholar', 'Fire', ('Liquefaction',), kind='Immanence', route_limit=3)
    sp2 = PartyAction('Scholar', 'Thunder', ('Impaction',), kind='Immanence', route_limit=3)
    jobs = {'Vanguard': 'WAR', 'Marksman': 'COR', 'Blade': 'SAM', 'Scholar': 'SCH'}

    # Non-consecutive repeat (steps 1, 3, 5) -> "Vanguard ×3" pill + highlighted step cards, no TP note
    route_135 = (
        ChainStep(v), ChainStep(m, 'Light'), ChainStep(v, 'Fusion'),
        ChainStep(b, 'Light'), ChainStep(v, 'Double Light'),
    )
    lane_135 = _RouteLane(route_135, jobs)
    qtbot.addWidget(lane_135)
    assert [p.text() for p in lane_135.repeat_pills] == ['Vanguard ×3']
    assert lane_135.tp_note is None
    assert lane_135.step_cards[0].repeat_color != ''
    assert lane_135.step_cards[1].repeat_color == ''
    assert lane_135.step_cards[2].repeat_color == lane_135.step_cards[0].repeat_color
    assert lane_135.step_cards[4].repeat_color == lane_135.step_cards[0].repeat_color

    # Back-to-back weaponskills -> repeat pill AND "needs TP for each" note
    route_b2b = (ChainStep(v), ChainStep(v, 'Fragmentation'), ChainStep(m, 'Light'))
    lane_b2b = _RouteLane(route_b2b, jobs)
    qtbot.addWidget(lane_b2b)
    assert [p.text() for p in lane_b2b.repeat_pills] == ['Vanguard ×2']
    assert lane_b2b.tp_note is not None
    assert 'needs TP for each' in lane_b2b.tp_note.text()
    assert 'Vanguard' in lane_b2b.tp_note.text()

    # Consecutive spells -> repeat pill, NO TP warning
    route_spells = (ChainStep(sp1), ChainStep(sp2, 'Fusion'))
    lane_spells = _RouteLane(route_spells, jobs)
    qtbot.addWidget(lane_spells)
    assert [p.text() for p in lane_spells.repeat_pills] == ['Scholar ×2']
    assert lane_spells.tp_note is None


def test_member_dialog_most_steps_limit_and_search_filtering(qtbot, tmp_path):
    windower = _seed_longer_party_windower(tmp_path)
    catalog = PartyCatalog(windower)
    jobs = {'WAR': (1, 'Warrior'), 'COR': (17, 'Corsair'), 'SAM': (12, 'Samurai')}

    # Blank = no limit
    existing = PartyMember('Vanguard', 1, 99, (21621,), (42,))
    dlg = _MemberDialog(None, catalog, jobs, existing, False)
    qtbot.addWidget(dlg)
    assert dlg.max_steps.text() == ''
    dlg._save()
    assert dlg.member is not None and dlg.member.max_steps is None

    # Set Most steps = 2 and verify round-trip
    dlg2 = _MemberDialog(None, catalog, jobs, existing, False)
    qtbot.addWidget(dlg2)
    dlg2.max_steps.setText('2')
    dlg2._save()
    assert dlg2.member is not None and dlg2.member.max_steps == 2

    dlg3 = _MemberDialog(None, catalog, jobs, dlg2.member, False)
    qtbot.addWidget(dlg3)
    assert dlg3.max_steps.text() == '2'

    # Invalid value rejected
    dlg3.max_steps.setText('0')
    dlg3.member = None
    dlg3._save()
    assert dlg3.member is None
    assert 'between 1 and 6' in dlg3.notice.text()

    # Search respects per-member Most steps = 1
    page = SkillchainsPage(_StubCtx(windower))
    qtbot.addWidget(page)
    page.catalog = catalog
    page.members = [
        PartyMember('Vanguard', 1, 99, (21621,), (34, 35, 42), max_steps=1),
        PartyMember('Marksman', 17, 99, (21485,), (221,)),
        PartyMember('Blade', 12, 99, (21954,), (148, 155, 156)),
    ]
    for m in page.members:
        page.party.addItem(m.name)
    page._update_buttons()
    page.steps.setValue(5)
    page.length_mode.setCurrentIndex(page.length_mode.findData('exact'))
    page.goal.setCurrentIndex(page.goal.findData('Light'))
    page._search()
    qtbot.waitUntil(lambda: page._pending_search is None)
    assert page.outcome_cards
    for lane in page.outcome_cards[0].lanes:
        assert sum(1 for s in lane.route if s.action.member == 'Vanguard') <= 1


def test_no_back_to_back_turns_checkbox(qtbot, tmp_path):
    windower = _seed_longer_party_windower(tmp_path)
    page = SkillchainsPage(_StubCtx(windower))
    qtbot.addWidget(page)
    page.catalog = PartyCatalog(windower)
    page.members = [
        PartyMember('Vanguard', 1, 99, (21621,), (34, 35, 42)),
        PartyMember('Marksman', 17, 99, (21485,), (221,)),
        PartyMember('Blade', 12, 99, (21954,), (148, 155, 156)),
    ]
    page._update_buttons()
    page.steps.setValue(5)
    box = page.no_back_to_back
    assert not box.isChecked()
    assert box.accessibleName() == 'No back-to-back turns' and box.toolTip()

    def search():
        page._search()
        qtbot.waitUntil(lambda: page._pending_search is None)
        return [[s.action.member for s in lane.route] for card in page.outcome_cards for lane in card.lanes]

    def repeats(names):
        return any(a == b for a, b in zip(names, names[1:]))

    assert any(repeats(names) for names in search())
    box.setChecked(True)
    assert not page.outcome_cards  # old results go away when toggled
    page.everyone.setChecked(True)
    page.length_mode.setCurrentIndex(page.length_mode.findData('exact'))
    found = search()
    assert found and not any(repeats(names) for names in found)
    assert all(len(names) == 5 and len(set(names)) == 3 for names in found)

    # One player can never take turns, so the page says so.
    page.members = page.members[:1]
    assert search() == []
    assert 'No back-to-back turns needs at least 2 party members' in page.notice.text()
    box.setChecked(False)
    page.length_mode.setCurrentIndex(page.length_mode.findData('up_to'))
    assert search()


_TRIO = (
    PartyMember('Vanguard', 1, 99, (21621,), (34, 35, 42)),
    PartyMember('Marksman', 17, 99, (21485,), (221,)),
    PartyMember('Blade', 12, 99, (21954,), (148, 155, 156), max_steps=3),
)


def _open_page(qtbot, windower, data_dir=''):
    ctx = _StubCtx(windower)
    ctx.data_dir = str(data_dir)
    page = SkillchainsPage(ctx)
    qtbot.addWidget(page)
    page.show()
    page.on_shown()
    qtbot.waitUntil(lambda: page._restored)
    return page


def _set_party(page, members):
    page._show_party(SavedParty(tuple(members)))
    page._party_changed()


def _routes(qtbot, page):
    page._search()
    qtbot.waitUntil(lambda: page._pending_search is None)
    page._set_all_expanded(True)
    return [lane.route for card in page.outcome_cards for lane in card.lanes]


def _choose(combo, value):
    combo.setCurrentIndex(combo.findData(value))


def test_party_and_settings_come_back_after_a_restart(qtbot, tmp_path):
    windower = _seed_longer_party_windower(tmp_path)
    page = _open_page(qtbot, windower, tmp_path / 'data')
    assert page.members == []
    _set_party(page, _TRIO)
    page.steps.setValue(5)
    for combo, value in ((page.goal, 'Light'), (page.length_mode, 'exact'), (page.sort_order, 'longest'),
                         (page.burst, 'Fire'), (page.opener, 'Blade'), (page.closer, 'Marksman'), (page.rest, 2)):
        _choose(combo, value)
    page.everyone.setChecked(True)
    page.no_back_to_back.setChecked(True)
    page.sortie.setChecked(True)

    again = _open_page(qtbot, windower, tmp_path / 'data')
    assert tuple(again.members) == _TRIO
    assert [again.party.item(i).text() for i in range(3)] == [page.party.item(i).text() for i in range(3)]
    assert 'Masamune' in again.party.item(2).text() and 'Max 3 steps' in again.party.item(2).text()
    assert again.steps.value() == 5 and again.length_mode.currentText() == 'Exactly 5 steps'
    assert [c.currentData() for c in (again.goal, again.sort_order, again.burst, again.opener, again.closer, again.rest)] \
        == ['Light', 'longest', 'Fire', 'Blade', 'Marksman', 2]
    assert again.everyone.isChecked() and again.no_back_to_back.isChecked() and again.sortie.isChecked()
    assert again.rest.isEnabled() and again.search_button.isEnabled()

    # Removing a player is remembered too, and frees the roles that player had.
    again.party.setCurrentRow(2)
    again._remove()
    third = _open_page(qtbot, windower, tmp_path / 'data')
    assert [m.name for m in third.members] == ['Vanguard', 'Marksman']
    assert third.opener.currentData() is None and third.closer.currentData() == 'Marksman'


def test_a_saved_weapon_the_game_data_no_longer_has_is_explained(qtbot, tmp_path):
    page = _open_page(qtbot, _seed_longer_party_windower(tmp_path))
    _set_party(page, [PartyMember('Vanguard', 1, 99, (99999,), (34,))])
    assert 'Unknown weapon' in page.party.item(0).text()
    page._search()
    assert 'Edit the party member' in page.notice.text()


def test_saved_parties_save_load_replace_and_delete(qtbot, tmp_path, monkeypatch):
    windower = _seed_longer_party_windower(tmp_path)
    page = _open_page(qtbot, windower, tmp_path / 'data')
    asked, answers = [], []
    monkeypatch.setattr(skillchains.QMessageBox, 'question',
                        lambda *args: asked.append(args[2]) or answers.pop(0))
    names = iter(['Omen group', 'Duo', 'duo'])
    monkeypatch.setattr(skillchains.QInputDialog, 'getText', lambda *a, **k: (next(names), True))
    yes, no = skillchains.QMessageBox.Yes, skillchains.QMessageBox.No
    assert not page.saved_parties.isEnabled() and not page.save_party_btn.isEnabled()

    _set_party(page, _TRIO)
    page._save_party()
    assert page.saved_parties.currentData() == 'Omen group' and not page.save_party_btn.isEnabled()

    # Plan for Sortie is part of a saved party.
    page.sortie.setChecked(True)
    assert page.saved_parties.currentData() is None and page.save_party_btn.isEnabled()
    page.sortie.setChecked(False)
    assert page.saved_parties.currentData() == 'Omen group'

    # Changing the party means it's no longer the saved one; loading over it asks first.
    page.party.setCurrentRow(2)
    page._remove()
    assert page.saved_parties.currentData() is None and page.save_party_btn.isEnabled()
    answers[:] = [no]
    _choose(page.saved_parties, 'Omen group')
    page._load_saved()
    assert len(page.members) == 2 and page.saved_parties.currentData() is None and len(asked) == 1

    # A saved party can be swapped for another one without a question.
    page._save_party()
    _choose(page.saved_parties, 'Omen group')
    page._load_saved()
    assert tuple(page.members) == _TRIO and page.party.count() == 3 and len(asked) == 1

    # The same name in other capitals asks before replacing.
    answers[:] = [yes, yes]
    page._save_party()
    assert 'Replace' in asked[-1] and set(page.store.saved) == {'Omen group', 'duo'}

    again = _open_page(qtbot, windower, tmp_path / 'data')
    assert again.saved_parties.count() == 3
    page._delete_saved()
    assert 'Delete' in asked[-1] and len(page.store.saved) == 1 and tuple(page.members) == _TRIO


def test_burst_opener_closer_and_rest_filters(qtbot, tmp_path):
    page = _open_page(qtbot, _seed_longer_party_windower(tmp_path))
    _set_party(page, _TRIO)
    page.steps.setValue(4)

    _choose(page.burst, 'Wind')
    found = _routes(qtbot, page)
    assert found and all('Wind' in route[-1].burst_elements for route in found)
    _choose(page.goal, 'Distortion')
    assert _routes(qtbot, page) == [] and "Distortion doesn't burst Wind" in page.notice.text()
    page.goal.setCurrentIndex(0)
    page.burst.setCurrentIndex(0)

    _choose(page.opener, 'Blade')
    _choose(page.closer, 'Marksman')
    found = _routes(qtbot, page)
    assert found and all(r[0].action.member == 'Blade' and r[-1].action.member == 'Marksman' for r in found)
    page.opener.setCurrentIndex(0)
    page.closer.setCurrentIndex(0)

    assert not page.rest.isEnabled()
    page.no_back_to_back.setChecked(True)
    _choose(page.rest, 2)
    found = _routes(qtbot, page)
    assert any(len(r) == 4 for r in found)
    for route in found:
        names = [s.action.member for s in route]
        assert all(name not in names[max(0, i - 2):i] for i, name in enumerate(names))

    # Two players can't both rest 2 steps in a longer chain, and other dead ends name the filters that are on.
    _set_party(page, _TRIO[:2])
    _choose(page.length_mode, 'exact')
    assert _routes(qtbot, page) == [] and 'at least 3 party members' in page.notice.text()
    _choose(page.rest, 1)
    _choose(page.opener, 'Marksman')
    _choose(page.goal, 'Compression')
    assert _routes(qtbot, page) == []
    assert 'No back-to-back turns' in page.notice.text() and 'Opens: Marksman' in page.notice.text()


def test_copy_puts_one_chat_line_on_the_clipboard(qtbot, qapp, tmp_path, monkeypatch):
    copied = []

    class Clipboard:
        setText = staticmethod(copied.append)

    monkeypatch.setattr(skillchains.QApplication, 'clipboard', lambda: Clipboard)
    page = _open_page(qtbot, _seed_longer_party_windower(tmp_path))
    _set_party(page, _TRIO)
    _routes(qtbot, page)
    lane = page.outcome_cards[0].lanes[0]
    lane.copy_btn.click()
    assert copied == [lane.chat_line] and 0 < len(copied[0]) <= 120
    assert lane.copy_btn.text() == 'Copied'
    qtbot.waitUntil(lambda: lane.copy_btn.text() == 'Copy', timeout=4000)
