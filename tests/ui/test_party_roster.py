"""Party Roster strip: hidden solo, one pill per box for 2-6, click switches character, S46 main + drag/keyboard order."""
from PySide6.QtCore import QMimeData, QPointF, Qt
from PySide6.QtGui import QDropEvent

from tests.test_bridge_multibox import bridge, clock, join  # noqa: F401  (fixtures)
from vanadiel_nexus.core.settings import Settings
from vanadiel_nexus.ui.party_roster import PartyRoster, _MIME_TYPE, order_sessions, splice_order


def test_hidden_with_one_character_and_shown_with_two(bridge, qtbot):
    roster = PartyRoster(bridge)
    qtbot.addWidget(roster)
    join(bridge, 'a', 'Alice', 50001, job='RDM')
    assert roster.isHidden()
    join(bridge, 'b', 'Bob', 50002, job='GEO')
    assert not roster.isHidden()
    assert [p.text() for p in roster._pills] == ['Alice · RDM', 'Bob · GEO']
    assert [p.property('tone') for p in roster._pills] == ['success', '']


def test_clicking_a_pill_switches_the_character(bridge, qtbot):
    roster = PartyRoster(bridge)
    qtbot.addWidget(roster)
    join(bridge, 'a', 'Alice', 50001)
    join(bridge, 'b', 'Bob', 50002)
    roster._pills[1].click()
    assert bridge.state['player_name'] == 'Bob'
    assert [p.property('tone') for p in roster._pills] == ['', 'success']


def test_mark_main_goes_first_and_never_switches_active_or_commands(bridge, tmp_path, qtbot):
    settings = Settings(str(tmp_path))
    roster = PartyRoster(bridge, settings=settings)
    qtbot.addWidget(roster)
    join(bridge, 'a', 'Kaelen', 50001, job='DRG')
    join(bridge, 'b', 'Lyra', 50002, job='RDM')
    join(bridge, 'c', 'Tovin', 50003, job='WHM')

    # Active character is Kaelen (connected first) on port 50001.
    sent = []
    bridge._send_port = lambda msg, port: sent.append((msg, port))
    assert bridge.state['player_name'] == 'Kaelen'

    # Mark Tovin as main: moves to first pill with star, but Kaelen stays active and commands still go to Kaelen.
    roster.set_main('Tovin')
    assert [p.character for p in roster._pills] == ['Tovin', 'Kaelen', 'Lyra']
    assert roster._pills[0].text() == '★ Tovin · WHM'
    assert roster._pills[0].property('tone') == 'gold'
    assert roster._pills[1].property('tone') == 'success'
    assert bridge.state['player_name'] == 'Kaelen'
    bridge.send('CMD|test')
    assert sent[-1] == ('CMD|test', 50001)

    # Clicking Tovin's pill STILL switches active to Tovin and sends commands to Tovin (50003).
    roster._pills[0].click()
    assert bridge.state['player_name'] == 'Tovin'
    assert roster._pills[0].property('tone') == 'success'
    bridge.send('CMD|tovin')
    assert sent[-1] == ('CMD|tovin', 50003)


def test_keyboard_reorder_and_main_toggle_keep_focus_and_do_not_switch_active(bridge, tmp_path, qtbot):
    settings = Settings(str(tmp_path))
    roster = PartyRoster(bridge, settings=settings)
    qtbot.addWidget(roster)
    roster.show()
    join(bridge, 'a', 'Kaelen', 50001, job='DRG')
    join(bridge, 'b', 'Lyra', 50002, job='RDM')
    join(bridge, 'c', 'Tovin', 50003, job='WHM')
    join(bridge, 'd', 'Corin', 50004, job='COR')

    assert bridge.state['player_name'] == 'Kaelen'

    # Press 'M' on Lyra's pill -> Lyra becomes main (moves to index 0), Kaelen stays active.
    roster._pills[1].setFocus()
    qtbot.keyClick(roster._pills[1], Qt.Key_M)
    assert [p.character for p in roster._pills] == ['Lyra', 'Kaelen', 'Tovin', 'Corin']
    assert bridge.state['player_name'] == 'Kaelen'
    assert roster.focusWidget() is roster._pills[0]

    # Main cannot move right with Alt+Right.
    qtbot.keyClick(roster._pills[0], Qt.Key_Right, Qt.AltModifier)
    assert [p.character for p in roster._pills] == ['Lyra', 'Kaelen', 'Tovin', 'Corin']

    # Move Corin (index 3) left twice with Alt+Left -> moves before Tovin, then before Kaelen, never before Main.
    roster._pills[3].setFocus()
    qtbot.keyClick(roster._pills[3], Qt.Key_Left, Qt.AltModifier)
    assert [p.character for p in roster._pills] == ['Lyra', 'Kaelen', 'Corin', 'Tovin']
    assert roster.focusWidget() is roster._pills[2]
    qtbot.keyClick(roster._pills[2], Qt.Key_Left, Qt.AltModifier)
    assert [p.character for p in roster._pills] == ['Lyra', 'Corin', 'Kaelen', 'Tovin']
    assert roster.focusWidget() is roster._pills[1]

    # Trying to move Corin left past Main (Lyra) is blocked.
    qtbot.keyClick(roster._pills[1], Qt.Key_Left, Qt.AltModifier)
    assert [p.character for p in roster._pills] == ['Lyra', 'Corin', 'Kaelen', 'Tovin']
    assert bridge.state['player_name'] == 'Kaelen'

    # Unmarking main with 'M' keeps focus on Lyra and allows moving again.
    roster._pills[0].setFocus()
    qtbot.keyClick(roster._pills[0], Qt.Key_M)
    assert roster.main_character() == ''
    assert roster.focusWidget() is roster._pills[0]
    qtbot.keyClick(roster._pills[0], Qt.Key_Right, Qt.AltModifier)
    assert [p.character for p in roster._pills] == ['Corin', 'Lyra', 'Kaelen', 'Tovin']
    assert bridge.state['player_name'] == 'Kaelen'


