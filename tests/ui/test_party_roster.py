"""Party Roster strip: hidden solo, one pill per box for 2-6, click switches the shown character."""
from tests.test_bridge_multibox import bridge, clock, join  # noqa: F401  (fixtures)

from vanadiel_nexus.ui.party_roster import PartyRoster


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
