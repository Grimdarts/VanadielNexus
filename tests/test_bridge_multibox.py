"""Same-PC multibox sessions (contract v1.2 §13): one verified session per addon 1.7.0 instance."""
import json
from pathlib import Path

import pytest

from tests.conftest import dispose_qobject, register_for_disposal
import vanadiel_nexus.bridge.udp as udp
from vanadiel_nexus.bridge.udp import GameBridge


@pytest.fixture
def clock(monkeypatch):
    now = [100.0]
    monkeypatch.setattr(udp.time, 'monotonic', lambda: now[0])
    return now


@pytest.fixture
def bridge(qapp, clock):
    b = GameBridge(listen_port=0)
    b._sweep.stop()
    b.out = []
    b._send_port = lambda message, port: b.out.append((message, port))
    b.seen, b.background, b.notices, b.links = [], [], [], []
    b.state_received.connect(b.seen.append)
    b.background_state.connect(b.background.append)
    b.notice.connect(b.notices.append)
    b.connection_changed.connect(b.links.append)
    yield b
    dispose_qobject(b)


def update(session, seq, name, port, challenge=None, server=1, job='RDM', **extra):
    return dict(type='STATE_UPDATE', session_id=session, update_seq=seq, challenge=challenge,
                listen_port=port, state=dict(player_name=name, server=server, main_job=job,
                                             snapshot_complete=False, **extra))


def join(b, session, name, port, server=1, job='RDM'):
    b._handle_payload(update(session, 1, name, port, server=server, job=job))
    message, target = b.out[-1]
    command = message.split('|')
    assert command[0] == 'SCAN' and command[2] == session and target == port
    b._handle_payload(update(session, 2, name, port, command[1], server=server, job=job))
    return command[1]


def test_two_boxes_each_get_their_own_session_and_port(bridge):
    join(bridge, 'a', 'Alice', 50001)
    join(bridge, 'b', 'Bob', 50002, job='GEO')
    rows = bridge.sessions()
    assert [(r['character'], r['main_job'], r['active']) for r in rows] == [
        ('Alice', 'RDM', True), ('Bob', 'GEO', False)]
    assert bridge.state['player_name'] == 'Alice'
    assert [s['player_name'] for s in bridge.seen] == ['Alice']
    assert [s['player_name'] for s in bridge.background] == ['Bob']
    bridge.send('ADDON|reload|GearInfo')
    assert bridge.out[-1] == ('ADDON|reload|GearInfo', 50001)


def test_switching_the_shown_character_moves_commands_and_state(bridge):
    join(bridge, 'a', 'Alice', 50001)
    join(bridge, 'b', 'Bob', 50002)
    assert bridge.set_active('b')
    assert bridge.state['player_name'] == 'Bob'
    assert bridge.seen[-1]['player_name'] == 'Bob'
    bridge.send('CMD|x')
    assert bridge.out[-1] == ('CMD|x', 50002)
    bridge.request_scan()
    assert bridge.out[-1][1] == 50002 and bridge.out[-1][0].endswith('|b')
    assert not bridge.set_active('nobody')


def test_send_to_targets_one_character_and_never_relays(bridge):
    join(bridge, 'a', 'Alice', 50001, server=1)
    join(bridge, 'b', 'Bob', 50002, server=1)
    assert bridge.send_to('bob', 1, 'GS|ps apply x')
    assert bridge.out[-1] == ('GS|ps apply x', 50002)
    count = len(bridge.out)
    assert not bridge.send_to('Carol', 1, 'GS|ps apply x')
    assert not bridge.send_to('Bob', 2, 'GS|ps apply x')
    assert len(bridge.out) == count


def test_relog_replaces_the_same_character_and_ignores_the_old_load(bridge):
    old = join(bridge, 'a1', 'Alice', 50001)
    join(bridge, 'b', 'Bob', 50002)
    join(bridge, 'a2', 'Alice', 50003)
    rows = bridge.sessions()
    assert [r['session_id'] for r in rows] == ['b', 'a2']
    assert bridge.state['player_name'] == 'Alice'
    bridge.send('CMD|x')
    assert bridge.out[-1][1] == 50003
    bridge._handle_payload(update('a1', 9, 'Alice', 50001, old, job='WAR'))
    assert bridge.state['main_job'] == 'RDM'


def test_same_name_on_another_server_is_a_different_character(bridge):
    join(bridge, 'a1', 'Alice', 50001, server=1)
    join(bridge, 'a2', 'Alice', 50002, server=2)
    assert len(bridge.sessions()) == 2


def test_seventh_box_is_refused_once(bridge):
    for i in range(6):
        join(bridge, f's{i}', f'Char{i}', 50000 + i)
    bridge._handle_payload(update('s6', 1, 'Seventh', 50006))
    nonce = bridge.out[-1][0].split('|')[1]
    bridge._handle_payload(update('s6', 2, 'Seventh', 50006, nonce))
    bridge._handle_payload(update('s6', 3, 'Seventh', 50006, nonce))
    assert len(bridge.sessions()) == 6
    assert bridge.notices == ["Vana'diel Nexus follows up to 6 characters at once."]


