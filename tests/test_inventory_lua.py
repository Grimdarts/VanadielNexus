"""Run the actual addon in a sandboxed Lua VM, with no network or game access.

Set VN_LUA_RUNTIME to a scratch directory containing lupa when not installed.
"""
import json
import os
from pathlib import Path
import sys

import pytest

if os.environ.get('VN_LUA_RUNTIME'):
    sys.path.insert(0, os.environ['VN_LUA_RUNTIME'])


def _load_addon(port=None, addon_path=None, prepare=""):
    lupa = pytest.importorskip('lupa.lua51', reason='Lua harness requires lupa (VN_LUA_RUNTIME supported)')
    lua = lupa.LuaRuntime(unpack_returned_tuples=True)
    lua.execute('''
        _addon = {}; events = {}; sent = {}; reads = {}; bag_failure = false
        coroutine.schedule = function() end
        bags = {}; for i=0,17 do bags[i] = {} end
        bags[0][1] = {id=1, count=2}
        bags[8][2] = {id=2, count=1}
        equipment = {main=2, main_bag=8}
        package.preload.socket = function() return {
            gettime=function() return 1000 end,
            udp=function() return {setsockname=function() end, settimeout=function() end,
                getsockname=function() return '127.0.0.1', test_listen_port end,
                receive=function() if queued then local m=queued; queued=nil; return m end end, sendto=function(self, data) sent[#sent+1] = data; return #data end} end} end
        package.preload.resources = function() return {
            items={[1]={en='Ore', category='General'}, [2]={en='Sword', category='Weapon'}}, zones={}} end
        windower = {ffxi={
            get_player=function() return {name='Alice'} end,
            get_info=function() return {logged_in=true} end,
            get_items=function(id)
                if id == nil then return {inventory=bags[0], wardrobe=bags[8], equipment=equipment} end
                reads[id] = (reads[id] or 0) + 1
                if bag_failure and id == 1 then return nil end
                return bags[id]
            end},
            register_event=function(name, fn) events[name] = fn end,
            add_to_chat=function() end, send_command=function() end}
    ''')
    source = Path(__file__).parents[1] / 'vanadiel_nexus/resources/VanadielNexus.lua'
    lua.globals().test_listen_port = port
    lua.globals().windower.addon_path = addon_path
    lua.execute("windower.dir_exists = function() return true end")
    if prepare:
        lua.execute(prepare)
    lua.execute(source.read_text(encoding='utf-8'))
    return lua


@pytest.fixture
def addon():
    return _load_addon()


def decode_sent(lua):
    packets = [json.loads(value) for _, value in lua.globals().sent.items()]
    if packets[0]['type'] == 'STATE_UPDATE':
        return packets, packets[0]['state']
    ordered = sorted(packets, key=lambda packet: packet['index'])
    raw = b''.join(bytes.fromhex(packet['data']) for packet in ordered)
    return packets, json.loads(raw)['state']


def test_numeric_bag_api_and_equipment_share_cached_reads(addon):
    addon.execute("events['load']()")
    packets, state = decode_sent(addon)
    assert {row['name'] for row in state['inventory']} == {'Ore', 'Sword'}
    assert state['equipped'] == [dict(slot='main', name='Sword', augments='')]
    assert addon.globals().reads[8] == 1
    assert state['snapshot_complete'] is True


def test_large_inventory_uses_bounded_roundtrippable_chunks(addon):
    addon.execute('''
        for bag=0,17 do for slot=1,80 do bags[bag][slot]={id=1, count=99} end end
        events['load']()
    ''')
    packets, state = decode_sent(addon)
    assert len(packets) > 1
    assert all(len(value.encode('utf-8')) <= 24000 for _, value in addon.globals().sent.items())
    assert len(state['inventory']) == 17 * 80
    assert all(packet['type'] == 'SNAPSHOT_CHUNK' for packet in packets)


def test_unavailable_bag_does_not_claim_complete_snapshot(addon):
    addon.execute("bag_failure = true; events['load']()")
    _, state = decode_sent(addon)
    assert state['snapshot_complete'] is False


def test_control_characters_and_utf8_roundtrip(addon):
    addon.execute("package.loaded.resources.items[1].en = 'Ore' .. string.char(1) .. '晶'")
    addon.execute("events['load']()")
    _, state = decode_sent(addon)
    assert state['inventory'][0]['name'] == 'Ore\x01晶'


def test_jse_inventory_decodes_system_four_and_preserves_earring_lines():
    addon = _load_addon(prepare='''
        package.preload.extdata = function()
            return {decode = function(item)
                if item.id == 25444 then
                    return {augments = {'System: 1 ID: 1676 Val: 0', 'Accuracy+7',
                        'Pet: Acc.+7, Mag. Acc.+7', 'none', '"Store TP"+3'}}
                end
            end}
        end
    ''')
    addon.execute('''
        local items = package.loaded.resources.items
        for _, id in ipairs({25441, 25442, 25443, 25444, 25549}) do
            items[id] = {en=tostring(id), category='Armor'}
        end
        local pad = string.rep(string.char(0), 17)
        bags[16][1] = {id=25443, count=1, extdata=string.char(3,0x83,0,0,0x28,0x0a,0x50) .. pad}
        bags[16][2] = {id=25441, count=1, extdata=string.char(3,0x83,0,0,0,0,0x50) .. pad}
        bags[16][3] = {id=25442, count=1, extdata=string.char(2,0x20,0x34,0,0x50,0,0) .. pad}
        bags[16][4] = {id=25444, count=1, extdata=string.rep(string.char(0), 24)}
        bags[16][5] = {id=25549, count=1, extdata=bags[16][1].extdata}
        events['load']()
    ''')
    _, state = decode_sent(addon)
    rows = {row['item_id']: row for row in state['inventory']}
    assert rows[25443]['jse_neck'] == dict(path='A', rank=20, rp_earned=650)
    assert rows[25443]['bag'] == 'Wardrobe 8'
    assert rows[25441]['jse_neck'] == {}
    assert rows[25442]['jse_neck'] == {}
    assert rows[25444]['jse_earring_augments'] == [
        'System: 1 ID: 1676 Val: 0', 'Accuracy+7', 'Pet: Acc.+7, Mag. Acc.+7', '"Store TP"+3',
    ]
    assert 'jse_neck' not in rows[25549] and 'jse_earring_augments' not in rows[25549]
    assert addon.globals().reads[16] == 1