def test_drop_reorders_non_main_without_changing_active_character(bridge, tmp_path, qtbot):
    settings = Settings(str(tmp_path))
    roster = PartyRoster(bridge, settings=settings)
    qtbot.addWidget(roster)
    roster.resize(700, 44)
    roster.show()
    join(bridge, 'a', 'Kaelen', 50001, job='DRG')
    join(bridge, 'b', 'Lyra', 50002, job='RDM')
    join(bridge, 'c', 'Tovin', 50003, job='WHM')
    roster.set_main('Kaelen')
    qtbot.wait(5)

    # Drop Tovin (index 2) to the left edge of Lyra (index 1).
    mime = QMimeData()
    mime.setData(_MIME_TYPE, b'tovin')
    target_x = float(roster._pills[1].geometry().left() + 2)
    drop = QDropEvent(QPointF(target_x, 20.0), Qt.MoveAction, mime, Qt.LeftButton, Qt.NoModifier)
    roster.dropEvent(drop)

    assert [p.character for p in roster._pills] == ['Kaelen', 'Tovin', 'Lyra']
    assert bridge.state['player_name'] == 'Kaelen'


def test_order_and_main_persist_across_sessions_and_preserve_offline_characters(bridge, tmp_path, qtbot):
    # Session 1: 4 characters online; set Lyra main and order Lyra, Corin, Kaelen, Tovin.
    s1 = Settings(str(tmp_path))
    r1 = PartyRoster(bridge, settings=s1)
    qtbot.addWidget(r1)
    join(bridge, 'a1', 'Kaelen', 50001, job='DRG')
    join(bridge, 'b1', 'Lyra', 50002, job='RDM')
    join(bridge, 'c1', 'Tovin', 50003, job='WHM')
    join(bridge, 'd1', 'Corin', 50004, job='COR')

    r1.set_main('Lyra')
    r1.move_character('Corin', -1)
    r1.move_character('Corin', -1)
    assert [p.character for p in r1._pills] == ['Lyra', 'Corin', 'Kaelen', 'Tovin']

    # Session 2 (new Settings instance from disk): only Tovin and Corin connect (Tovin first!),
    # while Lyra (main) and Kaelen are offline.
    # Order helper preserves Corin before Tovin, and reordering Tovin before Corin keeps Lyra & Kaelen intact!
    s2 = Settings(str(tmp_path))
    assert s2.get('roster_main') == 'lyra'
    assert s2.get('roster_order') == ['lyra', 'corin', 'kaelen', 'tovin']

    subset_rows = [
        {'session_id': 's1', 'character': 'Tovin', 'main_job': 'WHM', 'sub_job': '', 'active': True},
        {'session_id': 's2', 'character': 'Corin', 'main_job': 'COR', 'sub_job': '', 'active': False},
    ]
    ordered = order_sessions(subset_rows, s2.get('roster_main'), s2.get('roster_order'))
    assert [r['character'] for r in ordered] == ['Corin', 'Tovin']

    # Reordering the 2 online characters (Tovin before Corin) MUST keep offline Lyra (main) and Kaelen!
    updated = splice_order(s2.get('roster_order'), ['tovin', 'corin'], s2.get('roster_main'))
    assert updated == ['lyra', 'tovin', 'kaelen', 'corin']

    # When all 4 come back in a later session in arbitrary connection order, the updated order applies.
    all_rows = [
        {'session_id': 'x1', 'character': 'Corin', 'main_job': 'COR', 'sub_job': '', 'active': True},
        {'session_id': 'x2', 'character': 'Kaelen', 'main_job': 'DRG', 'sub_job': '', 'active': False},
        {'session_id': 'x3', 'character': 'Tovin', 'main_job': 'WHM', 'sub_job': '', 'active': False},
        {'session_id': 'x4', 'character': 'Lyra', 'main_job': 'RDM', 'sub_job': '', 'active': False},
    ]
    final_ordered = order_sessions(all_rows, 'lyra', updated)
    assert [r['character'] for r in final_ordered] == ['Lyra', 'Tovin', 'Kaelen', 'Corin']
    # Active flag stays strictly on Corin (never moved to Lyra).
    assert [r['active'] for r in final_ordered] == [False, False, False, True]


def test_row_is_not_rebuilt_while_a_character_is_being_dragged(bridge, tmp_path, qtbot):
    roster = PartyRoster(bridge, settings=Settings(str(tmp_path)))
    qtbot.addWidget(roster)
    join(bridge, 'a', 'Kaelen', 50001)
    join(bridge, 'b', 'Lyra', 50002)
    before = list(roster._pills)

    roster._begin_drag()
    join(bridge, 'c', 'Tovin', 50003)
    assert roster.move_character_to_index('Lyra', 0)
    assert roster._pills == before

    roster._end_drag()
    qtbot.waitUntil(lambda: [p.character for p in roster._pills] == ['Lyra', 'Kaelen', 'Tovin'], timeout=2000)