def test_challenge_answer_must_come_from_the_challenged_port(bridge):
    bridge._handle_payload(update('a', 1, 'Alice', 50001))
    nonce = bridge.out[-1][0].split('|')[1]
    bridge._handle_payload(update('a', 2, 'Alice', 50009, nonce))
    assert not bridge.sessions() and not bridge.state


def test_goodbye_drops_a_box_and_the_next_one_is_shown(bridge):
    join(bridge, 'a', 'Alice', 50001)
    nonce_b = join(bridge, 'b', 'Bob', 50002)
    nonce_a = bridge._sessions['a']._session_challenge
    bridge._handle_payload(dict(type='GOODBYE', session_id='a', update_seq=2, challenge='wrong', listen_port=50001))
    assert len(bridge.sessions()) == 2
    bridge._handle_payload(dict(type='GOODBYE', session_id='a', update_seq=2, challenge=nonce_a, listen_port=50001))
    assert [r['character'] for r in bridge.sessions()] == ['Bob']
    assert bridge.state['player_name'] == 'Bob' and bridge.connected
    bridge._handle_payload(dict(type='GOODBYE', session_id='b', update_seq=2, challenge=nonce_b, listen_port=50002))
    assert not bridge.sessions()
    assert bridge.links == [True, False] and not bridge.connected


def test_quiet_box_times_out_but_heartbeat_keeps_it(bridge, clock):
    join(bridge, 'a', 'Alice', 50001)
    nonce_b = join(bridge, 'b', 'Bob', 50002)
    clock[0] += 20
    bridge._handle_payload(dict(type='HEARTBEAT', session_id='b', update_seq=2, challenge=nonce_b, listen_port=50002))
    clock[0] += 15
    bridge._expire_stale()
    assert [r['character'] for r in bridge.sessions()] == ['Bob']


def test_a_box_that_logged_out_or_went_quiet_can_come_back(bridge, clock):
    nonce = join(bridge, 'a', 'Alice', 50001)
    join(bridge, 'b', 'Bob', 50002)
    bridge._handle_payload(dict(type='GOODBYE', session_id='a', update_seq=2, challenge=nonce, listen_port=50001))
    assert [r['character'] for r in bridge.sessions()] == ['Bob']
    # Same addon load logs back in: a fresh challenge brings it back.
    bridge._handle_payload(update('a', 3, 'Alice', 50001, nonce))
    fresh = bridge.out[-1][0].split('|')[1]
    assert fresh != nonce
    bridge._handle_payload(update('a', 4, 'Alice', 50001, fresh))
    assert [r['character'] for r in bridge.sessions()] == ['Bob', 'Alice']
    clock[0] += 31
    bridge._expire_stale()
    bridge._handle_payload(dict(type='HEARTBEAT', session_id='b', update_seq=2, challenge='', listen_port=50002))
    assert bridge.out[-1][0].endswith('|b') and bridge.out[-1][1] == 50002


def test_heartbeat_from_an_unknown_box_starts_discovery(bridge):
    bridge._handle_payload(dict(type='HEARTBEAT', session_id='late', update_seq=5, challenge='', listen_port=50004))
    message, port = bridge.out[-1]
    assert message.startswith('SCAN|') and message.endswith('|late') and port == 50004
    assert not bridge.sessions()


def test_chunked_snapshot_lands_on_its_own_session(bridge):
    join(bridge, 'a', 'Alice', 50001)
    nonce = join(bridge, 'b', 'Bob', 50002)
    state = dict(player_name='Bob', server=1, main_job='GEO', inventory=[dict(name='Ore', count=2)],
                 snapshot_complete=True)
    message = dict(type='STATE_UPDATE', state=state, session_id='b', update_seq=3, challenge=nonce, listen_port=50002)
    data = json.dumps(message).encode().hex()
    parts = [data[i:i + 100] for i in range(0, len(data), 100)]
    for i, part in reversed(list(enumerate(parts))):
        bridge._handle_payload(dict(type='SNAPSHOT_CHUNK', scan_id='3', scan_time=1, session_id='b', update_seq=3,
                                    challenge=nonce, listen_port=50002, index=i, total=len(parts), data=part))
    assert bridge.background[-1]['inventory'] == [dict(name='Ore', count=2)]
    assert bridge.state['player_name'] == 'Alice'


def test_layout_messages_only_from_the_shown_character(bridge):
    seen = []
    bridge.layout_message.connect(seen.append)
    nonce_a = join(bridge, 'a', 'Alice', 50001)
    nonce_b = join(bridge, 'b', 'Bob', 50002)
    bridge._handle_payload(dict(type='LAYOUT_REQUEST', session_id='b', update_seq=3, challenge=nonce_b, listen_port=50002))
    assert not seen
    bridge._handle_payload(dict(type='LAYOUT_REQUEST', session_id='a', update_seq=3, challenge=nonce_a, listen_port=50001))
    assert len(seen) == 1