def activate_addon(addon, bridge):
    """Exercise the real Lua receive path and bridge-issued targeted challenge."""
    requests = []
    bridge.send = requests.append
    addon.execute('sent={}; events["load"]()')
    bridge._handle_datagram(addon.globals().sent[1].encode())
    assert requests and requests[-1].startswith('SCAN|')
    addon.globals().queued = requests[-1]
    addon.execute('os.clock=function() return 100 end; sent={}; events["prerender"]()')


def test_large_lua_snapshot_over_actual_loopback_udp(addon, tmp_path, qtbot):
    from PySide6.QtNetwork import QHostAddress, QUdpSocket
    from tests.conftest import register_for_disposal
    from vanadiel_nexus.bridge.udp import GameBridge
    bridge = register_for_disposal(GameBridge(listen_port=0))
    assert bridge.listening
    sender = register_for_disposal(QUdpSocket())
    seen = []
    bridge.state_received.connect(seen.append)
    addon.execute('for bag=0,17 do for slot=1,80 do bags[bag][slot]={id=1, count=99} end end')
    activate_addon(addon, bridge)
    for _, data in addon.globals().sent.items():
        raw = data.encode('utf-8')
        assert sender.writeDatagram(raw, QHostAddress(QHostAddress.LocalHost), bridge._sock.localPort()) == len(raw)
    qtbot.waitUntil(lambda: bool(seen), timeout=2000)
    assert len(seen[0]['inventory']) == 1360
    bridge._sock.close()


def test_lua_packets_feed_real_bridge_to_saved_snapshot(addon, tmp_path, qapp):
    from vanadiel_nexus.bridge.udp import GameBridge
    from vanadiel_nexus.core.jse_accessories import progress
    from vanadiel_nexus.ui.context import AppContext
    from tests.test_live_inventory import Settings
    from PySide6.QtCore import QObject
    bridge = GameBridge.__new__(GameBridge)
    QObject.__init__(bridge)
    bridge.connected = False
    bridge.state = {}
    ctx = AppContext.__new__(AppContext)
    QObject.__init__(ctx)
    ctx.settings = Settings()
    ctx.job = ''
    ctx._snapshot_path = str(tmp_path / 'snapshot.json')
    ctx.inventory_snapshot = {'Imported: old.csv': [dict(name='Ore', count=10, character='Alice')]}
    bridge.state_received.connect(ctx._on_state)
    addon.execute('''
        package.loaded.resources.items[25443] = {en='Dls. Torque +2', category='Armor'}
        bags[16][3] = {id=25443, count=1, extdata=string.char(3,0x83,0,0,0x50,0,0x34) ..
            string.rep(string.char(0), 17)}
    ''')
    activate_addon(addon, bridge)
    for _, data in addon.globals().sent.items():
        bridge._handle_datagram(data.encode('utf-8'))
    assert sum(row['count'] for row in ctx.all_inventory()) == 4
    assert json.loads((tmp_path / 'snapshot.json').read_text())['Alice'] == ctx.inventory_snapshot['Alice']
    copy = progress('RDM', ctx.all_inventory(), 'Alice')['neck']['copies_by_tier']['+2'][0]
    assert (copy['rank'], copy['rp_to_next'], copy['rp_to_cap']) == (13, 840, 21020)


@pytest.mark.parametrize('bag', [
    '{[1]={id=999999,count=1},max=80,count=1,enabled=true}',
    '{max=80,count=1,enabled=true}',
    '{[1]={id=1,count=0},max=80,count=1,enabled=true}',
    '{[1]={id=1,count=0}}',
    '{[1]={id=0,count=1},max=80,count=0,enabled=true}',
])
def test_incomplete_occupied_bag_preserves_saved_inventory(addon, bag, qapp):
    from vanadiel_nexus.bridge.udp import GameBridge
    from PySide6.QtCore import QObject
    receiver = GameBridge.__new__(GameBridge)
    QObject.__init__(receiver)
    receiver.connected = False
    receiver.state = dict(player_name='Alice', inventory=[dict(name='Saved', count=3)])
    addon.execute('bags[0]=' + bag + '; bags[8]={}')
    activate_addon(addon, receiver)
    _, state = decode_sent(addon)
    assert state['snapshot_complete'] is False
    for _, data in addon.globals().sent.items():
        receiver._handle_datagram(data.encode())
    assert receiver.state['inventory'] == [dict(name='Saved', count=3)]


def test_all_lua_updates_have_reload_identity_and_monotonic_order(addon):
    addon.execute('events["load"]()')
    first = json.loads(addon.globals().sent[1])
    addon.globals().queued = 'SCAN|' + 'a' * 32 + '|' + first['session_id']
    addon.execute('os.clock=function() return 100 end; sent={}; events["prerender"]()')
    response = json.loads(addon.globals().sent[1])
    assert response['challenge'] == 'a' * 32
    addon.execute('sent={}; events["zone change"]()')
    assert json.loads(addon.globals().sent[1])['challenge'] == 'a' * 32
    addon.execute('sent={}; events["load"]()')
    full = json.loads(addon.globals().sent[1])
    addon.execute('sent={}; events["zone change"]()')
    partial = json.loads(addon.globals().sent[1])
    assert full['session_id'] == partial['session_id']
    assert partial['update_seq'] > full['update_seq']
    source = Path(__file__).parents[1] / 'vanadiel_nexus/resources/VanadielNexus.lua'
    addon.execute(source.read_text(encoding='utf-8'))
    addon.execute('sent={}; events["load"]()')
    reload = json.loads(addon.globals().sent[1])
    assert reload['session_id'] != full['session_id']
    assert reload['update_seq'] == 1