def test_background_box_inventory_is_saved_without_switching(bridge, tmp_path):
    from PySide6.QtCore import QObject
    from vanadiel_nexus.ui.context import AppContext
    from tests.test_live_inventory import Settings
    ctx = AppContext.__new__(AppContext)
    QObject.__init__(ctx)
    register_for_disposal(ctx)
    ctx.settings, ctx.job, ctx.inventory_snapshot = Settings(), '', {}
    ctx._snapshot_path = str(tmp_path / 'snapshot.json')
    jobs = []
    ctx.set_job = jobs.append
    bridge.state_received.connect(ctx._on_state)
    bridge.background_state.connect(ctx._on_background_state)
    join(bridge, 'a', 'Alice', 50001, job='RDM')
    nonce = join(bridge, 'b', 'Bob', 50002, job='GEO')
    bridge._handle_payload(dict(type='STATE_UPDATE', session_id='b', update_seq=3, challenge=nonce, listen_port=50002,
                                state=dict(player_name='Bob', server=1, main_job='GEO', snapshot_complete=True,
                                           inventory=[dict(name='Ore', count=1)])))
    assert ctx.inventory_snapshot['Bob'] == [dict(name='Ore', count=1)]
    assert jobs == ['RDM']


# ---- addon 1.7.0 in the Lua harness ------------------------------------------------------------

@pytest.fixture
def addon():
    lupa = pytest.importorskip('lupa.lua51', reason='Lua harness requires lupa (VN_LUA_RUNTIME supported)')
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute('''
        _addon = {}; events = {}; sent = {}; bound = nil; wall = 1000
        package.preload.socket = function() return {
            gettime=function() return wall end,
            udp=function() return {
                setsockname=function(self, host, port) bound = port end,
                getsockname=function() return '127.0.0.1', 50123 end,
                settimeout=function() end,
                receive=function() if queued then local m=queued; queued=nil; return m end end,
                sendto=function(self, data) sent[#sent+1] = data; return #data end} end} end
        package.preload.resources = function() return {items={}, zones={}} end
        windower = {ffxi={
            get_player=function() return {name='Alice'} end,
            get_info=function() return {logged_in=true, server=3} end,
            get_items=function() return {} end},
            register_event=function(name, fn)
                if events[name] then local prev = events[name]; events[name] = function(...) prev(...); return fn(...) end
                else events[name] = fn end end,
            add_to_chat=function() end, send_command=function() end}
    ''')
    source = Path(__file__).parents[1] / 'vanadiel_nexus/resources/VanadielNexus.lua'
    lua.execute(source.read_text(encoding='utf-8'))
    return lua


def _sent(lua):
    return [json.loads(value) for _, value in lua.globals().sent.items()]


def test_addon_binds_an_os_port_and_reports_it(addon):
    assert addon.globals().bound == 0
    addon.execute("events['zone change']()")
    packet = _sent(addon)[-1]
    assert packet['listen_port'] == 50123 and packet['state']['server'] == 3


def test_addon_heartbeat_every_ten_seconds_without_advancing_sequence(addon):
    addon.execute("events['zone change'](); sent = {}; os.clock = function() return 5 end; wall = 1011; events['prerender']()")
    beats = _sent(addon)
    assert [b['type'] for b in beats] == ['HEARTBEAT'] and beats[0]['update_seq'] == 1
    addon.execute("sent = {}; os.clock = function() return 6 end; wall = 1015; events['prerender']()")
    assert not _sent(addon)
    addon.execute("sent = {}; os.clock = function() return 7 end; wall = 1022; events['prerender']()")
    assert [b['type'] for b in _sent(addon)] == ['HEARTBEAT']


def test_addon_says_goodbye_on_unload_and_logout(addon):
    addon.execute("events['unload'](); events['logout']()")
    assert [p['type'] for p in _sent(addon)] == ['GOODBYE', 'GOODBYE']
    assert all(p['listen_port'] == 50123 for p in _sent(addon))


def test_addon_and_bridge_complete_the_handshake_on_the_reported_port(addon, bridge):
    addon.execute("events['zone change']()")
    bridge._handle_datagram(addon.globals().sent[1].encode())
    message, port = bridge.out[-1]
    assert message.startswith('SCAN|') and port == 50123
    addon.globals().queued = message
    addon.execute("sent = {}; os.clock = function() return 100 end; events['prerender']()")
    for packet in _sent(addon):
        bridge._handle_payload(packet)
    assert bridge.sessions()[0]['character'] == 'Alice' and bridge.sessions()[0]['server'] == 3


def test_running_addons_names_each_character_and_blank_for_an_older_addon(bridge):
    join(bridge, 'a', 'Alice', 50001)
    command = join(bridge, 'b', 'Bob', 50002)
    bridge._handle_payload(update('b', 3, 'Bob', 50002, command, addon_version='1.24.11'))
    assert bridge.running_addons() == [('Alice', ''), ('Bob', '1.24.11')]