def test_scan_targeting_old_load_discovers_new_addon_without_accepting_nonce(addon):
    addon.globals().queued = 'SCAN|' + 'b' * 32 + '|retired-load'
    addon.execute('os.clock=function() return 100 end; sent={}; events["prerender"]()')
    packet = json.loads(addon.globals().sent[1])
    assert packet['challenge'] == ''
    assert packet['state']['snapshot_complete'] is False


def test_inventory_commit_waits_for_next_network_sequence(addon):
    addon.execute('''
        events["incoming chunk"](0x00A, string.char(0,0,10,0))
        events["incoming chunk"](0x01D, string.char(0,0,11,0))
        events["incoming chunk"](0x037, string.char(0,0,11,0))
        sent={}
        events["addon command"]("scan")
    ''')
    assert decode_sent(addon)[1]['snapshot_complete'] is False
    addon.execute('sent={}; events["incoming chunk"](0x037, string.char(0,0,12,0))')
    assert decode_sent(addon)[1]['snapshot_complete'] is True


def test_zone_inventory_waits_until_after_inventory_finished_packet(addon):
    addon.execute('events["incoming chunk"](0x00B); events["incoming chunk"](0x00A); events["addon command"]("scan")')
    assert decode_sent(addon)[1]['snapshot_complete'] is False
    addon.execute('sent={}; events["incoming chunk"](0x01D, string.char(0,0,255,255)); events["addon command"]("scan")')
    assert decode_sent(addon)[1]['snapshot_complete'] is False
    addon.execute('sent={}; events["incoming chunk"](0x037, string.char(0,0,0,0))')
    assert decode_sent(addon)[1]['snapshot_complete'] is True


def test_storage_slip_contents_are_listed_under_the_slip(addon):
    # Bits 0 and 9 set: the slip's 1st and 10th entries are stored; entry 2 is a 0 placeholder.
    addon.execute('''
        local res = package.loaded.resources
        res.items[3] = {en='Storage Slip 08', category='General'}
        res.items[4] = {en='Hat', category='Armor', slots={[4]=true}}
        res.items[5] = {en='Boots', category='Armor', slots={[8]=true}}
        local list = {4, 0}
        for i=3,9 do list[i] = 99 end
        list[10] = 5
        res.slips = {[8]={id=8, en='Storage Slip 08', item_id=3, items=list}}
        bags[2][1] = {id=3, count=1, extdata=string.char(1, 2) .. string.rep(string.char(0), 22)}
        bags[17][1] = {id=3, count=1, extdata=string.rep(string.char(255), 24)}
        events['load']()
    ''')
    _, state = decode_sent(addon)
    slip_rows = [row for row in state['inventory'] if row['bag'] == 'Storage Slip 08']
    assert sorted((row['name'], row['category']) for row in slip_rows) == [
        ('Boots', 'Legs, Feet & Waist'), ('Hat', 'Head & Neck')]
    assert state['materials']['Hat'] == 1
    assert state['snapshot_complete'] is True


def test_state_carries_numeric_server_when_windower_reports_it(addon):
    addon.execute("windower.ffxi.get_info = function() return {logged_in=true, server=28} end")
    addon.execute("events['load']()")
    _, state = decode_sent(addon)
    assert state['server'] == 28 and type(state['server']) is int


@pytest.mark.parametrize('value', ['nil', '0', '-1', '"28"', '2.5'])
def test_state_omits_server_when_missing_or_invalid(addon, value):
    addon.execute(f"windower.ffxi.get_info = function() return {{logged_in=true, server={value}}} end")
    addon.execute("events['load']()")
    _, state = decode_sent(addon)
    assert 'server' not in state


@pytest.fixture
def move_addon(tmp_path):
    (tmp_path / "data").mkdir()
    addon = _load_addon(port=5555, addon_path=tmp_path.as_posix() + "/")
    addon.execute("""
        wall, cpu, server = 1000, 100, 28
        package.loaded.socket.gettime = function() return wall end
        package.loaded.resources.items[1].stack = 12
        package.loaded.resources.items[2].stack = 1
        windower.ffxi.get_info = function() return {logged_in=true, server=server} end
        for id=0,17 do bags[id]={max=80, count=0} end
        bags[5][1], bags[5].count = {id=1, count=6, status=0}, 1
        bags[7][4], bags[7].count = {id=1, count=5, status=0}, 1
        windower.ffxi.get_bag_info = function(id)
            return {max=bags[id].max, count=bags[id].count, enabled=true}
        end
        calls = {}
        windower.ffxi.move_item = function(from, to, slot, count)
            calls[#calls+1] = {from, to, slot, count}
        end
        windower.ffxi.get_item = function(from, slot, count)
            calls[#calls+1] = {from, 0, slot, count}
        end
        windower.ffxi.put_item = function(to, slot, count)
            calls[#calls+1] = {0, to, slot, count}
        end
        windower.ffxi.stack_items = function(bag) calls[#calls+1] = {bag} end
        os.clock = function() return cpu end
        function frame(seconds)
            wall, cpu = wall + seconds, cpu + math.max(seconds, .26)
            events.prerender()
        end
        function submit(from, to, slot, arrival)
            local input = bags[from]
            local output = bags[to]
            local item = input[slot]
            item.count = item.count - 3
            output[arrival] = {id=item.id, count=3, status=0, extdata=item.extdata}
            output.count = output.count + 1
            if item.count == 0 then input[slot], input.count = nil, input.count - 1 end
        end
        events['load']()
    """)
    session_id = json.loads(addon.globals().sent[1])["session_id"]
    addon.globals().move_session = session_id
    send_move_request(addon, f"SCAN|{'a' * 32}|{session_id}")
    return addon


def send_move_request(addon, request):
    addon.globals().queued = request
    addon.execute("frame(0.25)")


def move_request(addon, action="MOVE_START", job=1, character="Alice", server=28, args="1|5|7|3|-"):
    fields = [action, addon.globals().move_session, "a" * 32, str(job), character, str(server)]
    if action == "MOVE_START":
        fields.append(args)
    send_move_request(addon, "|".join(fields))


def move_packets(addon, kind="MOVE_RESULT"):
    packets = (json.loads(raw) for _, raw in addon.globals().sent.items())
    return [packet for packet in packets if packet["type"] == kind]


def move_calls(addon):
    return [list(call.values()) for _, call in addon.globals().calls.items()]


def test_move_waits_for_both_cache_updates_and_confirms_merge_separately(move_addon):
    addon = move_addon
    move_request(addon)
    assert move_calls(addon) == [[5, 7, 1, 3]]
    addon.execute("bags[5][1].count = 3; events['remove item'](); frame(.1)")
    assert not move_packets(addon)
    assert move_calls(addon) == [[5, 7, 1, 3]]
    addon.execute("bags[7][8]={id=1, count=3, status=0}; bags[7].count=2; frame(.1)")
    assert move_packets(addon, "MOVE_PROGRESS")[-1]["status"] == "arrived"
    addon.execute("frame(.1)")
    assert move_calls(addon) == [[5, 7, 1, 3]]
    addon.execute("frame(.25)")
    assert move_calls(addon) == [[5, 7, 1, 3], [7]]
    assert not move_packets(addon)
    addon.execute("bags[7][4].count=8; bags[7][8]=nil; bags[7].count=1; frame(.25)")
    result = move_packets(addon)[-1]
    assert result["status"] == "moved"
    assert result["last_confirmed_bag"] == 7
    assert "merged stacks" in result["message"]
    move_request(addon, "MOVE_STATUS")
    move_request(addon)
    assert move_packets(addon)[-3:] == [result, result, result]
    assert move_calls(addon) == [[5, 7, 1, 3], [7]]


def test_move_chooses_the_requested_stack_size(move_addon):
    addon = move_addon
    addon.execute("bags[5][2]={id=1, count=3, status=0}; bags[5].count=2")
    move_request(addon, args="1|5|7|3|-|3")
    assert move_calls(addon) == [[5, 7, 2, 3]]
    addon.execute("submit(5,7,2,8); frame(.25)")
    assert addon.globals().bags[5][1]["count"] == 6
    assert addon.globals().bags[5][2] is None


def test_full_destination_skips_even_with_partial_stack(move_addon):
    move_addon.execute("bags[7].max=1")
    move_request(move_addon)
    assert move_calls(move_addon) == []
    assert move_packets(move_addon)[-1]["message"] == "Mog Case is full."


def test_silent_move_remains_unconfirmed_and_replay_does_not_resubmit(move_addon):
    move_request(move_addon)
    move_addon.execute("frame(5.1)")
    result = move_packets(move_addon)[-1]
    assert result["status"] == "unconfirmed"
    move_request(move_addon)
    assert move_packets(move_addon)[-1] == result
    assert move_calls(move_addon) == [[5, 7, 1, 3]]

    move_request(move_addon, job=2)
    assert "Scan your bags" in move_packets(move_addon)[-1]["message"]
    assert move_calls(move_addon) == [[5, 7, 1, 3]]
    move_addon.execute("events['addon command']('scan')")
    move_request(move_addon, job=3)
    assert move_calls(move_addon) == [[5, 7, 1, 3], [5, 7, 1, 3]]


def test_evicted_move_job_id_cannot_run_again(move_addon):
    move_addon.execute("bags[7].max=1")
    for job in range(1, 34):
        move_request(move_addon, job=job)
    move_addon.execute("bags[7].max=80; sent={}")
    move_request(move_addon, job=1)
    assert not move_packets(move_addon)
    assert not move_calls(move_addon)


def test_cancel_observes_submitted_leg_and_leaves_stacks_alone(move_addon):
    move_request(move_addon)
    move_request(move_addon, "MOVE_CANCEL")
    move_addon.execute("submit(5,7,1,8); frame(.25); frame(.25)")
    result = move_packets(move_addon)[-1]
    assert result["status"] == "moved"
    assert result["last_confirmed_bag"] == 7
    assert "cancelled" in result["message"]
    assert move_calls(move_addon) == [[5, 7, 1, 3]]


def test_zone_change_waits_for_committed_cache_and_stops_after_arrival(move_addon):
    move_request(move_addon)
    move_addon.execute("""
        events['incoming chunk'](0x00B)
        submit(5,7,1,8)
        frame(6)
        events['incoming chunk'](0x01D, string.char(0,0,11,0))
        frame(.25)
    """)
    assert not move_packets(move_addon)
    move_addon.execute("events['incoming chunk'](0x037, string.char(0,0,12,0)); frame(.25); frame(.25)")
    assert "Zone changed" in move_packets(move_addon)[-1]["message"]
    assert move_packets(move_addon)[-1]["last_confirmed_bag"] == 7
    assert move_calls(move_addon) == [[5, 7, 1, 3]]


@pytest.mark.parametrize("second_leg", ["cancel", "silent", "arrive", "changed"])
def test_fallback_uses_observed_inventory_arrival(move_addon, second_leg):
    addon = move_addon
    addon.execute("windower.ffxi.move_item=nil")
    move_request(addon)
    addon.execute("submit(5,0,1,17); frame(.25)")
    assert move_calls(addon) == [[5, 0, 1, 3]]
    if second_leg == "cancel":
        move_request(addon, "MOVE_CANCEL")
    elif second_leg == "changed":
        addon.execute("bags[0][17].count=4; frame(.26)")
        assert move_calls(addon) == [[5, 0, 1, 3]]
    else:
        addon.execute("frame(.26)")
        assert move_calls(addon) == [[5, 0, 1, 3], [0, 7, 17, 3]]
        if second_leg == "arrive":
            addon.execute("submit(0,7,17,9); frame(.25); frame(.25)")
            assert move_calls(addon)[-1] == [7]
            return
        addon.execute("frame(5.1)")
    result = move_packets(addon)[-1]
    assert result["last_confirmed_bag"] == 0
    assert "Last confirmed: 3 in Inventory" in result["message"]


def test_gear_moves_require_the_exact_extdata_copy(move_addon):
    addon = move_addon
    addon.execute("""
        bags[5][1]={id=2,count=1,status=0,extdata=string.rep('a',24)}
        bags[5][2]={id=2,count=1,status=0,extdata=string.rep('b',24)}
        bags[5].count=2
    """)
    move_request(addon, args="2|5|7|1|-")
    assert move_calls(addon) == []
    move_request(addon, job=2, args=f"2|5|7|1|{'62' * 24}")
    assert move_calls(addon) == [[5, 7, 2, 1]]


def test_move_auth_binds_session_challenge_player_and_world(move_addon):
    addon = move_addon
    move_request(addon, character="Bob")
    move_request(addon, server=29)
    for session, challenge in [("stale", "a" * 32), (addon.globals().move_session, "b" * 32)]:
        send_move_request(addon, f"MOVE_START|{session}|{challenge}|1|Alice|28|1|5|7|3|-")
    assert move_calls(addon) == []
    move_request(addon)
    assert move_calls(addon) == [[5, 7, 1, 3]]


def test_stack_merge_does_not_change_unrelated_partial_stacks(move_addon):
    addon = move_addon
    addon.execute("""
        package.loaded.resources.items[3]={en='Pebbles', stack=12}
        bags[7][1], bags[7][2] = {id=3,count=1,status=0}, {id=3,count=2,status=0}
        bags[7].count=3
    """)
    move_request(addon)
    addon.execute("submit(5,7,1,8); frame(.25); frame(.25)")
    assert move_calls(addon) == [[5, 7, 1, 3]]
    assert move_packets(addon)[-1]["status"] == "merge_unconfirmed"


def test_addon_result_reaches_verified_bridge_without_touching_snapshot_order(move_addon, qtbot):
    from tests.conftest import register_for_disposal
    from vanadiel_nexus.bridge.udp import GameBridge

    addon = move_addon
    bridge = register_for_disposal(GameBridge(listen_port=0))
    requests = []
    bridge._send_port = lambda message, port: requests.append(message)
    results = []
    bridge.move_message.connect(results.append)

    def deliver():
        for _, raw in addon.globals().sent.items():
            bridge._handle_datagram(raw.encode())

    addon.execute("sent={}; events.load()")
    deliver()
    assert requests
    addon.execute("sent={}")
    send_move_request(addon, requests[-1])
    deliver()
    assert bridge.state["move_protocol"] == 1
    session = bridge._sessions[addon.globals().move_session]
    previous = session._published_update_seq

    addon.execute("sent={}; bags[7].max=1; events['addon command']('move', '5', '7', '1', '3'); frame(.25)")
    result = move_packets(addon)[-1]
    for override in ({"server": 29}, {"challenge": "stale"}, {"listen_port": 5018}):
        bridge._handle_datagram(json.dumps(result | override).encode())
    assert not results
    deliver()
    updates = results.copy()
    assert [update['type'] for update in updates] == ['MOVE_PROGRESS', 'MOVE_RESULT']
    assert updates[-1] == result
    bridge._handle_datagram(json.dumps(updates[0]).encode())
    assert results == updates
    assert session._published_update_seq == previous



def test_mog_access_changes_without_scanning_and_move_help_stays_hidden(move_addon):
    addon = move_addon
    addon.execute("""
        sent = {}
        mog_enabled = false
        windower.ffxi.get_bag_info = function(id)
            return {max=bags[id].max, count=bags[id].count, enabled=id == 4 and mog_enabled}
        end
        events.load()
    """)
    _, state = decode_sent(addon)
    assert state["mog_house_bags_open"] is False
    assert state["move_capacity"]["5"]["free"] == 79
    assert next(item for item in state["inventory"] if item["bag"] == "Mog Satchel")["move_copy"] == "-"
    for enabled in (True, False):
        addon.globals().mog_enabled = enabled
        addon.execute("sent={}; reads={}; frame(.3)")
        state, = move_packets(addon, "STATE_UPDATE")
        assert state["state"]["mog_house_bags_open"] is enabled
        assert state["state"]["snapshot_complete"] is False
        assert not list(addon.globals().reads.items())
    addon.execute("""
        windower.add_to_chat = function(_, text) help = text end
        events['addon command']('help')
    """)
    assert "//vn move" not in addon.globals().help


def test_fallback_from_inventory_puts_straight_into_the_target(move_addon):
    addon = move_addon
    addon.execute("windower.ffxi.move_item=nil; bags[0][2], bags[0].count = {id=1, count=6, status=0}, 1")
    move_request(addon, args="1|0|7|3|-")
    assert move_calls(addon) == [[0, 7, 2, 3]]
    addon.execute("submit(0,7,2,9); frame(.25); frame(.25)")
    assert move_packets(addon, "MOVE_PROGRESS")[-1]["status"] in ("arrived", "merging")
    assert move_calls(addon)[-1] == [7]


@pytest.fixture
def field_addon(move_addon):
    move_addon.execute("""
        local resources = package.loaded.resources.items
        resources[1].en, resources[1].category = 'Echo Drops', 'Usable'
        resources[2].en, resources[2].category, resources[2].slots = 'Warp Ring', 'Armor', {left_ring=true}
        resources[3] = {en='Sword', category='Weapon', stack=1, slots={main=true}}
        bags[7][4].count = 8
        commands, chat, gear_uses = {}, {}, {}
        windower.add_to_chat = function(_, message) chat[#chat+1] = message end
        windower.send_command = function(command)
            commands[#commands+1] = command
            local input = command:sub(7)
            -- Replay through outgoing text before a GearSwap-style inventory lookup.
            replay_blocked = events['outgoing text'](input, input, false)
            if not replay_blocked and bags[0][2] and bags[0][2].id == 1 then
                gear_uses[#gear_uses+1] = input
            end
        end
    """)
    return move_addon


def field_command(addon, command='/item "Echo Drops" <me>'):
    return addon.globals().events['outgoing text'](command, command, False)


def send_field_settings(addon, enabled=1, put_back=1, challenge='a' * 32):
    send_move_request(addon, f"FIELD_ITEMS|{addon.globals().move_session}|{challenge}|{enabled}|{put_back}")


def observe_field_pull(addon):
    addon.execute("""
        local count = calls[1][4]
        bags[5][1], bags[5].count = nil, bags[5].count - 1
        bags[0][2], bags[0].count = {id=1, count=count, status=0}, 1
        frame(.15)
        frame(.15)
    """)


@pytest.mark.parametrize('command', ['/item "Echo Drops" <me>', '/i Echo Drops <stpc>', "/item 'Echo Drops' <t>"])
def test_field_pull_use_return_and_merge(field_addon, command):
    addon = field_addon
    addon.execute("""
        windower.ffxi.move_item = nil
        bags[5][1].count = 3
        bags[5][3], bags[5].count = {id=1, count=6, status=0}, 2
        bags[6][1], bags[6].count = {id=1, count=4, status=0}, 1
    """)
    assert field_command(addon, command) is True
    addon.execute('frame(.1)')
    assert move_calls(addon) == [[5, 0, 1, 3]]
    assert not list(addon.globals().commands.values())
    observe_field_pull(addon)
    assert list(addon.globals().commands.values()) == ['input ' + command]
    assert list(addon.globals().gear_uses.values()) == [command]
    assert addon.globals().replay_blocked is None
    addon.execute("bags[0][2].count = 2; frame(.6)")
    assert move_calls(addon)[-1] == [0, 5, 2, 2]
    addon.execute("""
        bags[0][2], bags[0].count = nil, 0
        bags[5][1], bags[5].count = {id=1, count=2, status=0}, 2
        frame(.15)
        frame(.6)
    """)
    assert move_calls(addon)[-1] == [5]
    addon.execute('bags[5][1], bags[5][3].count, bags[5].count = nil, 8, 1; frame(.2); frame(.2)')
    assert not list(addon.globals().chat.values())
    assert len(move_calls(addon)) == 3
    assert len(addon.globals().commands) == 1


def test_carried_field_item_is_untouched(field_addon):
    field_addon.execute('bags[0][2], bags[0].count = {id=1, count=1, status=0}, 1')
    assert field_command(field_addon) is None
    field_addon.execute('frame(.6)')
    assert not move_calls(field_addon)


@pytest.mark.parametrize("name,item_id", [("Warp Ring", 2), ("Sword", 3), ("Missing item", 4)])
def test_field_excludes_gear_and_missing_items(field_addon, name, item_id):
    if item_id != 4:
        field_addon.execute(f'bags[5][2], bags[5].count = {{id={item_id}, count=1, status=0}}, 2')
    assert field_command(field_addon, f'/item "{name}" <me>') is None
    field_addon.execute('frame(.6)')
    assert not move_calls(field_addon)


def test_inventory_full_blocks_field_item(field_addon):
    field_addon.execute('bags[0][2], bags[0].count, bags[0].max = {id=2, count=1, status=0}, 1, 1')
    assert field_command(field_addon) is True
    assert list(field_addon.globals().chat.values()) == [
        '[VanadielNexus] Inventory is full: free one slot to use Echo Drops from your Satchel.'
    ]
    field_addon.execute('frame(.6)')
    assert not move_calls(field_addon)
    assert not len(field_addon.globals().commands)


@pytest.mark.parametrize('interrupt', [
    """events['incoming chunk'](0x00A, string.char(0,0,10,0))""",
    """events['zone change']()""",
    """events.logout()""",
    """windower.ffxi.get_player = function() return {name='Bob'} end""",
])
def test_field_interrupt_leaves_arrival_in_inventory(field_addon, interrupt):
    assert field_command(field_addon) is True
    field_addon.execute('frame(.2); ' + interrupt)
    observe_field_pull(field_addon)
    field_addon.execute('frame(30)')
    assert move_calls(field_addon) == [[5, 0, 1, 6]]
    assert not len(field_addon.globals().commands)
    assert field_addon.globals().bags[0][2].count == 6


def test_field_is_blocked_during_a_bag_move(field_addon):
    move_request(field_addon)
    assert field_command(field_addon) is True
    assert list(field_addon.globals().chat.values()) == ['[VanadielNexus] Wait for your bag moves to finish.']
    assert move_calls(field_addon) == [[5, 7, 1, 3]]


def test_field_setting_persists_across_reload(field_addon, tmp_path):
    send_field_settings(field_addon, enabled=0, challenge='b' * 32)
    assert not (tmp_path / 'data/field-items.txt').exists()
    send_field_settings(field_addon, enabled=0)
    assert (tmp_path / 'data/field-items.txt').read_text().strip() == '01'
    assert field_command(field_addon) is None
    reloaded = _load_addon(port=5555, addon_path=tmp_path.as_posix() + "/")
    reloaded.execute("""
        package.loaded.resources.items[1].category = 'Usable'
        bags[0][1] = nil
        bags[5][1] = {id=1, count=2, status=0}
        windower.ffxi.get_bag_info = function(id)
            return {max=80, count=id == 5 and 1 or 0, enabled=true}
        end
    """)
    assert field_command(reloaded, '/item Ore <me>') is None


def test_leftovers_setting_off_keeps_arrival(field_addon):
    send_field_settings(field_addon, put_back=0)
    assert field_command(field_addon) is True
    field_addon.execute('frame(.2)')
    observe_field_pull(field_addon)
    field_addon.execute('bags[0][2].count = 5; frame(1); frame(15)')
    assert len(move_calls(field_addon)) == 1
    assert field_addon.globals().bags[0][2].count == 5


@pytest.fixture
def shadow_addon(field_addon):
    field_addon.execute("""
        windower.ffxi.move_item = nil
        local resources = package.loaded.resources.items
        resources[1179] = {en='Shihei', category='General', stack=99}
        resources[2972] = {en='Shikanofuda', category='General', stack=99}
        bags[5][1] = {id=2972, count=6, status=0}
        bags[5][3], bags[5].count = {id=1179, count=10, status=0}, 2
    """)
    return field_addon


@pytest.mark.parametrize('command', ['/ma "Utsusemi: Ni" <me>', '/magic Utsusemi: Ichi <me>', '/nin "Utsusemi: San" <me>'])
def test_utsusemi_pulls_shihei_first_and_keeps_it(shadow_addon, command):
    # Owner, 2026-12-20: ninja tools in the Satchel were never used for shadows.
    addon = shadow_addon
    assert field_command(addon, command) is True
    addon.execute('frame(.1)')
    assert move_calls(addon) == [[5, 0, 3, 10]]
    addon.execute("""
        bags[5][3], bags[5].count = nil, 1
        bags[0][2], bags[0].count = {id=1179, count=10, status=0}, 1
        frame(.15)
        frame(.15)
    """)
    assert list(addon.globals().commands.values()) == ['input ' + command]
    assert addon.globals().replay_blocked is None
    addon.execute('bags[0][2].count = 9; frame(1); frame(15)')
    assert len(move_calls(addon)) == 1
    assert addon.globals().bags[0][2].count == 9
    assert not list(addon.globals().chat.values())


def test_utsusemi_falls_back_to_shikanofuda(shadow_addon):
    shadow_addon.execute('bags[5][3], bags[5].count = nil, 1')
    assert field_command(shadow_addon, '/ma "Utsusemi: Ni" <me>') is True
    shadow_addon.execute('frame(.1)')
    assert move_calls(shadow_addon) == [[5, 0, 1, 6]]


@pytest.fixture
def toolbag_addon(shadow_addon):
    shadow_addon.execute("""
        local resources = package.loaded.resources.items
        resources[5314] = {en='Toolbag (Shihe)', category='Usable', stack=12, cast_time=1}
        resources[5868] = {en='Toolbag (Shika)', category='Usable', stack=12, cast_time=1}
        bags[5][1], bags[5][3] = nil, nil
        bags[5][4], bags[5][5], bags[5].count = {id=5868, count=4, status=0}, {id=5314, count=3, status=0}, 2
    """)
    return shadow_addon


def test_utsusemi_opens_a_toolbag_returns_it_and_then_casts(toolbag_addon):
    # Owner, 2026-12-20: with no loose tools, open a toolbag, put the toolbag stack back, keep the tools.
    addon = toolbag_addon
    command = '/ma "Utsusemi: Ni" <me>'
    assert field_command(addon, command) is True
    addon.execute('frame(.1)')
    assert move_calls(addon) == [[5, 0, 5, 3]]
    addon.execute("""
        bags[5][5], bags[5].count = nil, 1
        bags[0][2], bags[0].count = {id=5314, count=3, status=0}, 1
        frame(.15)
        frame(.15)
    """)
    assert list(addon.globals().commands.values()) == ['input /item "Toolbag (Shihe)" <me>']
    assert addon.globals().replay_blocked is None
    addon.execute("""
        bags[0][2].count = 2
        bags[0][3], bags[0].count = {id=1179, count=99, status=0}, 2
        frame(.6)
    """)
    assert move_calls(addon)[-1] == [0, 5, 2, 2]
    assert len(addon.globals().commands) == 1
    addon.execute("""
        bags[0][2], bags[0].count = nil, 1
        bags[5][5], bags[5].count = {id=5314, count=2, status=0}, 2
        frame(.2)
        frame(.6)
        frame(.2)
        frame(2)
    """)
    assert list(addon.globals().commands.values())[-1] == 'input ' + command
    assert addon.globals().replay_blocked is None
    assert len(addon.globals().commands) == 2
    assert addon.globals().bags[0][3].count == 99
    assert not list(addon.globals().chat.values())


def test_utsusemi_opens_a_carried_toolbag_without_moving_it(toolbag_addon):
    addon = toolbag_addon
    addon.execute('bags[0][2], bags[0].count = {id=5868, count=1, status=0}, 1')
    assert field_command(addon, '/ma "Utsusemi: Ichi" <me>') is True
    addon.execute('frame(.1)')
    assert list(addon.globals().commands.values()) == ['input /item "Toolbag (Shika)" <me>']
    addon.execute("""
        bags[0][2] = nil
        bags[0][3] = {id=2972, count=99, status=0}
        frame(.2)
        frame(2)
    """)
    assert not move_calls(addon)
    assert list(addon.globals().commands.values())[-1] == 'input /ma "Utsusemi: Ichi" <me>'


def test_toolbag_needs_two_free_slots(toolbag_addon):
    toolbag_addon.execute('bags[0][2], bags[0].count, bags[0].max = {id=2, count=1, status=0}, 1, 2')
    assert field_command(toolbag_addon, '/ma "Utsusemi: Ni" <me>') is True
    assert list(toolbag_addon.globals().chat.values()) == [
        '[VanadielNexus] Inventory is full: free two slots to use Toolbag (Shihe) from your Satchel.'
    ]
    toolbag_addon.execute('frame(.6)')
    assert not move_calls(toolbag_addon)


def test_loose_tools_win_over_a_toolbag(toolbag_addon):
    toolbag_addon.execute('bags[6][1], bags[6].count = {id=2972, count=5, status=0}, 1')
    assert field_command(toolbag_addon, '/ma "Utsusemi: Ni" <me>') is True
    toolbag_addon.execute('frame(.1)')
    assert move_calls(toolbag_addon) == [[6, 0, 1, 5]]


@pytest.mark.parametrize('setup,command', [
    ('bags[0][2], bags[0].count = {id=2972, count=1, status=0}, 1', '/ma "Utsusemi: Ni" <me>'),
    ('', '/ma "Katon: Ni" <t>'),
    ('', '/ma "Cure IV" <me>'),
])
def test_shadow_tools_left_alone(shadow_addon, setup, command):
    shadow_addon.execute(setup)
    assert field_command(shadow_addon, command) is None
    shadow_addon.execute('frame(.6)')
    assert not move_calls(shadow_addon)


def test_field_timeout_returns_unused_stack(field_addon):
    assert field_command(field_addon) is True
    field_addon.execute('frame(.2)')
    observe_field_pull(field_addon)
    field_addon.execute('frame(15)')
    assert move_calls(field_addon)[-1] == [0, 5, 2, 6]
    field_addon.execute("""
        bags[0][2], bags[0].count = nil, 0
        bags[5][1], bags[5].count = {id=1, count=6, status=0}, 1
        frame(.2)
        frame(.6)
        frame(.2)
    """)
    assert list(field_addon.globals().chat.values()) == ['[VanadielNexus] Could not confirm use of Echo Drops.']


@pytest.mark.parametrize(("fields", "sub", "level"), [
    ("", "", 0),
    (", sub_job='NON', sub_job_level=49", "", 0),
    (", sub_job='RDM', sub_job_level=25", "RDM", 25),
])
def test_player_state_reports_the_actual_subjob(addon, fields, sub, level):
    addon.execute("windower.ffxi.get_player = function() return {name='Alice', main_job='WHM'"
                  + fields + "} end; events['load']()")
    _, state = decode_sent(addon)
    assert (state['main_job'], state['sub_job'], state['sub_job_lvl']) == ('WHM', sub, level)


# I25: a move cut off by a zone left a stale Windower slot, so one cape showed in two bags.
def item_update(bag, index, item_id, count=1, sequence=20):
    body = count.to_bytes(4, 'little') + bytes(4) + item_id.to_bytes(2, 'little') + bytes([bag, index, 0]) + bytes(27)
    return bytes([0x20, 0, sequence % 256, sequence // 256]) + body


def zone_load(addon, updates, finished=True):
    chunk = addon.globals().events['incoming chunk']
    chunk(0x00A, bytes([0x0A, 0, 10, 0]))
    for bag, index, item_id, count in updates:
        chunk(0x020, item_update(bag, index, item_id, count))
    chunk(0x01D, bytes([0x1D, 0, 21, 0, 1 if finished else 0, 18, 0, 0]))
    addon.execute('sent={}')
    chunk(0x037, bytes([0x37, 0, 22, 0]))


def satchel_ghost(addon):
    # Real Sword in Wardrobe slot 2, real Ore in Satchel slot 1, stale Sword in Satchel slot 3.
    addon.execute('bags[5][1] = {id=1, count=5}; bags[5][3] = {id=2, count=1}')


def listed(addon):
    return sorted((item['bag'], item['name']) for item in decode_sent(addon)[1]['inventory'])


def test_zone_load_hides_a_slot_the_server_never_sent(addon):
    satchel_ghost(addon)
    zone_load(addon, [(0, 1, 1, 2), (8, 2, 2, 1), (5, 1, 1, 5)])
    assert decode_sent(addon)[1]['snapshot_complete'] is True
    assert listed(addon) == [('Inventory', 'Ore'), ('Mog Satchel', 'Ore'), ('Wardrobe 1', 'Sword')]


def test_stale_slot_stays_until_a_full_zone_load(addon):
    satchel_ghost(addon)
    addon.execute('sent={}; events["addon command"]("scan")')
    assert ('Mog Satchel', 'Sword') in listed(addon)
    zone_load(addon, [(0, 1, 1, 2), (8, 2, 2, 1), (5, 1, 1, 5)], finished=False)
    assert ('Mog Satchel', 'Sword') in listed(addon)


def test_unsent_slot_stays_when_the_server_has_no_other_copy(addon):
    satchel_ghost(addon)
    zone_load(addon, [(0, 1, 1, 2), (5, 1, 1, 5)])
    assert ('Mog Satchel', 'Sword') in listed(addon)
    assert ('Wardrobe 1', 'Sword') in listed(addon)


def test_bag_the_server_did_not_send_is_left_alone(addon):
    addon.execute('bags[5][3] = {id=2, count=1}')
    zone_load(addon, [(0, 1, 1, 2), (8, 2, 2, 1)])
    assert ('Mog Satchel', 'Sword') in listed(addon)


def test_emptied_slot_packet_counts_as_never_sent(addon):
    satchel_ghost(addon)
    zone_load(addon, [(0, 1, 1, 2), (8, 2, 2, 1), (5, 1, 1, 5), (5, 3, 2, 1)])
    assert ('Mog Satchel', 'Sword') in listed(addon)
    quantity = (0).to_bytes(4, 'little') + bytes([5, 3, 0, 0])
    addon.globals().events['incoming chunk'](0x01E, bytes([0x1E, 0, 30, 0]) + quantity)
    addon.execute('sent={}; events["addon command"]("scan")')
    assert ('Mog Satchel', 'Sword') not in listed(addon)


def test_move_skips_the_stale_copy(move_addon):
    addon = move_addon
    addon.execute("""
        bags[5][2]={id=2,count=1,status=0,extdata=string.rep('a',24)}
        bags[5][3]={id=2,count=1,status=0,extdata=string.rep('a',24)}
        bags[5].count=3
    """)
    zone_load(addon, [(5, 1, 1, 6), (7, 4, 1, 5), (5, 3, 2, 1)])
    move_request(addon, args=f"2|5|7|1|{'61' * 24}")
    assert move_calls(addon) == [[5, 7, 3, 1]]
    addon.execute("""
        bags[7][8], bags[7].count = bags[5][3], bags[7].count + 1
        bags[5][3], bags[5].count = nil, bags[5].count - 1
        frame(.25); frame(.25); frame(.25)
    """)
    assert move_packets(addon)[-1]["status"] == "moved"


# I24: right after a zone, an unconfirmed move says the bags are still loading.
def test_unconfirmed_move_right_after_zone_says_bags_are_loading(move_addon):
    zone_load(move_addon, [(5, 1, 1, 6), (7, 4, 1, 5)])
    move_request(move_addon)
    move_addon.execute("frame(5.1)")
    result = move_packets(move_addon)[-1]
    assert result["status"] == "unconfirmed"
    assert result["message"] == "Your bags are still loading after the zone. Try again in a moment."


def test_unconfirmed_move_later_keeps_the_check_your_bags_line(move_addon):
    zone_load(move_addon, [(5, 1, 1, 6), (7, 4, 1, 5)])
    move_addon.execute("frame(9)")
    move_request(move_addon)
    move_addon.execute("frame(5.1)")
    assert "did not confirm the transfer" in move_packets(move_addon)[-1]["message"]
