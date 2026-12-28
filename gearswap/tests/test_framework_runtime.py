import json
import re
import shutil
import struct
import time
from pathlib import Path

import pytest
from lupa.lua51 import LuaRuntime as Lua51Runtime


FRAMEWORK = Path(__file__).resolve().parents[1]
PAYLOAD = FRAMEWORK / 'PlayerSystem'
FIXTURE = FRAMEWORK / 'tests' / 'fixtures' / 'rdm_slice1'


# Restrict the entry environment to GearSwap's relevant globals. In particular,
# native require is on gearswap and the user environment exposes dofile.
# Windower 4's Lua has no ffi module (live check 2026-11-11), so the harness
# removes it before anything loads: a payload that needs it fails here too.
HOST = b"""
package.loaded.ffi=nil
package.preload.ffi=nil
assert(not pcall(require,'ffi'),'harness must run without ffi, like Windower 4')
local root, sources, use_windows, overlay_folder, job, job_id = ...
local host={
    time=0, swaps={}, messages={}, chat_rows={}, colours={}, events={}, event_id=0, sent={}, injected={}, live={}, cancels=0,
    sources=sources,
    player={name='Fictionalred',main_job_id=job_id,main_job_level=99,status=0,sub_job='NIN',sub_job_id=13},
    info={server=123,day=0,weather=0},
}
local function add_item(items,name,slot)
    items[#items+1]={en=name,slots={[slot]=true},jobs={[5]=true},level=99}
end
local items={}
add_item(items,'Fableweave Coat',5)
add_item(items,'Dayglass Sash',10)
add_item(items,'Stillwind Hood',4)
add_item(items,'Swiftspell Hood',4)
add_item(items,'Mendercloth Hood',4)
add_item(items,'Menderglass Chain',9)
add_item(items,'Stillwind Sash',10)
add_item(items,'Fableblade',0)
add_item(items,'Menderglass Ring',13)
add_item(items,'Stillwind Ring',14)
local env={
    lua_base_path=root..'/', dofile=dofile, empty={}, bit=require('bit'),
    gearswap={require=require,res={items=items,bags={{en='Wardrobe 2',equippable=true}},
        days={[0]={element=0},[6]={element=6}},weather={[0]={element=0},[16]={element=6},[18]={element=7}}}},
    player={status='Idle',equipment={}},world={},buffactive={},
    equip=function(gear) host.swaps[#host.swaps+1]=gear end,
    midaction=function() return host.busy==true end,
    cancel_spell=function() host.cancels=host.cancels+1 end,
}
env.windower={
    ffxi={
        get_player=function() return host.player end,
        get_info=function() return host.info end,
        get_items=function() return host.inventory end,
        get_mob_by_target=function(target)
            if target=='t' then
                host.target_reads=(host.target_reads or 0)+1
                return host.target
            end
        end,
        get_abilities=function()
            host.ability_reads=(host.ability_reads or 0)+1
            return {weapon_skills=host.weapon_skills}
        end,
    },
    add_to_chat=function(colour,text)
        -- What the game gets, row by row; messages joins a split line's later rows ("  ...") back on.
        host.chat_rows[#host.chat_rows+1]={text=text,colour=colour}
        text=text:gsub('[\\30\\31].','')   -- messages holds the words; chat_rows keeps the colour codes
        if text:sub(1,2)=='  ' and #host.messages>0 then
            host.messages[#host.messages]=host.messages[#host.messages]..text:sub(2)
            return
        end
        host.messages[#host.messages+1]=text
        host.colours[#host.messages]=colour
    end,
    raw_register_event=function(name,fn)
        if host.fail_event==name then error('observer registration failed') end
        host.event_id=host.event_id+1
        host.events[name]={id=host.event_id,fn=setfenv(fn,env)}
        return host.event_id
    end,
    unregister_event=function(id)
        for name,event in pairs(host.events) do
            if event.id==id then
                host.events[name]=nil
                if host.fail_dispose==name then error('observer removal failed') end
                return
            end
        end
        error('duplicate observer removal')
    end,
    send_command=function(command) host.sent[#host.sent+1]=command end,
    packets={inject_outgoing=function(id,data)
        host.injected[#host.injected+1]={id=id,buff=data:byte(5)+256*data:byte(6),len=#data}
    end},
}
env._G=env
if not use_windows then
    env.services={
        now=function() return host.time end,
        overlay_folder=overlay_folder,
        overlay_root=overlay_folder and (overlay_folder.."/nexus_overlay/"),
        publish_live=function(state) host.live[#host.live+1]=state end,
        read_profile=function(profile_id,name,limit)
            assert(profile_id=='rdm_slice1' and limit==2097152)
            if host.on_read then host.on_read(name) end
            if host.read_failure and host.read_failure.name==name then
                return nil,host.read_failure
            end
            return sources[name]
        end,
    }
end
local entry_source=[[
local data_root = lua_base_path .. 'data'
local bootstrap = dofile(data_root .. '/PlayerSystem/core/bootstrap.lua')
return bootstrap.install(_G, data_root, {
    profile_id = 'rdm_slice1', character = 'Fictionalred', server = 123, job = '%s',
})
]]
entry_source=entry_source:format(job)
if not use_windows then entry_source=entry_source:gsub('}%)%s*$', '}, services)') end
local entry=assert(loadstring(entry_source))
host.session=setfenv(entry,env)()
host.env=env
return host
"""


@pytest.fixture
def create_host(lua, sources, tmp_path):
    data = tmp_path / 'data'
    shutil.copytree(PAYLOAD, data / 'PlayerSystem')

    def create(use_windows=False, overlay_folder=None, job=b'RDM', job_id=5, character=b'Fictionalred'):
        if use_windows:
            profile = data / 'PlayerProfiles' / 'rdm_slice1'
            (profile / '.live').mkdir(parents=True, exist_ok=True)
            for filename, source in sources.items():
                target = profile / filename.decode()
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source)
        profile_sources = sources
        if character != b'Fictionalred':
            profile_sources = {**sources, b'Profile.lua': sources[b'Profile.lua'].replace(b'Fictionalred', character)}
        return lua.execute(HOST.replace(b'Fictionalred', character), tmp_path.as_posix().encode(),
                           lua.table_from(profile_sources), use_windows, overlay_folder, job, job_id)

    return create


def spell(lua, action=b'Magic', spell_id=4):
    return lua.table_from({b'action_type': action, b'id': spell_id, b'name': b'localized display'})


def fire(host, event, *args):
    host[b'events'][event][b'fn'](*args)


def latest_live(host):
    return host[b'live'][len(host[b'live'])]


def request_apply(host, number, revision, sub=13):
    nonce = latest_live(host)[b'session_nonce']
    host[b'env'][b'self_command'](b'ps apply %s %d %d %s' % (nonce, number, sub, revision))


def runtime_revision(lua, host):
    reader = lua.execute((PAYLOAD / 'core' / 'managed_data.lua').read_bytes())
    return reader[b'revision'](host[b'sources'], b'RDM')


def extend_sets(host, definitions):
    sources = host[b'sources']
    sources[b'Sets/RDM.lua'] = sources[b'Sets/RDM.lua'].replace(
        b'definitions = {', b'definitions = {' + definitions, 1)


def test_mode_weapon_and_lock_changes_say_what_changed_in_chat(lua, create_host):
    # the owner, 2026-12-05: the old job files said mode changes in chat; the framework now does too.
    host = create_host()
    extend_sets(host, b"""
        defensive={path={'idle','Defensive'},slots={head='Stillwind Hood'}},
        accuracy={path={'midcast','Cure','MagicAccuracy'},slots={head='Swiftspell Hood'}},
        weapon={path={'weapons','Sword'},slots={main='Fableblade'}},
        """)
    env, messages, colours = host[b'env'], host[b'messages'], host[b'colours']
    env[b'get_sets']()

    def said(command):
        start = len(messages)
        env[b'self_command'](command)
        lines = [messages[i] for i in range(start + 1, len(messages) + 1)]
        assert all(colours[i] == 207 for i in range(start + 1, len(messages) + 1))
        return [line.split(b'] ', 1)[1] for line in lines]

    # the owner, 2026-12-06: plain English, not the names used inside the set files.
    assert said(b'ps mode casting magicaccuracy') == [b'Casting gear: Magic Accuracy.']
    assert said(b'ps mode casting magicaccuracy') == []          # nothing changed, nothing said
    # the owner, 2026-12-06: one weapon lock. Picking a set locks it on; Weapon Lock or Default unlocks.
    picked = [b'Weapon Set: Sword (Fableblade), locked on. Weapon Lock or the Default step unlocks it.']
    default = [b'Weapon Set: Default (your sets choose your weapons).']
    rows_before = len(host[b'chat_rows'])
    assert said(b'ps weapon Sword') == picked
    # S80: the picked name is green; codes take no room when a long line is split, and never run past a row.
    rows = [row[b'text'] for key, row in host[b'chat_rows'].items() if key > rows_before]
    assert len(rows) == 2 and b'Weapon Set: \x1e\x02Sword\x1e\x01 (' in rows[0]
    for row in rows:
        assert row.count(b'\x1e\x02') == row.count(b'\x1e\x01')
        assert len(row.replace(b'\x1e\x02', b'').replace(b'\x1e\x01', b'')) <= 96
    assert said(b'ps lock weapon') == default                     # second press removes the lock
    assert said(b'ps lock weapon') == [b'Weapons locked: your sets will not change the weapons you are holding '
                                       b'until you press Weapon Lock again.']
    assert said(b'ps lock weapon') == default
    assert said(b'ps lock defense') == [b'Defense locked: staying in your idle defensive set until you unlock it.']
    assert said(b'ps lock defense') == [b'Defense unlocked: your normal sets are back.']
    assert said(b'ps cycle weapon') == picked                     # Default -> Sword
    assert said(b'ps weapon next') == default                     # the G13 "Next Weapon Set" action cycles too
    assert said(b'ps weapon default') == []                       # already on Default: nothing changed
    start = len(messages)
    env[b'self_command'](b'ps mode casting Nonsense')
    assert colours[len(messages)] == 123 and len(messages) == start + 1   # a refusal still says only why


def test_route_variant_overlays_locks_and_native_disables(lua, create_host):
    host = create_host()
    extend_sets(host, b"""
        defensive={path={'idle','Defensive'},slots={head='Stillwind Hood',waist='Stillwind Sash'}},
        crisis={path={'engaged','Defensive'},slots={head='Swiftspell Hood',waist='Stillwind Sash'}},
        doom={path={'utility','Doom'},slots={head='Mendercloth Hood',waist={ref='lightSash'}}},
        accuracy={path={'midcast','Cure','MagicAccuracy'},slots={head='Swiftspell Hood'}},
        weapon={path={'weapons','Sword'},slots={main='Fableblade'}},
        """)
    env, swaps = host[b'env'], host[b'swaps']
    env[b'get_sets']()
    env[b'self_command'](b'ps mode casting magicaccuracy')
    host[b'info'][b'day'] = 6
    env[b'midcast'](spell(lua))
    assert swaps[len(swaps)][b'head'] == b'Swiftspell Hood'
    assert swaps[len(swaps)][b'waist'][b'name'] == b'Dayglass Sash'
    assert swaps[len(swaps)][b'body'][b'name'] == b'Fableweave Coat'   # base midcast.Cure fills what the mode set leaves out (1.2.21)
    env[b'aftercast'](spell(lua))
    env[b'self_command'](b'ps weapon Sword')
    env[b'self_command'](b'ps lock weapon')
    env[b'self_command'](b'ps lock defense')
    host[b'info'][b'day'] = 6
    env[b'midcast'](spell(lua))
    gear = swaps[len(swaps)]
    assert gear[b'head'] == b'Stillwind Hood' and gear[b'main'] is None
    assert gear[b'waist'] == b'Stillwind Sash' and gear[b'body'][b'name'] == b'Fableweave Coat'
    env[b'gearswap'][b'slot_map'] = lua.table_from({b'waist': 10})
    env[b'gearswap'][b'disable_table'] = lua.table_from({10: True})
    host[b'busy'] = True
    env[b'buffactive'][15] = True
    env[b'buff_change'](b'doom', True)
    gear = swaps[len(swaps)]
    assert gear[b'head'] == b'Mendercloth Hood' and gear[b'waist'] is None
    env[b'buffactive'][15] = None
    env[b'buff_change'](b'doom', False)
    host[b'player'][b'status'] = 1
    env[b'buffactive'][28] = True
    env[b'buff_change'](b'terror', True)
    assert swaps[len(swaps)][b'head'] == b'Swiftspell Hood'
    env[b'self_command'](b'ps weapon Sword')
    assert swaps[len(swaps)][b'main'] == b'Fableblade'
    env[b'midcast'](spell(lua))
    assert swaps[len(swaps)][b'main'] is None


def test_ammo_guard_and_action_scoped_buff_cancel(lua, create_host):
    host = create_host()
    extend_sets(host, b"rangeSet={path={'midcast','RA'},slots={ammo='Animikii Bullet'}},")
    add_resource(lua, host, b'Animikii Bullet', 3, 5)
    env = host[b'env']
    env[b'get_sets']()
    env[b'player'][b'equipment'][b'ammo'] = b'Animikii Bullet'
    env[b'precast'](lua.table_from({b'action_type': b'Ranged Attack'}))
    env[b'precast'](lua.table_from({b'type': b'WeaponSkill', b'skill': 26, b'english': b'Last Stand'}))
    env[b'precast'](lua.table_from({b'type': b'WeaponSkill', b'skill': 3, b'english': b'Savage Blade'}))
    assert host[b'cancels'] == 2
    env[b'player'][b'equipment'][b'ammo'] = None
    env[b'precast'](lua.table_from({b'action_type': b'Ranged Attack'}))
    assert host[b'cancels'] == 3
    env[b'buffactive'][71] = True
    env[b'buffactive'][445] = True
    env[b'precast'](lua.table_from({b'english': b'Spectral Jig'}))
    env[b'precast'](lua.table_from({b'english': b'Utsusemi: Ichi'}))
    injected = [(row[b'id'], row[b'buff'], row[b'len']) for row in host[b'injected'].values()]
    assert injected == [(0x0F1, 71, 8)]
    env[b'midcast'](lua.table_from({b'english': b'Utsusemi: Ichi'}))
    env[b'midcast'](lua.table_from({b'english': b'Utsusemi: San'}))
    injected = [(row[b'id'], row[b'buff'], row[b'len']) for row in host[b'injected'].values()]
    assert injected == [(0x0F1, 71, 8), (0x0F1, 445, 8)]
    assert not list(host[b'sent'])


def test_buff_cancel_warns_once_without_packets_and_respects_disable(lua, sources, create_host):
    host = create_host()
    env = host[b'env']
    env[b'get_sets']()
    env[b'windower'][b'packets'] = None
    env[b'buffactive'][71] = True
    env[b'precast'](lua.table_from({b'english': b'Spectral Jig'}))
    env[b'aftercast'](lua.table_from({b'english': b'Spectral Jig'}))
    env[b'precast'](lua.table_from({b'english': b'Spectral Jig'}))
    assert not list(host[b'injected'])
    assert list(host[b'messages'].values()) == [
        b'[PlayerSystem rdm_slice1/RDM] Buff cancellation requires Windower packet injection.'
    ]

    sources[b'Settings.lua'] = (
        b"return { schema = 1, kind = 'settings', shared = { protections = { buff_cancel = false } }, jobs = {} }"
    )
    disabled_host = create_host()
    disabled_env = disabled_host[b'env']
    disabled_env[b'get_sets']()
    disabled_env[b'buffactive'][71] = True
    disabled_env[b'buffactive'][445] = True
    disabled_env[b'precast'](lua.table_from({b'english': b'Spectral Jig'}))
    disabled_env[b'midcast'](lua.table_from({b'english': b'Utsusemi: Ichi'}))
    assert not list(disabled_host[b'injected'])
    assert not list(disabled_host[b'messages'])


def test_apply_now_ordering_digest_and_aftercast_activation(lua, create_host):
    host = create_host()
    env = host[b'env']
    env[b'get_sets']()
    original = latest_live(host)[b'active_revision']
    env[b'precast'](spell(lua))
    extend_sets(host, b"newSet={path={'utility','Doom'},slots={head='Swiftspell Hood'}},")
    revision = runtime_revision(lua, host)
    request_apply(host, 3, revision, sub=3)
    assert latest_live(host)[b'request'] is None
    request_apply(host, 1, original)
    assert latest_live(host)[b'request'][b'reason'] == b'files differ from the save'
    request_apply(host, 2, revision)
    assert latest_live(host)[b'request'][b'state'] == b'pending'
    request_apply(host, 1, original)
    request_apply(host, 2, revision)
    env[b'status_change'](b'Idle')
    assert latest_live(host)[b'active_revision'] == original
    swaps = len(host[b'swaps'])
    env[b'aftercast'](spell(lua))
    assert latest_live(host)[b'request'][b'state'] == b'active'
    assert latest_live(host)[b'active_revision'] == revision
    assert len(host[b'swaps']) == swaps + 1
    nonce = latest_live(host)[b'session_nonce']
    host[b'time'] = 2
    fire(host, b'prerender')
    assert latest_live(host)[b'heartbeat_at'] == 2
    env[b'file_unload']()
    env[b'get_sets']()
    assert latest_live(host)[b'session_nonce'] != nonce
    assert latest_live(host)[b'request'] is None


def test_apply_retry_prepares_in_timer_but_activates_in_gearswap_callback(lua, create_host):
    host = create_host()
    env = host[b'env']
    env[b'get_sets']()
    original = latest_live(host)[b'active_revision']
    extend_sets(host, b"newSet={path={'utility','Doom'},slots={head='Swiftspell Hood'}},")
    revision = runtime_revision(lua, host)
    host[b'read_failure'] = lua.table_from({
        b'name': b'Equipment.lua', b'message': b'cannot open Equipment.lua: Lua error 13', b'retryable': True,
    })
    request_apply(host, 1, revision)
    host[b'read_failure'] = None
    host[b'time'] = 0.5
    fire(host, b'prerender')
    assert latest_live(host)[b'active_revision'] == original
    assert len(host[b'swaps']) == 0
    command = host[b'sent'][1]
    assert command.startswith(b'gs c ps apply-ready ')
    env[b'self_command'](command.removeprefix(b'gs c '))
    assert latest_live(host)[b'active_revision'] == revision
    assert len(host[b'swaps']) == 1


def test_apply_rejects_missing_selected_set_without_disabling_session(lua, create_host):
    host = create_host()
    extend_sets(host, b"weapon={path={'weapons','Sword'},slots={main='Fableblade'}},")
    env = host[b'env']
    env[b'get_sets']()
    env[b'self_command'](b'ps weapon Sword')                     # a picked set is locked on by itself
    original = latest_live(host)[b'active_revision']
    raw = host[b'sources'][b'Sets/RDM.lua']
    host[b'sources'][b'Sets/RDM.lua'] = raw.replace(b"'weapons','Sword'", b"'weapons','Other'")
    request_apply(host, 1, runtime_revision(lua, host))
    assert latest_live(host)[b'request'][b'reason'] == b'selected Weapon Set is missing'
    assert latest_live(host)[b'active_revision'] == original
    assert host[b'session'][b'state'] == b'ready'
    env[b'self_command'](b'ps weapon Sword')
    assert host[b'swaps'][len(host[b'swaps'])][b'main'] == b'Fableblade'


def test_pending_apply_expires_without_aftercast_or_rejects_subjob_change(lua, create_host):
    host = create_host()
    env = host[b'env']
    env[b'get_sets']()
    original = latest_live(host)[b'active_revision']
    extend_sets(host, b"newSet={path={'utility','Doom'},slots={head='Swiftspell Hood'}},")
    revision = runtime_revision(lua, host)
    env[b'precast'](spell(lua))
    request_apply(host, 1, revision)
    host[b'player'][b'sub_job_id'] = 3
    host[b'player'][b'sub_job'] = b'WHM'
    env[b'sub_job_change']()
    assert latest_live(host)[b'request'][b'reason'] == b'job changed'
    request_apply(host, 2, revision, sub=3)
    host[b'time'] = 12
    fire(host, b'prerender')
    assert latest_live(host)[b'request'][b'reason'] == b'no safe moment'
    assert latest_live(host)[b'active_revision'] == original


def test_reactions_start_off_yield_to_manual_action_and_survive_refresh(lua, create_host):
    host = create_host()
    env = host[b'env']
    env[b'get_sets']()
    host[b'inventory'] = lua.table_from([lua.table_from({b'id': 4154, b'count': 2})])
    env[b'buffactive'][15] = True
    env[b'buff_change'](b'doom', True)
    host[b'time'] = 1
    fire(host, b'prerender')
    assert not list(host[b'sent'])
    env[b'self_command'](b'ps toggle reactions')
    env[b'precast'](spell(lua))
    host[b'time'] = 2
    fire(host, b'prerender')
    assert not list(host[b'sent'])
    env[b'aftercast'](spell(lua))
    request_apply(host, 1, runtime_revision(lua, host))
    host[b'time'] = 3
    fire(host, b'prerender')
    assert list(host[b'sent'].values()) == [b'input /item "Holy Water" <me>']
    env[b'file_unload']()
    env[b'get_sets']()
    env[b'buff_change'](b'doom', True)
    host[b'time'] = 4
    fire(host, b'prerender')
    assert len(host[b'sent']) == 1


def test_reaction_pauses_after_one_failed_retry(lua, create_host):
    host = create_host()
    env = host[b'env']
    env[b'get_sets']()
    host[b'inventory'] = lua.table_from([lua.table_from({b'id': 4155, b'count': 4})])
    env[b'buffactive'][4] = True
    env[b'self_command'](b'ps toggle reactions')
    remedy = lua.table_from({b'action_type': b'Item', b'id': 4155, b'interrupted': True})
    for timestamp in (1, 3):
        host[b'time'] = timestamp
        fire(host, b'prerender')
        env[b'precast'](remedy)
        env[b'aftercast'](remedy)
    host[b'time'] = 6
    fire(host, b'prerender')
    assert list(host[b'sent'].values()) == [b'input /item "Remedy" <me>'] * 2
    assert b'Remedy reaction paused' in host[b'messages'][len(host[b'messages'])]


SANGUINE_COMMAND = b'input /ws "Sanguine Blade" <t>'


def emergency_ws_settings(job, enabled=True, hpp=40):
    policy = f'enabled = {str(enabled).lower()}, hpp = {hpp}'
    return ("return {schema = 1, kind = 'settings', shared = {}, "
            f"jobs = {{{job} = {{features = {{emergency_hp_ws = {{{policy}}}}}}}}}}}").encode()


def sanguine_host(lua, create_host, enabled=True):
    host = create_host()
    host[b'player'][b'status'] = 1
    host[b'player'][b'vitals'] = lua.table_from({b'hp': 800, b'hpp': 40, b'tp': 1000})
    host[b'target'] = lua.table_from({b'id': 1234, b'spawn_type': 16, b'hpp': 80,
                                      b'distance': 16, b'model_size': 1})
    host[b'weapon_skills'] = lua.table_from([45, 47])
    if enabled:
        host[b'sources'][b'Settings.lua'] = emergency_ws_settings('RDM')
    return host


@pytest.mark.parametrize(('condition', 'fires'), [
    ('at threshold', True), ('below', True), ('above', False), ('off', False), ('999 TP', False),
    ('idle', False), ('dead', False), ('zero HP', False), ('no skill', False),
    ('no target', False), ('dead monster', False), ('friendly target', False), ('invalid target', False),
    ('out of range', False), ('small model', False), ('amnesia', False), ('sleep', False),
    ('stun', False), ('terror', False), ('petrification', False), ('charm', False), ('impairment', False),
    ('midaction', False), ('precast in progress', False),
])
def test_emergency_sanguine_checks_live_requirements(lua, create_host, condition, fires):
    host = sanguine_host(lua, create_host, condition != 'off')
    player, target, env = host[b'player'], host[b'target'], host[b'env']
    change = {
        'below': (player[b'vitals'], b'hpp', 36), 'above': (player[b'vitals'], b'hpp', 41),
        '999 TP': (player[b'vitals'], b'tp', 999), 'idle': (player, b'status', 0),
        'dead': (player, b'status', 2), 'zero HP': (player[b'vitals'], b'hp', 0),
        'no skill': (host, b'weapon_skills', lua.table_from([45])),
        'no target': (host, b'target', None), 'dead monster': (target, b'hpp', 0),
        'friendly target': (target, b'spawn_type', 2), 'invalid target': (target, b'valid_target', False),
        'out of range': (target, b'distance', 25), 'small model': (target, b'model_size', 0),
        'midaction': (host, b'busy', True),
    }.get(condition)
    if change:
        table, key, value = change
        table[key] = value
    buff = {'amnesia': 16, 'sleep': 19, 'stun': 10, 'terror': 28,
            'petrification': 7, 'charm': 14, 'impairment': 261}.get(condition)
    if buff is not None:
        env[b'buffactive'][buff] = True
    env[b'get_sets']()
    assert host[b'session'][b'state'] == b'ready'
    if condition == 'precast in progress':
        env[b'precast'](spell(lua))
    fire(host, b'prerender')
    assert list(host[b'sent'].values()) == ([SANGUINE_COMMAND] if fires else [])
    if condition in ('off', 'idle', 'dead', 'above'):
        assert host[b'ability_reads'] is None
        assert host[b'target_reads'] is None


def test_emergency_sanguine_throttles_and_retries_only_if_still_eligible(lua, create_host):
    host = sanguine_host(lua, create_host)
    host[b'player'][b'vitals'][b'hpp'] = 42
    env = host[b'env']
    env[b'get_sets']()
    fire(host, b'prerender')
    assert len(host[b'sent']) == 0
    host[b'player'][b'vitals'][b'hpp'] = 40
    host[b'time'] = 0.25
    fire(host, b'prerender')
    assert len(host[b'sent']) == 0
    host[b'time'] = 0.5
    fire(host, b'prerender')
    for t in (0.51, 1, 3.49):
        host[b'time'] = t
        fire(host, b'prerender')
    assert host[b'ability_reads'] == 1
    assert list(host[b'sent'].values()) == [SANGUINE_COMMAND]
    host[b'time'] = 3.5
    fire(host, b'prerender')
    assert list(host[b'sent'].values()) == [SANGUINE_COMMAND] * 2
    host[b'player'][b'vitals'][b'tp'] = 3
    host[b'time'] = 7
    fire(host, b'prerender')
    assert len(host[b'sent']) == 2
    assert sum(b'Low HP: using Sanguine Blade.' in m for m in host[b'messages'].values()) == 2


def test_emergency_sanguine_yields_and_uses_regular_precast_with_weapon_lock(lua, create_host):
    host = sanguine_host(lua, create_host)
    extend_sets(host, b"""
        sanguine={path={'precast','WS','Sanguine Blade'},slots={head='Mendercloth Hood',main='Fableblade'}},
        """)
    env = host[b'env']
    env[b'get_sets']()
    env[b'self_command'](b'ps lock weapon')
    host[b'player'][b'vitals'][b'hpp'] = 41
    fire(host, b'prerender')
    host[b'player'][b'vitals'][b'hpp'] = 40
    host[b'time'] = 1
    manual = spell(lua)
    env[b'precast'](manual)
    fire(host, b'prerender')
    env[b'aftercast'](manual)
    fire(host, b'prerender')
    assert not list(host[b'sent'])
    host[b'time'] = 1.5
    fire(host, b'prerender')
    assert list(host[b'sent'].values()) == [SANGUINE_COMMAND]
    env[b'precast'](lua.table_from({b'action_type': b'WeaponSkill', b'id': 47,
                                   b'english': b'Sanguine Blade', b'tp': 1000}))
    gear = host[b'swaps'][len(host[b'swaps'])]
    assert gear[b'head'] == b'Mendercloth Hood'
    assert gear[b'main'] is None and gear[b'sub'] is None


def test_emergency_sanguine_settings_apply_live_and_reload(lua, create_host):
    host = sanguine_host(lua, create_host, enabled=False)
    env, sources = host[b'env'], host[b'sources']
    env[b'get_sets']()
    fire(host, b'prerender')
    assert not list(host[b'sent'])
    sources[b'Settings.lua'] = emergency_ws_settings('RDM', hpp=35)
    request_apply(host, 1, runtime_revision(lua, host))
    assert latest_live(host)[b'request'][b'state'] == b'active'
    fire(host, b'prerender')
    assert not list(host[b'sent'])
    sources[b'Settings.lua'] = emergency_ws_settings('RDM', hpp=42)
    request_apply(host, 2, runtime_revision(lua, host))
    host[b'time'] = 1
    fire(host, b'prerender')
    assert list(host[b'sent'].values()) == [SANGUINE_COMMAND]
    env[b'file_unload']()
    env[b'get_sets']()
    host[b'time'] = 2
    fire(host, b'prerender')
    assert list(host[b'sent'].values()) == [SANGUINE_COMMAND] * 2
    sources[b'Settings.lua'] = emergency_ws_settings('RDM', enabled=False, hpp=42)
    request_apply(host, 1, runtime_revision(lua, host))
    host[b'time'] = 8
    fire(host, b'prerender')
    assert len(host[b'sent']) == 2


@pytest.mark.parametrize(('job', 'weapon_skills', 'expected'), [
    ('DRK', [100, 105, 109], 'Catastrophe'),
    ('DRK', [45, 47], 'Sanguine Blade'),
    ('DRK', [100, 109], None),
    ('WAR', [100, 105, 109], None),
])
def test_emergency_hp_ws_uses_current_weapon_and_limits_catastrophe_to_drk(lua, job, weapon_skills, expected):
    host = _wave1_host(lua, job, {
        ('precast', 'WS', 'Catastrophe'): {'head': 'Scythe Hood', 'main': 'Spare Scythe'},
        ('precast', 'WS', 'Sanguine Blade'): {'head': 'Sword Hood', 'main': 'Spare Sword'},
    }, settings_lua=emergency_ws_settings(job).decode(),
        extra_res={b'learned_abilities': lua.table_from({b'weapon_skills': lua.table_from(weapon_skills)})})
    env = host[b'env']
    player = host[b'player']
    player[b'status'] = 1
    player[b'vitals'] = lua.table_from({b'hp': 800, b'hpp': 40, b'tp': 1000})
    player[b'target'] = lua.table_from({b'id': 1234, b'spawn_type': 16, b'hpp': 80,
                                        b'distance': 16, b'model_size': 1})
    env[b'self_command'](b'ps lock weapon')
    host[b'events'][b'prerender']()

    if expected is None:
        assert not list(host[b'sent'].values())
        return

    assert list(host[b'sent'].values()) == [f'input /ws "{expected}" <t>'.encode()]
    assert sum(f'Low HP: using {expected}.'.encode() in m for m in host[b'messages'].values()) == 1
    ws_id, head = (105, b'Scythe Hood') if expected == 'Catastrophe' else (47, b'Sword Hood')
    env[b'precast'](_mk_spell(lua, expected, action_type='WeaponSkill', id=ws_id, tp=1000))
    assert _latest_gear(host) == {b'head': head}


def test_native_live_file_preserves_replacement_nonce_on_teardown(create_host, tmp_path):
    host = create_host(use_windows=True)
    env = host[b'env']
    env[b'get_sets']()
    path = tmp_path / 'data' / 'PlayerProfiles' / 'rdm_slice1' / '.live' / 'state.json'
    live = json.loads(path.read_bytes())
    assert live['active_revision'].startswith('ps-rev-1:')
    assert live['main'] == 'RDM' and live['sub'] == 'NIN'
    live['session_nonce'] = 'replacement'
    path.write_text(json.dumps(live), encoding='utf-8')
    env[b'file_unload']()
    assert json.loads(path.read_bytes())['session_nonce'] == 'replacement'


def test_native_entry_and_casts_through_checked_windows_reads(lua, create_host):
    host = create_host(use_windows=True)
    env, swaps = host[b'env'], host[b'swaps']
    cure = spell(lua)
    env[b'get_sets']()
    assert host[b'session'][b'state'] == b'ready'
    assert len(swaps) == 0
    observers = dict(host[b'events'].items())
    env[b'get_sets']()
    assert set(host[b'events'].keys()) == set(observers)
    assert host[b'event_id'] == len(observers)

    env[b'precast'](cure)
    assert dict(swaps[1].items()) == {b'head': b'Swiftspell Hood'}
    env[b'midcast'](cure)
    assert len(swaps) == 2
    base = swaps[2]
    assert base[b'head'] == b'Mendercloth Hood'
    assert base[b'body'][b'name'] == b'Fableweave Coat'
    assert base[b'waist'] == b'Stillwind Sash'
    assert base[b'neck'] is None
    assert lua.eval(b'rawequal')(base[b'sub'], env[b'empty'])

    base[b'body'][b'name'] = b'Mutated transient descriptor'
    env[b'aftercast'](cure)
    assert swaps[3][b'head'] == b'Stillwind Hood'
    assert swaps[3][b'body'][b'name'] == b'Fableweave Coat'

    host[b'info'][b'day'] = 6
    host[b'info'][b'weather'] = 16
    env[b'precast'](cure)
    env[b'midcast'](cure)
    assert len(swaps) == 5
    assert swaps[5][b'waist'][b'name'] == b'Dayglass Sash'
    assert swaps[5][b'waist'][b'bag'] == b'Wardrobe 2'
    assert swaps[5][b'waist'][b'priority'] == 4
    assert swaps[5][b'body'][b'name'] == b'Fableweave Coat'
    assert swaps[5][b'head'] == b'Mendercloth Hood'

    host[b'player'][b'status'] = 1
    env[b'status_change'](b'Engaged', b'Idle')
    env[b'buff_change'](b'Protect', True)
    fire(host, b'job change', 5, 99, 3, 49)
    env[b'sub_job_change'](b'WHM', b'BLM')
    assert len(swaps) == 5
    env[b'self_command'](b'ps status')
    assert b'midcast.Cure -> midcast.Cure.LightDayWeather' in host[b'messages'][1]
    assert host[b'colours'][1] == 207        # LC-11: "Ready." is not printed in the error colour
    cure[b'interrupted'] = True
    env[b'aftercast'](cure)
    assert len(swaps) == 6
    assert dict(swaps[6].items()) == {b'main': b'Fableblade'}

    env[b'file_unload']()
    env[b'file_unload']()
    assert not list(host[b'events'])
    env[b'midcast'](cure)
    assert len(swaps) == 6


@pytest.mark.parametrize(('day', 'weather', 'cached_real', 'effective', 'overlay'), [
    (6, None, None, None, True),
    (0, 16, None, None, True),
    (0, 0, 0, 16, True),
    (0, 16, 16, 18, False),
    (None, None, 0, 16, False),
    (0, 0, 16, 16, False),
])
def test_light_context_uses_declared_overlay(lua, create_host, day, weather, cached_real, effective, overlay):
    host = create_host()
    env = host[b'env']
    host[b'info'][b'day'] = day
    host[b'info'][b'weather'] = weather
    env[b'world'][b'real_weather_id'] = cached_real
    env[b'world'][b'weather_id'] = effective
    env[b'get_sets']()
    env[b'midcast'](spell(lua))
    waist = host[b'swaps'][1][b'waist']
    assert (waist[b'name'] if overlay else waist) == (b'Dayglass Sash' if overlay else b'Stillwind Sash')


def test_only_cure_magic_uses_midcast_route(lua, create_host):
    host = create_host()
    env = host[b'env']
    env[b'get_sets']()
    host[b'info'][b'day'] = 6
    env[b'midcast'](spell(lua, b'Ability', 4))
    env[b'midcast'](spell(lua, b'Magic', 20))
    env[b'precast'](spell(lua, b'Ranged Attack', 0))
    env[b'midcast'](spell(lua, b'Ranged Attack', 0))
    env[b'self_command'](b'other status')
    assert len(host[b'swaps']) == len(host[b'messages']) == 0
    env[b'self_command'](b'ps set unknown value')
    assert b'Unsupported command' in host[b'messages'][1]


def test_missing_fast_cast_and_overlay_use_declared_base(lua, sources, create_host):
    sets = sources[b'Sets/RDM.lua']
    sets = sets.replace(b"{'precast', 'FC'}", b"{'test', 'OtherFC'}")
    sources[b'Sets/RDM.lua'] = sets.replace(b"'LightDayWeather'", b"'OtherWeather'")
    host = create_host()
    env = host[b'env']
    host[b'info'][b'day'] = 6
    env[b'get_sets']()
    env[b'precast'](spell(lua))
    assert len(host[b'swaps']) == 0
    env[b'midcast'](spell(lua))
    assert host[b'swaps'][1][b'waist'] == b'Stillwind Sash'


def test_readiness_waits_retires_and_invalidates_stale_callbacks(lua, create_host):
    host = create_host()
    env, session = host[b'env'], host[b'session']
    host[b'info'][b'server'] = None
    env[b'get_sets']()
    assert session[b'state'] == b'waiting'
    stale = host[b'events'][b'prerender'][b'fn']
    env[b'precast'](spell(lua))
    assert len(host[b'swaps']) == 0
    host[b'info'][b'server'] = 123
    host[b'time'] = 0.49
    stale()
    assert session[b'state'] == b'waiting'
    host[b'time'] = 0.5
    stale()
    assert session[b'state'] == b'ready'
    assert host[b'events'][b'prerender'][b'fn'] != stale
    fire(host, b'logout')
    stale()
    assert session[b'candidate'] is None
    assert not list(host[b'events'])
    env[b'get_sets']()
    assert session[b'state'] == b'ready'
    fire(host, b'job change', 1, 5)
    env[b'aftercast'](spell(lua))
    assert session[b'state'] == b'stopped'
    assert len(host[b'swaps']) == 0


@pytest.mark.parametrize(('part', 'key', 'value', 'message'), [
    (b'player', b'name', b'Anotherred', b'character mismatch'),
    (b'info', b'server', 124, b'server mismatch'),
])
def test_identity_mismatch_cleans_up_before_read(create_host, part, key, value, message):
    host = create_host()
    host[part][key] = value
    host[b'env'][b'get_sets']()
    assert host[b'session'][b'state'] == b'failed'
    assert message in host[b'messages'][1]
    assert not list(host[b'events'])


# Slice 1 live check 2026-11-21 (S1.6): on a job change GearSwap loads the RDM file while get_player() still
# reports the previous job for a moment, so a job mismatch during startup means "not yet", not "wrong profile".
def test_job_change_lag_waits_until_the_new_job_shows(create_host):
    host = create_host()
    reads = []
    host[b'on_read'] = reads.append
    host[b'player'][b'main_job_id'] = 22  # RUN, the job being left
    host[b'env'][b'get_sets']()
    assert host[b'session'][b'state'] == b'waiting'
    assert not reads
    host[b'player'][b'main_job_id'] = 5
    host[b'time'] = 0.5
    fire(host, b'prerender')
    assert host[b'session'][b'state'] == b'ready'
    # 1.0.4: a wait that ends in Ready prints nothing (1.0.3 printed a red "waiting for identity" line every time).
    assert not list(host[b'messages'].values())


def test_job_that_never_matches_fails_after_the_wait(create_host):
    host = create_host()
    reads = []
    host[b'on_read'] = reads.append
    host[b'player'][b'main_job_id'] = 1
    host[b'env'][b'get_sets']()
    host[b'time'] = 9.9
    fire(host, b'prerender')
    assert host[b'session'][b'state'] == b'waiting'
    host[b'time'] = 10
    fire(host, b'prerender')
    assert host[b'session'][b'state'] == b'failed'
    assert list(host[b'messages'].values()) == [host[b'messages'][1]]
    assert b'main job mismatch' in host[b'messages'][1]
    assert not reads
    assert not list(host[b'events'])


def test_startup_reopens_all_inputs_after_a_mismatched_pass(create_host):
    host = create_host()
    seen = []

    def observe(name):
        seen.append(name)
        if seen.count(b'Equipment.lua') == 2 and name == b'Equipment.lua':
            host[b'sources'][name] += b'\n'

    host[b'on_read'] = observe
    host[b'env'][b'get_sets']()
    inputs = [b'Profile.lua', b'Equipment.lua', b'Settings.lua', b'Hotkeys.lua',
              b'Controls.lua', b'Sets/RDM.lua']
    assert seen == inputs * 2
    assert host[b'session'][b'candidate'] is None
    assert host[b'session'][b'state'] == b'preparing'
    fire(host, b'prerender')
    assert seen == inputs * 2
    host[b'time'] = 0.1
    fire(host, b'prerender')
    assert seen == inputs * 4
    assert host[b'session'][b'state'] == b'ready'
    assert host[b'events'][b'prerender'] is not None
    assert not list(host[b'messages'].values())


@pytest.mark.parametrize(('next_time', 'failure'), [
    (0.5, None),
    (2, b'deadline expired'),
    (-1, b'clock unavailable'),
])
def test_startup_access_denied_retries_with_one_deadline(lua, create_host, next_time, failure):
    host = create_host()
    diagnostic = b'profile read: cannot read Equipment.lua (access denied, Lua error 13)'
    host[b'read_failure'] = lua.table_from({
        b'name': b'Equipment.lua', b'message': diagnostic, b'retryable': True,
    })
    host[b'env'][b'get_sets']()
    assert host[b'session'][b'state'] == b'preparing'
    assert host[b'session'][b'candidate'] is None
    host[b'time'] = next_time
    if failure is None:
        host[b'read_failure'] = None
    fire(host, b'prerender')
    if failure is None:
        assert host[b'session'][b'state'] == b'ready'
    else:
        assert host[b'session'][b'state'] == b'failed'
        assert diagnostic in host[b'messages'][1]
        assert failure in host[b'messages'][1]
    assert (host[b'events'][b'prerender'] is None) is (failure is not None)


@pytest.mark.parametrize(('setup', 'expected'), [
    ('failed', b'Not running: server mismatch'),
    ('stopped', b'Not running: stopped'),
    ('waiting', b'Starting'),
])
def test_status_explains_a_session_that_is_not_ready(create_host, setup, expected):
    host = create_host()
    env = host[b'env']
    if setup == 'failed':
        host[b'info'][b'server'] = 124
    elif setup == 'waiting':
        host[b'info'][b'server'] = None
    env[b'get_sets']()
    if setup == 'stopped':
        fire(host, b'job change', 1, 5)
    before = len(host[b'messages'])
    env[b'self_command'](b'ps status')
    assert len(host[b'messages']) == before + 1
    assert expected in host[b'messages'][before + 1]
    # LC-11: red is for problems only; "Starting" is an ordinary status line
    assert host[b'colours'][before + 1] == (207 if setup == 'waiting' else 123)


def test_missing_identity_times_out_once(create_host):
    host = create_host()
    host[b'info'][b'server'] = None
    host[b'env'][b'get_sets']()
    host[b'time'] = 9.9
    fire(host, b'prerender')
    assert host[b'session'][b'state'] == b'waiting'
    host[b'time'] = 10
    fire(host, b'prerender')
    assert host[b'session'][b'state'] == b'failed'
    assert len(host[b'messages']) == 1
    assert b'identity unavailable after 10 seconds' in host[b'messages'][1]
    assert not list(host[b'events'])


def test_unload_during_prepare_prevents_publish(lua, create_host):
    host = create_host()
    host[b'on_read'] = host[b'env'][b'file_unload']
    host[b'env'][b'get_sets']()
    host[b'env'][b'midcast'](spell(lua))
    assert host[b'session'][b'state'] == b'stopped'
    assert host[b'session'][b'candidate'] is None
    assert len(host[b'swaps']) == 0
    assert not list(host[b'events'])


def test_partial_observer_registration_is_released(create_host):
    host = create_host()
    host[b'fail_event'] = b'job change'
    host[b'env'][b'get_sets']()
    assert host[b'session'][b'state'] == b'failed'
    assert not list(host[b'events'])


def test_cleanup_continues_after_disposer_error(create_host):
    host = create_host()
    env = host[b'env']
    env[b'get_sets']()
    host[b'fail_dispose'] = b'job change'
    env[b'file_unload']()
    assert host[b'session'][b'candidate'] is None
    assert not list(host[b'events'])
    assert b'observer removal failed' in host[b'messages'][1]


@pytest.mark.parametrize(('mode', 'message'), [
    ('syntax', b'unsupported value'),
    ('binding', b'binding mismatch'),
    ('eligibility', b'cannot equip in head'),
])
def test_bad_profile_never_equips_or_publishes(lua, sources, create_host, mode, message):
    if mode == 'syntax':
        sources[b'Sets/RDM.lua'] = (FIXTURE / 'invalid_sets.lua').read_bytes()
    elif mode == 'binding':
        sources[b'Profile.lua'] = sources[b'Profile.lua'].replace(b'123', b'124')
    else:
        sources[b'Sets/RDM.lua'] = sources[b'Sets/RDM.lua'].replace(b'Swiftspell Hood', b'Dayglass Sash')
    host = create_host()
    env = host[b'env']
    env[b'get_sets']()
    env[b'precast'](spell(lua))
    assert host[b'session'][b'state'] == b'failed'
    assert message in host[b'messages'][1]
    assert host[b'session'][b'candidate'] is None
    assert not list(host[b'events'])
    assert len(host[b'swaps']) == 0


def test_ready_session_stops_on_lost_identity(lua, create_host):
    host = create_host()
    env = host[b'env']
    env[b'get_sets']()
    host[b'player'] = None
    env[b'midcast'](spell(lua))
    assert host[b'session'][b'state'] == b'failed'
    assert len(host[b'swaps']) == 0
    assert not list(host[b'events'])


def test_payload_needs_no_ffi_or_native_require():
    # Windower 4 has no ffi, and its require only searches addon library folders.
    for path in PAYLOAD.rglob('*.lua'):
        code = '\n'.join(line.split('--', 1)[0] for line in path.read_text(encoding='utf-8').splitlines())
        assert not re.search(r'\bffi\b', code), path
        assert not re.search(r'\brequire\s*[(\'"]', code), path


PLAIN_READER = b"""
local module_path, root = ...
package.loaded.ffi=nil
package.preload.ffi=nil
local files=dofile(module_path)
return files.new(root), files.clock()
"""


@pytest.fixture
def plain_reader(lua, tmp_path):
    profiles = tmp_path / 'PlayerProfiles'
    profile = profiles / 'rdm_live'
    (profile / 'Sets').mkdir(parents=True)
    (profile / 'Profile.lua').write_bytes(b'return {}\r\n')
    (profile / 'Sets' / 'RDM.lua').write_bytes(b'x' * 64)
    read, clock = lua.execute(PLAIN_READER, str(PAYLOAD / 'core' / 'windows_profile_files.lua').encode(),
                              str(profiles).encode())
    return read, clock, profile


def test_plain_reader_returns_exact_bytes_and_nil_when_missing(plain_reader):
    read, _, profile = plain_reader
    assert read(b'rdm_live', b'Profile.lua', 2097152) == b'return {}\r\n'
    assert read(b'rdm_live', b'Sets/RDM.lua', 64) == b'x' * 64
    assert read(b'rdm_live', b'Equipment.lua', 2097152) is None
    assert read(b'other_profile', b'Profile.lua', 2097152) is None
    (profile / 'Controls.lua').write_bytes(b'')
    assert read(b'rdm_live', b'Controls.lua', 1) == b''


def test_plain_reader_accepts_non_rdm_job_profile_bytes(plain_reader):
    read, _, profile = plain_reader
    sources = b"return { kind = 'sets', job = 'WHM' }\r\n"
    (profile / 'Sets' / 'WHM.lua').write_bytes(sources)
    assert read(b'rdm_live', b'Sets/WHM.lua', len(sources)) == sources
    assert read(b'rdm_live', b'Sets/BLM.lua', len(sources)) is None


def test_plain_reader_enforces_bound_names_and_file_type(lua, plain_reader):
    read, _, profile = plain_reader
    pcall = lua.eval(b'pcall')
    ok, message = pcall(read, b'rdm_live', b'Sets/RDM.lua', 63)
    assert not ok and b'exceeded bytes limit 63' in message
    for args in [(b'../rdm_live', b'Profile.lua'), (b'rdm_live', b'Sets/XYZ.lua'),
                 (b'rdm_live', b'Sets/../x.lua'), (b'rdm_live', b'Sets\\WHM.lua'),
                 (b'rdm_live', b'../x.lua')]:
        ok, _ = pcall(read, *args, 2097152)
        assert not ok
    (profile / 'Equipment.lua').mkdir()
    data, failure = read(b'rdm_live', b'Equipment.lua', 2097152)
    assert data is None
    assert b'cannot open Equipment.lua' in failure[b'message']
    assert b'Lua error 13' in failure[b'message']
    assert failure[b'retryable']


def test_plain_clock_counts_whole_seconds(plain_reader):
    _, clock, _ = plain_reader
    first = clock()
    assert first == int(first) and abs(first - time.time()) < 5


# Framework 1.0.2 (review 2026-11-15): Windower's item resources hold several item IDs under one name
# (every relic, mythic and empyrean stage: Murgleis has 11), and a piece above the current level is
# GearSwap's own business at equip time. Neither may stop the whole profile from loading.

def add_resource(lua, host, name, slot, job):
    items = host[b'env'][b'gearswap'][b'res'][b'items']
    items[len(items) + 1] = lua.table_from({b'en': name, b'slots': lua.table_from({slot: True}),
                                            b'jobs': lua.table_from({job: True}), b'level': 99})


@pytest.mark.parametrize('other_job', [5, 1])
def test_a_name_shared_by_several_item_ids_loads(lua, create_host, other_job):
    host = create_host()
    add_resource(lua, host, b'Swiftspell Hood', 4, other_job)    # a second ID with the same name
    add_resource(lua, host, b'Swiftspell Hood', 4, 2)
    host[b'env'][b'get_sets']()
    assert host[b'session'][b'state'] == b'ready', list(host[b'messages'].values())


def test_a_shared_name_no_id_can_wear_still_fails(lua, sources, create_host):
    sources[b'Sets/RDM.lua'] = sources[b'Sets/RDM.lua'].replace(b'Swiftspell Hood', b'Otherjob Hood')
    host = create_host()
    add_resource(lua, host, b'Otherjob Hood', 4, 1)
    add_resource(lua, host, b'Otherjob Hood', 4, 2)
    host[b'env'][b'get_sets']()
    assert host[b'session'][b'state'] == b'failed'
    assert b'Otherjob Hood is not eligible for this job' in host[b'messages'][1]


# Nova's 1.0.2 review (2026-11-18): the test above passes on the fixture's own row, so it never reaches the
# loop over the other IDs. These rename the piece so only the added rows exist, and try both row orders so
# whichever row the index sees first, a valid later one is still found.
RDM, HEAD, BODY = 5, 4, 5


def _rename_hood(sources, name):
    sources[b'Sets/RDM.lua'] = sources[b'Sets/RDM.lua'].replace(b'Swiftspell Hood', name)


@pytest.mark.parametrize('wrong', [(HEAD, 1), (BODY, RDM)], ids=['wrong-job', 'wrong-slot'])
@pytest.mark.parametrize('valid_first', [False, True], ids=['valid-later', 'valid-first'])
def test_a_shared_name_loads_when_any_one_id_fits(lua, sources, create_host, wrong, valid_first):
    _rename_hood(sources, b'Stagehood')
    host = create_host()
    rows = [wrong, (HEAD, RDM)]
    for slot, job in (reversed(rows) if valid_first else rows):
        add_resource(lua, host, b'Stagehood', slot, job)
    host[b'env'][b'get_sets']()
    assert host[b'session'][b'state'] == b'ready', list(host[b'messages'].values())


def test_a_shared_name_with_every_id_in_the_wrong_slot_fails(lua, sources, create_host):
    _rename_hood(sources, b'Stagehood')
    host = create_host()
    add_resource(lua, host, b'Stagehood', BODY, RDM)
    add_resource(lua, host, b'Stagehood', 8, RDM)
    host[b'env'][b'get_sets']()
    assert host[b'session'][b'state'] == b'failed'
    assert b'Stagehood cannot equip in head' in host[b'messages'][1]


@pytest.mark.parametrize('order', [0, 1])
def test_slot_from_one_id_and_job_from_another_is_not_eligible(lua, sources, create_host, order):
    _rename_hood(sources, b'Stagehood')
    host = create_host()
    rows = [(HEAD, 1), (BODY, RDM)]     # one fits the slot, the other fits the job, neither fits both
    for slot, job in (rows if order == 0 else rows[::-1]):
        add_resource(lua, host, b'Stagehood', slot, job)
    host[b'env'][b'get_sets']()
    assert host[b'session'][b'state'] == b'failed'


def test_gear_above_the_current_level_does_not_stop_the_profile(create_host):
    host = create_host()
    host[b'player'][b'main_job_level'] = 30     # level sync or a capped fight; every fixture piece is level 99
    host[b'env'][b'get_sets']()
    assert host[b'session'][b'state'] == b'ready', list(host[b'messages'].values())


_WAVE1_JOB_IDS = {
    'RDM': 5, 'SMN': 15, 'BLU': 16, 'SCH': 20, 'RUN': 22,
    'GEO': 21, 'BRD': 10, 'COR': 17, 'WHM': 3, 'BLM': 4,
    'PLD': 7, 'WAR': 1, 'SAM': 12, 'DRK': 8, 'DRG': 14, 'MNK': 2,
    'THF': 6, 'DNC': 19, 'NIN': 13, 'RNG': 11, 'BST': 9, 'PUP': 18,
}
_WAVE1_SLOT_BITS = {
    'main': 0, 'sub': 1, 'range': 2, 'ammo': 3, 'head': 4, 'body': 5, 'hands': 6, 'legs': 7,
    'feet': 8, 'neck': 9, 'waist': 10, 'ear1': 11, 'ear2': 12, 'ring1': 13, 'ring2': 14, 'back': 15,
}
_WAVE1_HOST_SCRIPT = """
local root, sources, job_name, job_id, sub_job, sub_job_id, items_res, character_name, extra_res, disk_root = ...
local bitlib = bit or require('bit')
local reader_mod = dofile(root .. '/PlayerSystem/core/managed_data.lua')
local test_controls
local env = {
    empty = { name = 'empty' },
    bit = bitlib,
    dofile = function(path)
        if disk_root and path:sub(1,#disk_root)==disk_root then path=root..path:sub(#disk_root+1) end
        local fn, err = loadfile(path)
        if not fn then error(err) end
        local module = fn()
        if path:match('/modules/controls%.lua$') then
            local new = module.new
            module.new = function(...)
                test_controls = new(...)
                return test_controls
            end
        end
        return module
    end,
}
local player = {
    name = character_name, main_job = job_name, main_job_id = job_id, main_job_level = 99,
    sub_job = sub_job, sub_job_id = sub_job_id, sub_job_level = 49, status = 'Idle', equipment = {},
}
local info = { server = 123, day = 0, weather = 0 }
local world, buffactive, pet, ability_recasts = {}, {}, { isvalid = false }, {}
local sent, messages, colours, equipped, events, live_log = {}, {}, {}, {}, {}, {}
local cancel_state = { count = 0 }
local send_state = { loaded = true }
local now_time = 0

env.player, env.world, env.buffactive, env.pet = player, world, buffactive, pet
env.midaction = function() return false end
env.pet_midaction = function() return false end
env.cancel_spell = function() cancel_state.count = cancel_state.count + 1 end
env.cast_delay = function() end
env.equip = function(gear)
    local copy = {}
    for k, v in pairs(gear) do copy[k] = v end
    equipped[#equipped + 1] = copy
end
env.gearswap = {
    disable_table = {},
    slot_map = {
        main = 0, sub = 1, range = 2, ammo = 3, head = 4, body = 5, hands = 6, legs = 7,
        feet = 8, neck = 9, waist = 10, lear = 11, rear = 12, lring = 13, rring = 14, back = 15,
    },
    res = {
        items = items_res,
        bags = {
            [0] = { id = 0, en = 'Inventory', equippable = true },
            [8] = { id = 8, en = 'Wardrobe', equippable = true },
            [10] = { id = 10, en = 'Wardrobe 2', equippable = true },
        },
        days = { [0] = { element = 0 }, [1] = { element = 1 }, [6] = { element = 6 }, [7] = { element = 7 } },
        weather = { [0] = { element = 0, intensity = 0 }, [1] = { element = 1, intensity = 1 },
            [4] = { element = 0, intensity = 1 },
            [16] = { element = 6, intensity = 1 }, [18] = { element = 7, intensity = 1 } },
        weapon_skills = (extra_res and extra_res.weapon_skills) or {
            [1] = { id = 1, en = 'Fast Blade', skill = 3 },
            [42] = { id = 42, en = 'Savage Blade', skill = 3 },
            [224] = { id = 224, en = 'Resolution', skill = 3 },
            [225] = { id = 225, en = 'Dimidiation', skill = 3 },
            [209] = { id = 209, en = 'Wildfire', skill = 26 },
        },
        spells = extra_res and extra_res.spells or nil,
        job_abilities = extra_res and extra_res.job_abilities or nil,
    },
}
env.windower = {
    add_to_chat = function(colour, message)
        message = message:gsub('[\\30\\31].','')
        if message:sub(1,2)=='  ' and #messages>0 then   -- a split line's later row: join it back on
            messages[#messages]=messages[#messages]..message:sub(2)
            return
        end
        messages[#messages + 1] = message
        colours[#messages] = colour
    end,
    send_command = function(command)
        sent[#sent + 1] = command
    end,
    raw_register_event = function(name, callback) events[name] = callback; return name end,
    unregister_event = function(name) events[name] = nil end,
    packets = { inject_outgoing = function() end },
    ffxi = {
        get_player = function() return player end,
        get_info = function() return info end,
        get_mob_by_target = function(target)
            if target == 'pet' then return pet.isvalid and pet or nil end
            return player.target
        end,
        get_mob_by_id = function(id) return player.target and player.target.id==id and player.target end,
        get_items = function() return (extra_res and extra_res.items_bag) or { inventory = {} } end,
        get_ability_recasts = function() return ability_recasts end,
        get_spells = extra_res and extra_res.learned_spells and function() return extra_res.learned_spells end or nil,
        get_abilities = extra_res and extra_res.learned_abilities and function() return extra_res.learned_abilities end or nil,
    },
}
local services = {
    now = function() return now_time end,
    prepare_clock = function() return now_time end,
    read_profile = function(_, name) return sources[name] end,
    publish_live = function(state) live_log[#live_log + 1] = state end,
    send_loaded = function() return send_state.loaded end,
}
local boot = env.dofile(root .. '/PlayerSystem/core/bootstrap.lua')
if disk_root then services.read_profile=nil end
local session = boot.install(env, disk_root or root, {
    profile_id = 'wave1', character = character_name, server = 123, job = job_name,
}, services)
return {
    env = env, player = player, info = info, world = world, buffactive = buffactive, pet = pet,
    ability_recasts = ability_recasts, sent = sent, messages = messages, colours = colours, equipped = equipped,
    events = events, session = session, sources = sources,
    live = live_log, send_state = send_state, cancel_state = cancel_state, controls = test_controls,
    revision = function() return reader_mod.revision(sources, job_name) end,
    set_time = function(t) now_time = t end,
}
"""


def _lua_quote(value):
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def _wave1_host(lua, job, path_slots, sub_job='WHM', sub_job_id=3, *,
                character='Fictional', settings_lua=None, controls_lua=None,
                extra_res=None, extra_items=None, disk_root=None, profile_jobs=None, hotkeys_lua=None):
    from pathlib import Path
    gearswap_root = Path(__file__).resolve().parents[1]
    examples_dir = gearswap_root / 'examples'

    equip_entries = []
    def_entries = []
    items_res = {}
    item_slots_by_name = {}

    for index, (path, slot_map) in enumerate(path_slots.items(), start=1):
        slot_lines = []
        for slot, item_name in slot_map.items():
            ref = f'ref_{index}_{slot}'
            equip_entries.append(f"        {ref} = {{ name = {_lua_quote(item_name)}, label = {_lua_quote(item_name)} }},")
            slot_lines.append(f"{slot} = {{ ref = {_lua_quote(ref)} }}")
            item_slots_by_name.setdefault(item_name, set()).add(_WAVE1_SLOT_BITS[slot])
        lua_path = ', '.join(_lua_quote(part) for part in path)
        def_entries.append(f"        def_{index} = {{ path = {{{lua_path}}}, slots = {{ {', '.join(slot_lines)} }} }},")

    all_jobs_table = lua.table_from({jid: True for jid in _WAVE1_JOB_IDS.values()})
    for item_id, (item_name, slot_bits) in enumerate(item_slots_by_name.items(), start=10001):
        name_bytes = item_name.encode()
        items_res[item_id] = lua.table_from({
            b'id': item_id, b'en': name_bytes, b'enl': name_bytes,
            b'slots': lua.table_from({bit_idx: True for bit_idx in slot_bits}),
            b'jobs': all_jobs_table,
        })
    for item_id, row in (extra_items or {}).items():
        items_res[item_id] = row

    profile_lua = (
        "return {\n"
        "    schema = 1, kind = 'profile', framework_version = '1.0.6',\n"
        f"    profile_id = 'wave1', character = '{character}', server = 123,\n"
        "    created_by = 'nexus', jobs = {" + ', '.join(_lua_quote(code) for code in (profile_jobs or _WAVE1_JOB_IDS)) + "},\n"
        "}\n"
    )
    equipment_lua = "return {\n    schema = 1, kind = 'equipment',\n    items = {\n" + "\n".join(equip_entries) + "\n    },\n}\n"
    sets_lua = f"return {{\n    schema = 1, kind = 'sets', job = '{job}',\n    definitions = {{\n" + "\n".join(def_entries) + "\n    },\n}\n"

    sources_dict = {
        b'Profile.lua': profile_lua.encode(),
        b'Equipment.lua': equipment_lua.encode(),
        b'Settings.lua': settings_lua.encode() if settings_lua is not None else (examples_dir / 'Settings.lua').read_bytes(),
        b'Hotkeys.lua': hotkeys_lua.encode() if hotkeys_lua is not None else (examples_dir / 'Hotkeys.lua').read_bytes(),
        f'Sets/{job}.lua'.encode(): sets_lua.encode(),
    }
    if controls_lua is not None:
        sources_dict[b'Controls.lua'] = controls_lua.encode()

    if disk_root:
        profile_dir = disk_root / 'PlayerProfiles' / 'wave1'
        (profile_dir / 'Sets').mkdir(parents=True)
        for name, data in sources_dict.items():
            (profile_dir / name.decode()).write_bytes(data)

    sources = lua.table_from(sources_dict)
    extra_table = lua.table_from(extra_res) if extra_res is not None else None

    loader = lua.eval(f'function(...) {_WAVE1_HOST_SCRIPT} end')
    host = loader(
        str(gearswap_root).encode(),
        sources,
        job.encode(),
        _WAVE1_JOB_IDS[job],
        sub_job.encode(),
        sub_job_id,
        lua.table_from(items_res),
        character.encode(),
        extra_table,
        str(disk_root).encode() if disk_root else None,
    )
    host[b'env'][b'get_sets']()
    assert host[b'session'][b'state'] == b'ready', list(host[b'messages'].values())
    return host


def _last_paths(host):
    return [tuple(p.values()) for p in host[b'session'][b'candidate'][b'last_paths'].values()]


def _latest_gear(host):
    return {slot: piece[b'name'] for slot, piece in host[b'equipped'][len(host[b'equipped'])].items()}


def _clear_lua_table(table):
    for key in list(table):
        del table[key]


def _mk_spell(lua, english, action_type='Magic', **fields):
    raw = {b'english': english.encode(), b'action_type': action_type.encode()}
    for key, value in fields.items():
        if key == 'target_type':
            raw[b'target'] = lua.table_from({b'type': value.encode()})
        elif isinstance(value, str):
            raw[key.encode()] = value.encode()
        else:
            raw[key.encode()] = value
    return lua.table_from(raw)


def test_phase1_job_routes_in_stock_lua51():
    lua = Lua51Runtime(register_eval=False, register_builtins=False)
    lua.execute(
        '''
        local root = ...
        local function job(name) return dofile(root .. '/jobs/' .. name .. '.lua') end
        local function path(paths, index) return table.concat(paths[index], '.') end
        local ctx = {modes={}, has_set=function() return true end}
        local rdm = job('RDM')
        local distract = {english='Distract', action_type='Magic', skill='Enfeebling Magic'}
        for _, mode in ipairs({'Duration','Immunobreak'}) do
            ctx.modes.Enfeebling = mode
            local paths = rdm.action_paths('midcast', distract, nil, nil, ctx)
            assert(#paths == 1 and path(paths, 1) == 'midcast.Enfeebling')
        end
        ctx.modes.Enfeebling = 'Potency'
        local skill_paths = rdm.action_paths('midcast', distract, nil, nil, ctx)
        assert(#skill_paths == 2 and path(skill_paths, 1) == 'midcast.Enfeebling' and path(skill_paths, 2) == 'midcast.Enfeebling.Skill')

        local blm = job('BLM')
        local fire = {english='Fire VI', action_type='Magic', skill='Elemental Magic'}
        ctx.modes.Casting, ctx.modes.Burst = 'Spaekona', 'Off'
        local paths = blm.action_paths('midcast', fire, nil, nil, ctx)
        assert(#paths == 1 and path(paths, 1) == 'midcast.Elemental')
        for _, mode in ipairs({'Death','Refresh'}) do
            ctx.modes.Idle = mode
            assert(path(blm.status_paths('Idle', ctx), 1) == 'idle')
        end
        assert(path(job('WHM').status_paths('Idle', ctx), 1) == 'idle')
        assert(table.concat(job('SCH').options.mode_order.Idle, '/') == 'Normal/Defensive/Recovery/Refresh')

        local blu = job('BLU')
        local function blue(name)
            return blu.action_paths('midcast', {english=name, action_type='Magic', skill='Blue Magic'},
                nil, nil, ctx)
        end
        ctx.modes.Casting = 'Damage'
        assert(path(blue('Cruel Joke'), 1) == 'midcast.BlueMagic.MagicAccuracy')
        ctx.modes.Casting = 'Accuracy'
        local t_paths = blue('Tenebral Crush')
        assert(#t_paths == 2 and path(t_paths, 1) == 'midcast.BlueMagic.Magical.Dark' and path(t_paths, 2) == 'midcast.BlueMagic.Magical.Accuracy')
        local p_paths = blue('Thrashing Assault')
        assert(#p_paths == 2 and path(p_paths, 1) == 'midcast.BlueMagic.Physical.STR' and path(p_paths, 2) == 'midcast.BlueMagic.Physical.Accuracy')

        local pup = job('PUP')
        assert(pup.pet_action({english='Bone Crusher', type='Monster'}))
        assert(pup.pet_action({english='Cure IV', action_type='Pet'}))
        assert(not pup.pet_action({english='Repair', type='JobAbility', action_type='Ability'}))

        ctx.has_set = function() return false end
        ctx.modes.Enfeebling, ctx.modes.Idle, ctx.modes.Casting = 'Duration', 'Refresh', 'Spaekona'
        assert(path(rdm.action_paths('midcast', distract, nil, nil, ctx), 1) == 'midcast.Enfeebling')
        assert(path(blm.action_paths('midcast', fire, nil, nil, ctx), 1) == 'midcast.Elemental')
        assert(path(blm.status_paths('Idle', ctx), 1) == 'idle')
        assert(path(job('WHM').status_paths('Idle', ctx), 1) == 'idle')
        ''',
        PAYLOAD.as_posix(),
    )


def test_wave1_rdm_routing_modes_and_overlays(lua):
    host = _wave1_host(lua, 'RDM', {
        ('idle',): {'head': 'RdmIdleHead'},
        ('engaged',): {'head': 'RdmEngagedHead'},
        ('engaged', 'DW'): {'head': 'RdmDwHead'},
        ('engaged', 'Enspell'): {'body': 'RdmEnspellBody'},
        ('precast', 'FC'): {'head': 'RdmFcHead'},
        ('precast', 'WS', 'Savage Blade'): {'head': 'RdmSavageHead'},
        ('midcast', 'SIRD'): {'waist': 'RdmSirdWaist'},
        ('midcast', 'Cure'): {'head': 'RdmCureHead'},
        ('midcast', 'Cure', 'LightDayWeather'): {'back': 'RdmLightBack'},
        ('midcast', 'Enhancing'): {'head': 'RdmEnhHead'},
        ('midcast', 'Enhancing', 'Others'): {'head': 'RdmEnhOthersHead'},
        ('midcast', 'Enhancing', 'Skill'): {'head': 'RdmEnhSkillHead'},
        ('midcast', 'Enhancing', 'Gain'): {'head': 'RdmGainHead'},
        ('midcast', 'Refresh'): {'head': 'RdmRefHead'},
        ('midcast', 'Refresh', 'Others'): {'head': 'RdmRefOthersHead'},
        ('midcast', 'Phalanx'): {'head': 'RdmPhaHead'},
        ('midcast', 'Phalanx', 'Others'): {'head': 'RdmPhaOthersHead'},
        ('midcast', 'Enfeebling'): {'head': 'RdmEnfHead'},
        ('midcast', 'Enfeebling', 'Skill'): {'head': 'RdmEnfSkillHead'},
        ('midcast', 'Enfeebling', 'MND'): {'head': 'RdmEnfMndHead'},
        ('midcast', 'Enfeebling', 'INT'): {'head': 'RdmEnfIntHead'},
        ('midcast', 'Enfeebling', 'Accuracy'): {'head': 'RdmEnfAccHead'},
        ('midcast', 'Enfeebling', 'Duration'): {'head': 'RdmEnfDurationHead'},
        ('midcast', 'Enfeebling', 'Immunobreak'): {'head': 'RdmEnfImmunobreakHead'},
        ('midcast', 'Enfeebling', 'Saboteur'): {'hands': 'RdmSabHands'},
        ('midcast', 'Elemental'): {'head': 'RdmNukeHead'},
        ('midcast', 'Elemental', 'MagicBurst'): {'ring1': 'RdmMbRing'},
    }, sub_job='NIN', sub_job_id=13)
    env = host[b'env']

    env[b'buffactive'][b'enfire'] = True
    host[b'player'][b'status'] = b'Engaged'
    env[b'status_change'](b'Engaged')
    # the owner, 2026-12-06: the DW set is laid over the engaged set, not used in its place.
    assert _last_paths(host) == [(b'engaged',), (b'engaged', b'DW'), (b'engaged', b'Enspell')]
    latest = _latest_gear(host)
    assert latest[b'head'] == b'RdmDwHead' and latest[b'body'] == b'RdmEnspellBody'

    _clear_lua_table(host[b'buffactive'])
    host[b'player'][b'sub_job'] = b'WHM'
    host[b'player'][b'sub_job_id'] = 3
    env[b'status_change'](b'Engaged')
    assert _last_paths(host) == [(b'engaged',)]

    enhancing_cases = [
        ('Haste II', {'skill': 'Enhancing Magic', 'target_type': 'SELF'}, [(b'midcast', b'Enhancing')]),
        ('Haste II', {'skill': 'Enhancing Magic', 'target_type': 'PLAYER'}, [(b'midcast', b'Enhancing', b'Others')]),
        ('Refresh III', {'skill': 'Enhancing Magic', 'target_type': 'SELF'}, [(b'midcast', b'Refresh')]),
        ('Refresh III', {'skill': 'Enhancing Magic', 'target_type': 'PLAYER'}, [(b'midcast', b'Refresh', b'Others')]),
        ('Phalanx II', {'skill': 'Enhancing Magic', 'target_type': 'PLAYER'}, [(b'midcast', b'Phalanx', b'Others')]),
        ('Gain-MND', {'skill': 'Enhancing Magic', 'target_type': 'SELF'}, [(b'midcast', b'Enhancing', b'Gain')]),
        ('Enfire II', {'skill': 'Enhancing Magic', 'target_type': 'SELF'}, [(b'midcast', b'Enhancing', b'Skill')]),
    ]
    for name, kwargs, expected_paths in enhancing_cases:
        sp = _mk_spell(lua, name, **kwargs)
        env[b'midcast'](sp)
        assert _last_paths(host) == expected_paths
        env[b'aftercast'](sp)

    enfeeb_cases = [
        ('Paralyze II', {}, [], [(b'midcast', b'Enfeebling'), (b'midcast', b'Enfeebling', b'MND')]),
        ('Blind II', {}, [], [(b'midcast', b'Enfeebling'), (b'midcast', b'Enfeebling', b'INT')]),
        ('Frazzle III', {}, [], [(b'midcast', b'Enfeebling'), (b'midcast', b'Enfeebling', b'Skill')]),
        ('Paralyze II', {b'Saboteur': True}, [], [(b'midcast', b'Enfeebling'), (b'midcast', b'Enfeebling', b'MND'), (b'midcast', b'Enfeebling', b'Saboteur')]),
        ('Paralyze II', {}, [b'ps mode enfeebling Skill'], [(b'midcast', b'Enfeebling'), (b'midcast', b'Enfeebling', b'Skill')]),
        ('Paralyze II', {b'Saboteur': True}, [b'ps mode enfeebling Duration'],
         [(b'midcast', b'Enfeebling'), (b'midcast', b'Enfeebling', b'Duration'), (b'midcast', b'Enfeebling', b'Saboteur')]),
        ('Distract', {}, [b'ps mode enfeebling Immunobreak'], [(b'midcast', b'Enfeebling'), (b'midcast', b'Enfeebling', b'Immunobreak')]),
        ('Paralyze II', {}, [b'ps mode enfeebling Potency', b'ps mode casting MagicAccuracy'], [(b'midcast', b'Enfeebling'), (b'midcast', b'Enfeebling', b'Accuracy')]),
    ]
    for name, buffs, cmds, expected_paths in enfeeb_cases:
        _clear_lua_table(host[b'buffactive'])
        for bkey, bval in buffs.items():
            host[b'buffactive'][bkey] = bval
        for cmd in cmds:
            env[b'self_command'](cmd)
        sp = _mk_spell(lua, name, skill='Enfeebling Magic')
        env[b'midcast'](sp)
        assert _last_paths(host) == expected_paths
        env[b'aftercast'](sp)

    _clear_lua_table(host[b'buffactive'])
    thunder = _mk_spell(lua, 'Thunder V', skill='Elemental Magic')
    env[b'midcast'](thunder)
    assert _last_paths(host) == [(b'midcast', b'Elemental')]
    env[b'aftercast'](thunder)

    env[b'self_command'](b'ps mode burst On')
    env[b'midcast'](thunder)
    assert _last_paths(host) == [(b'midcast', b'Elemental'), (b'midcast', b'Elemental', b'MagicBurst')]
    env[b'aftercast'](thunder)

    host[b'info'][b'day'] = 6
    env[b'self_command'](b'ps mode sird On')
    cure = _mk_spell(lua, 'Cure IV', id=4, skill='Healing Magic')
    env[b'midcast'](cure)
    assert _last_paths(host) == [(b'midcast', b'Cure'), (b'midcast', b'Cure', b'LightDayWeather'), (b'midcast', b'SIRD')]
    latest = _latest_gear(host)
    assert latest[b'head'] == b'RdmCureHead' and latest[b'back'] == b'RdmLightBack' and latest[b'waist'] == b'RdmSirdWaist'
    env[b'aftercast'](cure)

    savage = _mk_spell(lua, 'Savage Blade', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill', id=42)
    env[b'precast'](savage)
    assert _last_paths(host) == [(b'precast', b'WS', b'Savage Blade')]


def test_wave1_run_modes_runes_enmity_sird_embolden_and_ws(lua):
    host = _wave1_host(lua, 'RUN', {
        ('idle',): {'head': 'RunIdleHead'},
        ('idle', 'Defensive'): {'head': 'RunDefHead'},
        ('engaged',): {'head': 'RunEngHead'},
        ('engaged', 'Tank'): {'head': 'RunTankHead'},
        ('engaged', 'Damage'): {'head': 'RunDmgHead'},
        ('engaged', 'Accuracy'): {'head': 'RunAccHead'},
        ('precast', 'FC'): {'head': 'RunFcHead'},
        ('precast', 'WS'): {'head': 'RunWsHead'},
        ('precast', 'WS', 'Dimidiation'): {'head': 'RunDimiHead'},
        ('precast', 'WS', 'Resolution'): {'head': 'RunResHead'},
        ('precast', 'WS', 'Resolution', 'Accuracy'): {'head': 'RunResAccHead'},
        ('precast', 'JA', 'Enmity'): {'head': 'RunEnmJaHead'},
        ('precast', 'JA', 'Vallation'): {'head': 'RunValHead'},
        ('precast', 'JA', 'Lunge'): {'head': 'RunLungeHead'},
        ('midcast', 'Enmity'): {'head': 'RunEnmSpHead'},
        ('midcast', 'SIRD'): {'waist': 'RunSirdWaist'},
        ('midcast', 'Phalanx'): {'head': 'RunPhaHead'},
        ('buff', 'Embolden'): {'hands': 'RunEmbHands'},
    })
    env = host[b'env']

    env[b'self_command'](b'ps rune apply')
    assert not list(host[b'sent'])
    assert b'No rune selected' in host[b'messages'][len(host[b'messages'])]

    env[b'self_command'](b'ps rune select bogus')
    assert not list(host[b'sent'])
    assert b'Unknown rune' in host[b'messages'][len(host[b'messages'])]

    env[b'self_command'](b'ps rune select ignis')
    assert b'Selected rune: Ignis (resists Ice: Paralyze, Bind, Frost).' in host[b'messages'][len(host[b'messages'])]
    assert host[b'colours'][len(host[b'messages'])] == 207
    env[b'self_command'](b'ps status')
    assert b'Rune: Ignis' in host[b'messages'][len(host[b'messages'])]

    env[b'self_command'](b'ps rune apply')
    env[b'self_command'](b'ps rune use gelus')
    assert list(host[b'sent'].values()) == [b'input /ja "Ignis" <me>', b'input /ja "Gelus" <me>']

    host[b'player'][b'status'] = b'Engaged'
    env[b'status_change'](b'Engaged')
    assert _last_paths(host) == [(b'engaged',), (b'engaged', b'Tank')]
    env[b'self_command'](b'ps mode engaged Damage')
    assert _last_paths(host) == [(b'engaged',), (b'engaged', b'Damage')]
    env[b'self_command'](b'ps mode engaged Accuracy')
    assert _last_paths(host) == [(b'engaged',), (b'engaged', b'Accuracy')]
    host[b'player'][b'status'] = b'Idle'

    action_cases = [
        (_mk_spell(lua, 'Provoke', action_type='Ability', prefix='/jobability'), 'precast', [(b'precast', b'JA', b'Enmity')]),
        (_mk_spell(lua, 'Vallation', action_type='Ability', prefix='/jobability'), 'precast', [(b'precast', b'JA', b'Vallation')]),
        (_mk_spell(lua, 'Swipe', action_type='Ability', prefix='/jobability'), 'precast', [(b'precast', b'JA', b'Lunge')]),
        (_mk_spell(lua, 'Flash', skill='Divine Magic'), 'midcast', [(b'midcast', b'Enmity')]),
    ]
    for sp, phase, expected_paths in action_cases:
        env[phase.encode()](sp)
        assert _last_paths(host) == expected_paths
        env[b'aftercast'](sp)

    env[b'self_command'](b'ps mode casting SIRD')
    host[b'buffactive'][b'Embolden'] = True
    phalanx = _mk_spell(lua, 'Phalanx', skill='Enhancing Magic')
    env[b'midcast'](phalanx)
    assert _last_paths(host) == [(b'midcast', b'Phalanx'), (b'buff', b'Embolden')]
    latest = _latest_gear(host)
    assert latest[b'head'] == b'RunPhaHead' and b'waist' not in latest and latest[b'hands'] == b'RunEmbHands'
    env[b'aftercast'](phalanx)

    dimi = _mk_spell(lua, 'Dimidiation', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill', id=225)
    env[b'precast'](dimi)
    assert _last_paths(host) == [(b'precast', b'WS', b'Dimidiation')]
    env[b'aftercast'](dimi)

    env[b'self_command'](b'ps mode ws Accuracy')
    res = _mk_spell(lua, 'Resolution', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill', id=224)
    env[b'precast'](res)
    assert _last_paths(host) == [(b'precast', b'WS', b'Resolution'), (b'precast', b'WS', b'Resolution', b'Accuracy')]


def test_wave1_sch_arts_commands_regen_helix_and_overlays(lua):
    host = _wave1_host(lua, 'SCH', {
        ('idle',): {'head': 'SchIdleHead'},
        ('idle', 'Sublimation'): {'body': 'SchSubBody'},
        ('idle', 'Defensive'): {'head': 'SchDefHead'},
        ('engaged',): {'head': 'SchEngHead'},
        ('precast', 'FC'): {'head': 'SchFcHead'},
        ('precast', 'FC', 'Grimoire'): {'legs': 'SchGrimLegs'},
        ('precast', 'FC', 'CelerityAlacrity'): {'feet': 'SchCelFeet'},
        ('midcast', 'Cure'): {'head': 'SchCureHead'},
        ('midcast', 'Cure', 'LightDayWeather'): {'back': 'SchLightBack'},
        ('midcast', 'Cure', 'Rapture'): {'hands': 'SchRaptHands'},
        ('midcast', 'Enhancing'): {'head': 'SchEnhHead'},
        ('midcast', 'Enhancing', 'Perpetuance'): {'neck': 'SchPerpNeck'},
        ('midcast', 'Regen'): {'head': 'SchRegHead'},
        ('midcast', 'Regen', 'Duration'): {'head': 'SchRegDurHead'},
        ('midcast', 'Regen', 'Potency'): {'head': 'SchRegPotHead'},
        ('midcast', 'Elemental'): {'head': 'SchNukeHead'},
        ('midcast', 'Elemental', 'MagicBurst'): {'ring1': 'SchMbRing'},
        ('midcast', 'Elemental', 'Ebullience'): {'ear1': 'SchEbulEar'},
        ('midcast', 'Elemental', 'Klimaform'): {'waist': 'SchKlimWaist'},
        ('midcast', 'Helix'): {'head': 'SchHelixHead'},
        ('midcast', 'Helix', 'MagicBurst'): {'ring1': 'SchHelixMbRing'},
    })
    env = host[b'env']

    scholar_cases = [
        ({}, {}, 'ps scholar power', None, b'No Arts is active'),
        ({}, {}, 'ps scholar addendum', None, b'No Arts is active'),
        ({}, {}, 'ps scholar light', b'input /ja "Light Arts" <me>', None),
        ({b'Light Arts': True}, {}, 'ps scholar light', b'input /ja "Addendum: White" <me>', None),
        ({b'Addendum: White': True}, {}, 'ps scholar light', None, b'Addendum: White is already active.'),
        ({b'Light Arts': True}, {}, 'ps scholar skillchain', None, b'requires Dark Arts'),
        ({b'Dark Arts': True}, {}, 'ps scholar duration', None, b'requires Light Arts'),
        ({b'Light Arts': True}, {}, 'ps scholar power', b'input /ja "Rapture" <me>', None),
        ({b'Dark Arts': True}, {}, 'ps scholar power', b'input /ja "Ebullience" <me>', None),
        ({b'Dark Arts': True}, {231: 12}, 'ps scholar power', None, b'has no charge ready'),
    ]
    for buffs, recasts, cmd, expected_sent, expected_msg in scholar_cases:
        _clear_lua_table(host[b'buffactive'])
        for k, v in buffs.items():
            host[b'buffactive'][k] = v
        _clear_lua_table(host[b'ability_recasts'])
        for k, v in recasts.items():
            host[b'ability_recasts'][k] = v
        before_sent = len(host[b'sent'])
        env[b'self_command'](cmd.encode())
        if expected_sent is not None:
            assert len(host[b'sent']) == before_sent + 1
            assert host[b'sent'][len(host[b'sent'])] == expected_sent
        else:
            assert len(host[b'sent']) == before_sent
            assert expected_msg in host[b'messages'][len(host[b'messages'])]

    _clear_lua_table(host[b'ability_recasts'])
    _clear_lua_table(host[b'buffactive'])
    host[b'buffactive'][187] = True
    env[b'status_change'](b'Idle')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'Sublimation')]
    env[b'self_command'](b'ps mode idle Defensive')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'Defensive')]
    env[b'self_command'](b'ps mode idle Normal')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'Sublimation')]

    _clear_lua_table(host[b'buffactive'])
    host[b'buffactive'][b'Dark Arts'] = True
    host[b'buffactive'][b'Alacrity'] = True
    fire5 = _mk_spell(lua, 'Fire V', skill='Elemental Magic')
    env[b'precast'](fire5)
    assert _last_paths(host) == [(b'precast', b'FC'), (b'precast', b'FC', b'Grimoire'), (b'precast', b'FC', b'CelerityAlacrity')]
    env[b'aftercast'](fire5)

    _clear_lua_table(host[b'buffactive'])
    regen5 = _mk_spell(lua, 'Regen V', skill='Enhancing Magic')
    env[b'midcast'](regen5)
    assert _last_paths(host) == [(b'midcast', b'Regen'), (b'midcast', b'Regen', b'Duration')]
    env[b'aftercast'](regen5)

    env[b'self_command'](b'ps cycle regen')
    host[b'buffactive'][b'Perpetuance'] = True
    env[b'midcast'](regen5)
    assert _last_paths(host) == [(b'midcast', b'Regen'), (b'midcast', b'Regen', b'Potency'), (b'midcast', b'Enhancing', b'Perpetuance')]
    env[b'aftercast'](regen5)

    _clear_lua_table(host[b'buffactive'])
    host[b'info'][b'day'] = 6
    host[b'buffactive'][b'Rapture'] = True
    cure4 = _mk_spell(lua, 'Cure IV', skill='Healing Magic')
    env[b'midcast'](cure4)
    assert _last_paths(host) == [(b'midcast', b'Cure'), (b'midcast', b'Cure', b'LightDayWeather'), (b'midcast', b'Cure', b'Rapture')]
    env[b'aftercast'](cure4)

    _clear_lua_table(host[b'buffactive'])
    env[b'self_command'](b'ps mode burst On')
    host[b'buffactive'][b'Ebullience'] = True
    pyro = _mk_spell(lua, 'Pyrohelix II', skill='Elemental Magic')
    env[b'midcast'](pyro)
    assert _last_paths(host) == [(b'midcast', b'Helix'), (b'midcast', b'Helix', b'MagicBurst'), (b'midcast', b'Elemental', b'Ebullience')]
    env[b'aftercast'](pyro)

    host[b'buffactive'][b'Klimaform'] = True
    host[b'info'][b'weather'] = 4
    fire5[b'element'] = 0
    env[b'midcast'](fire5)
    assert _last_paths(host) == [
        (b'midcast', b'Elemental'), (b'midcast', b'Elemental', b'MagicBurst'),
        (b'midcast', b'Elemental', b'Ebullience'), (b'midcast', b'Elemental', b'Klimaform'),
    ]


def test_wave1_blu_families_affinities_and_th(lua):
    host = _wave1_host(lua, 'BLU', {
        ('idle',): {'head': 'BluIdleHead'},
        ('engaged',): {'head': 'BluEngHead'},
        ('precast', 'FC'): {'head': 'BluFcHead'},
        ('precast', 'FC', 'BlueMagic'): {'head': 'BluFcBmHead'},
        ('midcast', 'BlueMagic', 'Physical'): {'head': 'BluPhysHead'},
        ('midcast', 'BlueMagic', 'Physical', 'STR'): {'head': 'BluStrHead'},
        ('midcast', 'BlueMagic', 'Physical', 'DEX'): {'head': 'BluDexHead'},
        ('midcast', 'BlueMagic', 'Physical', 'VIT'): {'head': 'BluVitHead'},
        ('midcast', 'BlueMagic', 'Physical', 'AGI'): {'head': 'BluAgiHead'},
        ('midcast', 'BlueMagic', 'Physical', 'Accuracy'): {'head': 'BluPhysAccHead'},
        ('midcast', 'BlueMagic', 'ChainAffinity'): {'hands': 'BluCaHands'},
        ('midcast', 'BlueMagic', 'Efflux'): {'legs': 'BluEffLegs'},
        ('midcast', 'BlueMagic', 'Magical'): {'head': 'BluMagHead'},
        ('midcast', 'BlueMagic', 'Magical', 'Accuracy'): {'head': 'BluMagAccHead'},
        ('midcast', 'BlueMagic', 'Magical', 'Dark'): {'head': 'BluMagDarkHead'},
        ('midcast', 'BlueMagic', 'MagicAccuracy'): {'head': 'BluDebuffHead'},
        ('midcast', 'BlueMagic', 'BurstAffinity'): {'ring1': 'BluBaRing'},
        ('midcast', 'BlueMagic', 'Skill'): {'head': 'BluSkillHead'},
        ('midcast', 'BlueMagic', 'Buffs'): {'head': 'BluBuffsHead'},
        ('midcast', 'BlueMagic', 'Diffusion'): {'feet': 'BluDiffFeet'},
        ('midcast', 'BlueMagic', 'Healing'): {'head': 'BluHealHead'},
        ('utility', 'TH'): {'waist': 'BluThWaist'},
    })
    env = host[b'env']

    for sp_name, sub_key in [
        ('Thrashing Assault', b'STR'), ('Disseverment', b'DEX'),
        ('Cannonball', b'VIT'), ('Benthic Typhoon', b'AGI'), ('Heavy Strike', b'Accuracy'),
    ]:
        sp = _mk_spell(lua, sp_name, skill='Blue Magic')
        env[b'midcast'](sp)
        assert _last_paths(host) == [(b'midcast', b'BlueMagic', b'Physical', sub_key)]
        env[b'aftercast'](sp)

    env[b'self_command'](b'ps mode th On')
    host[b'buffactive'][164] = True
    host[b'buffactive'][457] = True
    thrash = _mk_spell(lua, 'Thrashing Assault', skill='Blue Magic')
    hostile = lua.table_from({b'id': 200, b'spawn_type': 16})
    thrash[b'target'] = hostile
    env[b'midcast'](thrash)
    assert _last_paths(host) == [
        (b'midcast', b'BlueMagic', b'Physical', b'STR'),
        (b'midcast', b'BlueMagic', b'ChainAffinity'),
        (b'midcast', b'BlueMagic', b'Efflux'),
        (b'utility', b'TH'),
    ]
    latest = _latest_gear(host)
    assert latest[b'head'] == b'BluStrHead' and latest[b'hands'] == b'BluCaHands'
    assert latest[b'legs'] == b'BluEffLegs' and latest[b'waist'] == b'BluThWaist'
    env[b'aftercast'](thrash)

    _clear_lua_table(host[b'buffactive'])
    env[b'self_command'](b'ps mode th Off')
    spectral = _mk_spell(lua, 'Spectral Floe', skill='Blue Magic')
    spectral[b'target'] = hostile
    env[b'midcast'](spectral)
    assert _last_paths(host) == [(b'midcast', b'BlueMagic', b'Magical')]
    env[b'aftercast'](spectral)

    tenebral = _mk_spell(lua, 'Tenebral Crush', skill='Blue Magic')
    env[b'midcast'](tenebral)
    assert _last_paths(host) == [(b'midcast', b'BlueMagic', b'Magical', b'Dark')]
    env[b'aftercast'](tenebral)

    cruel_joke = _mk_spell(lua, 'Cruel Joke', skill='Blue Magic')
    env[b'midcast'](cruel_joke)
    assert _last_paths(host) == [(b'midcast', b'BlueMagic', b'MagicAccuracy')]
    env[b'aftercast'](cruel_joke)

    env[b'self_command'](b'ps mode casting Accuracy')
    for spell, expected_paths in (
        (thrash, [(b'midcast', b'BlueMagic', b'Physical', b'STR'), (b'midcast', b'BlueMagic', b'Physical', b'Accuracy')]),
        (tenebral, [(b'midcast', b'BlueMagic', b'Magical', b'Dark'), (b'midcast', b'BlueMagic', b'Magical', b'Accuracy')]),
    ):
        env[b'midcast'](spell)
        assert _last_paths(host) == expected_paths
        env[b'aftercast'](spell)

    env[b'self_command'](b'ps mode th On')
    host[b'buffactive'][165] = True
    env[b'midcast'](spectral)
    assert _last_paths(host) == [
        (b'midcast', b'BlueMagic', b'Magical'),
        (b'midcast', b'BlueMagic', b'Magical', b'Accuracy'),
        (b'midcast', b'BlueMagic', b'BurstAffinity'),
        (b'utility', b'TH'),
    ]
    env[b'aftercast'](spectral)

    _clear_lua_table(host[b'buffactive'])
    occultation = _mk_spell(lua, 'Occultation', skill='Blue Magic')
    env[b'midcast'](occultation)
    assert _last_paths(host) == [(b'midcast', b'BlueMagic', b'Skill')]
    env[b'aftercast'](occultation)

    host[b'buffactive'][b'Diffusion'] = True
    mighty = _mk_spell(lua, 'Mighty Guard', skill='Blue Magic')
    env[b'midcast'](mighty)
    assert _last_paths(host) == [(b'midcast', b'BlueMagic', b'Buffs'), (b'midcast', b'BlueMagic', b'Diffusion')]
    env[b'aftercast'](mighty)

    fruit = _mk_spell(lua, 'Magic Fruit', skill='Blue Magic')
    env[b'midcast'](fruit)
    assert _last_paths(host) == [(b'midcast', b'BlueMagic', b'Healing')]


def test_wave1_smn_two_phase_blood_pacts_siphon_and_favor(lua):
    host = _wave1_host(lua, 'SMN', {
        ('idle',): {'head': 'SmnIdleHead'},
        ('idle', 'Perpetuation'): {'head': 'SmnPerpHead'},
        ('idle', 'Defensive'): {'head': 'SmnDefHead'},
        ('idle', 'AvatarFavor'): {'ring1': 'SmnFavorRing'},
        ('engaged',): {'head': 'SmnEngHead'},
        ('precast', 'FC'): {'head': 'SmnFcHead'},
        ('precast', 'FC', 'Summoning'): {'head': 'SmnFcSumHead'},
        ('precast', 'BP'): {'head': 'SmnBpPreHead'},
        ('precast', 'JA', 'Elemental Siphon'): {'head': 'SmnSiphonHead'},
        ('precast', 'JA', 'Elemental Siphon', 'LightDarkDay'): {'back': 'SmnSiphonDayBack'},
        ('pet_midcast', 'Physical'): {'head': 'SmnPhysHead'},
        ('pet_midcast', 'Physical', 'Accuracy'): {'head': 'SmnPhysAccHead'},
        ('pet_midcast', 'Physical', 'Single'): {'head': 'SmnSingleHead'},
        ('pet_midcast', 'Hybrid'): {'head': 'SmnHybridHead'},
        ('pet_midcast', 'Magical'): {'head': 'SmnMagHead'},
        ('pet_midcast', 'Ward'): {'head': 'SmnWardHead'},
        ('pet_midcast', 'Ward', 'Healing'): {'head': 'SmnWardHealHead'},
        ('pet_midcast', 'Ward', 'Debuff'): {'head': 'SmnWardDebuffHead'},
    })
    env = host[b'env']

    env[b'status_change'](b'Idle')
    assert _last_paths(host) == [(b'idle',)]
    host[b'pet'][b'isvalid'] = True
    host[b'buffactive'][b"Avatar's Favor"] = True
    env[b'status_change'](b'Idle')
    assert _last_paths(host) == [(b'idle', b'Perpetuation'), (b'idle', b'AvatarFavor')]
    latest = _latest_gear(host)
    assert latest[b'head'] == b'SmnPerpHead' and latest[b'ring1'] == b'SmnFavorRing'

    env[b'self_command'](b'ps mode idle Defensive')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'Defensive')]
    env[b'self_command'](b'ps mode idle Normal')
    _clear_lua_table(host[b'buffactive'])

    predator = _mk_spell(lua, 'Predator Claws', action_type='Ability', type='BloodPactRage', prefix='/pet')
    env[b'precast'](predator)
    assert _last_paths(host) == [(b'precast', b'BP')]
    after_precast_count = len(host[b'equipped'])
    env[b'aftercast'](predator)
    assert len(host[b'equipped']) == after_precast_count
    assert _last_paths(host) == [(b'precast', b'BP')]

    env[b'pet_midcast'](predator)
    assert _last_paths(host) == [(b'pet_midcast', b'Physical')]
    env[b'pet_aftercast']()
    assert _last_paths(host) == [(b'idle', b'Perpetuation')]

    env[b'self_command'](b'ps mode pact Accuracy')
    env[b'precast'](predator)
    env[b'aftercast'](predator)
    env[b'pet_midcast'](predator)
    assert _last_paths(host) == [(b'pet_midcast', b'Physical'), (b'pet_midcast', b'Physical', b'Accuracy')]
    env[b'pet_aftercast']()
    env[b'self_command'](b'ps mode pact Normal')

    pact_cases = [
        ('Shock Strike', 'BloodPactRage', [(b'pet_midcast', b'Physical', b'Single')]),
        ('Flaming Crush', 'BloodPactRage', [(b'pet_midcast', b'Hybrid')]),
        ('Meteor Strike', 'BloodPactRage', [(b'pet_midcast', b'Magical')]),
        ('Hastega II', 'BloodPactWard', [(b'pet_midcast', b'Ward')]),
        ('Healing Ruby II', 'BloodPactWard', [(b'pet_midcast', b'Ward', b'Healing')]),
        ('Mewing Lullaby', 'BloodPactWard', [(b'pet_midcast', b'Ward', b'Debuff')]),
    ]
    for name, bp_type, expected_paths in pact_cases:
        pact = _mk_spell(lua, name, action_type='Ability', type=bp_type, prefix='/pet')
        env[b'precast'](pact)
        env[b'aftercast'](pact)
        env[b'pet_midcast'](pact)
        assert _last_paths(host) == expected_paths
        env[b'pet_aftercast']()

    siphon = _mk_spell(lua, 'Elemental Siphon', action_type='Ability', prefix='/jobability')
    host[b'info'][b'day'] = 0
    env[b'precast'](siphon)
    assert _last_paths(host) == [(b'precast', b'JA', b'Elemental Siphon')]
    env[b'aftercast'](siphon)

    for day_id in (6, 7):
        host[b'info'][b'day'] = day_id
        env[b'precast'](siphon)
        assert _last_paths(host) == [(b'precast', b'JA', b'Elemental Siphon'), (b'precast', b'JA', b'Elemental Siphon', b'LightDarkDay')]
        env[b'aftercast'](siphon)


@pytest.mark.parametrize('named_sets', [False, True])
@pytest.mark.parametrize('idle_mode', [b'Normal', b'Perpetuation'])
def test_smn_named_avatar_idle_overlays(lua, named_sets, idle_mode):
    sets = {
        ('idle',): {'head': 'Idle'},
        ('idle', 'Perpetuation'): {'head': 'Perpetuation'},
        ('idle', 'Defensive'): {'head': 'Defensive'},
        ('idle', 'PetDT'): {'head': 'Pet Defense'},
        ('idle', 'Spirit'): {'head': 'Spirit'},
        ('idle', 'Avatar', 'Engaged'): {'hands': 'Pet Engaged', 'back': 'Engaged Back'},
        ('idle', 'Perpetuation', 'Day'): {'body': 'Day', 'back': 'Day Back'},
        ('idle', 'Perpetuation', 'Weather'): {'feet': 'Weather', 'back': 'Weather Back'},
        ('idle', 'AvatarFavor'): {'neck': 'Favor Base'},
        ('idle', 'AvatarFavor', 'AllOut'): {'ring1': 'Favor', 'back': 'Favor Back'},
        ('engaged',): {'head': 'Master Engaged'},
        ('precast', 'JA', 'Elemental Siphon'): {'head': 'Siphon'},
        ('pet_midcast', 'Spirit', 'WhiteMagic'): {'head': 'Spirit White'},
        ('pet_midcast', 'Spirit', 'Elemental'): {'head': 'Spirit Elemental'},
    }
    avatars = (b'Ifrit', b'Shiva', b'Garuda', b'Titan', b'Ramuh', b'Leviathan', b'Fenrir')
    if named_sets:
        for avatar in avatars:
            sets[('idle', 'Perpetuation', avatar.decode())] = {
                'legs': avatar.decode(), 'back': 'Named Back',
            }
    host = _wave1_host(lua, 'SMN', sets)
    env, pet, info = host[b'env'], host[b'pet'], host[b'info']
    env[b'self_command'](b'ps mode Idle ' + idle_mode)
    assert _latest_gear(host)[b'head'] == (b'Idle' if idle_mode == b'Normal' else b'Perpetuation')

    pet[b'isvalid'], pet[b'name'] = True, b'Unknown Pet'
    env[b'pet_change']()
    assert _latest_gear(host) == {b'head': b'Perpetuation'}

    info[b'day'], info[b'weather'] = 0, 1
    world = env[b'world']
    world[b'real_weather_id'], world[b'weather_id'] = 1, 4
    pet[b'name'] = b'Ifrit'
    env[b'pet_change']()
    assert (b'idle', b'Avatar', b'Engaged') not in _last_paths(host)
    pet[b'status'] = b'Engaged'
    env[b'pet_status_change']()
    expected = [
        (b'idle', b'Perpetuation'), (b'idle', b'Avatar', b'Engaged'),
        (b'idle', b'Perpetuation', b'Day'), (b'idle', b'Perpetuation', b'Weather'),
    ]
    if named_sets:
        expected.append((b'idle', b'Perpetuation', b'Ifrit'))
    assert _last_paths(host) == ([(b'idle',)] if idle_mode == b'Perpetuation' else []) + expected
    gear = _latest_gear(host)
    assert (gear[b'hands'], gear[b'body'], gear[b'feet']) == (b'Pet Engaged', b'Day', b'Weather')
    assert gear[b'back'] == (b'Named Back' if named_sets else b'Weather Back')
    host[b'buffactive'][431] = True
    env[b'self_command'](b'ps mode Favor AllOut')
    assert _last_paths(host)[-1] == (b'idle', b'AvatarFavor', b'AllOut')
    assert _latest_gear(host)[b'back'] == b'Favor Back'
    host[b'buffactive'][431] = None

    for mode, head in [(b'Defensive', b'Defensive'), (b'PetDT', b'Pet Defense')]:
        env[b'self_command'](b'ps mode Idle ' + mode)
        assert _latest_gear(host) == {b'head': head}
    env[b'self_command'](b'ps mode Idle ' + idle_mode)
    pet[b'status'] = b'Idle'
    env[b'status_change'](b'Engaged')
    assert _last_paths(host) == [(b'engaged',)]
    env[b'status_change'](b'Idle')

    for avatar in avatars:
        pet[b'name'] = avatar
        env[b'pet_change']()
        assert _latest_gear(host).get(b'legs') == (avatar if named_sets else None)

    for spirit in (b'Air Spirit', b'Fire Spirit', b'Light Spirit', b'Dark Spirit'):
        pet[b'name'], pet[b'status'] = spirit, 1
        env[b'pet_change']()
        assert _last_paths(host) == ([(b'idle',)] if idle_mode == b'Perpetuation' else []) + [(b'idle', b'Perpetuation'), (b'idle', b'Spirit')]
    for skill, path in [('Healing Magic', b'WhiteMagic'), ('Elemental Magic', b'Elemental')]:
        cast = _mk_spell(lua, 'Spirit spell', skill=skill)
        env[b'pet_midcast'](cast)
        assert _last_paths(host)[-1] == (b'pet_midcast', b'Spirit', path)
        env[b'pet_aftercast'](cast)
        assert _latest_gear(host)[b'head'] == b'Spirit'

    siphon = _mk_spell(lua, 'Elemental Siphon', action_type='Ability', prefix='/jobability')
    env[b'precast'](siphon)
    assert _last_paths(host) == [(b'precast', b'JA', b'Elemental Siphon')]
    env[b'aftercast'](siphon)
    assert _latest_gear(host)[b'head'] == b'Spirit'
    pet[b'isvalid'] = False
    env[b'pet_change']()
    assert _latest_gear(host)[b'head'] == (b'Idle' if idle_mode == b'Normal' else b'Perpetuation')


@pytest.mark.parametrize('specialization', [False, True])
@pytest.mark.parametrize('generic_accuracy', [False, True])
def test_smn_ifrit_magical_accuracy_follows_eligible_overlays(lua, specialization, generic_accuracy):
    magical = ('pet_midcast', 'Magical')
    sets = {
        ('idle',): {'head': 'Idle'},
        ('precast', 'BP'): {'head': 'Delay'},
        magical: {'head': 'Magical'},
        magical + ('Ifrit',): {'body': 'Ifrit', 'hands': 'Ifrit Hands'},
        magical + ('Merit',): {'legs': 'Merit'},
        magical + ('TPBonus',): {'body': 'TP Bonus', 'feet': 'TP Feet'},
        ('pet_midcast', 'Hybrid'): {'head': 'Hybrid'},
        ('pet_midcast', 'Hybrid', 'FlamingCrush'): {'neck': 'Flaming Crush'},
        ('pet_midcast', 'Physical', 'TPBonus'): {'feet': 'Physical TP Bonus'},
        ('pet_midcast', 'Ward'): {'head': 'Ward'},
    }
    if specialization:
        sets[magical + ('Ifrit', 'Accuracy')] = {'body': 'Ifrit Accuracy'}
    if generic_accuracy:
        sets[magical + ('Accuracy',)] = {'head': 'Magical Accuracy'}
    host = _wave1_host(lua, 'SMN', sets)
    env, pet = host[b'env'], host[b'pet']
    pet[b'isvalid'], pet[b'name'] = True, b'Ifrit'

    for name, limit in [('Meteor Strike', 749), ('Conflag Strike', 2350)]:
        pact = _mk_spell(lua, name, action_type='Ability', type='BloodPactRage', prefix='/pet')
        for mode in (b'Normal', b'Accuracy'):
            env[b'self_command'](b'ps mode Pact ' + mode)
            for tp in (limit, limit + 1, None):
                pet[b'tp'] = tp
                env[b'precast'](pact)
                assert _last_paths(host) == [(b'precast', b'BP')]
                env[b'aftercast'](pact)
                env[b'pet_midcast'](pact)
                base = (b'pet_midcast', b'Magical')
                has_generic = mode == b'Accuracy' and generic_accuracy
                paths = ([base, base + (b'Accuracy',)] if has_generic else [base]) + [base + (b'Ifrit',)]
                expected = {b'head': b'Magical Accuracy' if has_generic else b'Magical',
                            b'body': b'Ifrit', b'hands': b'Ifrit Hands'}
                if name == 'Meteor Strike':
                    paths.append(base + (b'Merit',))
                    expected[b'legs'] = b'Merit'
                if tp == limit:
                    paths.append(base + (b'TPBonus',))
                    expected.update({b'body': b'TP Bonus', b'feet': b'TP Feet'})
                if mode == b'Accuracy' and specialization:
                    paths.append(base + (b'Ifrit', b'Accuracy'))
                    expected[b'body'] = b'Ifrit Accuracy'
                assert _last_paths(host) == paths
                assert _latest_gear(host) == expected
                env[b'pet_aftercast'](pact)

    for avatar, valid, name, pact_type in [
        (b'Garuda', True, 'Wind Blade', 'BloodPactRage'),
        (b'Ifrit', False, 'Meteor Strike', 'BloodPactRage'),
        (b'Ifrit', True, 'Meteor Strike', 'BloodPactWard'),
        (b'Ifrit', True, 'Flaming Crush', 'BloodPactRage'),
    ]:
        pet[b'name'], pet[b'isvalid'], pet[b'tp'] = avatar, valid, 0
        pact = _mk_spell(lua, name, action_type='Ability', type=pact_type, prefix='/pet')
        env[b'pet_midcast'](pact)
        assert (b'pet_midcast', b'Magical', b'Ifrit', b'Accuracy') not in _last_paths(host)
        if name == 'Flaming Crush':
            assert _last_paths(host) == [
                (b'pet_midcast', b'Hybrid'), (b'pet_midcast', b'Hybrid', b'FlamingCrush'),
            ]
        env[b'pet_aftercast'](pact)


@pytest.mark.parametrize('tp', [0, 2350, 2351, None])
@pytest.mark.parametrize('mode', ['Normal', 'Accuracy'])
def test_smn_hybrid_pacts_exclude_physical_tp_bonus(lua, tp, mode):
    hybrid = ('pet_midcast', 'Hybrid')
    physical = ('pet_midcast', 'Physical')
    magical = ('pet_midcast', 'Magical')
    sets = {
        hybrid: {'head': 'Hybrid'},
        hybrid + ('FlamingCrush',): {'neck': 'Flaming Crush'},
        physical: {'head': 'Physical'},
        physical + ('TPBonus',): {'feet': 'Physical TP Bonus'},
        magical: {'head': 'Magical'},
        magical + ('TPBonus',): {'feet': 'Magical TP Bonus'},
    }
    host = _wave1_host(lua, 'SMN', sets)
    env, pet = host[b'env'], host[b'pet']
    pet[b'isvalid'], pet[b'tp'] = True, tp
    env[b'self_command'](b'ps mode Pact ' + mode.encode())

    for avatar, name, base, gear in [
        (b'Ifrit', 'Burning Strike', hybrid, {b'head': b'Hybrid'}),
        (b'Ifrit', 'Flaming Crush', hybrid, {b'head': b'Hybrid', b'neck': b'Flaming Crush'}),
        (b'Garuda', 'Predator Claws', physical, {b'head': b'Physical'}),
        (b'Ifrit', 'Conflag Strike', magical, {b'head': b'Magical'}),
    ]:
        pet[b'name'] = avatar
        pact = _mk_spell(lua, name, action_type='Ability', type='BloodPactRage', prefix='/pet')
        env[b'pet_midcast'](pact)
        paths = [base]
        if name == 'Flaming Crush':
            paths.append(hybrid + ('FlamingCrush',))
        if base != hybrid and tp is not None and tp <= 2350:
            paths.append(base + ('TPBonus',))
            gear[b'feet'] = base[1].encode() + b' TP Bonus'
        assert _last_paths(host) == [tuple(part.encode() for part in path) for path in paths]
        assert _latest_gear(host) == gear
        env[b'pet_aftercast'](pact)


@pytest.mark.parametrize('specialization', [False, True])
def test_smn_ifrit_magical_accuracy_conduit_hold(lua, specialization):
    sets = {
        ('idle',): {'head': 'Idle'},
        ('precast', 'BP'): {'head': 'Delay'},
        ('pet_midcast', 'Magical'): {'head': 'Pact'},
    }
    if specialization:
        sets[('pet_midcast', 'Magical', 'Ifrit', 'Accuracy')] = {'head': 'Ifrit Accuracy'}
    host = _wave1_host(lua, 'SMN', sets)
    env, pet = host[b'env'], host[b'pet']
    pet[b'isvalid'], pet[b'name'], pet[b'id'] = True, b'Ifrit', 700
    env[b'self_command'](b'ps mode Pact Accuracy')
    env[b'self_command'](b'ps mode Conduit Hold')
    host[b'buffactive'][504] = True
    pact = _mk_spell(lua, 'Meteor Strike', action_type='Ability', type='BloodPactRage', prefix='/pet', id=551)
    for interrupted in (True, False):
        before = len(host[b'equipped'])
        env[b'precast'](pact)
        assert len(host[b'equipped']) == before
        env[b'aftercast'](pact)
        env[b'pet_midcast'](pact)
        pact_head = b'Ifrit Accuracy' if specialization else b'Pact'
        assert _latest_gear(host)[b'head'] == pact_head
        pact[b'interrupted'] = interrupted
        env[b'pet_aftercast'](pact)
        assert _latest_gear(host)[b'head'] == (b'Idle' if interrupted else pact_head)
        assert (host[b'session'][b'pet_hold'] is None) == interrupted
    pet[b'isvalid'] = False
    env[b'pet_change']()
    assert host[b'session'][b'pet_hold'] is None
    assert _latest_gear(host)[b'head'] == b'Idle'


@pytest.mark.parametrize('overlays', [False, True])
@pytest.mark.parametrize('idle_mode', [b'Normal', b'Perpetuation'])
def test_smn_named_spirit_idle_overlays(lua, overlays, idle_mode):
    names = (b'Air Spirit', b'Fire Spirit', b'Light Spirit')
    sets = {
        ('idle',): {'head': 'Idle'},
        ('idle', 'Perpetuation'): {'head': 'Perpetuation'},
        ('idle', 'Spirit'): {'body': 'Generic Spirit', 'feet': 'Spirit Feet'},
        ('idle', 'Defensive'): {'head': 'Defensive'},
        ('idle', 'PetDT'): {'head': 'Pet Defense'},
    }
    if overlays:
        for name in names + (b'Dark Spirit', b'Carbuncle'):
            sets[('idle', 'Spirit', name.decode())] = {'body': name.decode()}
    host = _wave1_host(lua, 'SMN', sets)
    env, pet = host[b'env'], host[b'pet']
    env[b'self_command'](b'ps mode Idle ' + idle_mode)
    pet[b'isvalid'] = True
    base = (b'idle', b'Perpetuation')
    generic = (b'idle', b'Spirit')

    for name in (b'Dark Spirit',) + names:
        pet[b'name'] = name
        env[b'pet_change']()
        named = overlays and name in names
        assert _last_paths(host) == ([(b'idle',)] if idle_mode == b'Perpetuation' else []) + [base, generic] + ([generic + (name,)] if named else [])
        assert _latest_gear(host) == {
            b'head': b'Perpetuation', b'body': name if named else b'Generic Spirit', b'feet': b'Spirit Feet',
        }

    for mode, head in [(b'Defensive', b'Defensive'), (b'PetDT', b'Pet Defense')]:
        env[b'self_command'](b'ps mode Idle ' + mode)
        assert _last_paths(host) == [(b'idle',), (b'idle', mode)]
        assert _latest_gear(host) == {b'head': head}
    env[b'self_command'](b'ps mode Idle ' + idle_mode)
    pet[b'isvalid'] = False
    env[b'pet_change']()
    assert _last_paths(host) == ([(b'idle',)] if idle_mode == b'Normal' else [(b'idle',), base])
    assert _latest_gear(host) == {b'head': b'Idle' if idle_mode == b'Normal' else b'Perpetuation'}

    pet[b'isvalid'], pet[b'name'] = True, b'Carbuncle'
    env[b'pet_change']()
    assert _last_paths(host) == ([(b'idle',)] if idle_mode == b'Perpetuation' else []) + [base]
    assert _latest_gear(host) == {b'head': b'Perpetuation'}


@pytest.mark.parametrize('overlays', [False, True])
def test_smn_engaged_perpetuation_opt_in_and_restore(lua, overlays):
    prefix = ('engaged', 'Perpetuation')
    named = (b'Carbuncle', b'Cait Sith', b'Air Spirit', b'Fire Spirit', b'Light Spirit')
    sets = {
        ('idle',): {'head': 'Idle'},
        ('idle', 'Avatar', 'Engaged'): {'hands': 'Idle With Engaged Avatar'},
        ('engaged',): {'head': 'Engaged'},
        ('engaged', 'Accuracy'): {'head': 'Accuracy'},
        ('engaged', 'Defensive'): {'head': 'Defensive'},
        ('precast', 'FC'): {'head': 'Casting'},
    }
    if overlays:
        sets.update({
            prefix: {'back': 'Perpetuation', 'body': 'Perpetuation Body'},
            prefix + ('AvatarEngaged',): {'body': 'Avatar Engaged', 'hands': 'Pet Hands'},
            prefix + ('Weather',): {'body': 'Weather', 'feet': 'Weather Feet'},
        })
        for name in named:
            sets[prefix + (name.decode(),)] = {'body': name.decode()}
    host = _wave1_host(lua, 'SMN', sets)
    env, pet, player, info = host[b'env'], host[b'pet'], host[b'player'], host[b'info']
    world = env[b'world']
    info[b'day'], info[b'weather'] = 6, 18
    pet[b'isvalid'], pet[b'name'], pet[b'status'] = True, b'Carbuncle', 1

    env[b'pet_change']()
    assert _latest_gear(host) == {b'head': b'Idle', b'hands': b'Idle With Engaged Avatar'}
    env[b'self_command'](b'ps mode EngagedPerpetuation On')
    assert _latest_gear(host) == {b'head': b'Idle', b'hands': b'Idle With Engaged Avatar'}
    env[b'self_command'](b'ps mode EngagedPerpetuation Off')
    player[b'status'] = b'Engaged'
    env[b'status_change'](b'Engaged')
    assert _latest_gear(host) == {b'head': b'Engaged'}
    env[b'self_command'](b'ps mode Engaged Accuracy')
    assert _latest_gear(host) == {b'head': b'Accuracy'}

    env[b'self_command'](b'ps mode EngagedPerpetuation On')
    assert _latest_gear(host) == (
        {b'head': b'Accuracy', b'back': b'Perpetuation', b'body': b'Carbuncle', b'hands': b'Pet Hands'}
        if overlays else {b'head': b'Accuracy'}
    )
    world[b'real_weather_id'], world[b'weather_id'] = 18, 16
    env[b'status_change'](1)
    base = (b'engaged', b'Perpetuation')
    assert _last_paths(host) == [(b'engaged',), (b'engaged', b'Accuracy')] + ([
        base, base + (b'AvatarEngaged',), base + (b'Weather',), base + (b'Carbuncle',),
    ] if overlays else [])
    assert _latest_gear(host).get(b'feet') == (b'Weather Feet' if overlays else None)

    spell = _mk_spell(lua, 'Cure')
    env[b'precast'](spell)
    assert _latest_gear(host) == {b'head': b'Casting'}
    world[b'weather_id'] = 18
    before = len(host[b'equipped'])
    env[b'status_change'](b'Engaged')
    assert len(host[b'equipped']) == before
    env[b'aftercast'](spell)
    assert _latest_gear(host)[b'head'] == b'Accuracy'
    assert b'feet' not in _latest_gear(host)

    pet[b'status'], pet[b'name'] = b'Idle', b'Ifrit'
    info[b'weather'] = 4
    env[b'pet_status_change']()
    expected = {b'head': b'Accuracy'}
    if overlays:
        expected.update({b'back': b'Perpetuation', b'body': b'Weather', b'feet': b'Weather Feet'})
    assert _latest_gear(host) == expected
    pet[b'status'] = b'Engaged'
    env[b'pet_status_change']()
    if overlays:
        expected[b'hands'] = b'Pet Hands'
    assert _latest_gear(host) == expected

    env[b'gearswap'][b'res'][b'weather'][20] = lua.table_from({b'element': 2, b'intensity': 1})
    for name, weather in zip(named, (16, 16, 20, 4, 16)):
        pet[b'name'], info[b'weather'] = name, weather
        env[b'pet_change']()
        expected = {b'head': b'Accuracy'}
        if overlays:
            expected.update({b'back': b'Perpetuation', b'body': name, b'feet': b'Weather Feet'})
            if not name.endswith(b'Spirit'):
                expected[b'hands'] = b'Pet Hands'
        assert _latest_gear(host) == expected

    for name in (b'Dark Spirit', b'Unknown Pet'):
        pet[b'name'] = name
        env[b'pet_change']()
        assert _latest_gear(host) == {b'head': b'Accuracy'}
    pet[b'name'] = b'Carbuncle'
    env[b'self_command'](b'ps mode Engaged Defensive')
    assert _latest_gear(host)[b'head'] == b'Defensive'
    assert _latest_gear(host).get(b'body') == (b'Carbuncle' if overlays else None)
    pet[b'isvalid'] = False
    env[b'pet_change']()
    assert _latest_gear(host) == {b'head': b'Defensive'}
    pet[b'isvalid'] = True
    env[b'pet_change']()
    assert _latest_gear(host).get(b'body') == (b'Carbuncle' if overlays else None)
    env[b'self_command'](b'ps mode EngagedPerpetuation Off')
    assert _latest_gear(host) == {b'head': b'Defensive'}


@pytest.mark.parametrize('overlays', [False, True])
def test_smn_engaged_perpetuation_preserves_locks_and_held_pact(lua, overlays):
    sets = {
        ('idle',): {'head': 'Idle'},
        ('engaged',): {'head': 'Engaged', 'main': 'Engaged Staff'},
        ('engaged', 'Defensive'): {'head': 'Defense'},
        ('pet_midcast', 'Magical'): {'head': 'Pact', 'main': 'Pact Staff'},
    }
    if overlays:
        sets[('engaged', 'Perpetuation')] = {'head': 'Perpetuation', 'main': 'Perpetuation Staff'}
    host = _wave1_host(lua, 'SMN', sets, settings_lua=(
        "return {schema=1,kind='settings',shared={},jobs={SMN={default_modes={EngagedPerpetuation='On'}}}}"
    ))
    env, pet = host[b'env'], host[b'pet']
    host[b'player'][b'status'] = b'Engaged'
    pet[b'isvalid'], pet[b'name'], pet[b'id'] = True, b'Ifrit', 700
    env[b'pet_change']()
    restore_head = b'Perpetuation' if overlays else b'Engaged'
    assert _latest_gear(host)[b'head'] == restore_head
    env[b'self_command'](b'ps lock weapon')
    env[b'self_command'](b'ps mode Conduit Hold')
    host[b'buffactive'][504] = True
    pact = _mk_spell(lua, 'Meteor Strike', action_type='Ability', type='BloodPactRage', prefix='/pet', id=551)
    env[b'pet_midcast'](pact)
    assert _latest_gear(host) == {b'head': b'Pact'}
    env[b'pet_aftercast'](pact)
    assert _latest_gear(host) == {b'head': b'Pact'}
    env[b'self_command'](b'ps lock defense')
    assert _latest_gear(host) == {b'head': b'Defense'}
    env[b'self_command'](b'ps lock defense')
    assert _latest_gear(host) == {b'head': b'Pact'}
    host[b'buffactive'][504] = None
    env[b'buff_change'](b'Astral Conduit', False, lua.table_from({b'id': 504}))
    assert _latest_gear(host) == {b'head': restore_head}


def test_wave2_geo_luopan_idle_geomancy_entrust_and_bolster(lua):
    host = _wave1_host(lua, 'GEO', {
        ('idle',): {'head': 'GeoIdleHead'},
        ('idle', 'Pet'): {'head': 'GeoPetHead'},
        ('idle', 'Defensive'): {'head': 'GeoDefHead'},
        ('engaged',): {'head': 'GeoEngHead'},
        ('precast', 'FC'): {'head': 'GeoFcHead'},
        ('precast', 'FC', 'Geomancy'): {'head': 'GeoFcGeoHead'},
        ('precast', 'FC', 'Impact'): {'body': 'GeoFcImpactBody'},
        ('midcast', 'Geomancy'): {'head': 'GeoGeoHead'},
        ('midcast', 'Indicolure'): {'head': 'GeoIndiHead'},
        ('midcast', 'Indicolure', 'Entrust'): {'main': 'GeoEntrustMain'},
        ('midcast', 'Elemental'): {'head': 'GeoNukeHead'},
        ('midcast', 'Elemental', 'MagicBurst'): {'ring1': 'GeoMbRing'},
        ('midcast', 'Impact'): {'body': 'GeoImpactBody'},
        ('buff', 'Bolster'): {'body': 'GeoBolsterBody'},
        ('buff', 'Blaze of Glory'): {'hands': 'GeoBogHands'},
        ('buff', 'Ecliptic Attrition'): {'legs': 'GeoEclipLegs'},
    }, settings_lua="return {schema=1,kind='settings',shared={features={required_gear={enabled=false}}}}")
    env = host[b'env']

    env[b'status_change'](b'Idle')
    assert _last_paths(host) == [(b'idle',)]
    host[b'pet'][b'isvalid'] = True
    env[b'status_change'](b'Idle')
    assert _last_paths(host) == [(b'idle', b'Pet')]
    env[b'self_command'](b'ps mode idle Defensive')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'Defensive')]
    env[b'self_command'](b'ps mode idle Normal')

    geo_spell = _mk_spell(lua, 'Geo-Frailty', skill='Geomancy')
    env[b'precast'](geo_spell)
    assert _last_paths(host) == [(b'precast', b'FC', b'Geomancy')]
    host[b'buffactive'][b'Bolster'] = True
    host[b'buffactive'][b'Blaze of Glory'] = True
    host[b'buffactive'][b'Ecliptic Attrition'] = True
    env[b'midcast'](geo_spell)
    assert _last_paths(host) == [
        (b'midcast', b'Geomancy'), (b'buff', b'Bolster'),
        (b'buff', b'Blaze of Glory'), (b'buff', b'Ecliptic Attrition'),
    ]
    latest = _latest_gear(host)
    assert latest[b'head'] == b'GeoGeoHead' and latest[b'body'] == b'GeoBolsterBody'
    assert latest[b'hands'] == b'GeoBogHands' and latest[b'legs'] == b'GeoEclipLegs'
    env[b'aftercast'](geo_spell)

    _clear_lua_table(host[b'buffactive'])
    indi = _mk_spell(lua, 'Indi-Haste', skill='Geomancy', target_type='SELF')
    env[b'midcast'](indi)
    assert _last_paths(host) == [(b'midcast', b'Indicolure')]
    env[b'aftercast'](indi)

    host[b'buffactive'][b'Entrust'] = True
    indi_other = _mk_spell(lua, 'Indi-Fury', skill='Geomancy', target_type='PLAYER')
    env[b'midcast'](indi_other)
    assert _last_paths(host) == [(b'midcast', b'Indicolure'), (b'midcast', b'Indicolure', b'Entrust')]
    env[b'aftercast'](indi_other)

    _clear_lua_table(host[b'buffactive'])
    env[b'self_command'](b'ps mode burst On')
    fire5 = _mk_spell(lua, 'Fire V', skill='Elemental Magic')
    env[b'midcast'](fire5)
    assert _last_paths(host) == [(b'midcast', b'Elemental'), (b'midcast', b'Elemental', b'MagicBurst')]
    env[b'aftercast'](fire5)

    impact = _mk_spell(lua, 'Impact', skill='Elemental Magic')
    env[b'precast'](impact)
    assert _last_paths(host) == [(b'precast', b'FC', b'Impact')]
    env[b'midcast'](impact)
    assert _last_paths(host) == [(b'midcast', b'Impact')]


def test_wave2_brd_dummy_vs_potency_songs_debuffs_and_ja_overlays(lua):
    host = _wave1_host(lua, 'BRD', {
        ('idle',): {'head': 'BrdIdleHead'},
        ('engaged',): {'head': 'BrdEngHead'},
        ('engaged', 'DW'): {'head': 'BrdDwHead'},
        ('precast', 'FC'): {'head': 'BrdFcHead'},
        ('precast', 'FC', 'Song'): {'head': 'BrdFcSongHead'},
        ('precast', 'FC', 'Honor March'): {'range': 'BrdMarsyasPre'},
        ('midcast', 'Song'): {'head': 'BrdSongHead'},
        ('midcast', 'Song', 'Dummy'): {'range': 'BrdDaurdabla'},
        ('midcast', 'Song', 'Duration'): {'head': 'BrdDurHead'},
        ('midcast', 'Song', 'Honor March'): {'range': 'BrdMarsyasMid'},
        ('midcast', 'Song', 'March'): {'hands': 'BrdMarchHands'},
        ('midcast', 'Song', 'Minuet'): {'body': 'BrdMinuetBody'},
        ('midcast', 'Song', 'Scherzo'): {'feet': 'BrdScherzoFeet'},
        ('midcast', 'Song', 'Debuff'): {'head': 'BrdDebuffHead'},
        ('midcast', 'Song', 'Debuff', 'MagicAccuracy'): {'head': 'BrdDebuffAccHead'},
        ('midcast', 'Song', 'Horde Lullaby'): {'range': 'BrdHarp'},
        ('midcast', 'Song', 'Elegy'): {'neck': 'BrdElegyNeck'},
        ('midcast', 'Song', 'Threnody'): {'body': 'BrdThrenBody'},
        ('buff', 'Nightingale'): {'feet': 'BrdNightFeet'},
        ('buff', 'Troubadour'): {'body': 'BrdTroubBody'},
        ('buff', 'Marcato'): {'neck': 'BrdMarcatoNeck'},
    }, sub_job='NIN', sub_job_id=13, settings_lua="return {schema=1,kind='settings',shared={features={required_gear={enabled=false}}}}")
    env = host[b'env']

    env[b'status_change'](b'Engaged')
    assert _last_paths(host) == [(b'engaged',), (b'engaged', b'DW')]   # DW laid over engaged (2026-12-06)

    honor = _mk_spell(lua, 'Honor March', type='BardSong', skill='Singing')
    env[b'precast'](honor)
    assert _last_paths(host) == [(b'precast', b'FC', b'Song'), (b'precast', b'FC', b'Honor March')]

    host[b'buffactive'][347] = True
    host[b'buffactive'][348] = True
    host[b'buffactive'][231] = True
    env[b'midcast'](honor)
    assert _last_paths(host) == [
        (b'midcast', b'Song', b'Duration'), (b'midcast', b'Song', b'Honor March'),
        (b'buff', b'Nightingale'), (b'buff', b'Troubadour'), (b'buff', b'Marcato'),
    ]
    latest = _latest_gear(host)
    assert latest[b'range'] == b'BrdMarsyasMid' and latest[b'feet'] == b'BrdNightFeet'
    env[b'aftercast'](honor)

    _clear_lua_table(host[b'buffactive'])
    for song_name, family in [('Victory March', b'March'), ('Valor Minuet V', b'Minuet'), ("Sentinel's Scherzo", b'Scherzo')]:
        sp = _mk_spell(lua, song_name, type='BardSong', skill='Singing')
        env[b'midcast'](sp)
        assert _last_paths(host) == [(b'midcast', b'Song', b'Duration'), (b'midcast', b'Song', family)]
        env[b'aftercast'](sp)

    env[b'self_command'](b'ps mode song Dummy')
    host[b'buffactive'][347] = True
    dummy_song = _mk_spell(lua, 'Valor Minuet', type='BardSong', skill='Singing')
    env[b'midcast'](dummy_song)
    assert _last_paths(host) == [(b'midcast', b'Song'), (b'midcast', b'Song', b'Dummy')]
    assert _latest_gear(host)[b'range'] == b'BrdDaurdabla'
    env[b'aftercast'](dummy_song)

    env[b'self_command'](b'ps mode song Potency')
    horde = _mk_spell(lua, 'Horde Lullaby II', type='BardSong', skill='Singing')
    env[b'midcast'](horde)
    assert _last_paths(host) == [(b'midcast', b'Song', b'Debuff'), (b'midcast', b'Song', b'Horde Lullaby')]
    env[b'aftercast'](horde)

    env[b'self_command'](b'ps mode casting MagicAccuracy')
    threnody = _mk_spell(lua, 'Fire Threnody II', type='BardSong', skill='Singing')
    env[b'midcast'](threnody)
    assert _last_paths(host) == [(b'midcast', b'Song', b'Debuff'), (b'midcast', b'Song', b'Debuff', b'MagicAccuracy'), (b'midcast', b'Song', b'Threnody')]


def test_wave2_cor_rolls_luzaf_quick_draw_flurry_and_elemental_ws(lua):
    host = _wave1_host(lua, 'COR', {
        ('idle',): {'head': 'CorIdleHead'},
        ('engaged',): {'head': 'CorEngHead'},
        ('engaged', 'DW'): {'head': 'CorDwHead'},
        ('precast', 'FC'): {'head': 'CorFcHead'},
        ('precast', 'RA'): {'head': 'CorPreshotHead'},
        ('precast', 'RA', 'Flurry1'): {'head': 'CorFlurry1Head'},
        ('precast', 'RA', 'Flurry2'): {'head': 'CorFlurry2Head'},
        ('precast', 'JA', 'Phantom Roll'): {'head': 'CorRollHead'},
        ('precast', 'JA', 'Phantom Roll', 'Luzaf'): {'ring1': 'CorLuzafRing'},
        ('precast', 'JA', "Caster's Roll"): {'legs': 'CorCasterLegs'},
        ('precast', 'JA', 'Quick Draw', 'Damage'): {'head': 'CorQdDmgHead'},
        ('precast', 'JA', 'Quick Draw', 'Accuracy'): {'head': 'CorQdAccHead'},
        ('precast', 'JA', 'Quick Draw', 'StoreTP'): {'head': 'CorQdStpHead'},
        ('precast', 'JA', 'Quick Draw', 'Weather'): {'waist': 'CorQdObiWaist'},
        ('precast', 'WS', 'Leaden Salute'): {'head': 'CorLeadenHead'},
        ('precast', 'WS', 'Leaden Salute', 'Weather'): {'waist': 'CorLeadenObi'},
        ('precast', 'WS', 'Wildfire'): {'head': 'CorWildHead'},
        ('precast', 'WS', 'Wildfire', 'Weather'): {'waist': 'CorWildObi'},
        ('midcast', 'RA'): {'head': 'CorMidRaHead'},
        ('midcast', 'RA', 'Accuracy'): {'head': 'CorMidRaAccHead'},
        ('midcast', 'RA', 'TripleShot'): {'body': 'CorTripleBody'},
        ('midcast', 'RA', 'Aftermath'): {'legs': 'CorAmLegs'},
    }, sub_job='NIN', sub_job_id=13)
    env = host[b'env']

    caster = _mk_spell(lua, "Caster's Roll", action_type='Ability', type='CorsairRoll', prefix='/jobability')
    env[b'precast'](caster)
    assert _last_paths(host) == [
        (b'precast', b'JA', b'Phantom Roll'),
        (b'precast', b'JA', b'Phantom Roll', b'Luzaf'),
        (b'precast', b'JA', b"Caster's Roll"),
    ]
    env[b'aftercast'](caster)

    env[b'self_command'](b'ps mode luzaf Off')
    chaos = _mk_spell(lua, 'Chaos Roll', action_type='Ability', type='CorsairRoll', prefix='/jobability')
    env[b'precast'](chaos)
    assert _last_paths(host) == [(b'precast', b'JA', b'Phantom Roll')]
    env[b'aftercast'](chaos)

    fire_shot = _mk_spell(lua, 'Fire Shot', action_type='Ability', type='CorsairShot', prefix='/jobability')
    host[b'info'][b'day'] = 1
    host[b'info'][b'weather'] = 1
    env[b'precast'](fire_shot)
    assert _last_paths(host) == [(b'precast', b'JA', b'Quick Draw', b'Damage')]
    env[b'aftercast'](fire_shot)

    host[b'info'][b'day'] = 0
    env[b'precast'](fire_shot)
    assert _last_paths(host) == [(b'precast', b'JA', b'Quick Draw', b'Damage'), (b'precast', b'JA', b'Quick Draw', b'Weather')]
    env[b'aftercast'](fire_shot)

    host[b'info'][b'day'] = 6
    light_shot = _mk_spell(lua, 'Light Shot', action_type='Ability', type='CorsairShot', prefix='/jobability')
    env[b'precast'](light_shot)
    assert _last_paths(host) == [(b'precast', b'JA', b'Quick Draw', b'Accuracy'), (b'precast', b'JA', b'Quick Draw', b'Weather')]
    env[b'aftercast'](light_shot)

    env[b'self_command'](b'ps mode qd StoreTP')
    dark_shot = _mk_spell(lua, 'Dark Shot', action_type='Ability', type='CorsairShot', prefix='/jobability')
    env[b'precast'](dark_shot)
    assert _last_paths(host) == [(b'precast', b'JA', b'Quick Draw', b'StoreTP')]
    env[b'aftercast'](dark_shot)

    ra = _mk_spell(lua, 'Ranged', action_type='Ranged Attack', type='Ranged Attack', prefix='/range')
    env[b'precast'](ra)
    assert _last_paths(host) == [(b'precast', b'RA')]
    host[b'buffactive'][b'Flurry II'] = True
    env[b'precast'](ra)
    assert _last_paths(host) == [(b'precast', b'RA', b'Flurry2')]
    env[b'self_command'](b'ps mode flurry Flurry1')
    env[b'precast'](ra)
    assert _last_paths(host) == [(b'precast', b'RA'), (b'precast', b'RA', b'Flurry1')]

    host[b'buffactive'][b'Triple Shot'] = True
    host[b'buffactive'][b'Aftermath: Lv.3'] = True
    env[b'self_command'](b'ps mode ranged Accuracy')
    env[b'midcast'](ra)
    assert _last_paths(host) == [(b'midcast', b'RA'), (b'midcast', b'RA', b'Accuracy'), (b'midcast', b'RA', b'TripleShot'), (b'midcast', b'RA', b'Aftermath')]
    env[b'aftercast'](ra)

    host[b'info'][b'day'] = 7
    leaden = _mk_spell(lua, 'Leaden Salute', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill', id=209)
    env[b'precast'](leaden)
    assert _last_paths(host) == [(b'precast', b'WS', b'Leaden Salute'), (b'precast', b'WS', b'Leaden Salute', b'Weather')]


def test_wave2_whm_solace_cure_curaga_cursna_caress_and_bars(lua):
    host = _wave1_host(lua, 'WHM', {
        ('idle',): {'head': 'WhmIdleHead'},
        ('idle', 'Sublimation'): {'waist': 'WhmSubWaist'},
        ('idle', 'Refresh'): {'head': 'WhmRefreshHead'},
        ('engaged',): {'head': 'WhmEngHead'},
        ('precast', 'FC'): {'head': 'WhmFcHead'},
        ('precast', 'FC', 'Cure'): {'head': 'WhmFcCureHead'},
        ('precast', 'FC', 'StatusRemoval'): {'head': 'WhmFcSrHead'},
        ('midcast', 'Cure'): {'head': 'WhmCureHead'},
        ('midcast', 'Cure', 'Solace'): {'body': 'WhmSolaceBody'},
        ('midcast', 'Cure', 'LightDayWeather'): {'back': 'WhmLightBack'},
        ('midcast', 'Curaga'): {'head': 'WhmCuragaHead'},
        ('midcast', 'Curaga', 'LightDayWeather'): {'back': 'WhmCuragaLightBack'},
        ('midcast', 'Cursna'): {'head': 'WhmCursnaHead'},
        ('midcast', 'StatusRemoval'): {'head': 'WhmSrHead'},
        ('midcast', 'Erase'): {'neck': 'WhmEraseNeck'},
        ('midcast', 'Esuna'): {'main': 'WhmEsunaMain'},
        ('midcast', 'BarElement'): {'head': 'WhmBarElemHead'},
        ('midcast', 'BarStatus'): {'head': 'WhmBarStatHead'},
        ('midcast', 'Auspice'): {'feet': 'WhmAuspiceFeet'},
        ('buff', 'Afflatus Solace'): {'back': 'WhmSolaceBack'},
        ('buff', 'Afflatus Misery'): {'legs': 'WhmMiseryLegs'},
        ('buff', 'Divine Caress'): {'hands': 'WhmCaressHands'},
    })
    env = host[b'env']

    host[b'buffactive'][187] = True
    env[b'status_change'](b'Idle')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'Sublimation')]
    env[b'self_command'](b'ps mode idle Refresh')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'Refresh')]
    env[b'self_command'](b'ps mode idle Normal')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'Sublimation')]

    _clear_lua_table(host[b'buffactive'])
    cure5 = _mk_spell(lua, 'Cure V', skill='Healing Magic')
    env[b'precast'](cure5)
    assert _last_paths(host) == [(b'precast', b'FC', b'Cure')]
    env[b'midcast'](cure5)
    assert _last_paths(host) == [(b'midcast', b'Cure')]
    env[b'aftercast'](cure5)

    host[b'buffactive'][b'Afflatus Solace'] = True
    host[b'info'][b'day'] = 6
    env[b'midcast'](cure5)
    assert _last_paths(host) == [
        (b'midcast', b'Cure', b'Solace'), (b'buff', b'Afflatus Solace'), (b'midcast', b'Cure', b'LightDayWeather'),
    ]
    env[b'aftercast'](cure5)

    curaga3 = _mk_spell(lua, 'Curaga III', skill='Healing Magic')
    env[b'midcast'](curaga3)
    assert _last_paths(host) == [(b'midcast', b'Curaga'), (b'midcast', b'Curaga', b'LightDayWeather')]
    env[b'aftercast'](curaga3)

    _clear_lua_table(host[b'buffactive'])
    host[b'buffactive'][b'Divine Caress'] = True
    cursna = _mk_spell(lua, 'Cursna', skill='Healing Magic')
    env[b'precast'](cursna)
    assert _last_paths(host) == [(b'precast', b'FC', b'StatusRemoval')]
    env[b'midcast'](cursna)
    assert _last_paths(host) == [(b'midcast', b'Cursna'), (b'buff', b'Divine Caress')]
    env[b'aftercast'](cursna)

    paralyna = _mk_spell(lua, 'Paralyna', skill='Healing Magic')
    env[b'midcast'](paralyna)
    assert _last_paths(host) == [(b'midcast', b'StatusRemoval'), (b'buff', b'Divine Caress')]
    env[b'aftercast'](paralyna)

    host[b'buffactive'][b'Afflatus Misery'] = True
    esuna = _mk_spell(lua, 'Esuna', skill='Healing Magic')
    env[b'midcast'](esuna)
    assert _last_paths(host) == [(b'midcast', b'Esuna'), (b'buff', b'Afflatus Misery')]
    env[b'aftercast'](esuna)

    erase = _mk_spell(lua, 'Erase', skill='Enhancing Magic')
    env[b'midcast'](erase)
    assert _last_paths(host) == [(b'midcast', b'Erase')]
    env[b'aftercast'](erase)

    _clear_lua_table(host[b'buffactive'])
    host[b'buffactive'][b'Afflatus Solace'] = True
    barfira = _mk_spell(lua, 'Barfira', skill='Enhancing Magic')
    env[b'midcast'](barfira)
    assert _last_paths(host) == [(b'midcast', b'BarElement'), (b'buff', b'Afflatus Solace')]
    env[b'aftercast'](barfira)

    for sp_name, expected_path in [('Barparalyzra', (b'midcast', b'BarStatus')), ('Auspice', (b'midcast', b'Auspice'))]:
        sp = _mk_spell(lua, sp_name, skill='Enhancing Magic')
        env[b'midcast'](sp)
        assert _last_paths(host) == [expected_path]
        env[b'aftercast'](sp)


def test_wave2_blm_free_nuke_magic_burst_spaekona_weather_death_and_manawall(lua):
    host = _wave1_host(lua, 'BLM', {
        ('idle',): {'head': 'BlmIdleHead'},
        ('idle', 'ManaWall'): {'head': 'BlmIdleMwHead'},
        ('idle', 'Death'): {'head': 'BlmIdleDeathHead'},
        ('idle', 'Refresh'): {'head': 'BlmIdleRefreshHead'},
        ('engaged',): {'head': 'BlmEngHead'},
        ('precast', 'FC'): {'head': 'BlmFcHead'},
        ('precast', 'FC', 'Elemental'): {'head': 'BlmFcElemHead'},
        ('precast', 'FC', 'Death'): {'head': 'BlmFcDeathHead'},
        ('midcast', 'Elemental'): {'head': 'BlmNukeHead'},
        ('midcast', 'Elemental', 'MagicAccuracy'): {'head': 'BlmNukeAccHead'},
        ('midcast', 'Elemental', 'Spaekona'): {'body': 'BlmSpaekonaBody'},
        ('midcast', 'Elemental', 'MagicBurst'): {'body': 'BlmMbBody', 'ring1': 'BlmMbRing'},
        ('midcast', 'Elemental', 'Weather'): {'waist': 'BlmObiWaist'},
        ('midcast', 'Elemental', 'Debuff'): {'legs': 'BlmDebuffLegs'},
        ('midcast', 'Death'): {'head': 'BlmDeathHead', 'body': 'BlmDeathBody'},
        ('midcast', 'Death', 'MagicBurst'): {'ring1': 'BlmDeathMbRing'},
        ('buff', 'Mana Wall'): {'feet': 'BlmMwFeet'},
        ('buff', 'Elemental Seal'): {'hands': 'BlmEsHands'},
    })
    env = host[b'env']

    host[b'buffactive'][b'Mana Wall'] = True
    env[b'status_change'](b'Idle')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'ManaWall'), (b'buff', b'Mana Wall')]
    env[b'self_command'](b'ps mode idle Refresh')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'Refresh'), (b'buff', b'Mana Wall')]
    env[b'self_command'](b'ps mode idle Death')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'Death'), (b'buff', b'Mana Wall')]

    _clear_lua_table(host[b'buffactive'])
    env[b'status_change'](b'Idle')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'Death')]
    fire6 = _mk_spell(lua, 'Fire VI', skill='Elemental Magic')
    host[b'info'][b'day'] = 1
    host[b'info'][b'weather'] = 1
    env[b'precast'](fire6)
    assert _last_paths(host) == [(b'precast', b'FC', b'Elemental')]
    env[b'midcast'](fire6)
    assert _last_paths(host) == [(b'midcast', b'Elemental')]
    env[b'aftercast'](fire6)

    env[b'self_command'](b'ps mode casting MagicAccuracy')
    env[b'midcast'](fire6)
    assert _last_paths(host) == [(b'midcast', b'Elemental'), (b'midcast', b'Elemental', b'MagicAccuracy')]
    env[b'aftercast'](fire6)

    env[b'self_command'](b'ps mode casting Spaekona')
    env[b'midcast'](fire6)
    assert _last_paths(host) == [(b'midcast', b'Elemental'), (b'midcast', b'Elemental', b'Spaekona')]
    env[b'aftercast'](fire6)

    env[b'self_command'](b'ps mode burst On')
    host[b'info'][b'day'] = 0
    host[b'buffactive'][79] = True
    host[b'buffactive'][b'Mana Wall'] = True
    env[b'midcast'](fire6)
    assert _last_paths(host) == [
        (b'midcast', b'Elemental'),
        (b'midcast', b'Elemental', b'Spaekona'),
        (b'midcast', b'Elemental', b'MagicBurst'),
        (b'midcast', b'Elemental', b'Spaekona'),
        (b'midcast', b'Elemental', b'Weather'),
        (b'buff', b'Elemental Seal'),
        (b'buff', b'Mana Wall'),
    ]
    latest = _latest_gear(host)
    assert latest[b'body'] == b'BlmSpaekonaBody' and latest[b'ring1'] == b'BlmMbRing'
    assert latest[b'waist'] == b'BlmObiWaist' and latest[b'feet'] == b'BlmMwFeet'
    env[b'aftercast'](fire6)

    host[b'info'][b'day'] = 7
    death = _mk_spell(lua, 'Death', skill='Dark Magic')
    env[b'precast'](death)
    assert _last_paths(host) == [(b'precast', b'FC', b'Death'), (b'buff', b'Mana Wall')]
    env[b'midcast'](death)
    assert _last_paths(host) == [
        (b'midcast', b'Death'), (b'midcast', b'Death', b'MagicBurst'),
        (b'midcast', b'Elemental', b'Weather'), (b'buff', b'Mana Wall'),
    ]
    assert _latest_gear(host)[b'body'] == b'BlmDeathBody'
    env[b'aftercast'](death)

    burn = _mk_spell(lua, 'Burn', skill='Elemental Magic')
    env[b'midcast'](burn)
    assert _last_paths(host) == [(b'midcast', b'Elemental', b'Debuff'), (b'buff', b'Mana Wall')]


@pytest.mark.parametrize('profile_enabled', [False, True])
def test_stock_entry_routes_player_owned_controls(sources, create_host, tmp_path, profile_enabled):
    if profile_enabled:
        settings = sources[b'Settings.lua']
        sources[b'Settings.lua'] = settings.replace(b'shared = {', b'shared = { controls = true,', 1)
    sources[b'Controls.lua'] = (
        b"return {kind='controls',schema=1,shared={M2={[15]={command='follow',args={'Altbox'}}}}}"
    )
    host = create_host(use_windows=True)
    env, sent, messages = host[b'env'], host[b'sent'], host[b'messages']
    command = env[b'self_command']
    live_path = tmp_path / 'data' / 'PlayerProfiles' / 'rdm_slice1' / '.live' / 'state.json'

    env[b'get_sets']()
    assert host[b'session'][b'state'] == b'ready'
    live = json.loads(live_path.read_bytes())
    if profile_enabled:
        assert live['controls']['page'] == 'M1'
    else:
        assert 'controls' not in live
        command(b'ps key M2 15')
        assert b'Controls are disabled.' in messages[len(messages)]
        command(b'ps controls on')

    assert not list(sent.values())
    command(b'ps page M2')
    assert json.loads(live_path.read_bytes())['controls'] == {
        'page': 'M2',
        'labels': {'15': 'Follow Altbox'},
    }
    command(b'ps key M2 15')
    command(b'ps controls off')
    assert 'controls' not in json.loads(live_path.read_bytes())
    command(b'ps key M2 15')
    command(b'ps controls on')
    assert json.loads(live_path.read_bytes())['controls']['page'] == 'M2'
    env[b'file_unload']()
    assert list(sent.values()) == [b'input /follow Altbox']



def test_settings_controls_enabled_survives_reload_main_job_change_and_zone(sources, create_host, tmp_path):
    settings = b"return {kind='settings',schema=1,shared={controls={enabled=true}}}"
    sources[b'Settings.lua'] = settings
    sources[b'Profile.lua'] = sources[b'Profile.lua'].replace(b"{'RDM'}", b"{'RDM','WHM'}")
    sources[b'Sets/WHM.lua'] = b"return {kind='sets',schema=1,job='WHM',definitions={}}"
    sources[b'Controls.lua'] = (
        b"return {kind='controls',schema=1,shared={pages={M2='Travel'},"
        b"M2={[15]={command='follow',args={'Altbox'}}}}}"
    )
    profile = tmp_path / 'data' / 'PlayerProfiles' / 'rdm_slice1'
    live_path = profile / '.live' / 'state.json'

    def live():
        return json.loads(live_path.read_bytes())

    host = create_host(use_windows=True)
    env = host[b'env']
    env[b'get_sets']()
    assert live()['controls']['page'] == 'M1'
    env[b'self_command'](b'ps controls off')
    assert 'controls' not in live()
    env[b'file_unload']()

    # A fresh GearSwap entry has no in-memory override from the old one.
    rdm = create_host(use_windows=True)
    rdm[b'env'][b'get_sets']()
    assert live()['controls']['page'] == 'M1'
    rdm[b'env'][b'self_command'](b'ps controls off')
    fire(rdm, b'job change', 3, 5)
    assert rdm[b'session'][b'state'] == b'stopped'

    whm = create_host(use_windows=True, job=b'WHM', job_id=3)
    env = whm[b'env']
    env[b'get_sets']()
    assert live()['main'] == 'WHM'
    assert live()['controls']['page'] == 'M1'
    env[b'self_command'](b'ps page M2')
    fire(whm, b'zone change', 246, 245)
    env[b'self_command'](b'ps page M2')
    assert live()['controls']['page_name'] == 'Travel'
    env[b'self_command'](b'ps key M2 15')
    assert list(whm[b'sent'].values()) == [b'input /follow Altbox']
    assert (profile / 'Settings.lua').read_bytes() == settings


def test_controls_lookup_remove_eligibility_and_one_table_live_state(lua):
    extra_res = {
        b'spells': lua.table_from({
            4: lua.table_from({b'id': 4, b'en': b'Cure IV', b'levels': lua.table_from({3: 41, 5: 48})}),
            143: lua.table_from({b'id': 143, b'en': b'Erase', b'levels': lua.table_from({3: 32, 20: 39})}),
            200: lua.table_from({b'id': 200, b'en': b'Arise', b'levels': lua.table_from({3: 99})}),
        }),
        b'learned_spells': lua.table_from({4: True, 143: True}),
    }
    controls_lua = """return {
    kind = 'controls', schema = 1,
    shared = {
        M3 = { [4] = { command = 'ps.mode', args = {'Defense'}, label = 'Defense Lock' } },
    },
    jobs = {
        RDM = {
            all = {
                M1 = {
                    [10] = { command = 'ma', args = {'Cure IV', '<me>'}, label = 'Cure4' },
                    [11] = { command = 'ma', args = {'Erase', '<me>'}, label = 'Erase' },
                },
                M2 = {
                    [5] = { command = 'ma', args = {'Arise', '<t>'}, label = 'Arise' },
                },
            },
            subjobs = {
                NIN = {
                    M1 = {
                        [10] = { remove = true },
                        [11] = { command = 'ma', args = {'Arise', '<t>'}, label = 'SubArise' },
                    },
                },
                WHM = {
                    M1 = {
                        [11] = { command = 'ma', args = {'Erase', '<me>'}, label = 'WhmErase' },
                    },
                },
            },
        },
    },
}"""
    host = _wave1_host(
        lua, 'RDM',
        {('idle',): {'head': 'RdmIdleHead'}, ('idle', 'Defensive'): {'head': 'RdmDefHead'}},
        sub_job='NIN', sub_job_id=13,
        settings_lua="return { schema = 1, kind = 'settings', shared = { controls = true }, jobs = {} }",
        controls_lua=controls_lua,
        extra_res=extra_res,
    )
    env = host[b'env']

    live_ctrl = host[b'live'][len(host[b'live'])][b'controls']
    assert live_ctrl[b'page'] == b'M1'
    labels = dict(live_ctrl[b'labels'].items())
    assert b'10' not in labels
    assert labels[b'11'] == b'SubArise (unavailable)'

    before_sent = len(host[b'sent'])
    env[b'self_command'](b'ps key M1 10')
    assert len(host[b'sent']) == before_sent
    assert b'No action assigned' in host[b'messages'][len(host[b'messages'])]

    env[b'self_command'](b'ps key M1 11')
    assert len(host[b'sent']) == before_sent
    assert b'unavailable for RDM/NIN' in host[b'messages'][len(host[b'messages'])]

    env[b'self_command'](b'ps key M3 4')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'Defensive')]

    env[b'self_command'](b'ps page M2')
    assert host[b'live'][len(host[b'live'])][b'controls'][b'page'] == b'M2'
    assert host[b'live'][len(host[b'live'])][b'controls'][b'labels'][b'5'] == b'Arise (unavailable)'

    env[b'self_command'](b'ps page M1')
    host[b'player'][b'sub_job'] = b'WHM'
    host[b'player'][b'sub_job_id'] = 3
    env[b'sub_job_change']()
    whm_labels = dict(host[b'live'][len(host[b'live'])][b'controls'][b'labels'].items())
    assert whm_labels[b'10'] == b'Cure4'
    assert whm_labels[b'11'] == b'WhmErase'

    env[b'self_command'](b'ps key M1 11')
    assert host[b'sent'][len(host[b'sent'])] == b'input /ma "Erase" <me>'

    env[b'self_command'](b'ps page M2')
    host[b'sources'][b'Controls.lua'] = controls_lua.replace("label = 'Arise'", "label = 'NewArise'").encode()
    new_rev = host[b'revision']()
    env[b'self_command'](
        b'ps apply ' + host[b'live'][len(host[b'live'])][b'session_nonce'] + b' 1 3 ' + new_rev
    )
    after_apply = host[b'live'][len(host[b'live'])][b'controls']
    assert after_apply[b'page'] == b'M2'
    assert after_apply[b'labels'][b'5'] == b'NewArise (unavailable)'


def test_controls_remote_send_follow_all_others_and_recipient_eligibility(lua):
    extra_res = {
        b'spells': lua.table_from({
            4: lua.table_from({b'id': 4, b'en': b'Cure IV', b'levels': lua.table_from({3: 41, 5: 48})}),
            143: lua.table_from({b'id': 143, b'en': b'Erase', b'levels': lua.table_from({3: 32, 20: 39})}),
            165: lua.table_from({b'id': 165, b'en': b'Fire VI', b'levels': lua.table_from({4: 99})}),
        }),
        b'learned_spells': lua.table_from({4: True, 143: True}),
    }
    controls_lua = """return {
    kind = 'controls', schema = 1,
    shared = {
        M1 = {
            [1] = { command = 'follow', args = {'Mainbox'}, target_character = '@all', label = 'Follow' },
            [2] = { command = 'ps.mode', args = {'Idle', 'Defensive'}, target_character = '@others', label = 'Alts DT' },
            [3] = { command = 'ma', args = {'Erase', '<me>'}, target_character = 'Whmalt', label = 'Alt Erase' },
            [4] = { command = 'ma', args = {'Fire VI', '<t>'}, target_character = 'Whmalt', label = 'Alt Fire6' },
        },
    },
    jobs = {},
}"""
    main_box = _wave1_host(
        lua, 'RDM',
        {('idle',): {'head': 'MainIdle'}, ('idle', 'Defensive'): {'head': 'MainDef'}},
        sub_job='NIN', sub_job_id=13, character='Mainbox',
        settings_lua="return { schema = 1, kind = 'settings', shared = { controls = true }, jobs = {} }",
        controls_lua=controls_lua,
        extra_res=extra_res,
    )
    whm_alt = _wave1_host(
        lua, 'WHM', {('idle',): {'head': 'WhmIdle'}, ('idle', 'Defensive'): {'head': 'WhmDef'}},
        sub_job='SCH', sub_job_id=20, character='Whmalt',
        extra_res=extra_res,
    )
    war_alt = _wave1_host(
        lua, 'RUN', {('idle',): {'head': 'RunIdle'}},
        sub_job='SAM', sub_job_id=12, character='Runalt',
        extra_res=extra_res,
    )

    labels = dict(main_box[b'live'][len(main_box[b'live'])][b'controls'][b'labels'].items())
    assert labels[b'1'] == b'Follow \xe2\x86\x92 @all'
    assert labels[b'2'] == b'Alts DT \xe2\x86\x92 @others'
    assert labels[b'3'] == b'Alt Erase \xe2\x86\x92 Whmalt'

    before = len(main_box[b'sent'])
    main_box[b'env'][b'self_command'](b'ps key M1 2')
    assert list(main_box[b'sent'].values())[before:] == [b'send @others gs c ps mode Idle Defensive']
    main_box[b'env'][b'status_change'](b'Idle')
    assert _last_paths(main_box) == [(b'idle',)]

    before = len(main_box[b'sent'])
    main_box[b'env'][b'self_command'](b'ps key M1 1')
    assert list(main_box[b'sent'].values())[before:] == [
        b'input /follow Mainbox',
        b'send @others gs c ps act follow "Mainbox"',
    ]

    before = len(main_box[b'sent'])
    main_box[b'env'][b'self_command'](b'ps key M1 3')
    sent_cmd = main_box[b'sent'][before + 1]
    assert sent_cmd == b'send Whmalt gs c ps act ma "Erase" "<me>"'
    forwarded = sent_cmd.removeprefix(b'send Whmalt gs c ')
    whm_alt[b'env'][b'self_command'](forwarded)
    assert list(whm_alt[b'sent'].values()) == [b'input /ma "Erase" <me>']

    war_alt[b'env'][b'self_command'](forwarded)
    assert not list(war_alt[b'sent'])
    assert b'unavailable for RUN/SAM' in war_alt[b'messages'][len(war_alt[b'messages'])]

    before = len(main_box[b'sent'])
    main_box[b'env'][b'self_command'](b'ps key M1 4')
    fire_cmd = main_box[b'sent'][before + 1].removeprefix(b'send Whmalt gs c ')
    whm_before = len(whm_alt[b'sent'])
    whm_alt[b'env'][b'self_command'](fire_cmd)
    assert len(whm_alt[b'sent']) == whm_before
    assert b'unavailable for WHM/SCH' in whm_alt[b'messages'][len(whm_alt[b'messages'])]

    main_box[b'send_state'][b'loaded'] = False
    before = len(main_box[b'sent'])
    main_box[b'env'][b'self_command'](b'ps key M1 3')
    assert len(main_box[b'sent']) == before
    assert b'Send addon is not loaded' in main_box[b'messages'][len(main_box[b'messages'])]
    main_box[b'env'][b'self_command'](b'ps key M1 1')
    assert len(main_box[b'sent']) == before


def test_controls_runtime_rejects_unsafe_ps_act_arguments(lua):
    host = _wave1_host(lua, 'RDM', {('idle',): {'head': 'RdmIdleHead'}})
    env = host[b'env']
    for bad_cmd in (
        b'ps act ma "Cure IV;echo bad" "<me>"',
        b'ps act ma "Cure"IV" "<me>"',
        b'ps act ma "Cure\nIV" "<me>"',
        b'ps act follow bad_name',
        b'ps act arbitrary "Arg"',
    ):
        before = len(host[b'sent'])
        env[b'self_command'](bad_cmd)
        assert len(host[b'sent']) == before
        assert b'Rejected action command' in host[b'messages'][len(host[b'messages'])]





def test_ammo_guard_checks_the_selected_ranged_midcast_variant(lua):
    host = _wave1_host(lua, 'COR', {
        ('precast', 'RA'): {'head': 'Snapshot'},
        ('midcast', 'RA'): {'ammo': 'Ordinary Bullet'},
        ('midcast', 'RA', 'Accuracy'): {'ammo': 'Animikii Bullet'},
    })
    env = host[b'env']
    env[b'self_command'](b'ps mode Ranged Accuracy')
    before = len(host[b'equipped'])
    env[b'precast'](_mk_spell(lua, 'Ranged', action_type='Ranged Attack'))
    assert len(host[b'equipped']) == before
    assert any(b'Ranged action cancelled: protected ammo Animikii Bullet.' in line for line in host[b'messages'].values())


def test_buff_cancel_warns_once_when_packet_injection_fails(lua, create_host):
    host = create_host()
    env = host[b'env']
    env[b'get_sets']()
    env[b'buffactive'][71] = True
    env[b'windower'][b'packets'][b'inject_outgoing'] = lua.eval(b"function() error('unavailable') end")
    for _ in range(2):
        env[b'precast'](lua.table_from({b'english': b'Spectral Jig'}))
    assert len(host[b'messages']) == 1
    assert b'could not inject the Windower packet' in host[b'messages'][1]


def test_wave3_pld_cure_targets_sird_and_shield(lua):
    host = _wave1_host(lua, 'PLD', {
        ('idle',): {'head': 'Idle'},
        ('idle', 'Shield', 'Aegis'): {'sub': 'Shield'},
        ('midcast', 'Cure'): {'body': 'Cure'},
        ('midcast', 'Cure', 'Self'): {'head': 'Received'},
        ('midcast', 'Cure', 'Other'): {'head': 'Potency'},
        ('midcast', 'SIRD'): {'feet': 'Interruption'},
        ('precast', 'FC', 'HP'): {'body': 'Preserve HP'},
    })
    env = host[b'env']
    env[b'self_command'](b'ps mode Shield Aegis')
    assert _latest_gear(host)[b'sub'] == b'Shield'
    env[b'self_command'](b'ps mode Casting SIRD')
    self_cure = _mk_spell(lua, 'Cure IV', target_type='SELF')
    env[b'precast'](self_cure)
    assert _latest_gear(host)[b'body'] == b'Preserve HP'
    env[b'midcast'](self_cure)
    assert _latest_gear(host) == {b'body': b'Cure', b'head': b'Received', b'feet': b'Interruption'}
    env[b'midcast'](_mk_spell(lua, 'Cure IV', target_type='PLAYER'))
    assert _latest_gear(host)[b'head'] == b'Potency'


def test_wave3_war_fencer_checks_equipped_weapon_and_sub(lua):
    host = _wave1_host(lua, 'WAR', {
        ('precast', 'WS', 'Savage Blade', 'Accuracy'): {'head': 'WS Accuracy'},
        ('precast', 'WS', 'Fencer'): {'neck': 'Fencer'},
    })
    env = host[b'env']
    for item_id, name, fields in (
        (1, b'Sword', {b'skill': 3}), (2, b'Great Axe', {b'skill': 6}),
        (3, b'Shield', {b'shield_size': 3}),
    ):
        env[b'gearswap'][b'res'][b'items'][item_id] = lua.table_from({b'en': name, **fields})
    equipment = host[b'player'][b'equipment']
    env[b'self_command'](b'ps mode WS Accuracy')
    ws = _mk_spell(lua, 'Savage Blade', action_type='WeaponSkill')
    for main, sub, has_fencer in (
        (b'Sword', b'empty', True), (b'Sword', b'Shield', True),
        (b'Sword', b'Sword', False), (b'Great Axe', b'empty', False),
    ):
        equipment[b'main'], equipment[b'sub'] = main, sub
        env[b'precast'](ws)
        assert _latest_gear(host)[b'head'] == b'WS Accuracy'
        assert (b'neck' in _latest_gear(host)) is has_fencer


def test_wave3_sam_stance_and_hybrid_ws(lua):
    host = _wave1_host(lua, 'SAM', {
        ('engaged', 'Accuracy'): {'head': 'Accuracy'},
        ('engaged', 'Hasso'): {'body': 'Hasso'},
        ('precast', 'WS', 'Tachi: Jinpu'): {'head': 'Jinpu'},
        ('precast', 'WS', 'Tachi: Jinpu', 'Weather'): {'waist': 'Weather'},
        ('precast', 'WS', 'Sengikori'): {'feet': 'Sengikori'},
    })
    host[b'player'][b'status'] = b'Engaged'
    host[b'buffactive'][b'hasso'] = True
    env = host[b'env']
    env[b'self_command'](b'ps mode Engaged Accuracy')
    assert _latest_gear(host) == {b'head': b'Accuracy', b'body': b'Hasso'}
    host[b'info'][b'day'] = 2
    env[b'gearswap'][b'res'][b'days'][2] = lua.table_from({b'element': 2})
    host[b'buffactive'][b'sengikori'] = True
    env[b'precast'](_mk_spell(lua, 'Tachi: Jinpu', action_type='WeaponSkill'))
    assert _latest_gear(host) == {b'head': b'Jinpu', b'waist': b'Weather', b'feet': b'Sengikori'}


def test_wave3_drk_dark_magic_and_aftermath(lua):
    host = _wave1_host(lua, 'DRK', {
        ('engaged',): {'head': 'Engaged'},
        ('engaged', 'CaladbolgAM3'): {'feet': 'Aftermath'},
        ('midcast', 'Drain', 'MagicAccuracy'): {'head': 'Drain Accuracy'},
        ('midcast', 'Dark Seal'): {'legs': 'Dark Seal'},
    })
    env = host[b'env']
    host[b'player'][b'equipment'][b'main'] = b'Caladbolg'
    host[b'buffactive'][272] = True
    env[b'status_change'](b'Engaged')
    assert _latest_gear(host)[b'feet'] == b'Aftermath'
    env[b'self_command'](b'ps mode Casting MagicAccuracy')
    host[b'buffactive'][b'dark seal'] = True
    env[b'midcast'](_mk_spell(lua, 'Drain III', skill='Dark Magic'))
    assert _latest_gear(host) == {b'head': b'Drain Accuracy', b'legs': b'Dark Seal'}


def test_wave3_drg_healing_breath_only_equip_routes_and_returns(lua):
    host = _wave1_host(lua, 'DRG', {
        ('idle',): {'head': 'Idle'},
        ('idle', 'Wyvern'): {'head': 'Wyvern'},
        ('precast', 'FC'): {'head': 'Fast Cast'},
        ('precast', 'FC', 'HealingBreath'): {'head': 'Breath Trigger'},
        ('pet_midcast', 'HealingBreath'): {'head': 'Healing Breath'},
    })
    env = host[b'env']
    host[b'pet'][b'isvalid'] = True
    host[b'player'][b'vitals'] = lua.table_from({b'hpp': 70})
    cure = _mk_spell(lua, 'Cure')
    env[b'precast'](cure)
    assert _latest_gear(host)[b'head'] == b'Fast Cast'
    host[b'player'][b'vitals'][b'hpp'] = 35
    env[b'precast'](cure)
    assert _latest_gear(host)[b'head'] == b'Breath Trigger'
    env[b'pet_midcast'](_mk_spell(lua, 'Healing Breath IV', action_type='Monster'))
    env[b'aftercast'](cure)
    assert _latest_gear(host)[b'head'] == b'Healing Breath'
    env[b'pet_aftercast']()
    assert _latest_gear(host)[b'head'] == b'Wyvern'
    assert not list(host[b'sent'])


def test_wave3_mnk_engaged_mode_with_impetus_and_footwork(lua):
    host = _wave1_host(lua, 'MNK', {
        ('engaged', 'SubtleBlow'): {'head': 'Subtle Blow', 'body': 'Base Body'},
        ('engaged', 'Impetus'): {'body': 'Impetus'},
        ('engaged', 'Footwork'): {'feet': 'Kick Feet'},
    })
    host[b'player'][b'status'] = b'Engaged'
    host[b'buffactive'][b'impetus'] = True
    host[b'buffactive'][b'footwork'] = True
    host[b'env'][b'self_command'](b'ps mode Engaged SubtleBlow')
    assert _latest_gear(host) == {b'head': b'Subtle Blow', b'body': b'Impetus', b'feet': b'Kick Feet'}
    assert not list(host[b'sent'])


def test_non_rdm_bootstrap_loads_with_real_windows_reader(lua, tmp_path):
    host = _wave1_host(lua, 'NIN', {('idle',): {'head': 'Ninja Idle'}}, disk_root=tmp_path)
    host[b'env'][b'status_change'](b'Idle')
    assert _latest_gear(host)[b'head'] == b'Ninja Idle'


def test_wave4_thf_tag_retains_gear_on_miss_and_drops_on_registered_hit(lua):
    host = _wave1_host(lua, 'THF', {
        ('engaged',): {'hands': 'TP Hands'},
        ('utility', 'TH'): {'hands': 'Tag Hands'},
        ('engaged', 'Sneak Attack'): {'body': 'Sneak Body'},
        ('precast', 'WS', "Rudra's Storm"): {'body': 'WS Body'},
    })
    player, env, events = host[b'player'], host[b'env'], host[b'events']
    player[b'id'] = 100
    player[b'status'] = b'Engaged'
    player[b'target'] = lua.table_from({b'id': 200, b'spawn_type': 16})
    host[b'buffactive'][b'sneak attack'] = True
    env[b'self_command'](b'ps mode TH Tag')
    assert _latest_gear(host) == {b'hands': b'Tag Hands', b'body': b'Sneak Body'}

    def result(actor, target, message):
        events[b'action'](lua.table_from({
            b'actor_id': actor, b'category': 1, b'targets': lua.table_from([lua.table_from({
                b'id': target, b'actions': lua.table_from([lua.table_from({b'message': message})]),
            })]),
        }))

    result(100, 200, 15)  # Miss
    result(999, 200, 1)   # Someone else's hit
    assert not list(host[b'sent'])
    result(100, 200, 1)
    assert list(host[b'sent'].values()) == [b'gs c ps route-status']
    env[b'self_command'](b'ps route-status')
    assert _latest_gear(host) == {b'hands': b'TP Hands', b'body': b'Sneak Body'}

    player[b'target'][b'id'] = 201
    events[b'target change'](201)
    env[b'self_command'](b'ps route-status')
    assert _latest_gear(host)[b'hands'] == b'Tag Hands'
    player[b'target'][b'id'] = 200
    events[b'action message'](100, 200, 0, 0, 6)
    events[b'target change'](200)
    env[b'self_command'](b'ps route-status')
    assert _latest_gear(host)[b'hands'] == b'Tag Hands'
    env[b'file_unload']()
    assert not list(events)


def test_wave4_dnc_waltz_and_native_spectral_jig_cancel(lua):
    host = _wave1_host(lua, 'DNC', {
        ('precast', 'JA', 'Waltz'): {'head': 'Waltz'},
        ('precast', 'JA', 'Waltz', 'Self'): {'body': 'Waltz Self'},
        ('precast', 'JA', 'Waltz', 'Other'): {'body': 'Waltz Other'},
        ('precast', 'JA', 'Jig', 'Spectral Jig'): {'feet': 'Jig'},
    })
    env = host[b'env']
    env[b'precast'](_mk_spell(lua, 'Curing Waltz III', action_type='Ability', target_type='SELF'))
    assert _latest_gear(host) == {b'head': b'Waltz', b'body': b'Waltz Self'}
    env[b'precast'](_mk_spell(lua, 'Curing Waltz III', action_type='Ability', target_type='PLAYER'))
    assert _latest_gear(host)[b'body'] == b'Waltz Other'
    packets = lua.table()
    env[b'windower'][b'packets'][b'inject_outgoing'] = lua.eval(
        b'function(out) return function(id,chunk) out[id]=chunk end end'
    )(packets)
    host[b'buffactive'][71] = True
    env[b'precast'](_mk_spell(lua, 'Spectral Jig', action_type='Ability', type='Jig'))
    assert _latest_gear(host)[b'feet'] == b'Jig'
    assert dict(packets.items()) == {0x0F1: bytes([0xF1, 4, 0, 0, 71, 0, 0, 0])}
    assert not list(host[b'sent'])


def test_wave4_nin_utsusemi_tiers_and_elemental_burst(lua):
    host = _wave1_host(lua, 'NIN', {
        ('precast', 'FC', 'Utsusemi'): {'head': 'Shadow FC'},
        ('midcast', 'Utsusemi', 'Ichi'): {'head': 'Ichi'},
        ('midcast', 'Ninjutsu', 'Elemental', 'Katon', 'MagicBurst'): {'head': 'Katon Burst'},
        ('midcast', 'Ninjutsu', 'Futae'): {'feet': 'Futae'},
    })
    env = host[b'env']
    packets = lua.table()
    env[b'windower'][b'packets'][b'inject_outgoing'] = lua.eval(
        b'function(out) return function(_,chunk) out[#out+1]=chunk:byte(5)+256*chunk:byte(6) end end'
    )(packets)
    host[b'buffactive'][445] = True
    ichi = _mk_spell(lua, 'Utsusemi: Ichi', type='Ninjutsu')
    env[b'precast'](ichi)
    assert _latest_gear(host)[b'head'] == b'Shadow FC'
    env[b'midcast'](ichi)
    assert list(packets.values()) == [445]
    assert _latest_gear(host)[b'head'] == b'Ichi'
    env[b'midcast'](_mk_spell(lua, 'Utsusemi: San', type='Ninjutsu'))
    assert list(packets.values()) == [445]
    env[b'self_command'](b'ps mode Casting MagicBurst')
    host[b'buffactive'][b'futae'] = True
    env[b'midcast'](_mk_spell(lua, 'Katon: Ni', type='Ninjutsu'))
    assert _latest_gear(host) == {b'head': b'Katon Burst', b'feet': b'Futae'}
    assert not list(host[b'sent'])


def test_wave4_rng_flurry_barrage_and_rare_ammo_guard(lua):
    host = _wave1_host(lua, 'RNG', {
        ('precast', 'RA'): {'head': 'Snapshot'},
        ('precast', 'RA', 'Flurry2'): {'head': 'Flurry II'},
        ('midcast', 'RA', 'Crit'): {'ammo': 'Hauksbok Arrow'},
        ('midcast', 'RA'): {'body': 'Shot'},
        ('midcast', 'RA', 'Barrage'): {'feet': 'Barrage'},
    })
    env = host[b'env']
    ra = _mk_spell(lua, 'Ranged', action_type='Ranged Attack')
    host[b'buffactive'][581] = True
    env[b'precast'](ra)
    assert _latest_gear(host)[b'head'] == b'Flurry II'
    host[b'buffactive'][b'barrage'] = True
    env[b'midcast'](ra)
    assert _latest_gear(host) == {b'body': b'Shot', b'feet': b'Barrage'}
    env[b'aftercast'](ra)
    env[b'self_command'](b'ps mode Ranged Crit')
    prior = len(host[b'equipped'])
    env[b'precast'](ra)
    assert len(host[b'equipped']) == prior
    assert any(b'protected ammo Hauksbok Arrow' in line for line in host[b'messages'].values())


def test_wave4_bst_pairing_wield_ready_families_and_restore(lua):
    host = _wave1_host(lua, 'BST', {
        ('engaged', 'Hybrid'): {'head': 'Hybrid'},
        ('engaged', 'Wield', 'Single'): {'body': 'Single'},
        ('engaged', 'Wield', 'Dual'): {'body': 'Dual'},
        ('precast', 'Ready'): {'head': 'Ready Recast'},
        ('precast', 'JA', 'Bestial Loyalty'): {'head': 'Loyalty'},
        ('pet_midcast', 'Ready', 'MultiHit'): {'hands': 'MultiHit'},
        ('pet_midcast', 'Ready', 'MagicAccuracy'): {'hands': 'Magic Accuracy'},
        ('pet_midcast', 'Ready', 'PhysicalDebuff'): {'hands': 'Physical Debuff'},
        ('pet_midcast', 'Ready', 'Support'): {'hands': 'Support'},
    }, sub_job='DNC', sub_job_id=19)
    player, env = host[b'player'], host[b'env']
    player[b'status'] = b'Engaged'
    env[b'self_command'](b'ps mode Wield Single')
    assert _latest_gear(host) == {b'head': b'Hybrid', b'body': b'Single'}
    player[b'sub_job'], player[b'sub_job_id'] = b'NIN', 13
    env[b'sub_job_change']()
    assert _latest_gear(host)[b'body'] == b'Dual'
    player[b'sub_job'], player[b'sub_job_id'] = b'DNC', 19
    env[b'sub_job_change']()
    assert _latest_gear(host)[b'body'] == b'Single'
    summon = _mk_spell(lua, 'Bestial Loyalty', action_type='Ability')
    env[b'precast'](summon)
    assert _latest_gear(host)[b'head'] == b'Loyalty'
    env[b'aftercast'](summon)
    for name, item in (
        ('Pentapeck', b'MultiHit'), ('Corrosive Ooze', b'Magic Accuracy'),
        ('Wild Oats', b'Physical Debuff'), ('TP Drainkiss', b'Support'),
    ):
        action = _mk_spell(lua, name, action_type='Ability', type='Monster', prefix='/pet')
        env[b'precast'](action)
        assert _latest_gear(host)[b'head'] == b'Ready Recast'
        env[b'aftercast'](action)
        assert _latest_gear(host)[b'head'] == b'Ready Recast'
        env[b'pet_midcast'](action)
        assert _latest_gear(host)[b'hands'] == item
        env[b'pet_aftercast']()
        assert _latest_gear(host) == {b'head': b'Hybrid', b'body': b'Single'}
    assert not list(host[b'sent'])


def test_pup_base_sets_and_automaton_head_overlays_load_together(lua):
    host = _wave1_host(lua, 'PUP', {
        ('idle',): {'head': 'Idle Master Head'},
        ('engaged',): {'head': 'Engaged Master Head'},
        ('idle', 'AutomatonHead', 'Soulsoother Head'): {'body': 'Idle Automaton Body'},
        ('engaged', 'AutomatonHead', 'Soulsoother Head'): {'body': 'Engaged Automaton Body'},
    })
    pet = host[b'pet']
    pet[b'isvalid'], pet[b'head'] = True, b'Soulsoother Head'

    for status in (b'Idle', b'Engaged'):
        host[b'env'][b'status_change'](status)
        assert _latest_gear(host) == {
            b'head': status + b' Master Head',
            b'body': status + b' Automaton Body',
        }


def test_wave4_pup_automaton_profile_and_pet_callbacks(lua):
    host = _wave1_host(lua, 'PUP', {
        ('idle', 'Master'): {'head': 'Master'},
        ('idle', 'AutomatonHead', 'Soulsoother Head'): {'body': 'Head'},
        ('idle', 'Frame', 'Stormwaker Frame'): {'hands': 'Frame'},
        ('idle', 'Attachment', 'Damage Gauge'): {'legs': 'Attachment'},
        ('idle', 'Maneuver', 'Light'): {'feet': 'Maneuver'},
        ('precast', 'JA', 'Repair'): {'body': 'Repair'},
        ('pet_midcast', 'Cure'): {'body': 'Pet Cure'},
        ('pet_midcast', 'Magic'): {'body': 'Pet Magic'},
        ('pet_midcast', 'WS'): {'body': 'Pet WS'},
    })
    env, pet = host[b'env'], host[b'pet']
    env[b'status_change'](b'Idle')
    assert _latest_gear(host) == {b'head': b'Master'}
    pet[b'isvalid'], pet[b'head'], pet[b'frame'] = True, b'Soulsoother Head', b'Stormwaker Frame'
    pet[b'attachments'] = lua.table_from({b'Damage Gauge': True})
    host[b'buffactive'][b'light maneuver'] = True
    env[b'pet_change']()
    assert _latest_gear(host) == {
        b'head': b'Master', b'body': b'Head', b'hands': b'Frame',
        b'legs': b'Attachment', b'feet': b'Maneuver',
    }
    session = host[b'session']
    env[b'aftercast'](_mk_spell(lua, 'Repair', action_type='Ability', type='JobAbility'))
    assert not session[b'in_pet_action']
    action = _mk_spell(lua, 'Bone Crusher', action_type='Monster', type='Monster')
    action[b'interrupted'] = True
    env[b'aftercast'](action)
    assert not session[b'in_pet_action']
    action[b'interrupted'] = False
    env[b'aftercast'](action)
    assert session[b'in_pet_action'] and session[b'pet_deadline'] == 8
    equipped_count = len(host[b'equipped'])
    env[b'status_change'](b'Idle')
    assert len(host[b'equipped']) == equipped_count
    env[b'pet_midcast'](action)
    assert _latest_gear(host)[b'body'] == b'Pet WS'
    env[b'pet_aftercast']()
    assert not session[b'in_pet_action'] and session[b'pet_deadline'] is None
    assert _latest_gear(host)[b'body'] == b'Head'

    for name, action_type, expected in (
        ('Cure IV', 'Magic', b'Pet Cure'), ('Thunder IV', 'Magic', b'Pet Magic'),
        ('Bone Crusher', 'Monster', b'Pet WS'),
    ):
        env[b'pet_midcast'](_mk_spell(lua, name, action_type=action_type))
        assert _latest_gear(host)[b'body'] == expected
        env[b'pet_aftercast']()
        assert _latest_gear(host)[b'body'] == b'Head'
    assert not list(host[b'sent'])

    env[b'aftercast'](action)
    host[b'set_time'](7)
    host[b'events'][b'prerender']()
    assert session[b'in_pet_action']
    host[b'set_time'](8)
    host[b'events'][b'prerender']()
    assert not session[b'in_pet_action'] and session[b'pet_deadline'] is None
    assert list(host[b'sent'].values()) == [b'gs c ps route-status']
    env[b'self_command'](b'ps route-status')
    assert _latest_gear(host)[b'body'] == b'Head'


_ADDON_OPERATIONS = [
    ('checkparam.self', 'checkparam'),
    ('gearswap.validate', 'gearswap validate'),
    ('hudtoggle.hide', 'hudtoggle hide'),
    ('hudtoggle.show', 'hudtoggle show'),
    ('enemyhud.hide', 'enemyhud hide'),
    ('enemyhud.show', 'enemyhud show'),
    ('xivpetbar.hide', 'xivpetbar hide'),
    ('xivpetbar.show', 'xivpetbar show'),
    ('scoreboard.reset', 'scoreboard reset'),
    ('parse.pause', 'parse pause'),
    ('parse.reset', 'parse reset'),
    ('spellbook.current', 'spellbook current'),
    ('rolltracker.luckyinfo', 'rolltracker luckyinfo'),
    ('vanadielnexus.scan', 'vanadielnexus scan'),
    ('scoreboard.report.party', 'scoreboard report p'),
    ('parse.report.party', 'parse report p'),
    ('announcetarget.announce', 'announcetarget announce'),
    ('treasury.lotall', 'treasury lotall'),
    ('treasury.passall', 'treasury passall'),
    ('autojoin.anyone', 'autojoin mode blacklist'),
    ('autojoin.listonly', 'autojoin mode whitelist'),
    ('temps.buy', 'temps buy'),
    ('react.facemob', 'react facemob'),
    ('react.turnaround', 'react turnaround'),
    ('react.stoprun', 'react stoprun'),
]


@pytest.mark.parametrize('operation,command', _ADDON_OPERATIONS)
def test_controls_addon_literal_dispatch(lua, operation, command):
    controls = (
        "return {kind='controls',schema=1,shared={M1={[1]={command='addon',args={'"
        + operation + "'}}}}}"
    )
    host = _wave1_host(
        lua, 'RDM', {('idle',): {'head': 'RdmIdleHead'}},
        settings_lua="return {kind='settings',schema=1,shared={controls=true},jobs={}}",
        controls_lua=controls,
    )
    sent = host[b'sent']
    start = len(sent)
    host[b'env'][b'self_command'](b'ps key M1 1')
    assert list(sent.values())[start:] == [f'lua c {command}'.encode()]


_PICKED_ADDON_OPERATIONS = [
    ('azuresets.load', 'azureSets', 'azuresets set', 'Melee_2'),
    ('homepoint.warp', 'Homepoints', 'homepoints warp', "Southern San d'Oria [S] 1"),
    ('homepoint.warp', 'Homepoints', 'homepoints warp', 'Riverne - Site #B01 1'),
    ('homepoint.warp', 'Homepoints', 'homepoints warp', 'A' * 40),
]


@pytest.mark.parametrize('operation,addon,command,value', _PICKED_ADDON_OPERATIONS)
def test_controls_picked_addon_dispatch(lua, operation, addon, command, value):
    controls = (
        "return {kind='controls',schema=1,shared={M1={[1]={command='addon',args={'"
        + operation + "', \"" + value + "\"}}}}}"
    )
    host = _wave1_host(
        lua, 'RDM', {('idle',): {'head': 'RdmIdleHead'}},
        settings_lua="return {kind='settings',schema=1,shared={controls=true},jobs={}}",
        controls_lua=controls,
    )
    env = host[b'env']
    sent = host[b'sent']
    press = env[b'self_command']
    start = len(sent)
    loaded = lua.table_from({addon.lower().encode(): False})
    env[b'windower'][b'addon_loaded'] = lua.eval(b'function(loaded) return function(name) return loaded[name] end end')(loaded)
    press(b'ps key M1 1')
    assert len(sent) == start
    assert addon.lower().encode() + b' addon is not loaded' in host[b'messages'][len(host[b'messages'])]

    loaded[addon.lower().encode()] = True
    press(b'ps key M1 1')
    assert list(sent.values())[start:] == [f'lua c {command} {value}'.encode()]

    action = host[b'session'][b'candidate'][b'controls'][b'shared'][b'pages'][b'M1'][b'keys'][1][b'action']
    for malformed in [
        {1: operation.encode()},
        {1: operation.encode(), 2: b'bad;value'},
        {1: operation.encode(), 2: b'value', 3: b'extra'},
    ]:
        action[b'args'] = lua.table_from(malformed)
        press(b'ps key M1 1')
        assert b'malformed addon operation' in host[b'messages'][len(host[b'messages'])]
    assert len(sent) == start + 1


def test_manifest_declares_exact_addon_operations(lua):
    reader = lua.execute((PAYLOAD / 'core' / 'managed_data.lua').read_bytes())
    manifest = reader[b'manifest'](reader[b'parse']((PAYLOAD / 'manifest.lua').read_bytes(), b'manifest.lua'))
    expected = {op.encode() for op, _ in _ADDON_OPERATIONS}
    expected.update(op.encode() for op, _, _, _ in _PICKED_ADDON_OPERATIONS)
    assert set(manifest[b'addon_operations'].values()) == expected


def test_controls_addon_respects_state_precedence_refresh_and_local_only(lua):
    controls = """return {kind='controls',schema=1,
        shared={M1={[1]={command='follow',args={'Mainbox'}},[2]={command='addon',args={'parse.pause'}}},
                M2={[1]={command='addon',args={'parse.reset'}}},
                M3={[1]={command='addon',args={'scoreboard.reset'}}}},
        jobs={RDM={all={M1={[1]={command='addon',args={'parse.reset'}}}},
                   subjobs={NIN={M1={[1]={command='addon',args={'parse.pause'},label='NIN Parse'}}}}}}
    }"""
    host = _wave1_host(lua, 'RDM', {('idle',): {'head': 'RdmIdleHead'}},
                       sub_job='NIN', sub_job_id=13, controls_lua=controls)
    env = host[b'env']
    command = env[b'self_command']
    sent = host[b'sent']
    messages = host[b'messages']

    start = len(sent)
    command(b'ps key M1 1')
    assert len(sent) == start
    assert b'Controls are disabled' in messages[len(messages)]

    loaded = lua.table_from({b'parse': False, b'scoreboard': True})
    env[b'windower'][b'addon_loaded'] = lua.eval(b'function(loaded) return function(name) return loaded[name] end end')(loaded)
    command(b'ps controls on')

    def labels():
        return host[b'live'][len(host[b'live'])][b'controls'][b'labels']

    assert labels()[b'1'] == b'NIN Parse (unavailable)'
    assert labels()[b'2'] == b'Pause Parse (unavailable)'
    start = len(sent)
    command(b'ps key M1 1')
    assert len(sent) == start
    assert b'parse addon is not loaded' in messages[len(messages)]

    loaded[b'parse'] = True
    command(b'ps key M1 1')
    assert list(sent.values())[start:] == [b'lua c parse pause']
    command(b'ps page M1')
    assert labels()[b'1'] == b'NIN Parse'

    for page, label, literal in [(b'M2', b'Reset Parse', b'lua c parse reset'),
                                 (b'M3', b'Reset Scoreboard', b'lua c scoreboard reset')]:
        command(b'ps page ' + page)
        assert labels()[b'1'] == label
        command(b'ps key ' + page + b' 1')
        assert sent[len(sent)] == literal

    command(b'ps page M1')
    host[b'player'][b'sub_job'] = b'WHM'
    host[b'player'][b'sub_job_id'] = 3
    env[b'sub_job_change']()
    assert labels()[b'1'] == b'Reset Parse'
    command(b'ps key M1 1')
    assert sent[len(sent)] == b'lua c parse reset'

    host[b'sources'][b'Controls.lua'] = controls.replace(
        "args={'parse.reset'}", "args={'scoreboard.reset'}"
    ).encode()
    nonce = host[b'live'][len(host[b'live'])][b'session_nonce']
    command(b'ps apply ' + nonce + b' 1 3 ' + host[b'revision']())
    assert labels()[b'1'] == b'Reset Scoreboard'
    command(b'ps key M1 1')
    assert sent[len(sent)] == b'lua c scoreboard reset'

    action = host[b'session'][b'candidate'][b'controls'][b'jobs'][b'RDM'][b'all'][b'pages'][b'M1'][b'keys'][1][b'action']
    start = len(sent)
    for target in [b'@all', b'@others', b'Altbox', False]:
        action[b'target_character'] = target
        command(b'ps key M1 1')
        assert b'local only' in messages[len(messages)]
    action[b'target_character'] = None
    action[b'args'][b'extra'] = b'parse.reset'
    command(b'ps key M1 1')
    assert b'malformed addon operation' in messages[len(messages)]
    command(b'ps act addon "scoreboard.reset"')
    assert b'unsupported action addon' in messages[len(messages)]
    assert len(sent) == start

    env[b'file_unload']()
    assert len(sent) == start


@pytest.fixture
def overlay_host(lua, sources, tmp_path, create_host):
    sources[b'Controls.lua'] = b'''return {
        kind = "controls", schema = 1, shared = {
            M1 = {
                [1] = {command = "ma", args = {"Cure IV"}, label = "Cure4"},
                [2] = {command = "ja", args = {"Elemental Siphon"}},
                [3] = {command = "item", args = {"Distinctive Spectacular Festival Token"}},
                [4] = {command = "ja", args = {"Elemental Siphon"}, target_character = "Othercharacter"},
            },
            M2 = {[8] = {command = "ps.help"}},
        }, jobs = {},
    }'''
    root = tmp_path / 'nexus_overlay'
    root.mkdir()
    (tmp_path / 'data' / 'small-addons.txt').write_text(
        '0|0|0|0|0|0|0|global|-|boxes|g13,1,keycaps,nexus,1,100,0\n', encoding='ascii')
    (root / 'themes.json').write_text('{}', encoding='ascii')
    setup = lua.eval(b'''function(host)
        local live={shown=false}
        host.overlay=live
        host.env.dofile=function(path)
            if not path:match('pieces%.lua$') then return dofile(path) end
            return {color=function() return {0,0,0} end,new=function()
                local layer={draws={},alpha=255,main=false}
                function layer:begin(_,_,_,opacity)
                    self.draws={}
                    self.opacity=math.floor(255*opacity+0.5)
                end
                function layer:panel(x,y,w,h)
                    self.main=true
                    live.x,live.y,live.w,live.h=x,y,w,h
                end
                function layer:text(x,y,text)
                    self.draws[#self.draws+1]={x=x,y=y,value=text}
                end
                function layer:finish()
                    if self.main then
                        live.static=self.draws
                        live.shown=true
                        live.opacity=self.opacity
                    else live.activity=self.draws end
                end
                function layer:hide()
                    if self.main then live.shown=false else live.activity_hidden=true end
                end
                function layer:destroy() if self.main then live.destroyed=true end end
                return setmetatable(layer,{__index=function() return function() end end})
            end}
        end
        host.env.gearswap.require=function(name)
            if name=='json' then
                return {parse=function() return {nexus={panel='111929',header='20304A',edge='27CCE2',
                    text='F4F7FF',muted='B8C7DD',outline='070B15',track='35445C',alpha=238}} end}
            elseif name=='images' then return {} end
            return require(name)
        end
        host.env.texts={new=function()
            local probe={}
            function probe:text(value) self.value=value end
            function probe:extents() return #self.value*5 end
            function probe:size() end
            function probe:bold() end
            function probe:destroy() end
            return probe
        end}
        host.env.get_sets()
        host.env.self_command("ps controls on")
        host.events.prerender.fn()
    end''')

    def make(controls_source=None, *, character=b'Fictionalred', nexus_installed=False):
        if controls_source is not None:
            sources[b'Controls.lua'] = controls_source
        host = create_host(overlay_folder=tmp_path.as_posix().encode(), character=character)
        if nexus_installed:
            host[b'env'][b'windower'][b'file_exists'] = lua.eval(
                b"function(path) return path:match('/VanadielNexus%.lua$') ~= nil end")
        setup(host)
        assert host[b'session'][b'state'] == b'ready'
        return host, host[b'overlay']

    return make


def overlay_body(text):
    return b' '.join(entry[b'value'] for kind in (b'static', b'activity')
                     for entry in (text[kind] or {}).values())


def advance_overlay(host, time):
    host[b'time'] = time
    fire(host, b'prerender')


def alt_f12(host, alt=56):
    fire(host, b'keyboard', alt, True, 0, False)
    fire(host, b'keyboard', 88, True, 0, False)
    fire(host, b'keyboard', 88, True, 0, False)  # OS repeat
    fire(host, b'keyboard', 88, False, 0, False)
    fire(host, b'keyboard', alt, False, 0, False)


def test_overlay_shows_compact_keypad_modes_and_last_dispatch(overlay_host):
    host, text = overlay_host()
    body = overlay_body(text)
    keys = {}
    for entry in text[b'static'].values():
        value = entry[b'value']
        if re.fullmatch(rb'G[0-9]+', value):
            keys.setdefault(entry[b'y'], []).append(value)
    assert [len(keys[y]) for y in sorted(keys)] == [7, 7, 5, 3]
    assert [key for y in sorted(keys) for key in keys[y]] == [f'G{n}'.encode() for n in range(1, 23)]
    assert b'Nexus' in body and b'Fictionalred' in body and b'RDM/NIN' in body
    assert b'Idle Normal' in body and b'TP Normal' in body and b'M1 M2 M3' in body
    assert b'Elemental Siphon' in body and b'Distinctive Spectacular' in body
    assert b'READY' not in body and not re.search(rb'\b(?:\d+:\d\d|\d+s)\b', body)
    assert text[b'shown'] and text[b'w'] == 624
    assert len(host[b'sent']) == 0

    command = host[b'env'][b'self_command']
    command(b'ps key M1 1')
    command(b'ps mode Idle Defensive')
    host[b'player'][b'sub_job'] = b'WHM'
    host[b'player'][b'sub_job_id'] = 3
    host[b'env'][b'sub_job_change']()
    advance_overlay(host, 0.1)
    assert b'RDM/WHM' in overlay_body(text)
    assert b'Idle Defensive' in overlay_body(text)
    assert b'Last: G1 Cure IV' in overlay_body(text)
    assert host[b'sent'][1] == b'input /ma "Cure IV" <t>'
    command(b'ps key M1 5')
    advance_overlay(host, 0.2)
    assert b'Last: G5 Unassigned' in overlay_body(text)



def test_named_pages_use_the_same_title_in_overlay_chat_and_live_state(lua, overlay_host):
    host, text = overlay_host(b"""
        return {kind='controls',schema=1,
            shared={pages={M1='Combat',M2='Utility'}},
            jobs={RDM={all={pages={M2='Travel Tools'}}}},
        }
    """)
    assert b'M1 Combat' in overlay_body(text).splitlines()[0]
    assert latest_live(host)[b'controls'][b'page_name'] == b'Combat'

    command = host[b'env'][b'self_command']
    command(b'ps page M2')
    advance_overlay(host, 0.1)
    assert b'M2 Travel Tools' in overlay_body(text).splitlines()[0]
    assert latest_live(host)[b'controls'][b'page_name'] == b'Travel Tools'
    messages = host[b'messages']
    assert messages[len(messages)].endswith(b'Controls page M2 Travel Tools.')
    assert host[b'colours'][len(messages)] == 207
    count = len(messages)
    command(b'ps page M2')
    assert len(messages) == count

    host[b'sources'][b'Controls.lua'] = host[b'sources'][b'Controls.lua'].replace(
        b"M2='Travel Tools'", b"M2='Travel'"
    )
    request_apply(host, 1, runtime_revision(lua, host))
    advance_overlay(host, 0.2)
    assert b'M2 Travel M3' in overlay_body(text).splitlines()[0]
    assert latest_live(host)[b'controls'][b'page_name'] == b'Travel'

    command(b'ps page M3')
    advance_overlay(host, 0.3)
    assert b'M1 M2 M3' in overlay_body(text).splitlines()[0]
    assert latest_live(host)[b'controls'][b'page_name'] is None
    assert messages[len(messages)].endswith(b'Controls page M3.')


def test_overlay_popup_fade_pin_and_always_hide(overlay_host):
    host, text = overlay_host()
    command = host[b'env'][b'self_command']
    alt_f12(host)
    advance_overlay(host, 0.1)
    assert not text[b'shown']
    command(b'ps page M2')
    advance_overlay(host, 0.2)
    assert not text[b'shown']
    alt_f12(host, alt=184)
    advance_overlay(host, 0.3)
    assert text[b'shown']

    command(b'nova overlay popup')
    assert not text[b'shown']
    command(b'ps page M1')
    advance_overlay(host, 1)
    assert text[b'shown'] and text[b'opacity'] == 255
    advance_overlay(host, 4.8)
    assert 0 < text[b'opacity'] < 255
    advance_overlay(host, 5)
    assert not text[b'shown']
    command(b'ps key M1 1')
    advance_overlay(host, 5.1)
    assert text[b'shown']
    alt_f12(host)
    advance_overlay(host, 10)
    assert text[b'shown'] and text[b'opacity'] == 255
    alt_f12(host)
    advance_overlay(host, 10.1)
    assert not text[b'shown']

    host[b'info'][b'chat_open'] = True
    alt_f12(host)
    advance_overlay(host, 10.2)
    assert not text[b'shown']
    host[b'info'][b'chat_open'] = False
    command(b'ps page M1')
    advance_overlay(host, 10.3)
    assert not text[b'shown']
    assert list(host[b'sent'].values()) == [b'input /ma "Cure IV" <t>']


def test_overlay_remembers_character_layout_and_reads_app_setting(overlay_host, tmp_path):
    host, text = overlay_host()
    command = host[b'env'][b'self_command']
    cfg = tmp_path / 'g13-overlay-123-fictionalred.cfg'
    layout = tmp_path / 'g13-overlay-123-fictionalred.layout'
    assert not cfg.exists() and not layout.exists()
    assert (text[b'x'], text[b'y']) == (20, 220)
    command(b'nova size 7')
    assert text[b'w'] == 624 and layout.read_bytes() == b'20 220 7\n'
    command(b'nova size 14')
    mouse = host[b'events'][b'mouse'][b'fn']
    fire(host, b'prerender')
    assert mouse(1, 35, 235, 0, False)
    assert mouse(0, 100, 295, 0, False)
    assert mouse(2, 100, 295, 0, False)
    # Mouse events run on the game's window thread: they only record the drag (F4 freeze, 2026-12-06).
    assert (text[b'x'], text[b'y']) == (20, 220)
    assert layout.read_bytes() == b'20 220 14\n'
    fire(host, b'prerender')
    assert (text[b'x'], text[b'y']) == (85, 280)
    assert layout.read_bytes() == b'85 280 14\n'
    assert not mouse(0, 300, 300, 0, False)
    assert not mouse(1, 5, 5, 0, False)

    command(b'nova overlay popup')
    assert cfg.read_bytes() == b'overlay=popup\n'
    host[b'env'][b'file_unload']()
    assert text[b'destroyed'] and not list(host[b'events'])
    host, text = overlay_host()
    assert not text[b'shown']
    cfg.write_bytes(b'overlay=')
    advance_overlay(host, 1)
    assert not text[b'shown']
    cfg.write_bytes(b'overlay=always\n')
    advance_overlay(host, 2)
    assert text[b'shown']
    assert (text[b'x'], text[b'y'], text[b'w']) == (85, 280, 1248)


def test_overlay_follows_its_character_and_recovers_the_gate_after_reload(overlay_host, tmp_path):
    from tests.test_inventory_lua import _load_addon
    from tests.test_layout_lua import run_prerender

    challenge = 'a' * 32

    def make_client(character, port):
        addon = _load_addon(port)
        addon.globals().character = character
        addon.execute('''
            local get_player = windower.ffxi.get_player
            windower.ffxi.get_player = function()
                local player = get_player()
                player.name = character
                return player
            end
            commands = {}
            windower.send_command = function(line) commands[#commands+1]=line end
            events.load()
        ''')
        session = json.loads(addon.globals().sent[1])['session_id']
        run_prerender(addon, f'SCAN|{challenge}|{session}')
        host, text = overlay_host(character=character.encode(), nexus_installed=True)
        return addon, session, host, text

    def set_choice(addon, session, character, on):
        run_prerender(addon, f'ADDON_CHARACTERS|{session}|{challenge}|{character}|g13_overlay,{int(on)}')

    def apply_signal(host, addon, choice):
        assert addon.globals().commands[len(addon.globals().commands)] == f'nexus_overlay g13_overlay {choice}'
        fire(host, b'unhandled command', b'nexus_overlay', b'g13_overlay', choice.encode())

    def answer_query(host, addon, choice):
        query, = host[b'sent'].values()
        assert query == b'nexus_overlay g13_overlay query'
        assert addon.globals().events['unhandled command'](*query.decode().split())
        apply_signal(host, addon, choice)

    prefs = tmp_path / 'data' / 'small-addons.txt'
    shared = prefs.read_bytes()
    tiny_layout = tmp_path / 'g13-overlay-123-tiny.layout'
    tiny_layout.write_bytes(b'100 200 14\n')
    tiny_mode = tmp_path / 'g13-overlay-123-tiny.cfg'

    smalls_addon, smalls_session, smalls, smalls_text = make_client('Smalls', 50123)
    tiny_addon, tiny_session, tiny, tiny_text = make_client('Tiny', 50124)
    set_choice(smalls_addon, smalls_session, 'smalls', True)
    set_choice(tiny_addon, tiny_session, 'tiny', False)
    assert not smalls_text[b'shown'] and not tiny_text[b'shown']
    answer_query(smalls, smalls_addon, 'on')
    answer_query(tiny, tiny_addon, 'off')
    advance_overlay(smalls, 1)
    advance_overlay(tiny, 1)
    assert smalls_text[b'shown'] and not tiny_text[b'shown']

    previous_signals = len(tiny_addon.globals().commands)
    set_choice(tiny_addon, tiny_session, 'tiny', False)
    assert len(tiny_addon.globals().commands) == previous_signals

    tiny[b'env'][b'file_unload']()
    tiny, tiny_text = overlay_host(character=b'Tiny', nexus_installed=True)
    assert not tiny_text[b'shown']
    answer_query(tiny, tiny_addon, 'off')
    advance_overlay(tiny, 1)
    alt_f12(tiny)
    assert not tiny_text[b'shown']
    assert not tiny[b'events'][b'mouse'][b'fn'](1, 110, 210, 0, False)

    set_choice(tiny_addon, tiny_session, 'tiny', True)
    apply_signal(tiny, tiny_addon, 'on')
    advance_overlay(tiny, 2)
    assert tiny_text[b'shown']
    assert (tiny_text[b'x'], tiny_text[b'y'], tiny_text[b'w']) == (100, 200, 1248)
    tiny[b'env'][b'self_command'](b'nova overlay popup')
    alt_f12(tiny)
    advance_overlay(tiny, 2.1)
    assert tiny_text[b'shown']

    mouse = tiny[b'events'][b'mouse'][b'fn']
    assert mouse(1, 110, 210, 0, False)
    assert mouse(0, 140, 260, 0, False)
    set_choice(tiny_addon, tiny_session, 'tiny', False)
    apply_signal(tiny, tiny_addon, 'off')
    assert not mouse(1, 110, 210, 0, False)
    advance_overlay(tiny, 3)
    assert not tiny_text[b'shown'] and tiny_text[b'activity_hidden']
    assert tiny_layout.read_bytes() == b'130 250 14\n'
    assert tiny_mode.read_bytes() == b'overlay=popup\n'

    set_choice(tiny_addon, tiny_session, 'tiny', True)
    apply_signal(tiny, tiny_addon, 'on')
    advance_overlay(tiny, 4)
    assert not tiny_text[b'shown']
    alt_f12(tiny)
    advance_overlay(tiny, 4.1)
    assert tiny_text[b'shown'] and smalls_text[b'shown']
    assert (tiny_text[b'x'], tiny_text[b'y'], tiny_text[b'w']) == (130, 250, 1248)
    assert prefs.read_bytes() == shared
    tiny[b'env'][b'file_unload']()
    smalls[b'env'][b'file_unload']()


def _tier_settings(features='', jobs=''):
    return f"return {{schema=1,kind='settings',shared={{features={{{features}}}}},jobs={{{jobs}}}}}"


def _status_route(host):
    host[b'env'][b'self_command'](b'ps route-status')


def test_tier1_town_kiting_and_observe_only_movement(lua):
    host = _wave1_host(lua, 'RDM', {
        ('idle',): {'head': 'Idle'},
        ('idle', 'Town'): {'head': 'Town'},
        ('idle', 'Defensive'): {'head': 'Defense'},
        ('engaged',): {'head': 'Engaged'},
        ('utility', 'Kiting'): {'feet': 'Kiting'},
    }, settings_lua=_tier_settings('kiting={movement_detect=true}'))
    env, events = host[b'env'], host[b'events']
    host[b'world'][b'area'] = b"Port San d'Oria"
    env[b'status_change'](b'Idle')
    assert _latest_gear(host) == {b'head': b'Town'}
    env[b'self_command'](b'ps mode idle Defensive')
    env[b'self_command'](b'ps toggle kiting')
    assert _latest_gear(host) == {b'head': b'Defense', b'feet': b'Kiting'}
    env[b'self_command'](b'ps toggle kiting')
    env[b'self_command'](b'ps mode idle Normal')
    assert _latest_gear(host) == {b'head': b'Town'}

    pulse = events[b'outgoing chunk']
    for x in (0.0, 0.05, 0.25, 0.45):
        assert pulse(0x015, bytes(4) + struct.pack('<fff', x, 100.0, 0.0)) is None
    assert list(host[b'sent'].values()) == [b'gs c ps route-status']
    _status_route(host)
    assert _latest_gear(host)[b'feet'] == b'Kiting'
    for _ in range(3):
        pulse(0x015, bytes(4) + struct.pack('<fff', 0.45, 100.0, 0.0))
    _status_route(host)
    assert _latest_gear(host) == {b'head': b'Town'}
    host[b'player'][b'status'] = b'Engaged'
    env[b'status_change'](b'Engaged')
    env[b'self_command'](b'ps toggle kiting')
    assert _latest_gear(host) == {b'head': b'Engaged'}


def test_tier1_sleep_guards_packet_and_slot_precedence(lua):
    host = _wave1_host(lua, 'RDM', {
        ('idle',): {'body': 'Idle', 'ring1': 'Idle Ring'},
        ('idle', 'Defensive'): {'body': 'Crisis', 'ring1': 'Defense Ring'},
        ('utility', 'SleepWakeUp'): {'body': 'Wake Up', 'ring1': 'Wake Up Ring'},
        ('utility', 'Doom'): {'body': 'Doom'},
    }, settings_lua=_tier_settings("sleep_wakeup={enabled=true},no_swap_gear={items={'Protected Ring'}}"))
    env, player, buffs = host[b'env'], host[b'player'], host[b'buffactive']
    packets = lua.table()
    env[b'windower'][b'packets'][b'inject_outgoing'] = lua.eval(
        b'function(log) return function(id,data) log[#log+1]={id,data} end end'
    )(packets)
    player[b'hp'] = 300
    player[b'equipment'][b'left_ring'] = b'Protected Ring'
    buffs[2], buffs[37] = True, True
    env[b'buff_change'](b'Sleep', True)
    assert _latest_gear(host) == {b'body': b'Wake Up'}
    assert [tuple(row.values()) for row in packets.values()] == [
        (0x0F1, bytes([0xF1, 4, 0, 0, 37, 0, 0, 0])),
    ]
    env[b'status_change'](b'Idle')
    assert len(packets) == 1
    for danger in (14, 17, 3, 128, 186):
        buffs[danger] = True
        env[b'status_change'](b'Idle')
        assert _latest_gear(host) == {b'body': b'Crisis'}
        del buffs[danger]
    buffs[15] = True
    env[b'status_change'](b'Idle')
    assert _latest_gear(host) == {b'body': b'Doom'}
    del buffs[15]
    player[b'hp'] = 299
    env[b'status_change'](b'Idle')
    assert _latest_gear(host) == {b'body': b'Crisis'}
    del buffs[2]
    del player[b'equipment'][b'left_ring']
    env[b'buff_change'](b'Sleep', False)
    assert _latest_gear(host) == {b'body': b'Idle', b'ring1': b'Idle Ring'}


def test_tier1_received_party_aoe_accession_own_action_and_defense(lua):
    spells = lua.table_from({n: lua.table_from({b'en': name}) for n, name in {
        1: b'Phalanx II', 2: b'Curaga III', 3: b'Refresh III',
    }.items()})
    host = _wave1_host(lua, 'RDM', {
        ('idle',): {'body': 'Idle', 'hands': 'Idle Hands'},
        ('idle', 'Defensive'): {'body': 'Defense'},
        ('midcast', 'Cure'): {'body': 'Own Cast'},
        ('utility', 'PhalanxReceived'): {'body': 'Received Phalanx', 'hands': 'Phalanx Hands'},
        ('utility', 'CureReceived'): {'body': 'Received Cure'},
        ('utility', 'RefreshReceived'): {'body': 'Received Refresh'},
    }, extra_res={b'spells': spells})
    env, player, events = host[b'env'], host[b'player'], host[b'events']
    player[b'id'] = 100
    other = lua.table_from({b'id': 200, b'distance': 81.0})
    player[b'target'] = other
    party = lua.table_from({b'a10': lua.table_from({b'mob': other})})
    env[b'windower'][b'ffxi'][b'get_party'] = lua.eval(b'function(p) return function() return p end end')(party)
    env[b'windower'][b'ffxi'][b'get_mob_by_target'] = lua.eval(
        b"function(p) return function(key) if key=='t' then return p.target end return p end end"
    )(player)

    def event(actor, category, target=None, spell_id=None, param=24931):
        actions = lua.table_from([lua.table_from({b'param': spell_id})])
        targets = lua.table_from([lua.table_from({b'id': target, b'actions': actions})])
        events[b'action'](lua.table_from({
            b'actor_id': actor, b'category': category, b'param': param, b'targets': targets,
        }))
        _status_route(host)

    env[b'status_change'](b'Idle')
    event(999, 8, 100, 1)
    assert _latest_gear(host)[b'body'] == b'Idle'
    env[b'self_command'](b'ps lock defense')
    event(200, 8, 100, 1)
    assert _latest_gear(host) == {b'body': b'Defense', b'hands': b'Phalanx Hands'}
    event(200, 4)
    assert _latest_gear(host) == {b'body': b'Defense', b'hands': b'Idle Hands'}
    env[b'self_command'](b'ps lock defense')
    own = _mk_spell(lua, 'Cure IV', skill='Healing Magic')
    env[b'midcast'](own)
    event(200, 8, 100, 1)
    assert _latest_gear(host)[b'body'] == b'Own Cast'
    env[b'aftercast'](own)
    assert _latest_gear(host)[b'body'] == b'Idle'
    event(200, 8, 200, 2)
    assert _latest_gear(host)[b'body'] == b'Received Cure'
    event(200, 8, param=28787)
    assert _latest_gear(host)[b'body'] == b'Idle'

    packet = bytearray(244)
    struct.pack_into('<I', packet, 4, 200)
    packet[12] = 1
    packet[20] = 366 - 256
    assert events[b'incoming chunk'](0x076, bytes(packet)) is None
    event(200, 8, 200, 3)
    assert _latest_gear(host)[b'body'] == b'Received Refresh'
    host[b'set_time'](6)
    events[b'prerender']()
    _status_route(host)
    assert _latest_gear(host)[b'body'] == b'Idle'


def test_tier1_belts_helix_moonshade_lugra_and_shared_th(lua):
    host = _wave1_host(lua, 'RDM', {
        ('engaged',): {'hands': 'Engaged Hands'},
        ('midcast', 'Elemental'): {'waist': 'Base Waist'},
        ('overlay', 'Hachirin'): {'waist': 'Obi'},
        ('overlay', 'Orpheus'): {'waist': 'Sash'},
        ('precast', 'WS', 'Sanguine Blade'): {
            'ear1': 'Moonshade Earring', 'ear2': 'Other Earring', 'hands': 'WS Hands',
        },
        ('precast', 'WS', 'Savage Blade'): {
            'ear1': 'Focus Earring', 'ear2': 'Moonshade Earring',
        },
        ('overlay', 'MaxTP'): {'ear2': 'Focus Earring'},
        ('overlay', 'Lugra'): {'ear2': 'Lugra Earring'},
        ('utility', 'TH'): {'hands': 'Tag Hands'},
    })
    env, player, world = host[b'env'], host[b'player'], host[b'world']
    player[b'id'] = 100
    player[b'tp'] = 2750
    player[b'status'] = b'Engaged'
    player[b'model_size'] = 1
    hostile = lua.table_from({b'id': 200, b'spawn_type': 16, b'distance': 25.0, b'model_size': 3})
    player[b'target'] = hostile
    env[b'windower'][b'ffxi'][b'get_mob_by_target'] = lua.eval(
        b"function(p) return function(key) if key=='me' then return p end return p.target end end"
    )(player)
    host[b'info'][b'day'], host[b'info'][b'weather'] = 0, 1
    fire = _mk_spell(lua, 'Fire V', skill='Elemental Magic', element='Fire')
    fire[b'target'] = hostile
    env[b'midcast'](fire)
    # Fire day and opposing ice weather tie out at zero in this direction only if opposite.
    # The edge-distance sash wins here with model sizes reducing 5 yalms to 1.
    assert _latest_gear(host)[b'waist'] == b'Sash'
    host[b'info'][b'weather'] = 0
    env[b'midcast'](fire)
    assert _latest_gear(host)[b'waist'] == b'Obi'
    helix = _mk_spell(lua, 'Pyrohelix', skill='Elemental Magic', element='Fire')
    helix[b'target'] = hostile
    env[b'midcast'](helix)
    assert _latest_gear(host)[b'waist'] == b'Sash'
    hostile[b'distance'] = 400.0
    env[b'midcast'](helix)
    assert _latest_gear(host)[b'waist'] == b'Base Waist'
    env[b'aftercast'](helix)

    env[b'self_command'](b'ps mode TH Tag')
    world[b'time'] = 1020
    ws = _mk_spell(lua, 'Sanguine Blade', action_type='WeaponSkill', element='Dark')
    ws[b'target'] = hostile
    env[b'precast'](ws)
    assert _latest_gear(host)[b'ear1'] == b'Focus Earring'
    assert _latest_gear(host)[b'ear2'] == b'Lugra Earring'
    assert _latest_gear(host)[b'hands'] == b'Tag Hands'
    assert _last_paths(host)[-3:] == [
        (b'overlay', b'MaxTP'), (b'overlay', b'Lugra'), (b'utility', b'TH'),
    ]
    host[b'events'][b'action'](lua.eval(
        b"{actor_id=100,category=3,targets={{id=200,actions={{message=185}}}}}"
    ))
    env[b'aftercast'](ws)
    assert _latest_gear(host)[b'hands'] == b'Engaged Hands'
    world[b'time'] = 420
    duplicate = _mk_spell(lua, 'Savage Blade', action_type='WeaponSkill')
    duplicate[b'target'] = hostile
    env[b'precast'](duplicate)
    assert _latest_gear(host)[b'ear2'] == b'Moonshade Earring'
    assert (b'overlay', b'MaxTP') not in _last_paths(host)


def test_tier1_transport_lock_and_job_ui_commands(lua):
    host = _wave1_host(lua, 'RDM', {('idle',): {'head': 'Idle'}, ('precast', 'FC'): {'head': 'FC'}},
        sub_job='NIN', sub_job_id=13, settings_lua=_tier_settings(
            'transport_lock={enabled=true,window=3},lockstyle={enabled=true,delay=4},macros={enabled=true}',
            'RDM={lockstyle=12,macros={book=3,set=1,subjobs={NIN={book=4,set=2}}}}'))
    env, player = host[b'env'], host[b'player']
    cancelled = lua.table()
    env[b'cancel_spell'] = lua.eval(b"function(t) return function() t[#t+1]=true end end")(cancelled)
    warp = _mk_spell(lua, 'Warp', skill='Dark Magic')
    escape = _mk_spell(lua, 'Escape', skill='Dark Magic')
    env[b'precast'](warp)
    assert len(cancelled) == 1 and not host[b'session'][b'in_action']
    env[b'precast'](warp)
    assert len(cancelled) == 1 and host[b'session'][b'in_action']
    env[b'aftercast'](warp)
    env[b'precast'](escape)
    assert len(cancelled) == 2

    tick = host[b'events'][b'prerender']
    tick()
    assert list(host[b'sent'].values()) == [b'input /macro book 4']
    host[b'set_time'](1)
    tick()
    assert list(host[b'sent'].values())[-1] == b'input /macro set 2'
    player[b'sub_job'] = b'WHM'
    env[b'sub_job_change']()
    tick()
    assert list(host[b'sent'].values())[-1] == b'input /macro set 2'
    host[b'set_time'](2)
    tick()
    assert list(host[b'sent'].values())[-1] == b'input /macro book 3'
    host[b'set_time'](3)
    tick()
    assert list(host[b'sent'].values())[-1] == b'input /macro set 1'
    env[b'precast'](escape)
    assert len(cancelled) == 3
    host[b'set_time'](5)
    tick()
    tick()
    assert list(host[b'sent'].values()).count(b'input /lockstyleset 12') == 1


def _tier2_gear(host):
    gear = host[b'equipped'][len(host[b'equipped'])]
    return {slot: value if isinstance(value, bytes) else value[b'name'] for slot, value in gear.items()}


@pytest.mark.parametrize(('lock', 'cancelled'), [
    ('weapon', True), ('native', True), (None, False),
])
def test_tier2_dispelga_requires_daybreak_and_reconciles_weapon(lua, lock, cancelled):
    bag = lua.table_from([lua.table_from({b'id': 10002, b'count': 1})])
    host = _wave1_host(lua, 'RDM', {
        ('idle',): {'head': 'Idle'},
        ('precast', 'FC', 'Dispelga'): {'main': 'Daybreak'},
        ('weapons', 'Melee'): {'main': 'Naegling'},
    }, extra_res={b'items_bag': bag})
    env = host[b'env']
    env[b'cancel_spell'] = lua.eval(b'function(e) return function() e.cancelled = true end end')(env)
    env[b'self_command'](b'ps weapon Melee')
    host[b'player'][b'equipment'][b'main'] = b'Naegling'
    if lock == 'weapon':
        env[b'self_command'](b'ps weapon default')   # 2026-12-06: from Default, Weapon Lock freezes what is held
        env[b'self_command'](b'ps lock weapon')
    elif lock == 'native':
        env[b'gearswap'][b'disable_table'][0] = True
    dispelga = _mk_spell(lua, 'Dispelga', skill='Enfeebling Magic')
    env[b'precast'](dispelga)
    assert bool(env[b'cancelled']) == cancelled
    if cancelled:
        assert any(b'Dispelga cancelled: main is locked' in msg for msg in host[b'messages'].values())
        assert b'main' not in _tier2_gear(host)
    else:
        assert _tier2_gear(host)[b'main'] == b'Daybreak'
        host[b'player'][b'equipment'][b'main'] = b'Daybreak'
        env[b'midcast'](dispelga)
        env[b'aftercast'](dispelga)
        assert _tier2_gear(host)[b'main'] == b'Naegling'


@pytest.mark.parametrize(('mode', 'status', 'tp', 'finish', 'swap'), [
    ('Adaptive', 'Idle', 300, '429', True),
    ('Adaptive', 'Idle', 301, '429', False),
    ('Adaptive', 'Engaged', 0, '429', False),
    ('PreserveTP', 'Idle', 0, '429', False),
    ('AllowSwap', 'Engaged', 3000, 'timeout', True),
    ('AllowSwap', 'Idle', 3000, 'interrupt', True),
    ('AllowSwap', 'Idle', 3000, 'result', True),
    ('AllowSwap', 'Idle', 3000, 'new_weapon', True),
    ('AllowSwap', 'Idle', 3000, 'locked', False),
])
def test_tier2_cor_roll_swap_and_restore(lua, mode, status, tp, finish, swap):
    host = _wave1_host(lua, 'COR', {
        ('idle',): {'head': 'Idle'},
        ('engaged',): {'head': 'Engaged'},
        ('weapons', 'Melee'): {'main': 'Naegling'},
        ('weapons', 'Next'): {'main': 'Next Sword'},
        ('precast', 'JA', 'Phantom Roll'): {'head': 'Roll'},
        ('precast', 'JA', 'Phantom Roll', 'Weapon'): {'main': 'Rostam'},
    }, settings_lua=f"return {{schema=1,kind='settings',shared={{}},jobs={{COR={{default_modes={{RollMode='{mode}'}}}}}}}}")
    env, player, events = host[b'env'], host[b'player'], host[b'events']
    player[b'id'], player[b'status'] = 301, status.encode()
    player[b'vitals'] = lua.table_from({b'tp': tp})
    player[b'equipment'][b'main'] = b'Naegling'
    env[b'self_command'](b'ps weapon Melee')
    if finish == 'locked':
        env[b'self_command'](b'ps weapon default')   # 2026-12-06: from Default, Weapon Lock freezes what is held
        env[b'self_command'](b'ps lock weapon')
    roll = _mk_spell(lua, 'Chaos Roll', type='CorsairRoll', action_type='Ability', prefix='/jobability')
    roll[b'id'] = 100
    env[b'precast'](roll)
    assert (_tier2_gear(host).get(b'main') == b'Rostam') == swap
    if not swap:
        return
    player[b'equipment'][b'main'] = b'Rostam'
    if finish != 'interrupt':
        env[b'aftercast'](roll)
        assert _tier2_gear(host)[b'main'] == b'Rostam'
    for actor, action in ((302, 100), (301, 101)):
        events[b'action message'](actor, actor, 0, 0, 429, action)
        assert not any(x == b'gs c ps route-status' for x in host[b'sent'].values())
    if finish == 'timeout':
        host[b'set_time'](2.99)
        events[b'prerender']()
        assert _tier2_gear(host)[b'main'] == b'Rostam'
        host[b'set_time'](3)
        events[b'prerender']()
    elif finish == 'interrupt':
        roll[b'interrupted'] = True
        env[b'aftercast'](roll)
    elif finish == 'result':
        act = lua.eval(b"{actor_id=301,category=6,param=100,targets={{id=301,actions={{message=420}}}}}")
        events[b'action'](act)
    elif finish == 'new_weapon':
        env[b'self_command'](b'ps weapon Next')
    else:
        events[b'action message'](301, 301, 0, 0, 429, 100)
    if finish not in ('interrupt', 'new_weapon'):
        assert host[b'sent'][len(host[b'sent'])] == b'gs c ps route-status'
        _status_route(host)
    expected = b'Next Sword' if finish == 'new_weapon' else b'Naegling'
    assert _tier2_gear(host)[b'main'] == expected


def test_tier2_dw_source_freshness_and_native_disable(lua):
    host = _wave1_host(lua, 'RDM', {
        ('engaged',): {'head': 'Base'},
        ('engaged', 'DW', 'DW15'): {'head': 'Fifteen'},
        ('engaged', 'DW', 'DW30'): {'head': 'Thirty'},
    }, sub_job='NIN', sub_job_id=13, settings_lua="""
        return {schema=1,kind='settings',shared={features={dw_receiver={source='HasteInfo',timeout=5}}},
            jobs={RDM={default_modes={DWTier='Auto'}}}}
    """)
    env, player = host[b'env'], host[b'player']
    player[b'status'] = b'Engaged'
    env[b'status_change'](b'Engaged')
    assert _latest_gear(host)[b'head'] == b'Base'
    env[b'self_command'](b'gearinfo 15 30 false')
    env[b'self_command'](b'hasteinfo 15 extra')
    assert _latest_gear(host)[b'head'] == b'Base'
    env[b'self_command'](b'hasteinfo 15')
    assert _latest_gear(host)[b'head'] == b'Fifteen'
    env[b'self_command'](b'hasteinfo 15.01')
    assert _latest_gear(host)[b'head'] == b'Thirty'
    host[b'set_time'](5)
    host[b'events'][b'prerender']()
    _status_route(host)
    assert _latest_gear(host)[b'head'] == b'Base'
    env[b'self_command'](b'ps mode DWTier DW15')
    env[b'gearswap'][b'disable_table'][4] = True
    size = len(host[b'equipped'])
    env[b'status_change'](b'Engaged')
    assert len(host[b'equipped']) == size


def test_tier2_aftermath_requires_equipped_id_and_clears_on_loss(lua):
    host = _wave1_host(lua, 'BLU', {
        ('engaged',): {'head': 'Base'},
        ('engaged', 'Aftermath', 'AM3'): {'head': 'Aftermath'},
    }, settings_lua="""
        return {schema=1,kind='settings',shared={},jobs={BLU={features={aftermath={weapon_ids={22112}}}}}}
    """)
    env, player, buffs = host[b'env'], host[b'player'], host[b'buffactive']
    env[b'gearswap'][b'res'][b'items'][22112] = lua.table_from({b'en': b'Custom', b'level': 99})
    env[b'windower'][b'ffxi'][b'get_items'] = lua.eval(b'''function()
        local gear={main=1,main_bag=0}
        return function(bag,index)
            if bag==nil then return {equipment=gear} end
            return {id=gear.main==1 and 22112 or 9999}
        end,gear
    end''')()[0]
    player[b'status'] = b'Engaged'
    buffs[272] = True
    env[b'status_change'](b'Engaged')
    assert _latest_gear(host)[b'head'] == b'Aftermath'
    buffs[272] = None
    env[b'buff_change'](b'Aftermath: Lv.3', False)
    assert _latest_gear(host)[b'head'] == b'Base'


@pytest.mark.parametrize(('job', 'weapon', 'other'), [
    ('RUN', 'Epeolatry', 'Lionheart'),
    ('BLU', 'Tizona', 'Almace'),
])
@pytest.mark.parametrize(('source', 'level', 'available', 'mode', 'head'), [
    ('weapon', 3, 3, 'AccuracyLite', 'Variant'),
    ('weapon', 3, 3, 'CappedHaste', 'Variant'),
    ('weapon', 3, 2, 'AccuracyFull', 'Weapon Base'),
    ('weapon', 3, 1, 'AccuracyMid', 'Generic AM3'),
    ('weapon', 3, 0, 'AccuracyMid', 'Engaged'),
    ('other', 3, 3, 'AccuracyLite', 'Generic AM3'),
    ('weapon', 1, 3, 'AccuracyLite', 'Generic AM1'),
    ('weapon', 2, 3, 'AccuracyLite', 'Generic AM2'),
    ('weapon', 0, 3, 'AccuracyLite', 'Engaged'),
])
def test_weapon_am3_sparse_fallback(lua, job, weapon, other, source, level, available, mode, head):
    base = ('engaged', 'Aftermath')
    weapon_base = (*base, weapon, 'AM3')
    sets = {
        ('engaged',): {'head': 'Engaged', 'feet': 'Engaged Feet'},
        (*base, 'AM1'): {'head': 'Generic AM1'},
        (*base, 'AM2'): {'head': 'Generic AM2'},
    }
    if job == 'RUN':
        sets[(*base, weapon)] = {'legs': 'Retired Set'}
    if available >= 1:
        sets[(*base, 'AM3')] = {'head': 'Generic AM3', 'body': 'Generic Body'}
    if available >= 2:
        sets[weapon_base] = {'head': 'Weapon Base', 'hands': 'Weapon Hands'}
    if available >= 3:
        sets[(*weapon_base, mode)] = {'head': 'Variant'}
    host = _wave1_host(lua, job, sets)
    env, player, buffs = host[b'env'], host[b'player'], host[b'buffactive']
    env[b'gearswap'][b'res'][b'items'][50000] = lua.table_from({
        b'en': (weapon if source == 'weapon' else other).encode(), b'level': 99,
    })
    env[b'windower'][b'ffxi'][b'get_items'] = lua.eval(b'''function(bag)
        if bag==nil then return {equipment={main=1,main_bag=0}} end
        return {id=50000}
    end''')
    player[b'status'] = b'Engaged'
    if level:
        buffs[269 + level] = True
    env[b'self_command'](f'ps mode AM3 {mode}'.encode())
    env[b'status_change'](b'Engaged')
    gear = _latest_gear(host)
    assert gear[b'head'] == head.encode()
    assert gear.get(b'legs') is None
    assert gear[b'feet'] == b'Engaged Feet'
    assert gear.get(b'body') == (b'Generic Body' if level == 3 and available >= 1 else None)
    assert gear.get(b'hands') == (b'Weapon Hands' if source == 'weapon' and level == 3 and available >= 2 else None)


def test_tizona_am3_auto_uses_fresh_validated_dw_and_legacy_threshold(lua):
    base = ('engaged', 'Aftermath', 'Tizona', 'AM3')
    host = _wave1_host(lua, 'BLU', {
        ('engaged',): {'head': 'Engaged'},
        base: {'head': 'Tizona Base'},
        (*base, 'CappedHaste'): {'head': 'Capped Haste'},
        (*base, 'DualWield'): {'head': 'Dual Wield'},
        (*base, 'Accuracy'): {'head': 'Accuracy'},
    }, sub_job='NIN', sub_job_id=13, settings_lua="""
        return {schema=1,kind='settings',shared={features={dw_receiver={source='GearInfo',timeout=5}}},
            jobs={BLU={default_modes={AM3='Auto'}}}}
    """)
    env, player, buffs = host[b'env'], host[b'player'], host[b'buffactive']
    env[b'gearswap'][b'res'][b'items'][50000] = lua.table_from({b'en': b'Tizona', b'level': 99})
    env[b'windower'][b'ffxi'][b'get_items'] = lua.eval(b'''function(bag)
        if bag==nil then return {equipment={main=1,main_bag=0}} end
        return {id=50000}
    end''')
    player[b'status'], buffs[272] = b'Engaged', True
    env[b'status_change'](b'Engaged')
    assert _latest_gear(host)[b'head'] == b'Tizona Base'
    env[b'self_command'](b'gearinfo 11 300 false')
    env[b'self_command'](b'hasteinfo 11')
    assert _latest_gear(host)[b'head'] == b'Tizona Base'
    env[b'self_command'](b'gearinfo 11 30 false')
    assert _latest_gear(host)[b'head'] == b'Capped Haste'
    env[b'self_command'](b'gearinfo 11.01 30 false')
    assert _latest_gear(host)[b'head'] == b'Dual Wield'
    host[b'set_time'](5)
    host[b'events'][b'prerender']()
    _status_route(host)
    assert _latest_gear(host)[b'head'] == b'Tizona Base'
    env[b'self_command'](b'ps mode AM3 DualWield')
    assert _latest_gear(host)[b'head'] == b'Dual Wield'
    env[b'self_command'](b'ps mode Engaged Accuracy')
    env[b'self_command'](b'ps mode AM3 Default')
    assert _latest_gear(host)[b'head'] == b'Accuracy'


def test_tier2_action_skips_rich_context_without_consumers(lua):
    host = _wave1_host(lua, 'RDM', {('idle',): {'head': 'Idle'}})
    ffxi = host[b'env'][b'windower'][b'ffxi']
    ffxi[b'get_mob_by_target'] = lua.eval(b'function() error("unused action context") end')
    host[b'events'][b'action'](lua.eval(b'{actor_id=2,category=1,targets={}}'))


def test_tier2_controls_off_hides_overlay_even_with_alt_f12(overlay_host):
    host, text = overlay_host()
    command = host[b'env'][b'self_command']
    assert text[b'shown']
    command(b'ps controls off')
    assert not text[b'shown']
    alt_f12(host)
    advance_overlay(host, 0.1)
    assert not text[b'shown']
    command(b'ps controls on')
    assert text[b'shown']
    alt_f12(host)
    advance_overlay(host, 0.2)
    assert not text[b'shown']


@pytest.mark.parametrize(('job', 'mode', 'variant'), [
    ('DRK', 'Greatsword', 'Accuracy'), ('SAM', 'Dojikiri', 'Defensive'),
])
def test_tier2_t7_weapon_style_routes(lua, job, mode, variant):
    host = _wave1_host(lua, job, {
        ('engaged',): {'head': 'Base'},
        ('engaged', 'Weapon', mode): {'head': 'Weapon'},
        ('engaged', 'Weapon', mode, variant): {'head': 'Exact Variant'},
    })
    env = host[b'env']
    host[b'player'][b'status'] = b'Engaged'
    env[b'self_command'](f'ps mode Weapon {mode}'.encode())
    assert _latest_gear(host)[b'head'] == b'Weapon'
    env[b'self_command'](f'ps mode Engaged {variant}'.encode())
    assert _latest_gear(host)[b'head'] == b'Exact Variant'


@pytest.mark.parametrize(('mode', 'buff', 'tier'), [
    ('Flurry0', None, 'Flurry0'), ('Auto', 265, 'Flurry1'), ('Auto', 581, 'Flurry2'),
])
def test_tier2_gastraphetes_flurry_overrides_generic_snapshot(lua, mode, buff, tier):
    host = _wave1_host(lua, 'RNG', {
        ('precast', 'RA'): {'head': 'Snapshot'},
        ('precast', 'RA', 'Gastraphetes'): {'head': 'Gun'},
        ('precast', 'RA', 'Gastraphetes', tier): {'head': tier},
    })
    host[b'player'][b'equipment'][b'range'] = b'Gastraphetes'
    if buff:
        host[b'buffactive'][buff] = True
    env = host[b'env']
    env[b'self_command'](f'ps mode Flurry {mode}'.encode())
    env[b'precast'](_mk_spell(lua, 'Ranged', action_type='Ranged Attack', prefix='/range'))
    assert _latest_gear(host)[b'head'] == tier.encode()


@pytest.mark.parametrize(('job', 'name', 'slot', 'item', 'skill'), [
    ('RDM', 'Impact', 'body', 'Crepuscular Cloak', 'Elemental Magic'),
    ('BRD', 'Honor March', 'range', 'Marsyas', 'Singing'),
    ('BRD', 'Aria of Passion', 'range', 'Loughnashade', 'Singing'),
])
def test_tier2_required_items_apply_atomically(lua, job, name, slot, item, skill):
    route = ('precast', 'FC', name)
    bag = lua.table_from([lua.table_from({b'id': 10002, b'count': 1})])
    host = _wave1_host(lua, job, {
        ('idle',): {'head': 'Idle'},
        route: {slot: item},
    }, extra_res={b'items_bag': bag})
    env = host[b'env']
    env[b'cancel_spell'] = lua.eval(b'function(e) return function() e.cancelled = true end end')(env)
    spell = _mk_spell(lua, name, skill=skill, type='BardSong' if job=='BRD' else 'BlackMagic')
    host[b'player'][b'equipment'][b'head'] = b'Idle'
    env[b'precast'](spell)
    assert _tier2_gear(host)[slot.encode()] == item.encode()
    if name == 'Impact':
        assert _tier2_gear(host)[b'head'] == b'empty'
        env[b'aftercast'](spell)
        env[b'gearswap'][b'disable_table'][4] = True
        size = len(host[b'equipped'])
        env[b'precast'](spell)
        assert env[b'cancelled']
        assert all(b'body' not in host[b'equipped'][i] for i in range(size+1,len(host[b'equipped'])+1))


def test_tier2_comet_burst_variant(lua):
    host = _wave1_host(lua, 'BLM', {
        ('midcast', 'Elemental'): {'head': 'Base'},
        ('midcast', 'Elemental', 'Comet'): {'head': 'Comet'},
        ('midcast', 'Elemental', 'Comet', 'MagicBurst'): {'head': 'Comet Burst'},
    })
    spell = _mk_spell(lua, 'Comet', skill='Elemental Magic')
    env = host[b'env']
    env[b'midcast'](spell)
    assert _latest_gear(host)[b'head'] == b'Comet'
    env[b'aftercast'](spell)
    env[b'self_command'](b'ps mode Burst On')
    env[b'midcast'](spell)
    assert _latest_gear(host)[b'head'] == b'Comet Burst'


def test_tier2_enchant_waits_for_confirmed_slot_and_dispatches_once(lua):
    host = _wave1_host(lua, 'RDM', {('idle',): {'ring1': 'Idle Ring'},
        ('idle','Recovery'): {'ring1': 'Warp Ring'}}, settings_lua="""
        return {schema=1,kind='settings',shared={features={enchantment={enabled=true}}}}
    """)
    env, events = host[b'env'], host[b'events']
    host[b'player'][b'id'] = 301
    reader, equipment = lua.eval(b'''function()
        local equipment={}
        local extdata=string.char(0,255,0,64)..string.rep(string.char(0),8)
        return function(bag,index)
            if bag=='equipment' then return equipment end
            if bag==0 and index==2 then return {id=10002,count=1,extdata=extdata} end
            if bag==0 then return {{id=10002,count=1}} end
            return {}
        end,equipment
    end''')()
    env[b'windower'][b'ffxi'][b'get_items'] = reader
    host[b'player'][b'equipment'][b'left_ring'] = b'Idle Ring'
    env[b'self_command'](b'ps enchant Warp Ring')
    assert _tier2_gear(host)[b'ring1'] == b'Warp Ring'
    events[b'prerender']()
    assert len(host[b'sent']) == 0
    equipment[b'left_ring_bag'], equipment[b'left_ring'] = 0, 2
    host[b'set_time'](0.25)
    events[b'prerender']()
    host[b'set_time'](0.5)
    events[b'prerender']()
    assert list(host[b'sent'].values()) == [b'input /item "Warp Ring" <me>']
    host[b'player'][b'equipment'][b'left_ring'] = b'Warp Ring'
    env[b'aftercast'](_mk_spell(lua, 'Warp Ring', action_type='Item', type='Item', prefix='/item'))
    assert _tier2_gear(host)[b'ring1'] == b'Idle Ring'


def test_tier2_smn_conduit_holds_confirmed_pact_and_releases_on_pet_change(lua):
    host = _wave1_host(lua, 'SMN', {
        ('idle',): {'head': 'Idle'},
        ('precast', 'BP'): {'head': 'Delay'},
        ('pet_midcast','Magical'): {'head': 'Pact'},
    }, settings_lua="""
        return {schema=1,kind='settings',shared={},jobs={SMN={default_modes={Conduit='Hold'}}}}
    """)
    env, pet = host[b'env'], host[b'pet']
    pet[b'isvalid'], pet[b'name'], pet[b'id'] = True, b'Ifrit', 700
    host[b'buffactive'][504] = True
    spell = _mk_spell(lua, 'Meteor Strike', action_type='Ability', type='BloodPactRage', prefix='/pet', id=551)
    env[b'precast'](spell)
    assert (b'precast',b'BP') not in _last_paths(host)
    env[b'aftercast'](spell)
    env[b'pet_midcast'](spell)
    assert _latest_gear(host)[b'head'] == b'Pact'
    env[b'pet_aftercast'](spell)
    assert _latest_gear(host)[b'head'] == b'Pact'
    pet[b'id'] = 701
    env[b'pet_change']()
    assert _latest_gear(host)[b'head'] == b'Idle'


def test_tier2_skillchain_observer_checks_target_element_and_expiry(lua):
    host = _wave1_host(lua,'RDM',{
        ('midcast','Elemental'): {'head':'Normal'},
        ('midcast','Elemental','ObservedBurst'): {'head':'Burst'},
    }, settings_lua="""
        return {schema=1,kind='settings',shared={features={skillchain_observer={enabled=true}}}}
    """)
    env = host[b'env']
    spell = _mk_spell(lua,'Fire V',skill='Elemental Magic',element=0)
    spell[b'target'] = lua.table_from({b'id':101})
    action = lua.eval(b'{actor_id=123,category=3,targets={{id=101,actions={{add_effect_message=288}}}}}')
    host[b'events'][b'action'](action)
    env[b'midcast'](spell)
    assert _latest_gear(host)[b'head'] == b'Burst'
    spell[b'target'][b'id'] = 102
    env[b'midcast'](spell)
    assert _latest_gear(host)[b'head'] == b'Normal'
    spell[b'target'][b'id'] = 101
    spell[b'element'] = 5
    env[b'midcast'](spell)
    assert _latest_gear(host)[b'head'] == b'Normal'
    spell[b'element'] = 0
    host[b'set_time'](8)
    env[b'midcast'](spell)
    assert _latest_gear(host)[b'head'] == b'Normal'


def test_tier2_runtime_skips_inactive_settings_and_warns_once(lua):
    settings = (Path(__file__).resolve().parent / 'fixtures' / 'tier2' / 'Settings.lua').read_text()
    host = _wave1_host(lua,'COR',{('idle',): {'head':'Idle'}},
        settings_lua=settings,profile_jobs=('COR',))
    expected = b'Settings for inactive jobs skipped: RDM, SMN.'
    assert sum(expected in message for message in host[b'messages'].values()) == 1
    host[b'env'][b'get_sets']()
    host[b'events'][b'prerender']()
    assert sum(expected in message for message in host[b'messages'].values()) == 1
    assert host[b'session'][b'state'] == b'ready'


def test_tier2_nin_selector_respects_learned_spell_recast_and_proc_mode(lua):
    spells = lua.eval(b"{[320]={en='Katon: Ichi',levels={[13]=15}},"
                      b"[321]={en='Katon: Ni',levels={[13]=40}},"
                      b"[322]={en='Katon: San',levels={[13]=75}}}")
    learned = lua.eval(b'{[320]=true,[321]=true,[322]=true}')
    host = _wave1_host(lua,'NIN',{('idle',): {'head':'Idle'}},
        extra_res={b'spells':spells,b'learned_spells':learned})
    host[b'env'][b'windower'][b'ffxi'][b'get_spell_recasts'] = lua.eval(
        b'function() return {[320]=0,[321]=0,[322]=60} end')
    command = host[b'env'][b'self_command']
    command(b'ps ninjutsu selected')
    assert list(host[b'sent'].values()) == [b'input /ma "Katon: Ni" <t>']
    command(b'ps mode Proc On')
    command(b'ps ninjutsu Katon')
    assert list(host[b'sent'].values())[-1] == b'input /ma "Katon: Ni" <t>'
    learned[321] = False
    command(b'ps ninjutsu Katon')
    assert len(host[b'sent']) == 2



@pytest.mark.parametrize(('main_level', 'expected'), [(99, 'Utsusemi: San'), (98, 'Utsusemi: Ni')])
def test_tier2_ninjutsu_selector_allows_job_point_gift_spells_at_99(lua, main_level, expected):
    # LC-48: resources list Job Point Gift spells with a level above 99; a level 99 job that learned one may cast it.
    spells = lua.eval(b"{[338]={en='Utsusemi: Ichi',levels={[13]=12}},"
                      b"[339]={en='Utsusemi: Ni',levels={[13]=37}},"
                      b"[340]={en='Utsusemi: San',levels={[13]=100}}}")
    learned = lua.eval(b'{[338]=true,[339]=true,[340]=true}')
    host = _wave1_host(lua, 'NIN', {('idle',): {'head': 'Idle'}},
        extra_res={b'spells': spells, b'learned_spells': learned})
    host[b'player'][b'main_job_level'] = main_level
    host[b'env'][b'windower'][b'ffxi'][b'get_spell_recasts'] = lua.eval(
        b'function() return {[338]=0,[339]=0,[340]=0} end')
    host[b'env'][b'self_command'](b'ps ninjutsu Utsusemi')
    assert list(host[b'sent'].values())[-1] == f'input /ma "{expected}" <me>'.encode()


def test_tier1_missing_idle_town_set_falls_back_quietly(lua):
    # LC-42: an undeclared optional set (idle.Town here) is skipped without a chat warning.
    host = _wave1_host(lua, 'RDM', {('idle',): {'head': 'Idle'}})
    host[b'world'][b'area'] = b"Port San d'Oria"
    host[b'env'][b'status_change'](b'Idle')
    assert _latest_gear(host) == {b'head': b'Idle'}
    assert not any(b'has no declared set' in msg for msg in host[b'messages'].values())


def test_tier1_lockstyle_is_sent_again_after_a_subjob_change(lua):
    # LC-24: changing subjob resets the game's lockstyle, so the framework re-sends it after the delay.
    host = _wave1_host(lua, 'RDM', {('idle',): {'head': 'Idle'}},
        sub_job='NIN', sub_job_id=13, settings_lua=_tier_settings(
            'lockstyle={enabled=true,delay=4}', 'RDM={lockstyle=12}'))
    tick = host[b'events'][b'prerender']
    host[b'set_time'](4)
    tick()
    assert list(host[b'sent'].values()).count(b'input /lockstyleset 12') == 1
    host[b'player'][b'sub_job'] = b'WHM'
    host[b'env'][b'sub_job_change']()
    host[b'set_time'](6)
    tick()
    assert list(host[b'sent'].values()).count(b'input /lockstyleset 12') == 1
    host[b'set_time'](8)
    tick()
    assert list(host[b'sent'].values()).count(b'input /lockstyleset 12') == 2

@pytest.mark.parametrize(('job', 'weapon', 'item_id', 'slot', 'buff', 'level', 'eligible'), [
    ('SMN', 'Nirvana', 21142, 'main', 272, 'AM3', True),
    ('RDM', 'Murgleis', 20648, 'main', 272, 'AM3', True),
    ('COR', 'Death Penalty', 21263, 'range', 272, 'AM3', True),
    ('BST', 'Aymur', 20793, 'main', 272, 'AM3', True),
    ('SAM', 'Dojikiri Yasutsuna', 21025, 'main', 271, 'AM2', True),
    ('DRK', 'Foenaria', 21835, 'main', 272, 'AM3', True),
    ('DRK', 'Foenaria', 21834, 'main', 272, 'AM3', False),
    ('DRK', 'Helheim', 21649, 'main', 272, 'AM3', True),
    ('DRK', 'Helheim', 21651, 'main', 272, 'AM3', False),
    ('RNG', 'Pinaka', 22163, 'range', 272, 'AM3', True),
    ('RNG', 'Annihilator', 21261, 'range', 273, 'AM1', True),
    ('RNG', 'Annihilator', 21261, 'range', 272, 'AM3', False),
    ('PLD', 'Duban', 26495, 'sub', 272, 'AM3', False),
    ('BRD', 'Loughnashade', 22307, 'range', 272, 'AM3', False),
])
def test_tier2_builtin_aftermath_sources(lua, job, weapon, item_id, slot, buff, level, eligible):
    host = _wave1_host(lua, job, {
        ('engaged',): {'head': 'Base'},
        ('engaged', 'Aftermath', level): {'head': 'Aftermath'},
        ('midcast', 'RA'): {'head': 'Ranged'},
        ('midcast', 'RA', 'Aftermath', level): {'head': 'Ranged Aftermath'},
    })
    env = host[b'env']
    env[b'gearswap'][b'res'][b'items'][item_id] = lua.table_from({b'en': weapon.encode(), b'level': 99})
    inventory, equipment = lua.eval(b"""function(slot,id)
        local equipment={[slot]=1,[slot..'_bag']=0}
        return function(bag,index)
            if bag==nil then return {equipment=equipment} end
            return {id=id}
        end,equipment
    end""")(slot.encode(), item_id)
    env[b'windower'][b'ffxi'][b'get_items'] = inventory
    host[b'player'][b'status'] = b'Engaged'
    host[b'buffactive'][buff] = True
    env[b'status_change'](b'Engaged')
    assert _latest_gear(host)[b'head'] == (b'Aftermath' if eligible else b'Base')
    if slot == 'range' and eligible:
        env[b'midcast'](_mk_spell(lua, 'Ranged', action_type='Ranged Attack', prefix='/range'))
        assert _latest_gear(host)[b'head'] == b'Ranged Aftermath'
        env[b'aftercast'](_mk_spell(lua, 'Ranged', action_type='Ranged Attack'))
    if eligible:
        equipment[slot.encode()] = 0
        env[b'status_change'](b'Engaged')
        equipment[slot.encode()] = 1
        env[b'status_change'](b'Engaged')
        assert _latest_gear(host)[b'head'] == b'Base'
        host[b'buffactive'][buff] = None
        env[b'buff_change'](b'Aftermath', False)
        host[b'buffactive'][buff] = True
        env[b'buff_change'](b'Aftermath', True)
        assert _latest_gear(host)[b'head'] == b'Aftermath'


@pytest.mark.parametrize(('buff', 'enabled', 'expected'), [(48, True, b'Midcast'), (230, True, b'Midcast'),
                                                           (40, True, b'Fast Cast'), (48, False, b'Fast Cast')])
def test_tier2_rdm_instant_precise_gear(lua, buff, enabled, expected):
    host = _wave1_host(lua, 'RDM', {
        ('precast', 'FC'): {'head': 'Fast Cast'},
        ('midcast', 'Cure'): {'head': 'Midcast'},
    }, settings_lua="""return {schema=1,kind='settings',shared={},jobs={RDM={features={rdm={
        instant_precise_gear=ENABLED
    }}}}}""".replace('ENABLED', str(enabled).lower()))
    host[b'buffactive'][buff] = True
    host[b'env'][b'precast'](_mk_spell(lua, 'Cure IV', skill='Healing Magic'))
    assert _latest_gear(host)[b'head'] == expected


def test_tier2_rdm_tp_ceilings_preserve_weapons_only(lua):
    host = _wave1_host(lua, 'RDM', {
        ('engaged',): {'head': 'Melee'},
        ('engaged', 'Enspell'): {'main': 'Generic Sword', 'body': 'Enspell Body'},
        ('engaged', 'Enspell', 'Fencer'): {'main': 'Fencer Sword', 'head': 'Fencer Head'},
        ('precast', 'JA', 'Convert', 'Murgleis'): {'main': 'Murgleis', 'head': 'Convert Head'},
        ('midcast', 'Enhancing'): {'main': 'Buff Sword', 'head': 'Buff Head'},
    }, settings_lua="""
        return {schema=1,kind='settings',shared={},jobs={RDM={default_modes={EnspellMode='Fencer'},
            features={rdm={enspell_tp_ceiling=400,buff_weapon_tp_ceiling=200}}}}}
    """)
    env, player = host[b'env'], host[b'player']
    player[b'status'], player[b'tp'] = b'Engaged', 401
    host[b'buffactive'][277] = True
    env[b'status_change'](b'Engaged')
    assert _tier2_gear(host).get(b'main') is None
    assert _latest_gear(host)[b'head'] == b'Fencer Head'
    player[b'tp'] = 400
    env[b'status_change'](b'Engaged')
    assert _tier2_gear(host)[b'main'] == b'Fencer Sword'
    for callback, spell, weapon in [
        ('precast', _mk_spell(lua, 'Convert', action_type='Ability'), b'Murgleis'),
        ('midcast', _mk_spell(lua, 'Blink', skill='Enhancing Magic'), b'Buff Sword'),
    ]:
        player[b'tp'] = 201
        env[callback.encode()](spell)
        assert b'main' not in _tier2_gear(host)
        player[b'tp'] = 200
        env[callback.encode()](spell)
        assert _tier2_gear(host)[b'main'] == weapon


@pytest.mark.parametrize('job', ['RDM', 'SCH', 'BLU', 'WHM', 'BLM'])
def test_tier2_latent_refresh_at_threshold_and_reacts_on_tick(lua, job):
    host = _wave1_host(lua, job, {
        ('idle',): {'head': 'Idle'},
        ('idle', 'LatentRefresh'): {'head': 'Refresh'},
    })
    env = host[b'env']
    vitals = lua.table_from({b'mpp': 50, b'hpp': 100})
    host[b'player'][b'vitals'] = vitals
    env[b'status_change'](b'Idle')
    assert _latest_gear(host)[b'head'] == b'Refresh'
    host[b'events'][b'prerender']()
    env[b'self_command'](b'ps route-status')
    vitals[b'mpp'] = 51
    host[b'set_time'](1)
    host[b'events'][b'prerender']()
    assert host[b'sent'][len(host[b'sent'])] == b'gs c ps route-status'
    env[b'self_command'](b'ps route-status')
    assert _latest_gear(host)[b'head'] == b'Idle'


@pytest.mark.parametrize('protection', [True, False])
def test_tier2_run_sird_embolden_and_native_ward_cancel(lua, protection):
    enabled = str(protection).lower()
    host = _wave1_host(lua, 'RUN', {
        ('idle',): {'head': 'Idle'},
        ('utility', 'Embolden'): {'head': 'Embolden Gear'},
        ('midcast', 'Phalanx'): {'head': 'Phalanx Gear'},
        ('midcast', 'Phalanx', 'SIRD'): {'waist': 'Phalanx SIRD'},
        ('midcast', 'Enmity'): {'head': 'Enmity Gear'},
        ('midcast', 'SIRD'): {'head': 'SIRD Gear'},
    }, settings_lua="""return {schema=1,kind='settings',
        shared={protections={buff_cancel=ENABLED}},jobs={RUN={default_modes={Casting='SIRD'},
        features={run={embolden_hold=true,ward_cancel=true}}}}}""".replace('ENABLED', enabled))
    env, buffs = host[b'env'], host[b'buffactive']
    packets = lua.table()
    env[b'windower'][b'packets'][b'inject_outgoing'] = lua.eval(
        b'function(out) return function(id,data) out[#out+1]={id,data} end end')(packets)
    buffs[477] = True
    env[b'status_change'](b'Idle')
    assert _latest_gear(host)[b'head'] == b'Idle'
    buffs[534] = True
    env[b'buff_change'](b'Embolden', True)
    assert _latest_gear(host)[b'head'] == b'Embolden Gear'
    env[b'midcast'](_mk_spell(lua, 'Phalanx', skill='Enhancing Magic'))
    assert _latest_gear(host) == {b'head': b'Phalanx Gear'}
    env[b'midcast'](_mk_spell(lua, 'Flash', skill='Divine Magic'))
    assert _latest_gear(host)[b'head'] == b'SIRD Gear'
    buffs[531], buffs[535] = True, True
    env[b'precast'](_mk_spell(lua, 'Valiance', action_type='Ability'))
    assert len(packets) == int(protection)
    if protection:
        assert packets[1][1] == 0x0F1
        assert struct.unpack_from('<H', packets[1][2], 4)[0] == 531
    env[b'precast'](_mk_spell(lua, 'Swordplay', action_type='Ability'))
    assert len(packets) == int(protection)
    env[b'precast'](_mk_spell(lua, 'Liement', action_type='Ability'))
    assert len(packets) == 3 * int(protection)


def test_tier2_nin_movement_tools_migawari_and_nagi(lua):
    host = _wave1_host(lua, 'NIN', {
        ('idle',): {'head': 'Idle'}, ('idle', 'DayMovement'): {'feet': 'Day'},
        ('idle', 'NightMovement'): {'feet': 'Night'},
        ('precast', 'JA', 'Mijin Gakure', 'Nagi'): {'main': 'Nagi'},
    }, settings_lua="""return {schema=1,kind='settings',shared={},jobs={NIN={features={nin={
        migawari_notice=true,nagi_swap=true,day_movement=true,tool_warning=5
    }}}}}""")
    env = host[b'env']
    for minute, feet in [(359, b'Night'), (360, b'Day'), (1079, b'Day'), (1080, b'Night')]:
        host[b'world'][b'time'] = minute
        env[b'status_change'](b'Idle')
        assert _tier2_gear(host)[b'feet'] == feet
    env[b'precast'](_mk_spell(lua, 'Mijin Gakure', action_type='Ability'))
    assert _tier2_gear(host)[b'main'] == b'Nagi'
    env[b'windower'][b'ffxi'][b'get_items'] = lua.eval(
        b'function(bag) if bag==0 then return {{id=1179,count=2},{id=2972,count=3}} end end')
    shadows = _mk_spell(lua, 'Utsusemi: San', type='Ninjutsu')
    for _ in range(2):
        env[b'precast'](shadows)
    assert sum(b'2 Shihei, 3 Shikanofuda' in msg for msg in host[b'messages'].values()) == 1
    host[b'set_time'](31)
    env[b'precast'](shadows)
    assert sum(b'2 Shihei, 3 Shikanofuda' in msg for msg in host[b'messages'].values()) == 2
    env[b'buff_change'](b'Migawari', False, lua.table_from({b'id': 471}))
    assert b'Migawari wore off' in host[b'messages'][len(host[b'messages'])]


def test_tier2_blu_unbridled_notice_only_when_required(lua):
    host = _wave1_host(lua, 'BLU', {('precast', 'FC'): {'head': 'Fast Cast'}})
    env, buffs = host[b'env'], host[b'buffactive']
    spell = _mk_spell(lua, 'Mighty Guard', skill='Blue Magic')
    env[b'precast'](spell)
    assert b'requires Unbridled Learning' in host[b'messages'][len(host[b'messages'])]
    count = len(host[b'messages'])
    for buff in (485, 505):
        buffs[buff] = True
        env[b'precast'](spell)
        buffs[buff] = None
    env[b'precast'](_mk_spell(lua, 'Battery Charge', skill='Blue Magic'))
    assert len(host[b'messages']) == count


def test_tier2_blm_spaekona_threshold_and_latent_dt(lua):
    host = _wave1_host(lua, 'BLM', {
        ('idle',): {'head': 'Idle'},
        ('idle', 'LatentDT'): {'head': 'DT'},
        ('idle', 'LatentRefresh'): {'head': 'Refresh'},
        ('midcast', 'Elemental'): {'body': 'Nuke'},
        ('midcast', 'Elemental', 'Spaekona'): {'body': 'Spaekona'},
    }, settings_lua="""return {schema=1,kind='settings',shared={},jobs={BLM={features={blm={
        spaekona_auto=true,spaekona_mpp=40,latent_dt_hpp=25
    }}}}}""")
    env, player = host[b'env'], host[b'player']
    player[b'hpp'], player[b'mpp'] = 25, 40
    env[b'status_change'](b'Idle')
    assert _latest_gear(host)[b'head'] == b'DT'
    nuke = _mk_spell(lua, 'Fire V', skill='Elemental Magic', element=0)
    env[b'midcast'](nuke)
    assert _latest_gear(host)[b'body'] == b'Spaekona'
    player[b'hpp'], player[b'mpp'] = 26, 41
    env[b'aftercast'](nuke)
    assert _latest_gear(host)[b'head'] == b'Refresh'
    env[b'midcast'](nuke)
    assert _latest_gear(host)[b'body'] == b'Nuke'


@pytest.mark.parametrize('element', [1, 'Ice'])  # LC-41: live GearSwap passes spell.element as a name
@pytest.mark.parametrize(('job', 'weather_only'), [('SCH', True), ('SCH', False), ('GEO', True)])
def test_tier2_seidr_threshold_and_sch_weather(lua, job, weather_only, element):
    weather = ',klimaform_weather_only=' + str(weather_only).lower() if job == 'SCH' else ''
    host = _wave1_host(lua, job, {
        ('midcast', 'Elemental'): {'head': 'Nuke'},
        ('midcast', 'Elemental', 'Seidr'): {'body': 'Seidr'},
        ('midcast', 'Elemental', 'Klimaform'): {'feet': 'Klimaform'},
        ('midcast', 'Kaustra'): {'head': 'Kaustra'},
        ('midcast', 'Kaustra', 'Klimaform'): {'feet': 'Klimaform'},
    }, settings_lua="""return {schema=1,kind='settings',shared={},jobs={JOB={features={job_policy={
        seidr_mpp=30WEATHER
    }}}}}""".replace('JOB', job).replace('job_policy', job.lower()).replace('WEATHER', weather))
    env = host[b'env']
    host[b'player'][b'mpp'] = 30
    host[b'buffactive'][407] = True
    nuke = _mk_spell(lua, 'Blizzard V', skill='Elemental Magic', element=element)
    env[b'midcast'](nuke)
    gear = _latest_gear(host)
    assert gear[b'body'] == b'Seidr'
    assert (b'feet' in gear) == (job == 'SCH' and not weather_only)
    host[b'info'][b'weather'], host[b'player'][b'mpp'] = 1, 31
    env[b'midcast'](nuke)
    gear = _latest_gear(host)
    assert b'body' not in gear
    assert (b'feet' in gear) == (job == 'SCH')
    if job == 'SCH':
        host[b'info'][b'weather'] = 18
        env[b'midcast'](_mk_spell(lua, 'Kaustra', skill='Dark Magic', element=7))
        assert _latest_gear(host)[b'feet'] == b'Klimaform'


@pytest.mark.parametrize(('job', 'hold_mode', 'buff', 'name', 'type_', 'path'), [
    ('SMN', 'Conduit', 504, 'Meteor Strike', 'BloodPactRage', ('pet_midcast', 'Magical')),
    ('BST', 'Unleash', 498, 'Foot Kick', 'Monster', ('pet_midcast', 'Ready', 'Physical')),
])
def test_tier2_pet_hold_lifecycle(lua, job, hold_mode, buff, name, type_, path):
    host = _wave1_host(lua, job, {
        ('idle',): {'head': 'Idle'},
        ('idle', 'Defensive'): {'head': 'Defense'},
        ('utility', 'Doom'): {'head': 'Doom'},
        path: {'head': 'Pet'},
    })
    env, pet, buffs = host[b'env'], host[b'pet'], host[b'buffactive']
    pet[b'isvalid'], pet[b'id'] = True, 700
    buffs[buff] = True
    env[b'self_command'](f'ps mode {hold_mode} Hold'.encode())
    spell = _mk_spell(lua, name, action_type='Ability', type=type_, prefix='/pet', id=551)
    env[b'pet_midcast'](spell)
    env[b'pet_aftercast'](spell)
    host[b'set_time'](30)
    host[b'events'][b'prerender']()
    env[b'status_change'](b'Idle')
    assert _latest_gear(host)[b'head'] == b'Pet'
    env[b'self_command'](b'ps lock defense')
    assert _latest_gear(host)[b'head'] == b'Defense'
    env[b'self_command'](b'ps lock defense')
    buffs[15] = True
    env[b'buff_change'](b'Doom', True)
    assert _latest_gear(host)[b'head'] == b'Doom'
    buffs[15], buffs[10] = None, True
    env[b'buff_change'](b'Stun', True)
    assert _latest_gear(host)[b'head'] == b'Defense'
    buffs[10] = None
    env[b'buff_change'](b'Stun', False)
    assert _latest_gear(host)[b'head'] == b'Pet'
    buffs[buff] = None
    env[b'buff_change'](hold_mode.encode(), False, lua.table_from({b'id': buff}))
    assert _latest_gear(host)[b'head'] == b'Idle'
    buffs[buff] = True
    env[b'pet_midcast'](spell)
    env[b'pet_aftercast'](spell)
    env[b'precast'](spell)
    assert host[b'session'][b'pet_hold'] is None
    env[b'file_unload']()
    env[b'get_sets']()
    assert host[b'session'][b'pet_hold'] is None


def test_tier2_bst_preserve_master_ready_swaps_only_for_exceptions(lua):
    host = _wave1_host(lua, 'BST', {
        ('precast', 'Ready'): {'main': 'Delay Axe', 'head': 'Delay'},
        ('pet_midcast', 'Ready', 'Physical'): {'main': 'Ready Axe', 'head': 'Ready'},
    }, settings_lua="""return {schema=1,kind='settings',shared={},jobs={BST={default_modes={ReadyGear='PreserveMaster'},
        features={bst={always_swap_moves={'Special Move'}}}}}}""")
    env = host[b'env']
    for name, allow in [('Foot Kick', False), ('Special Move', True)]:
        spell = _mk_spell(lua, name, action_type='Ability', type='Monster', prefix='/pet')
        env[b'precast'](spell)
        assert (_tier2_gear(host).get(b'main') == b'Delay Axe') == allow
        env[b'pet_midcast'](spell)
        assert (_tier2_gear(host).get(b'main') == b'Ready Axe') == allow
        assert _latest_gear(host)[b'head'] == b'Ready'
        env[b'pet_aftercast'](spell)


def test_tier2_smn_pet_gear_timeout_outside_conduit(lua):
    host = _wave1_host(lua, 'SMN', {
        ('idle',): {'head': 'Idle'}, ('pet_midcast', 'Magical'): {'head': 'Pet'},
    }, settings_lua="""return {schema=1,kind='settings',shared={},
        jobs={SMN={features={smn={pet_gear_timeout=2}}}}}""")
    env = host[b'env']
    spell = _mk_spell(lua, 'Meteor Strike', action_type='Ability', type='BloodPactRage', prefix='/pet')
    env[b'pet_midcast'](spell)
    host[b'set_time'](1)
    host[b'events'][b'prerender']()
    assert _latest_gear(host)[b'head'] == b'Pet'
    host[b'set_time'](2)
    host[b'events'][b'prerender']()
    env[b'self_command'](b'ps route-status')
    assert _latest_gear(host)[b'head'] == b'Idle'

@pytest.mark.parametrize('exit_event', [b'job change', b'file_unload'])
def test_profile_hotkeys_bind_overrides_and_release_owned_chords(create_host, exit_event):
    host = create_host()
    host[b'sources'][b'Hotkeys.lua'] = b"""
        return {schema=1, kind='hotkeys', shared={
            ['^%e']={command='item',args={'Echo Drops','<me>'}},
            ['^r']={command='ps.status'}, ['^h']={command='ps.status'},
            ['@f8']={command='ps.cycle',args={'weapon'}},
            ['^b']={command='unknown'},
        }, jobs={RDM={
            ['%^`']={command='ps.status'},
            ['%^e']={command='ps.status'},
            ['^r']={remove=true},
        }}}
    """
    env = host[b'env']
    env[b'get_sets']()
    owned = {b'^%e', b'^h', b'^%`'}
    assert set(host[b'sent'].values()) == {b'bind %s gs c ps hotkey %s' % (k, k) for k in owned}
    messages = list(host[b'messages'].values())
    assert sum(b'Hotkey Win+F8 (next Weapon Set) is off on RDM: RDM has no Weapon Sets yet' in m for m in messages) == 1, messages
    assert sum(b'Hotkey Ctrl+B is skipped (Hotkeys.lua, line 6): the framework does not know the command "unknown"' in m
               for m in messages) == 1, messages
    env[b'self_command'](b'ps hotkey ^%e')
    assert b'Ready.' in host[b'messages'][len(host[b'messages'])]
    host[b'info'][b'chat_open'] = True
    message_count = len(host[b'messages'])
    env[b'self_command'](b'ps hotkey ^%e')
    assert len(host[b'messages']) == message_count
    if exit_event == b'file_unload':
        env[exit_event]()
    else:
        fire(host, exit_event, 20)
    env[b'file_unload']()
    assert list(host[b'sent'].values())[len(owned):].count(b'unbind ^%e') == 1
    assert set(list(host[b'sent'].values())[len(owned):]) == {b'unbind ' + k for k in owned}


def test_profile_addon_hotkeys_validate_and_dispatch_locally(create_host, lua):
    host = create_host()
    host[b'sources'][b'Hotkeys.lua'] = b"""
        return {schema=1, kind='hotkeys', shared={
            ['^%a']={command='addon',args={'azuresets.load','Melee_2'}},
            ['^%h']={command='addon',args={'homepoint.warp',"Southern San d'Oria [S] 1"}},
            ['^%c']={command='addon',args={'checkparam.self'}},
            ['^%b']={command='addon',args={'lua c checkparam'}},
            ['^%d']={command='addon',args={'checkparam.self'},target_character='@all'},
            ['^%e']={command='addon',args={'homepoint.warp','Port Jeuno 1;parse reset'}},
        }, jobs={}}
    """
    env = host[b'env']
    loaded = lua.table_from({b'azuresets': True, b'homepoints': True, b'checkparam': False})
    env[b'windower'][b'addon_loaded'] = lua.eval(
        b'function(loaded) return function(name) return loaded[name] end end')(loaded)
    env[b'get_sets']()
    sent = host[b'sent']
    assert set(sent.values()) == {b'bind %s gs c ps hotkey %s' % (k, k)
                                  for k in (b'^%a', b'^%h', b'^%c')}
    for reason in (b'unknown or malformed addon operation', b'addon actions are local only',
                   b'contains a ; or " character'):
        assert any(reason in message for message in host[b'messages'].values())

    press = env[b'self_command']
    press(b'ps hotkey ^%c')
    assert len(sent) == 3
    assert b'checkparam addon is not loaded' in host[b'messages'][len(host[b'messages'])]
    loaded[b'checkparam'] = True
    for key in (b'^%c', b'^%a', b'^%h'):
        press(b'ps hotkey ' + key)
    assert list(sent.values())[3:] == [
        b'lua c checkparam', b'lua c azuresets set Melee_2', b"lua c homepoints warp Southern San d'Oria [S] 1",
    ]


def test_profile_item_hotkey_reports_missing_item(create_host, lua):
    host = create_host()
    host[b'sources'][b'Hotkeys.lua'] = (
        b"return {schema=1,kind='hotkeys',shared={['^e']={command='item',args={'Echo Drops','<me>'}}},jobs={}}"
    )
    add_resource(lua, host, b'Echo Drops', 0, 5)
    host[b'inventory'] = lua.table()
    env = host[b'env']
    env[b'get_sets']()
    env[b'self_command'](b'ps hotkey ^e')
    assert b'Echo Drops is out of stock.' in host[b'messages'][len(host[b'messages'])]
    assert list(host[b'sent'].values()) == [b'bind ^e gs c ps hotkey ^e']


@pytest.mark.parametrize('ending', ['complete', 'keypress', 'zone', 'death'])
def test_teleport_ring_holds_right_slot_and_restores(lua, create_host, ending):
    host = create_host()
    extend_sets(host, b"ring_idle={path={'idle','Defensive'},slots={ring2='Stillwind Ring'}},")
    add_resource(lua, host, b'Warp Ring', 14, 5)
    host[b'sources'][b'Hotkeys.lua'] = (
        b"return {schema=1,kind='hotkeys',shared={['^%w']={command='ps.ring',args={'Warp Ring'}}},jobs={}}"
    )
    env = host[b'env']
    env[b'get_sets']()
    ffxi = env[b'windower'][b'ffxi']
    items = env[b'gearswap'][b'res'][b'items']
    ring_id = next(key for key, row in items.items() if row[b'en'] == b'Warp Ring')
    items[ring_id][b'id'] = ring_id
    host[b'player'][b'id'] = 301
    env[b'player'][b'equipment'][b'right_ring'] = b'Stillwind Ring'
    get_items, gear = lua.eval(b"""
        function(id)
            local gear={}
            local ring={id=id,count=1,extdata=string.char(0,10,0,0)..string.rep(string.char(0),8)}
            return function(bag,index)
                if bag=='equipment' then return gear end
                if bag==1 then return index and ring or {ring} end
                return {}
            end,gear
        end
    """)(ring_id)
    ffxi[b'get_items'] = get_items
    command = env[b'self_command']
    command(b'ps hotkey ^%w')
    assert b'input /equip ring2 "Warp Ring"' in host[b'sent'].values(), list(host[b'messages'].values())
    after_equip = len(host[b'swaps'])
    command(b'ps mode idle defensive')
    env[b'status_change'](b'Idle')
    assert all(swap[b'ring2'] is None for swap in list(host[b'swaps'].values())[after_equip:])
    item_command = b'input /item "Warp Ring" <me>'
    gear[b'right_ring_bag'], gear[b'right_ring'] = 1, 1
    advance_overlay(host, 0.5)
    assert item_command not in host[b'sent'].values()
    if ending == 'complete':
        get_items(1, 1)[b'extdata'] = bytes((0, 10, 0, 64)) + bytes(8)
        advance_overlay(host, 1)
        advance_overlay(host, 1.5)
        assert list(host[b'sent'].values()).count(item_command) == 1
        env[b'aftercast'](_mk_spell(lua, 'Warp Ring', action_type='Item', type='Item', prefix='/item'))
    elif ending == 'keypress':
        command(b'ps hotkey ^%w')
    elif ending == 'zone':
        fire(host, b'zone change')
        command(b'ps route-status')
    else:
        host[b'player'][b'status'] = 2
        env[b'status_change'](b'Dead')
    assert host[b'swaps'][len(host[b'swaps'])][b'ring2'] == b'Stillwind Ring'
    get_items(1, 1)[b'extdata'] = bytes((0, 10, 0, 64)) + bytes(8)
    advance_overlay(host, 2)
    assert list(host[b'sent'].values()).count(item_command) == (ending == 'complete')



@pytest.mark.parametrize('blocker', ['defense_lock', 'protected_ring', 'right_disabled', 'both_disabled'])
def test_teleport_ring_overrides_soft_locks_and_falls_back_left(lua, create_host, blocker):
    # Ctrl+W is a deliberate exit: the defense lock and no_swap gear yield; a GearSwap disable
    # on the right ring moves the teleport ring to the left one.
    host = create_host()
    extend_sets(host, b"ring_idle={path={'idle','Defensive'},slots={ring2='Stillwind Ring'}},")
    add_resource(lua, host, b'Warp Ring', 14, 5)
    add_resource(lua, host, b'Capacity Ring', 14, 5)
    env = host[b'env']
    env[b'get_sets']()
    if blocker == 'defense_lock':
        env[b'self_command'](b'ps lock defense')
        env[b'player'][b'equipment'][b'right_ring'] = b'Stillwind Ring'
    elif blocker == 'protected_ring':
        env[b'player'][b'equipment'][b'right_ring'] = b'Capacity Ring'
    else:
        env[b'gearswap'][b'slot_map'] = lua.table_from({b'lring': 13, b'rring': 14})
        disabled = {14: True, 13: True} if blocker == 'both_disabled' else {14: True}
        env[b'gearswap'][b'disable_table'] = lua.table_from(disabled)
    items = env[b'gearswap'][b'res'][b'items']
    ring_id = next(key for key, row in items.items() if row[b'en'] == b'Warp Ring')
    items[ring_id][b'id'] = ring_id
    host[b'player'][b'id'] = 301
    env[b'windower'][b'ffxi'][b'get_items'] = lua.eval(b"""
        function(id)
            local ring={id=id,count=1,extdata=string.char(0,10,0,0)..string.rep(string.char(0),8)}
            return function(bag,index)
                if bag=='equipment' then return {} end
                if bag==1 then return index and ring or {ring} end
                return {}
            end
        end
    """)(ring_id)
    swaps_before = len(host[b'swaps'])
    env[b'self_command'](b'ps ring Warp Ring')
    messages = list(host[b'messages'].values())
    if blocker == 'both_disabled':
        assert len(host[b'swaps']) == swaps_before
        assert any(b'Neither ring slot can take Warp Ring' in m for m in messages), messages
        return
    slot = b'ring1' if blocker == 'right_disabled' else b'ring2'
    assert b'input /equip %s "Warp Ring"' % slot in host[b'sent'].values(), messages
    if blocker == 'protected_ring':
        env[b'self_command'](b'ps ring Warp Ring')  # pressing again cancels and restores
        assert host[b'swaps'][len(host[b'swaps'])][b'ring2'] == b'Capacity Ring'



@pytest.mark.parametrize('ending', ['cancel', 'warp', 'never_arrives', 'inventory_full'])
def test_teleport_ring_in_satchel_is_fetched_equipped_and_put_back(lua, create_host, ending):
    # A Warp Ring kept in the Satchel comes into the inventory (windower.ffxi.get_item, no Itemizer),
    # is equipped once it lands, and goes back to the Satchel (put_item) when it is off the finger.
    host = create_host()
    add_resource(lua, host, b'Warp Ring', 14, 5)
    env = host[b'env']
    env[b'get_sets']()
    items = env[b'gearswap'][b'res'][b'items']
    ring_id = next(key for key, row in items.items() if row[b'en'] == b'Warp Ring')
    items[ring_id][b'id'] = ring_id
    host[b'player'][b'id'] = 301
    ffxi = env[b'windower'][b'ffxi']
    get_items, bags, gear, moves = lua.eval(b"""
        function(id, full, arrives, ffxi)
            local ring={id=id,count=1,status=0,slot=4,extdata=string.char(0,10,0,0)..string.rep(string.char(0),8)}
            local bags={[0]={max=full and 1 or 80,count=full and 1 or 0},[5]={[4]=ring,enabled=true,max=80,count=1}}
            local gear,moves={},{}
            ffxi.get_item=function(bag,slot,count)
                moves[#moves+1]=('get %d %d %d'):format(bag,slot,count)
                if arrives then bags[bag][slot]=nil; ring.slot=7; bags[0][7]=ring end
                return true
            end
            ffxi.move_item=nil
            ffxi.put_item=function(bag,slot,count)
                moves[#moves+1]=('put %d %d %d'):format(bag,slot,count)
                bags[0][slot]=nil; ring.slot=4; bags[bag][4]=ring
                return true
            end
            return function(bag,index)
                if bag=='equipment' then return gear end
                local b=bags[bag] or {}
                if index then return b[index] end
                return b
            end,bags,gear,moves
        end
    """)(ring_id, ending == 'inventory_full', ending != 'never_arrives', ffxi)
    ffxi[b'get_items'] = get_items
    def tick(t):
        advance_overlay(host, t)
    sent = lambda: list(host[b'sent'].values())
    messages = lambda: list(host[b'messages'].values())
    equip = b'input /equip ring2 "Warp Ring"'
    env[b'self_command'](b'ps ring Warp Ring')
    if ending == 'inventory_full':
        assert any(b'Inventory is full, so Warp Ring cannot come out of your satchel.' in m for m in messages())
        assert list(moves.values()) == []
        return
    assert list(moves.values()) == [b'get 5 4 1'], messages()
    assert equip not in sent()                           # nothing to equip until it lands
    if ending == 'never_arrives':
        tick(6)
        assert any(b'Warp Ring did not come out of your satchel (slot 4).' in m for m in messages()), messages()
        tick(8)
        assert equip not in sent() and list(moves.values()) == [b'get 5 4 1']
        return
    tick(1)
    assert sent().count(equip) == 1, messages()
    gear[b'right_ring_bag'], gear[b'right_ring'] = 0, 7
    tick(2)
    if ending == 'warp':
        # A real warp (live 2026-12-11): the ring is used, GearSwap's aftercast fires, then the zone.
        get_items(0, 7)[b'extdata'] = bytes((0, 10, 0, 64)) + bytes(8)
        tick(2.5)
        assert sent().count(b'input /item "Warp Ring" <me>') == 1, messages()
        env[b'aftercast'](_mk_spell(lua, 'Warp Ring', action_type='Item', type='Item', prefix='/item'))
        fire(host, b'zone change')
    else:
        env[b'self_command'](b'ps ring Warp Ring')       # pressing again cancels
        assert any(b'Warp Ring cancelled.' in m for m in messages())
    tick(3)
    assert list(moves.values()) == [b'get 5 4 1']        # still on the finger
    gear[b'right_ring_bag'], gear[b'right_ring'] = None, None
    tick(5)
    assert list(moves.values()) == [b'get 5 4 1', b'put 5 7 1']
    tick(7)
    assert list(moves.values()) == [b'get 5 4 1', b'put 5 7 1']


def _enchant_ext(ready_in=0, charges=10, usable=0):
    # Windower's enchanted extdata: charges at byte 2, usable flag in byte 4, next use time at 5-8.
    import time
    stamp = int(time.time()) + ready_in - 1009810800 if ready_in else 0
    return bytes((0, charges, 0, usable)) + stamp.to_bytes(4, 'little') + bytes(4)


def _teleport_host(lua, create_host, entries, names=(b'Warp Ring', b'Warp Cudgel', b'Instant Warp',
                                                    b'Dim. Ring (Holla)', b'Dim. Ring (Dem)', b'Dim. Ring (Mea)')):
    # entries: (bag, slot, name, extdata). Bag 1 is the harness's equippable Wardrobe 2, bag 5 the Satchel.
    host = create_host()
    for name in names:
        add_resource(lua, host, name, 0 if name == b'Warp Cudgel' else 14, 5)
    env = host[b'env']
    env[b'get_sets']()
    host[b'player'][b'id'] = 301
    items = env[b'gearswap'][b'res'][b'items']
    ids = {row[b'en']: key for key, row in items.items() if row[b'en'] in names}
    ffxi = env[b'windower'][b'ffxi']
    make = lua.eval(b"""
        function(ffxi)
            local bags={[0]={max=80,count=0}}
            local gear,moves={},{}
            ffxi.move_item=function(from,to,slot,count)
                moves[#moves+1]=('move %d %d %d'):format(from,to,slot)
                local entry=bags[from][slot]; bags[from][slot]=nil
                entry.slot=30+#moves; bags[to]=bags[to] or {}; bags[to][entry.slot]=entry
                return true
            end
            local function add(bag,slot,id,extdata)
                bags[bag]=bags[bag] or {}
                bags[bag][slot]={id=id,count=1,status=0,slot=slot,extdata=extdata}
            end
            return function(bag,index)
                if bag=='equipment' then return gear end
                local b=bags[bag] or {}
                if index then return b[index] end
                return b
            end,gear,moves,add
        end
    """)
    get_items, gear, moves, add = make(ffxi)
    for bag, slot, name, extdata in entries:
        add(bag, slot, ids[name], extdata)
    ffxi[b'get_items'] = get_items
    sent = lambda: list(host[b'sent'].values())
    messages = lambda: list(host[b'messages'].values())
    return host, env, get_items, gear, moves, sent, messages


def test_warp_ring_on_cooldown_falls_back_to_warp_cudgel_and_restores_the_weapon(lua, create_host):
    # the owner, 2026-12-11: Ctrl+W tries Warp Ring, then Warp Cudgel, then Instant Warp, and says why.
    host, env, get_items, gear, moves, sent, messages = _teleport_host(lua, create_host, [
        (1, 1, b'Warp Ring', _enchant_ext(ready_in=7530)),
        (1, 2, b'Warp Cudgel', _enchant_ext()),
    ])
    env[b'player'][b'equipment'][b'main'] = b'Crocea Mors'
    env[b'self_command'](b'ps ring Warp Ring')
    assert b'input /equip main "Warp Cudgel"' in sent(), messages()
    assert any(b'Warp Ring is on cooldown (ready in 2h 05m), so using Warp Cudgel.' in m for m in messages())
    assert b'input /equip ring2 "Warp Ring"' not in sent()
    gear[b'main_bag'], gear[b'main'] = 1, 2
    get_items(1, 2)[b'extdata'] = _enchant_ext(usable=64)
    advance_overlay(host, 1)
    assert sent().count(b'input /item "Warp Cudgel" <me>') == 1, messages()
    env[b'aftercast'](_mk_spell(lua, 'Warp Cudgel', action_type='Item', type='Item', prefix='/item'))
    assert host[b'swaps'][len(host[b'swaps'])][b'main'] == b'Crocea Mors'


def test_no_teleport_ready_names_every_wait(lua, create_host):
    host, env, get_items, gear, moves, sent, messages = _teleport_host(lua, create_host, [
        (1, 1, b'Warp Ring', _enchant_ext(ready_in=7530)),
        (5, 2, b'Warp Cudgel', _enchant_ext(charges=0)),
    ])
    swaps = len(host[b'swaps'])
    env[b'self_command'](b'ps ring Warp Ring')
    assert any(b'No teleport ready: Warp Ring is on cooldown (ready in 2h 05m); Warp Cudgel has no charges left.'
               in m for m in messages()), messages()
    assert not any(s.startswith(b'input /equip') for s in sent())
    assert list(moves.values()) == [] and len(host[b'swaps']) == swaps


def test_no_teleport_ready_is_split_into_rows_of_one_normal_colour(lua, create_host):
    # I38 (live 2026-12-13): the game wrapped this line and drew the second row white instead of red.
    host, env, get_items, gear, moves, sent, messages = _teleport_host(lua, create_host, [
        (1, 1, b'Warp Ring', _enchant_ext(ready_in=7530)),
        (5, 2, b'Warp Cudgel', _enchant_ext(charges=0)),
    ])
    before = len(host[b'chat_rows'])
    env[b'self_command'](b'ps ring Warp Ring')
    rows = [row for key, row in host[b'chat_rows'].items() if key > before]
    assert len(rows) == 2 and all(len(row[b'text']) <= 96 for row in rows)
    assert {row[b'colour'] for row in rows} == {207}


def test_instant_warp_scroll_is_ready_though_its_item_data_is_all_zeros(lua, create_host):
    # I37 (live 2026-12-13): a scroll's 24 zero bytes read as "has no charges left", so it was never used.
    host, env, get_items, gear, moves, sent, messages = _teleport_host(lua, create_host, [
        (5, 1, b'Warp Ring', _enchant_ext(ready_in=53)),
        (5, 2, b'Warp Cudgel', _enchant_ext(ready_in=49)),
        (5, 3, b'Instant Warp', bytes(24)),
    ])
    env[b'self_command'](b'ps ring Warp Ring')
    assert any(b', so using Instant Warp.' in m for m in messages()), messages()
    assert list(moves.values()) == [b'move 5 0 3']
    advance_overlay(host, 1)
    assert sent().count(b'input /item "Instant Warp" <me>') == 1, messages()


def test_instant_warp_comes_out_of_the_satchel_when_nothing_else_is_owned(lua, create_host):
    host, env, get_items, gear, moves, sent, messages = _teleport_host(lua, create_host, [
        (5, 3, b'Instant Warp', b''),
    ])
    env[b'self_command'](b'ps ring Warp Ring')
    assert any(b'No Warp Ring, so using Instant Warp.' in m for m in messages()), messages()
    assert list(moves.values()) == [b'move 5 0 3']
    advance_overlay(host, 1)
    assert sent().count(b'input /item "Instant Warp" <me>') == 1, messages()
    assert not any(s.startswith(b'input /equip') for s in sent())


def test_dim_ring_on_cooldown_uses_another_dim_ring_and_the_same_key_cancels(lua, create_host):
    # All three Dim. Rings lead to Reisenjima, so one on cooldown tries the others.
    host, env, get_items, gear, moves, sent, messages = _teleport_host(lua, create_host, [
        (5, 4, b'Dim. Ring (Holla)', _enchant_ext(ready_in=7530)),
        (5, 6, b'Dim. Ring (Dem)', _enchant_ext()),
        (5, 8, b'Dim. Ring (Mea)', _enchant_ext()),
    ])
    env[b'self_command'](b'ps ring Dim. Ring (Holla)')
    assert any(b'Dim. Ring (Holla) is on cooldown (ready in 2h 05m), so using Dim. Ring (Dem).' in m
               for m in messages()), messages()
    assert list(moves.values()) == [b'move 5 0 6']
    advance_overlay(host, 1)
    assert b'input /equip ring2 "Dim. Ring (Dem)"' in sent(), messages()
    env[b'self_command'](b'ps ring Dim. Ring (Holla)')
    assert any(b'Dim. Ring (Dem) cancelled.' in m for m in messages()), messages()


def test_equipped_copy_on_cooldown_says_so_instead_of_timing_out(lua, create_host):
    # Two Warp Cudgels: the game's /equip may put on the one that is not ready.
    host, env, get_items, gear, moves, sent, messages = _teleport_host(lua, create_host, [
        (1, 2, b'Warp Cudgel', _enchant_ext()),
        (1, 3, b'Warp Cudgel', _enchant_ext(ready_in=600)),
    ])
    env[b'self_command'](b'ps ring Warp Ring')
    assert any(b'No Warp Ring, so using Warp Cudgel.' in m for m in messages()), messages()
    assert b'input /equip main "Warp Cudgel"' in sent(), messages()
    gear[b'main_bag'], gear[b'main'] = 1, 3
    advance_overlay(host, 1)
    assert any(b'Warp Cudgel is on cooldown (ready in 10m).' in m or b'(ready in 9m)' in m
               for m in messages()), messages()
    assert b'input /item "Warp Cudgel" <me>' not in sent()


def _warp_caster(lua, host, env, *, main=5, main_level=99, sub=4, sub_level=49, mp=500, known=(261, 262),
                 recast=0, buffs=(), target=None, party=()):
    # I33: Ctrl+W tries the Warp spell first on BLM main or sub; Warp II on a targeted party member.
    player = host[b'player']
    player[b'main_job_id'], player[b'main_job_level'] = main, main_level
    player[b'sub_job_id'], player[b'sub_job_level'] = sub, sub_level
    player[b'vitals'] = lua.table_from({b'mp': mp})
    ffxi = env[b'windower'][b'ffxi']
    table = lambda d: lua.table_from(d)
    ffxi[b'get_spells'] = lua.eval(b'function(t) return function() return t end end')(table({k: True for k in known}))
    ffxi[b'get_spell_recasts'] = lua.eval(b'function(t) return function() return t end end')(
        table({261: recast, 262: recast}))
    members = {}
    for i, (mob_id, name) in enumerate(party, start=1):
        members[b'p%d' % i] = table({b'name': name, b'mob': table({b'id': mob_id})})
    ffxi[b'get_party'] = lua.eval(b'function(t) return function() return t end end')(table(members))
    tgt = table({b'id': target}) if target else None
    ffxi[b'get_mob_by_target'] = lua.eval(b'function(t) return function(k) if k=="t" then return t end end end')(tgt)
    for buff in buffs:
        env[b'buffactive'][buff] = True


def _warp_host(lua, create_host, **caster):
    host, env, get_items, gear, moves, sent, messages = _teleport_host(lua, create_host, [
        (1, 1, b'Warp Ring', _enchant_ext()),
    ])
    _warp_caster(lua, host, env, **caster)
    env[b'self_command'](b'ps ring Warp Ring')
    advance_overlay(host, 3.1)
    return sent(), messages(), host


def test_ctrl_w_casts_warp_on_blm_main(lua, create_host):
    # The harness profile is RDM, so BLM main is read straight from tier2's job check.
    host, env, *_ = _teleport_host(lua, create_host, [])
    _warp_caster(lua, host, env, main=4, sub=13)
    tier2 = lua.execute((PAYLOAD / 'core' / 'tier2.lua').read_bytes())[b'new'](env, b'BLM', lambda: 0, lambda *a: None)
    plan, command, message, *member = tier2[b'warp_spell'](b'Warp Ring')
    assert (plan, command, message) == (b'cast', b'input /ma "Warp" <me>', b'Casting Warp (BLM).')
    assert not any(member)


def test_ctrl_w_casts_warp_on_blm_sub(lua, create_host):
    sent, messages, _ = _warp_host(lua, create_host)
    assert b'input /ma "Warp" <me>' in sent, messages
    assert not any(s.startswith(b'input /equip') for s in sent)
    assert any(b'Casting Warp (/BLM) in 3 seconds (press Ctrl+W again to cancel).' in m for m in messages)


def test_ctrl_w_without_blm_goes_straight_to_the_ring_without_a_spell_line(lua, create_host):
    sent, messages, _ = _warp_host(lua, create_host, sub=13)
    assert b'input /equip ring2 "Warp Ring"' in sent, messages
    assert not any(b'Warp ' in m and b'recast' in m for m in messages)
    assert not any(b'/ma' in s for s in sent)


@pytest.mark.parametrize('caster, why', [
    ({'recast': 45 * 60}, b'Warp is on recast (ready in 45s), so using Warp Ring.'),
    ({'mp': 60}, b'Warp needs 100 MP (you have 60), so using Warp Ring.'),
    ({'known': (262,)}, b"You haven't learned Warp, so using Warp Ring."),
    ({'sub_level': 10}, b'Warp needs BLM level 17, so using Warp Ring.'),
    ({'buffs': (b'silence',)}, b"You can't cast Warp while Silenced, so using Warp Ring."),
])
def test_ctrl_w_says_why_warp_was_not_cast_and_uses_the_ring(lua, create_host, caster, why):
    sent, messages, host = _warp_host(lua, create_host, **caster)
    assert not any(b'/ma' in s for s in sent)
    assert b'input /equip ring2 "Warp Ring"' in sent, messages
    i = next(i for i, m in enumerate(messages) if why in m)
    assert host[b'colours'][i + 1] == 207


def test_ctrl_w_casts_warp_ii_on_a_targeted_party_member(lua, create_host):
    sent, messages, _ = _warp_host(lua, create_host, target=777, party=((777, b'Someonetiny'),))
    assert b'input /ma "Warp II" Someonetiny' in sent, messages
    assert b'input /p Warping Someonetiny in 3 seconds!' in sent
    assert any(b'Casting Warp II on Someonetiny in 3 seconds' in m for m in messages)
    assert not any(s.startswith(b'input /equip') for s in sent)


@pytest.mark.parametrize('caster, why', [
    ({'recast': 600}, b'Warp II is on recast (ready in 10s)'),
    ({'sub_level': 30}, b'Warp II needs BLM level 40'),
    ({'mp': 120}, b'Warp II needs 150 MP (you have 120)'),
])
def test_warp_ii_that_cannot_be_cast_never_falls_back_to_the_ring(lua, create_host, caster, why):
    sent, messages, _ = _warp_host(lua, create_host, target=777, party=((777, b'Someonetiny'),), **caster)
    assert any(b'Warp II not cast on Someonetiny: ' + why in m and b'you stay put' in m for m in messages), messages
    assert not any(s.startswith(b'input /equip') or b'/ma' in s or b'/item' in s for s in sent)


def test_target_outside_the_party_casts_warp_on_yourself(lua, create_host):
    sent, messages, _ = _warp_host(lua, create_host, target=888, party=((777, b'Someonetiny'),))
    assert b'input /ma "Warp" <me>' in sent, messages


def _warp_pending(lua, create_host, **caster):
    host, env, get_items, gear, moves, sent, messages = _teleport_host(lua, create_host, [
        (1, 1, b'Warp Ring', _enchant_ext()),
    ])
    _warp_caster(lua, host, env, **caster)
    env[b'self_command'](b'ps ring Warp Ring')
    return host, env, sent, messages


def test_warp_spell_waits_three_seconds_before_casting(lua, create_host):
    # the owner, 2026-12-12: the cast went off before he could move, so every Warp spell waits 3 s.
    host, env, sent, messages = _warp_pending(lua, create_host)
    assert not any(b'/ma' in s for s in sent()), messages()
    advance_overlay(host, 2)       # the harness clock is absolute seconds
    assert not any(b'/ma' in s for s in sent())
    advance_overlay(host, 3.1)
    assert sent().count(b'input /ma "Warp" <me>') == 1


def test_second_ctrl_w_cancels_warp_on_yourself_without_party_chat(lua, create_host):
    host, env, sent, messages = _warp_pending(lua, create_host)
    advance_overlay(host, 1)
    env[b'self_command'](b'ps ring Warp Ring')
    advance_overlay(host, 5)
    assert any(b'Warp cancelled.' in m for m in messages()), messages()
    assert not any(b'/ma' in s or b'/p ' in s or s.startswith(b'input /equip') for s in sent()), sent()


def test_second_ctrl_w_cancels_warp_ii_and_tells_the_party(lua, create_host):
    host, env, sent, messages = _warp_pending(lua, create_host, target=777, party=((777, b'Someonetiny'),))
    assert b'input /p Warping Someonetiny in 3 seconds!' in sent()
    env[b'self_command'](b'ps ring Warp Ring')
    advance_overlay(host, 5)
    assert b'input /p Warp cancelled.' in sent()
    assert not any(b'/ma' in s or s.startswith(b'input /equip') for s in sent()), sent()


def test_third_ctrl_w_after_a_cancel_starts_a_new_warp(lua, create_host):
    host, env, sent, messages = _warp_pending(lua, create_host)
    env[b'self_command'](b'ps ring Warp Ring')
    env[b'self_command'](b'ps ring Warp Ring')
    advance_overlay(host, 3.1)
    assert sent().count(b'input /ma "Warp" <me>') == 1


def test_warp_wait_is_a_shared_setting(lua, sources, create_host):
    # the owner, 2026-12-12: the wait belongs in the shared GearSwap settings (any job can be /BLM).
    sources[b'Settings.lua'] = _tier_settings('warp_spells={delay=5}').encode()
    host, env, sent, messages = _warp_pending(lua, create_host, target=777, party=((777, b'Someonetiny'),))
    assert b'input /p Warping Someonetiny in 5 seconds!' in sent(), messages()
    advance_overlay(host, 4)
    assert not any(b'/ma' in s for s in sent())
    advance_overlay(host, 5.1)
    assert b'input /ma "Warp II" Someonetiny' in sent()


def test_warp_wait_zero_casts_at_once_without_party_chat(lua, sources, create_host):
    sources[b'Settings.lua'] = _tier_settings('warp_spells={delay=0}').encode()
    host, env, sent, messages = _warp_pending(lua, create_host, target=777, party=((777, b'Someonetiny'),))
    assert b'input /ma "Warp II" Someonetiny' in sent(), messages()
    assert not any(b'/p ' in s for s in sent())
    assert any(b'Casting Warp II on Someonetiny.' in m for m in messages())


def test_ring_cooldown_uses_the_game_epoch_not_windowers(lua, create_host):
    # I34 (live 2026-12-12): a Warp Ring with 5 minutes left read as ready, because Windower's
    # extdata offset is 5 hours early. With the game's epoch it is on cooldown and Ctrl+W moves on.
    host, env, get_items, gear, moves, sent, messages = _teleport_host(lua, create_host, [
        (5, 4, b'Warp Ring', _enchant_ext(ready_in=300)),
    ])
    env[b'self_command'](b'ps ring Warp Ring')
    assert any(b'Warp Ring is on cooldown (ready in 5m)' in m for m in messages()), messages()
    assert list(moves.values()) == []


def test_dim_ring_press_on_blm_does_not_cast_warp(lua, create_host):
    host, env, get_items, gear, moves, sent, messages = _teleport_host(lua, create_host, [
        (1, 4, b'Dim. Ring (Dem)', _enchant_ext()),
    ])
    _warp_caster(lua, host, env)
    env[b'self_command'](b'ps ring Dim. Ring (Dem)')
    assert not any(b'/ma' in s for s in sent()), messages()


def test_overlay_alt_f12_has_one_owner(overlay_host, sources):
    sources[b'Hotkeys.lua'] = (
        b"return {schema=1,kind='hotkeys',shared={['!%f12']={command='ps.overlay'}},jobs={}}"
    )
    host, text = overlay_host()
    assert text[b'shown']
    alt_f12(host)
    advance_overlay(host, 0.1)
    assert text[b'shown']
    host[b'env'][b'self_command'](b'ps hotkey !%f12')
    assert not text[b'shown']


def test_profile_hotkey_cp_toggles_the_declared_set(create_host):
    host = create_host()
    extend_sets(host, b"cp={path={'utility','CP'},slots={ring2='Stillwind Ring'}},")
    settings = host[b'sources'][b'Settings.lua']
    host[b'sources'][b'Settings.lua'] = settings.replace(b'shared = {', b'shared = { features={cp={enabled=true}},', 1)
    host[b'sources'][b'Hotkeys.lua'] = b'''
        return {schema=1,kind='hotkeys',
            shared={['@%c']={command='ps.toggle',args={'cp'}}},jobs={}}
    '''
    env = host[b'env']
    env[b'get_sets']()
    assert b'bind @%c gs c ps hotkey @%c' in host[b'sent'].values()
    env[b'self_command'](b'ps hotkey @%c')
    assert host[b'swaps'][len(host[b'swaps'])][b'ring2'] == b'Stillwind Ring'
    env[b'self_command'](b'ps hotkey @%c')
    assert host[b'swaps'][len(host[b'swaps'])][b'ring2'] is None


def test_g13_overlay_never_creates_folders_from_the_game():
    # windower.create_dir on %APPDATA% froze pol.exe when the overlay was dropped (F4, 2026-12-06).
    source = (Path(__file__).parents[1] / 'PlayerSystem' / 'modules' / 'g13_overlay.lua').read_text(encoding='utf-8')
    code = '\n'.join(line.split('--', 1)[0] for line in source.splitlines())
    assert 'create_dir' not in code and 'APPDATA' not in code


def test_rdm_enhancing_duration_does_not_overwrite_skill_or_potency_sets(lua):
    host = _wave1_host(lua, 'RDM', {
        ('idle',): {'head': 'RdmIdleHead'},
        ('midcast', 'Enhancing'): {'head': 'RdmEnhHead', 'hands': 'RdmEnhHands'},
        ('midcast', 'Enhancing', 'Others'): {'head': 'RdmEnhOthersHead', 'hands': 'RdmEnhOthersHands'},
        ('midcast', 'Enhancing', 'Duration'): {'head': 'RdmDurHead', 'hands': 'RdmDurHands'},
        ('midcast', 'Enhancing', 'Gain'): {'head': 'RdmGainHead', 'hands': 'RdmGainHands'},
        ('midcast', 'Enhancing', 'Skill'): {'head': 'RdmSkillHead', 'hands': 'RdmSkillHands'},
        ('midcast', 'Phalanx'): {'head': 'RdmPhaHead', 'hands': 'RdmPhaHands'},
        ('midcast', 'Phalanx', 'Others'): {'head': 'RdmPhaOthersHead', 'hands': 'RdmPhaOthersHands'},
        ('midcast', 'Stoneskin'): {'head': 'RdmSsHead', 'hands': 'RdmSsHands'},
        ('midcast', 'Aquaveil'): {'head': 'RdmAqHead', 'hands': 'RdmAqHands'},
        ('midcast', 'Refresh'): {'head': 'RdmRefHead', 'hands': 'RdmRefHands'},
    })
    env = host[b'env']

    skill_potency_cases = [
        ('Phalanx', 'SELF', [(b'midcast', b'Phalanx')], b'RdmPhaHead'),
        ('Phalanx II', 'PLAYER', [(b'midcast', b'Phalanx', b'Others')], b'RdmPhaOthersHead'),
        ('Stoneskin', 'SELF', [(b'midcast', b'Stoneskin')], b'RdmSsHead'),
        ('Aquaveil', 'SELF', [(b'midcast', b'Aquaveil')], b'RdmAqHead'),
        ('Gain-MND', 'SELF', [(b'midcast', b'Enhancing', b'Gain')], b'RdmGainHead'),
        ('Enfire II', 'SELF', [(b'midcast', b'Enhancing', b'Skill')], b'RdmSkillHead'),
        ('Temper II', 'SELF', [(b'midcast', b'Enhancing', b'Skill')], b'RdmSkillHead'),
        ('Refresh III', 'SELF', [(b'midcast', b'Refresh')], b'RdmRefHead'),
    ]
    for name, target_type, expected_paths, expected_head in skill_potency_cases:
        sp = _mk_spell(lua, name, skill='Enhancing Magic', target_type=target_type)
        env[b'midcast'](sp)
        assert _last_paths(host) == expected_paths, f'{name}: {_last_paths(host)}'
        assert _latest_gear(host)[b'head'] == expected_head, f'{name}: {_latest_gear(host)}'
        env[b'aftercast'](sp)

    duration_cases = [
        ('Haste II', 'SELF', [(b'midcast', b'Enhancing'), (b'midcast', b'Enhancing', b'Duration')]),
        ('Flurry II', 'PLAYER', [(b'midcast', b'Enhancing', b'Others'), (b'midcast', b'Enhancing', b'Duration')]),
    ]
    for name, target_type, expected_paths in duration_cases:
        sp = _mk_spell(lua, name, skill='Enhancing Magic', target_type=target_type)
        env[b'midcast'](sp)
        assert _last_paths(host) == expected_paths, f'{name}: {_last_paths(host)}'
        assert _latest_gear(host)[b'head'] == b'RdmDurHead', f'{name}: {_latest_gear(host)}'
        env[b'aftercast'](sp)


def test_rdm_quick_magic_dead_branch_removed(lua):
    host = _wave1_host(lua, 'RDM', {
        ('idle',): {'head': 'RdmIdleHead'},
        ('precast', 'FC'): {'head': 'RdmFcHead'},
        ('precast', 'FC', 'QuickMagic'): {'head': 'RdmQmHead'},
    })
    env = host[b'env']
    host[b'buffactive'][b'quick magic'] = True
    sp = _mk_spell(lua, 'Haste II', skill='Enhancing Magic')
    env[b'precast'](sp)
    assert (b'precast', b'FC', b'QuickMagic') not in _last_paths(host)
    assert _latest_gear(host)[b'head'] == b'RdmFcHead'
    env[b'aftercast'](sp)


def test_sch_ja_precast_and_grimoire_arts_gating(lua):
    host = _wave1_host(lua, 'SCH', {
        ('idle',): {'head': 'SchIdleHead'},
        ('precast', 'JA', 'Tabula Rasa'): {'legs': 'SchTrLegs'},
        ('precast', 'JA', 'Enlightenment'): {'body': 'SchEnlBody'},
        ('precast', 'JA', 'Sublimation'): {'head': 'SchSubJaHead'},
        ('midcast', 'Cure'): {'head': 'SchCureHead'},
        ('midcast', 'Elemental'): {'head': 'SchNukeHead'},
        ('midcast', 'Grimoire', 'LightArts'): {'legs': 'SchLaLegs'},
        ('midcast', 'Grimoire', 'DarkArts'): {'body': 'SchDaBody'},
    })
    env = host[b'env']

    for ja_name, slot, item in [
        ('Tabula Rasa', b'legs', b'SchTrLegs'),
        ('Enlightenment', b'body', b'SchEnlBody'),
        ('Sublimation', b'head', b'SchSubJaHead'),
    ]:
        sp = _mk_spell(lua, ja_name, action_type='Ability', prefix='/jobability')
        env[b'precast'](sp)
        assert _last_paths(host) == [(b'precast', b'JA', ja_name.encode())]
        assert _latest_gear(host)[slot] == item
        env[b'aftercast'](sp)

    cure = _mk_spell(lua, 'Cure IV', skill='Healing Magic')
    env[b'midcast'](cure)
    assert _last_paths(host) == [(b'midcast', b'Cure')]
    env[b'aftercast'](cure)

    host[b'buffactive'][b'Light Arts'] = True
    env[b'midcast'](cure)
    assert _last_paths(host) == [(b'midcast', b'Cure'), (b'midcast', b'Grimoire', b'LightArts')]
    env[b'aftercast'](cure)

    _clear_lua_table(host[b'buffactive'])
    host[b'buffactive'][b'Addendum: White'] = True
    env[b'midcast'](cure)
    assert _last_paths(host) == [(b'midcast', b'Cure'), (b'midcast', b'Grimoire', b'LightArts')]
    env[b'aftercast'](cure)

    _clear_lua_table(host[b'buffactive'])
    host[b'buffactive'][b'Dark Arts'] = True
    fire = _mk_spell(lua, 'Fire V', skill='Elemental Magic')
    env[b'midcast'](fire)
    assert _last_paths(host) == [(b'midcast', b'Elemental'), (b'midcast', b'Grimoire', b'DarkArts')]
    env[b'aftercast'](fire)

    _clear_lua_table(host[b'buffactive'])
    host[b'buffactive'][b'Addendum: Black'] = True
    env[b'midcast'](fire)
    assert _last_paths(host) == [(b'midcast', b'Elemental'), (b'midcast', b'Grimoire', b'DarkArts')]
    env[b'aftercast'](fire)


def test_sch_status_removal_routes_na_and_erase_with_fallback(lua):
    host = _wave1_host(lua, 'SCH', {
        ('idle',): {'head': 'SchIdleHead'},
        ('midcast', 'Cure'): {'head': 'SchCureHead'},
        ('midcast', 'Cursna'): {'head': 'SchCursnaHead'},
        ('midcast', 'StatusRemoval'): {'head': 'SchSrHead'},
        ('midcast', 'Enhancing'): {'head': 'SchEnhHead'},
        ('midcast', 'Enhancing', 'Duration'): {'head': 'SchDurHead'},
    })
    env = host[b'env']

    for sp_name in ('Poisona', 'Paralyna', 'Blindna', 'Silena', 'Stona', 'Viruna'):
        sp = _mk_spell(lua, sp_name, skill='Healing Magic')
        env[b'midcast'](sp)
        assert _last_paths(host) == [(b'midcast', b'StatusRemoval')], f'{sp_name}: {_last_paths(host)}'
        assert _latest_gear(host)[b'head'] == b'SchSrHead'
        env[b'aftercast'](sp)

    erase = _mk_spell(lua, 'Erase', skill='Enhancing Magic')
    env[b'midcast'](erase)
    assert _last_paths(host) == [(b'midcast', b'StatusRemoval')], f'Erase: {_last_paths(host)}'
    assert _latest_gear(host)[b'head'] == b'SchSrHead'
    env[b'aftercast'](erase)

    cursna = _mk_spell(lua, 'Cursna', skill='Healing Magic')
    env[b'midcast'](cursna)
    assert _last_paths(host) == [(b'midcast', b'Cursna')]
    env[b'aftercast'](cursna)

    cure4 = _mk_spell(lua, 'Cure IV', skill='Healing Magic')
    env[b'midcast'](cure4)
    assert _last_paths(host) == [(b'midcast', b'Cure')]
    env[b'aftercast'](cure4)

    # Without StatusRemoval declared, fall back to the existing Cure / Enhancing routes.
    fallback_host = _wave1_host(lua, 'SCH', {
        ('idle',): {'head': 'SchIdleHead'},
        ('midcast', 'Cure'): {'head': 'SchCureHead'},
        ('midcast', 'Enhancing'): {'head': 'SchEnhHead'},
    })
    fenv = fallback_host[b'env']
    paralyna = _mk_spell(lua, 'Paralyna', skill='Healing Magic')
    fenv[b'midcast'](paralyna)
    assert _last_paths(fallback_host) == [(b'midcast', b'Cure')]
    fenv[b'aftercast'](paralyna)
    fenv[b'midcast'](erase)
    assert _last_paths(fallback_host) == [(b'midcast', b'Enhancing')]
    fenv[b'aftercast'](erase)


def test_sch_enhancing_duration_does_not_overwrite_specific_sets(lua):
    host = _wave1_host(lua, 'SCH', {
        ('idle',): {'head': 'SchIdleHead'},
        ('midcast', 'Enhancing'): {'head': 'SchEnhHead', 'hands': 'SchEnhHands'},
        ('midcast', 'Enhancing', 'Duration'): {'head': 'SchDurHead', 'hands': 'SchDurHands'},
        ('midcast', 'Regen'): {'head': 'SchRegHead'},
        ('midcast', 'Regen', 'Duration'): {'head': 'SchRegDurHead'},
        ('midcast', 'Regen', 'Potency'): {'head': 'SchRegPotHead'},
        ('midcast', 'Stoneskin'): {'head': 'SchSsHead'},
        ('midcast', 'Aquaveil'): {'head': 'SchAqHead'},
        ('midcast', 'Phalanx'): {'head': 'SchPhaHead'},
        ('midcast', 'Storm'): {'head': 'SchStormHead'},
        ('midcast', 'Storm', 'Stormsurge'): {'feet': 'SchStormFeet'},
        ('midcast', 'Haste'): {'legs': 'SchHasteLegs'},
    })
    env = host[b'env']

    non_duration_cases = [
        ('Regen V', [(b'midcast', b'Regen'), (b'midcast', b'Regen', b'Duration')], b'SchRegDurHead'),
        ('Stoneskin', [(b'midcast', b'Stoneskin')], b'SchSsHead'),
        ('Aquaveil', [(b'midcast', b'Aquaveil')], b'SchAqHead'),
        ('Phalanx', [(b'midcast', b'Enhancing'), (b'midcast', b'Phalanx')], b'SchPhaHead'),
        ('Firestorm II', [(b'midcast', b'Enhancing'), (b'midcast', b'Storm'), (b'midcast', b'Storm', b'Stormsurge')], b'SchStormHead'),
    ]
    for name, expected_paths, expected_head in non_duration_cases:
        sp = _mk_spell(lua, name, skill='Enhancing Magic')
        env[b'midcast'](sp)
        assert _last_paths(host) == expected_paths, f'{name}: {_last_paths(host)}'
        assert _latest_gear(host)[b'head'] == expected_head, f'{name}: {_latest_gear(host)}'
        env[b'aftercast'](sp)

    haste = _mk_spell(lua, 'Haste', skill='Enhancing Magic')
    env[b'midcast'](haste)
    assert _last_paths(host) == [(b'midcast', b'Enhancing'), (b'midcast', b'Enhancing', b'Duration'), (b'midcast', b'Haste')]
    assert _latest_gear(host)[b'head'] == b'SchDurHead'
    env[b'aftercast'](haste)


def test_sch_regen_mode_set_is_laid_over_the_regen_set(lua):
    # Live test 2026-12-08: The owner's Regen.Duration lists 5 slots. Regen mode Duration used it *instead of*
    # midcast.Regen, so Regen V went off in fast-cast gear. 1.2.21 lays any mode set over its base set.
    host = _wave1_host(lua, 'SCH', {
        ('idle',): {'head': 'SchIdleHead'},
        ('midcast', 'Regen'): {'head': 'RegenHead', 'body': 'RegenBody', 'legs': 'RegenLegs', 'feet': 'RegenFeet'},
        ('midcast', 'Regen', 'Duration'): {'head': 'DurationHead', 'feet': 'DurationFeet'},
    })
    env = host[b'env']
    regen5 = _mk_spell(lua, 'Regen V', skill='Enhancing Magic')
    env[b'midcast'](regen5)
    assert _last_paths(host) == [(b'midcast', b'Regen'), (b'midcast', b'Regen', b'Duration')]
    gear = _latest_gear(host)
    assert (gear[b'head'], gear[b'feet']) == (b'DurationHead', b'DurationFeet')   # the mode set wins where it says
    assert (gear[b'body'], gear[b'legs']) == (b'RegenBody', b'RegenLegs')         # the Regen set fills the rest
    env[b'aftercast'](regen5)


def test_sch_grimoire_celerity_and_alacrity_require_matching_weather(lua):
    host = _wave1_host(lua, 'SCH', {
        ('idle',): {'head': 'SchIdleHead'},
        ('midcast', 'Elemental'): {'head': 'SchNukeHead'},
        ('midcast', 'Cure'): {'head': 'SchCureHead'},
        ('midcast', 'Grimoire', 'Celerity'): {'feet': 'SchCelMidFeet'},
        ('midcast', 'Grimoire', 'Alacrity'): {'feet': 'SchAlaMidFeet'},
    })
    env = host[b'env']

    fire5 = _mk_spell(lua, 'Fire V', skill='Elemental Magic')
    fire5[b'element'] = 0
    cure4 = _mk_spell(lua, 'Cure IV', skill='Healing Magic')
    cure4[b'element'] = 6

    # Clear weather (intensity 0): Alacrity midcast set must not fire.
    host[b'info'][b'weather'] = 0
    host[b'buffactive'][b'Alacrity'] = True
    env[b'midcast'](fire5)
    assert (b'midcast', b'Grimoire', b'Alacrity') not in _last_paths(host)
    env[b'aftercast'](fire5)

    # Non-matching weather (Light weather, element 6, intensity 1): Alacrity must not fire on Fire V.
    host[b'info'][b'weather'] = 16
    env[b'midcast'](fire5)
    assert (b'midcast', b'Grimoire', b'Alacrity') not in _last_paths(host)
    env[b'aftercast'](fire5)

    # Matching natural weather (Fire weather, element 0, intensity 1): Alacrity fires.
    host[b'info'][b'weather'] = 4
    env[b'midcast'](fire5)
    assert (b'midcast', b'Grimoire', b'Alacrity') in _last_paths(host)
    assert _latest_gear(host)[b'feet'] == b'SchAlaMidFeet'
    env[b'aftercast'](fire5)

    # Matching Storm-adjusted weather (clear zone weather overridden by Aurorastorm): Celerity fires on Cure IV.
    _clear_lua_table(host[b'buffactive'])
    host[b'buffactive'][b'Celerity'] = True
    host[b'info'][b'weather'] = 0
    env[b'world'][b'real_weather_id'] = 0
    env[b'world'][b'weather_id'] = 16
    env[b'midcast'](cure4)
    assert (b'midcast', b'Grimoire', b'Celerity') in _last_paths(host)
    assert _latest_gear(host)[b'feet'] == b'SchCelMidFeet'
    env[b'aftercast'](cure4)


def test_s1_unsupported_shared_hotkey_warns_once_per_session(lua, tmp_path):
    data = tmp_path / 'data'
    (data / 'PlayerSystem').mkdir(parents=True)
    shutil.copytree(PAYLOAD, data / 'PlayerSystem', dirs_exist_ok=True)
    hotkeys = b"return {schema=1,kind='hotkeys',shared={['@%c']={command='ps.toggle',args={'cp'}}},jobs={}}"
    sources = lua.table_from({
        b'Profile.lua': (
            b"return {schema=1,kind='profile',framework_version='1.2.0',profile_id='rdm_slice1',"
            b"character='Fictionalred',server=123,created_by='nexus',jobs={'SCH','RDM'}}"
        ),
        b'Equipment.lua': (FIXTURE / 'Equipment.lua').read_bytes(),
        b'Settings.lua': (FIXTURE / 'Settings.lua').read_bytes(),
        b'Hotkeys.lua': hotkeys,
        b'Controls.lua': b"return {schema=1,kind='controls',shared={},jobs={}}",
        b'Sets/SCH.lua': b"return {schema=1,kind='sets',job='SCH',definitions={idle={path={'idle'},slots={}}}}",
        b'Sets/RDM.lua': b"return {schema=1,kind='sets',job='RDM',definitions={idle={path={'idle'},slots={}}}}",
    })
    messages = []
    shared_gearswap = lua.table_from({
        b'require': lua.eval(b'require'),
        b'res': lua.table_from({
            b'items': lua.table_from({1: lua.table_from({b'en': b'Fableweave Coat', b'slots': lua.table_from({5: True}), b'jobs': lua.table_from({5: True, 20: True}), b'level': 99})}),
            b'bags': lua.table(), b'days': lua.table(), b'weather': lua.table(),
        }),
    })

    def load_job(job_name):
        loader = lua.eval(b"""function(root, sources, job, shared_gs, on_msg)
            local env = {
                lua_base_path=root..'/', dofile=dofile, empty={}, bit=require('bit'),
                gearswap=shared_gs,
                player={status='Idle',equipment={}}, world={}, buffactive={},
                equip=function() end, midaction=function() return false end, cancel_spell=function() end,
            }
            local p={name='Fictionalred',main_job_id=20,main_job_level=99,status=0,sub_job='RDM',sub_job_id=5}
            env.windower={
                ffxi={get_player=function() return p end,get_info=function() return {server=123} end},
                add_to_chat=function(c,t) on_msg((t:gsub('[\\30\\31].',''))) end,
                raw_register_event=function() return 1 end,
                unregister_event=function() end,
                send_command=function() end,
            }
            env._G=env
            env.services={
                now=function() return 0 end,
                read_profile=function(_id, name) return sources[name] end,
            }
            local bootstrap=dofile(root..'/data/PlayerSystem/core/bootstrap.lua')
            return setfenv(function()
                local s=bootstrap.install(env, root..'/data', {
                    profile_id='rdm_slice1', character='Fictionalred', server=123, job=job
                }, env.services)
                env.get_sets()
                return env, s
            end, env)()
        end""")
        return loader(str(tmp_path).encode(), sources, job_name.encode(), shared_gearswap, messages.append)

    env1, _ = load_job('SCH')
    assert sum(b'Hotkey Win+C (turn Capacity Point gear on or off) is off on SCH:' in m for m in messages) == 1, messages
    env1[b'file_unload']()
    # Same env reload (e.g., //gs reload or job change back to SCH) must not warn again.
    env1[b'get_sets']()
    assert sum(b'Hotkey Win+C (turn Capacity Point gear on or off) is off on SCH:' in m for m in messages) == 1, messages
    env1[b'file_unload']()
    load_job('SCH')
    assert sum(b'Hotkey Win+C (turn Capacity Point gear on or off) is off on SCH:' in m for m in messages) == 1, messages


def test_s3_missing_kiting_set_hotkey_wording_matches_cp(create_host):
    host = create_host()
    host[b'sources'][b'Hotkeys.lua'] = (
        b"return {schema=1,kind='hotkeys',shared={['@%k']={command='ps.toggle',args={'kiting'}}},jobs={}}"
    )
    env = host[b'env']
    env[b'get_sets']()
    expected = (
        b'Hotkey Win+K (turn movement-speed gear on or off) is off on RDM: '
        b'RDM has no Kiting set, so movement-speed gear cannot be turned on. '
        b"Add a Kiting set (Utility > Kiting) in Vana'diel Nexus."
    )
    assert any(expected in m for m in host[b'messages'].values()), list(host[b'messages'].values())
    assert b'bind @%k gs c ps hotkey @%k' not in host[b'sent'].values()


def test_rdm_enfeebling_modes_lay_over_base_and_status_removal_routes(lua):
    host = _wave1_host(lua, 'RDM', {
        ('idle',): {'head': 'RdmIdleHead'},
        ('midcast', 'Enfeebling'): {'head': 'EnfBaseHead', 'body': 'EnfBaseBody', 'legs': 'EnfBaseLegs'},
        ('midcast', 'Enfeebling', 'Duration'): {'head': 'EnfDurHead'},
        ('midcast', 'Enfeebling', 'Immunobreak'): {'head': 'EnfImmHead'},
        ('midcast', 'Enfeebling', 'MND'): {'head': 'EnfMndHead'},
        ('midcast', 'Enfeebling', 'INT'): {'head': 'EnfIntHead'},
        ('midcast', 'Enfeebling', 'Skill'): {'head': 'EnfSkillHead'},
        ('midcast', 'Enfeebling', 'Accuracy'): {'head': 'EnfAccHead'},
        ('midcast', 'Enhancing'): {'body': 'EnhBody'},
        ('midcast', 'Enhancing', 'Duration'): {'legs': 'EnhDurLegs'},
        ('midcast', 'StatusRemoval'): {'head': 'SrHead', 'neck': 'SrNeck'},
    })
    env = host[b'env']

    paralyze = _mk_spell(lua, 'Paralyze II', skill='Enfeebling Magic')
    blind = _mk_spell(lua, 'Blind II', skill='Enfeebling Magic')
    frazzle = _mk_spell(lua, 'Frazzle III', skill='Enfeebling Magic')
    for mode, spell_obj, expected_head in [
        ('Duration', paralyze, b'EnfDurHead'),
        ('Immunobreak', paralyze, b'EnfImmHead'),
        ('Skill', paralyze, b'EnfSkillHead'),
        ('Accuracy', paralyze, b'EnfAccHead'),
        ('Potency', paralyze, b'EnfMndHead'),
        ('Potency', blind, b'EnfIntHead'),
        ('Potency', frazzle, b'EnfSkillHead'),
    ]:
        env[b'self_command'](f'ps mode enfeebling {mode}'.encode())
        env[b'midcast'](spell_obj)
        gear = _latest_gear(host)
        assert gear[b'head'] == expected_head
        assert gear[b'body'] == b'EnfBaseBody' and gear[b'legs'] == b'EnfBaseLegs'
        env[b'aftercast'](spell_obj)

    env[b'self_command'](b'ps mode enfeebling Potency')
    env[b'self_command'](b'ps mode casting MagicAccuracy')
    env[b'midcast'](paralyze)
    gear = _latest_gear(host)
    assert gear[b'head'] == b'EnfAccHead' and gear[b'body'] == b'EnfBaseBody'
    env[b'aftercast'](paralyze)

    paralyna = _mk_spell(lua, 'Paralyna', skill='Healing Magic')
    env[b'midcast'](paralyna)
    assert _last_paths(host) == [(b'midcast', b'StatusRemoval')]
    assert _latest_gear(host) == {b'head': b'SrHead', b'neck': b'SrNeck'}
    env[b'aftercast'](paralyna)

    erase = _mk_spell(lua, 'Erase', skill='Enhancing Magic')
    env[b'midcast'](erase)
    assert _last_paths(host) == [(b'midcast', b'StatusRemoval')]
    assert _latest_gear(host) == {b'head': b'SrHead', b'neck': b'SrNeck'}
    env[b'aftercast'](erase)

    # Empty StatusRemoval falls back to prior behavior (Erase -> Enhancing + Enhancing.Duration).
    host2 = _wave1_host(lua, 'RDM', {
        ('idle',): {'head': 'RdmIdleHead'},
        ('midcast', 'Enhancing'): {'body': 'EnhBody'},
        ('midcast', 'Enhancing', 'Duration'): {'legs': 'EnhDurLegs'},
    })
    host2[b'env'][b'midcast'](erase)
    assert _last_paths(host2) == [(b'midcast', b'Enhancing'), (b'midcast', b'Enhancing', b'Duration')]


def test_blm_spaekona_idle_modes_lay_over_base_and_status_removal(lua):
    host = _wave1_host(lua, 'BLM', {
        ('idle',): {'head': 'IdleHead', 'body': 'IdleBody'},
        ('idle', 'Refresh'): {'head': 'RefHead'},
        ('idle', 'Death'): {'head': 'DeathHead'},
        ('idle', 'ManaWall'): {'head': 'MwHead'},
        ('midcast', 'Elemental'): {'head': 'NukeHead', 'body': 'NukeBody'},
        ('midcast', 'Elemental', 'Spaekona'): {'body': 'SpaekonaBody'},
        ('midcast', 'Enhancing'): {'body': 'EnhBody'},
        ('midcast', 'Enhancing', 'Duration'): {'legs': 'EnhDurLegs'},
        ('midcast', 'StatusRemoval'): {'head': 'SrHead', 'neck': 'SrNeck'},
    }, settings_lua="""return {schema=1,kind='settings',shared={},jobs={BLM={features={blm={
        spaekona_auto=true,spaekona_mpp=40
    }}}}}""")
    env = host[b'env']

    for mode, expected_head in [('Refresh', b'RefHead'), ('Death', b'DeathHead'), ('ManaWall', b'MwHead')]:
        env[b'self_command'](f'ps mode idle {mode}'.encode())
        assert _latest_gear(host) == {b'head': expected_head, b'body': b'IdleBody'}

    env[b'self_command'](b'ps mode idle Normal')
    host[b'buffactive'][437] = True
    env[b'status_change'](b'Idle')
    assert _latest_gear(host) == {b'head': b'MwHead', b'body': b'IdleBody'}
    _clear_lua_table(host[b'buffactive'])

    fire6 = _mk_spell(lua, 'Fire VI', skill='Elemental Magic')
    env[b'self_command'](b'ps mode casting Spaekona')
    env[b'midcast'](fire6)
    assert _latest_gear(host) == {b'head': b'NukeHead', b'body': b'SpaekonaBody'}
    env[b'aftercast'](fire6)

    env[b'self_command'](b'ps mode casting Normal')
    host[b'player'][b'mpp'] = 35
    env[b'midcast'](fire6)
    assert _latest_gear(host) == {b'head': b'NukeHead', b'body': b'SpaekonaBody'}
    env[b'aftercast'](fire6)

    paralyna = _mk_spell(lua, 'Paralyna', skill='Healing Magic')
    env[b'midcast'](paralyna)
    assert _last_paths(host) == [(b'midcast', b'StatusRemoval')]
    assert _latest_gear(host) == {b'head': b'SrHead', b'neck': b'SrNeck'}
    env[b'aftercast'](paralyna)

    erase = _mk_spell(lua, 'Erase', skill='Enhancing Magic')
    env[b'midcast'](erase)
    assert _last_paths(host) == [(b'midcast', b'StatusRemoval')]
    assert _latest_gear(host) == {b'head': b'SrHead', b'neck': b'SrNeck'}
    env[b'aftercast'](erase)

    host2 = _wave1_host(lua, 'BLM', {
        ('idle',): {'head': 'IdleHead'},
        ('midcast', 'Enhancing'): {'body': 'EnhBody'},
        ('midcast', 'Enhancing', 'Duration'): {'legs': 'EnhDurLegs'},
    })
    host2[b'env'][b'midcast'](erase)
    assert _last_paths(host2) == [(b'midcast', b'Enhancing'), (b'midcast', b'Enhancing', b'Duration')]


def test_whm_idle_refresh_lays_over_base_idle(lua):
    host = _wave1_host(lua, 'WHM', {
        ('idle',): {'head': 'WhmIdleHead', 'body': 'WhmIdleBody'},
        ('idle', 'Refresh'): {'head': 'WhmRefHead'},
    })
    host[b'env'][b'self_command'](b'ps mode idle Refresh')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'Refresh')]
    assert _latest_gear(host) == {b'head': b'WhmRefHead', b'body': b'WhmIdleBody'}


def test_blu_accuracy_mode_lays_over_physical_and_magical_base_sets(lua):
    host = _wave1_host(lua, 'BLU', {
        ('idle',): {'head': 'BluIdleHead'},
        ('midcast', 'BlueMagic', 'Physical'): {'head': 'PhysHead', 'body': 'PhysBody'},
        ('midcast', 'BlueMagic', 'Physical', 'STR'): {'head': 'StrHead', 'legs': 'StrLegs'},
        ('midcast', 'BlueMagic', 'Physical', 'Accuracy'): {'head': 'PhysAccHead'},
        ('midcast', 'BlueMagic', 'Magical'): {'head': 'MagHead', 'body': 'MagBody'},
        ('midcast', 'BlueMagic', 'Magical', 'Dark'): {'head': 'DarkHead', 'legs': 'DarkLegs'},
        ('midcast', 'BlueMagic', 'Magical', 'Accuracy'): {'head': 'MagAccHead'},
    })
    env = host[b'env']
    env[b'self_command'](b'ps mode casting Accuracy')

    thrash = _mk_spell(lua, 'Thrashing Assault', skill='Blue Magic')
    env[b'midcast'](thrash)
    assert _last_paths(host) == [(b'midcast', b'BlueMagic', b'Physical', b'STR'), (b'midcast', b'BlueMagic', b'Physical', b'Accuracy')]
    assert _latest_gear(host) == {b'head': b'PhysAccHead', b'legs': b'StrLegs'}
    env[b'aftercast'](thrash)

    tenebral = _mk_spell(lua, 'Tenebral Crush', skill='Blue Magic')
    env[b'midcast'](tenebral)
    assert _last_paths(host) == [(b'midcast', b'BlueMagic', b'Magical', b'Dark'), (b'midcast', b'BlueMagic', b'Magical', b'Accuracy')]
    assert _latest_gear(host) == {b'head': b'MagAccHead', b'legs': b'DarkLegs'}
    env[b'aftercast'](tenebral)

    spectral = _mk_spell(lua, 'Spectral Floe', skill='Blue Magic')
    env[b'midcast'](spectral)
    assert _last_paths(host) == [(b'midcast', b'BlueMagic', b'Magical'), (b'midcast', b'BlueMagic', b'Magical', b'Accuracy')]
    assert _latest_gear(host) == {b'head': b'MagAccHead', b'body': b'MagBody'}
    env[b'aftercast'](spectral)

    # Without Physical.STR, Physical.Accuracy still lays over Physical with no duplicate path.
    host2 = _wave1_host(lua, 'BLU', {
        ('idle',): {'head': 'BluIdleHead'},
        ('midcast', 'BlueMagic', 'Physical'): {'head': 'PhysHead', 'body': 'PhysBody'},
        ('midcast', 'BlueMagic', 'Physical', 'Accuracy'): {'head': 'PhysAccHead'},
    })
    host2[b'env'][b'self_command'](b'ps mode casting Accuracy')
    host2[b'env'][b'midcast'](thrash)
    assert _last_paths(host2) == [(b'midcast', b'BlueMagic', b'Physical'), (b'midcast', b'BlueMagic', b'Physical', b'Accuracy')]
    assert _latest_gear(host2) == {b'head': b'PhysAccHead', b'body': b'PhysBody'}


def test_geo_luopan_pet_hp_threshold_and_idle_refresh(lua):
    host = _wave1_host(lua, 'GEO', {
        ('idle',): {'head': 'GeoIdleHead', 'body': 'GeoIdleBody'},
        ('idle', 'Pet', 'Refresh'): {'body': 'GeoPetRefBody'},
        ('utility', 'PetHP'): {'head': 'BaguaGalero'},
    })
    env = host[b'env']
    host[b'pet'][b'isvalid'] = True

    host[b'pet'][b'hpp'] = 74
    env[b'self_command'](b'ps mode luopan HoldHP')
    assert _latest_gear(host)[b'head'] == b'BaguaGalero'

    host[b'pet'][b'hpp'] = 73
    env[b'status_change'](b'Idle')
    assert _latest_gear(host)[b'head'] == b'GeoIdleHead'

    host[b'pet'][b'hpp'] = 50
    env[b'status_change'](b'Idle')
    assert _latest_gear(host)[b'head'] == b'GeoIdleHead'

    env[b'self_command'](b'ps mode idle Refresh')
    assert (b'idle', b'Pet', b'Refresh') in _last_paths(host)
    assert _latest_gear(host)[b'body'] == b'GeoPetRefBody'


def test_brd_status_removal_routes_and_falls_back(lua):
    host = _wave1_host(lua, 'BRD', {
        ('idle',): {'head': 'BrdIdleHead'},
        ('midcast', 'Enhancing'): {'body': 'BrdEnhBody'},
        ('midcast', 'StatusRemoval'): {'head': 'BrdSrHead', 'neck': 'BrdSrNeck'},
    })
    env = host[b'env']

    paralyna = _mk_spell(lua, 'Paralyna', skill='Healing Magic')
    env[b'midcast'](paralyna)
    assert _last_paths(host) == [(b'midcast', b'StatusRemoval')]
    assert _latest_gear(host) == {b'head': b'BrdSrHead', b'neck': b'BrdSrNeck'}
    env[b'aftercast'](paralyna)

    erase = _mk_spell(lua, 'Erase', skill='Enhancing Magic')
    env[b'midcast'](erase)
    assert _last_paths(host) == [(b'midcast', b'StatusRemoval')]
    assert _latest_gear(host) == {b'head': b'BrdSrHead', b'neck': b'BrdSrNeck'}
    env[b'aftercast'](erase)

    host2 = _wave1_host(lua, 'BRD', {
        ('idle',): {'head': 'BrdIdleHead'},
        ('midcast', 'Enhancing'): {'body': 'BrdEnhBody'},
    })
    host2[b'env'][b'midcast'](erase)
    assert _last_paths(host2) == [(b'midcast', b'Enhancing')]


def test_smn_idle_recovery_choice_is_selectable(lua):
    host = _wave1_host(lua, 'SMN', {
        ('idle',): {'head': 'SmnIdleHead', 'body': 'SmnIdleBody'},
        ('idle', 'Recovery'): {'head': 'SmnRecHead'},
        ('idle', 'Perpetuation', 'Ifrit'): {'feet': 'SmnIfritFeet'},
    })
    host[b'pet'][b'isvalid'] = True
    host[b'pet'][b'name'] = b'Ifrit'
    host[b'env'][b'self_command'](b'ps mode idle Recovery')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'Recovery')]
    assert _latest_gear(host) == {b'head': b'SmnRecHead', b'body': b'SmnIdleBody'}


def test_run_engaged_defensive_and_precast_fc_hp(lua):
    host = _wave1_host(lua, 'RUN', {
        ('idle',): {'head': 'RunIdleHead'},
        ('engaged',): {'head': 'RunEngHead', 'body': 'RunEngBody'},
        ('engaged', 'Defensive'): {'head': 'RunEngDefHead'},
        ('precast', 'FC'): {'head': 'RunFcHead', 'body': 'RunFcBody'},
        ('precast', 'FC', 'HP'): {'body': 'RunFcHpBody', 'legs': 'RunFcHpLegs'},
        ('precast', 'FC', 'Enhancing'): {'head': 'RunFcEnhHead'},
    })
    env = host[b'env']
    host[b'player'][b'status'] = b'Engaged'
    env[b'self_command'](b'ps mode engaged Defensive')
    assert _last_paths(host) == [(b'engaged',), (b'engaged', b'Defensive')]
    assert _latest_gear(host) == {b'head': b'RunEngDefHead', b'body': b'RunEngBody'}

    phalanx = _mk_spell(lua, 'Phalanx', skill='Enhancing Magic')
    env[b'precast'](phalanx)
    assert _last_paths(host) == [(b'precast', b'FC'), (b'precast', b'FC', b'HP'), (b'precast', b'FC', b'Enhancing')]
    assert _latest_gear(host) == {b'head': b'RunFcEnhHead', b'body': b'RunFcHpBody', b'legs': b'RunFcHpLegs'}
    env[b'aftercast'](phalanx)

    host2 = _wave1_host(lua, 'RUN', {
        ('precast', 'FC'): {'head': 'RunFcHead', 'body': 'RunFcBody'},
    })
    host2[b'env'][b'precast'](phalanx)
    assert _last_paths(host2) == [(b'precast', b'FC')]


def test_drg_steady_wing_holds_until_pet_aftercast(lua):
    host = _wave1_host(lua, 'DRG', {
        ('idle',): {'head': 'DrgIdleHead'},
        ('idle', 'Wyvern'): {'head': 'DrgWyvernHead'},
        ('precast', 'JA', 'Steady Wing'): {'head': 'DrgSwPreHead'},
        ('pet_midcast', 'SteadyWing'): {'head': 'DrgSwPetHead'},
    })
    env = host[b'env']
    host[b'pet'][b'isvalid'] = True
    sw = _mk_spell(lua, 'Steady Wing', action_type='Ability', type='JobAbility', prefix='/jobability')

    env[b'precast'](sw)
    assert _latest_gear(host)[b'head'] == b'DrgSwPreHead'
    env[b'aftercast'](sw)
    # Must stay in Steady Wing precast gear while waiting for the wyvern to act.
    assert _latest_gear(host)[b'head'] == b'DrgSwPreHead'
    env[b'pet_midcast'](sw)
    assert _latest_gear(host)[b'head'] == b'DrgSwPetHead'
    env[b'pet_aftercast'](sw)
    assert _latest_gear(host)[b'head'] == b'DrgWyvernHead'


def test_drk_dread_spikes_skips_nether_void_and_engaged_stances_overlay(lua):
    host = _wave1_host(lua, 'DRK', {
        ('idle',): {'head': 'DrkIdleHead'},
        ('engaged',): {'head': 'DrkEngHead'},
        ('engaged', 'Hasso'): {'body': 'DrkHassoBody'},
        ('engaged', 'Seigan'): {'body': 'DrkSeiganBody'},
        ('midcast', 'Drain'): {'head': 'DrkDrainHead', 'legs': 'DrkDrainLegs'},
        ('midcast', 'Dread Spikes'): {'head': 'DrkDsHead', 'legs': 'DrkDsHpLegs'},
        ('midcast', 'Dread Spikes', 'MaxHP'): {'body': 'DrkDsHpBody'},
        ('midcast', 'Nether Void'): {'legs': 'DrkNvLegs'},
    })
    env = host[b'env']

    host[b'buffactive'][b'Nether Void'] = True
    drain = _mk_spell(lua, 'Drain III', skill='Dark Magic')
    env[b'midcast'](drain)
    assert _latest_gear(host) == {b'head': b'DrkDrainHead', b'legs': b'DrkNvLegs'}
    env[b'aftercast'](drain)

    spikes = _mk_spell(lua, 'Dread Spikes', skill='Dark Magic')
    env[b'midcast'](spikes)
    assert (b'midcast', b'Nether Void') not in _last_paths(host)
    assert _latest_gear(host) == {b'head': b'DrkDsHead', b'body': b'DrkDsHpBody', b'legs': b'DrkDsHpLegs'}
    env[b'aftercast'](spikes)

    _clear_lua_table(host[b'buffactive'])
    host[b'buffactive'][b'Hasso'] = True
    env[b'status_change'](b'Idle')
    assert b'body' not in _latest_gear(host)

    host[b'player'][b'status'] = b'Engaged'
    env[b'status_change'](b'Engaged')
    assert _latest_gear(host)[b'body'] == b'DrkHassoBody'

    _clear_lua_table(host[b'buffactive'])
    host[b'buffactive'][354] = True
    env[b'status_change'](b'Engaged')
    assert _latest_gear(host)[b'body'] == b'DrkSeiganBody'


def test_war_engaged_weapon_style_overlays(lua):
    host = _wave1_host(lua, 'WAR', {
        ('idle',): {'head': 'WarIdleHead'},
        ('engaged',): {'head': 'WarEngHead'},
        ('engaged', 'TwoHanded'): {'body': 'TwoHandBody'},
        ('engaged', 'Fencer'): {'body': 'FencerBody'},
        ('engaged', 'DualWield'): {'body': 'DwBody'},
    })
    env = host[b'env']
    for item_id, name, fields in (
        (1, b'Sword', {b'skill': 3}), (2, b'Great Axe', {b'skill': 6}),
        (3, b'Shield', {b'shield_size': 3}),
    ):
        env[b'gearswap'][b'res'][b'items'][item_id] = lua.table_from({b'en': name, **fields})
    equipment = host[b'player'][b'equipment']
    host[b'player'][b'status'] = b'Engaged'

    for main, sub, expected_body in (
        (b'Great Axe', b'empty', b'TwoHandBody'),
        (b'Sword', b'empty', b'FencerBody'),
        (b'Sword', b'Shield', b'FencerBody'),
        (b'Sword', b'Sword', b'DwBody'),
    ):
        equipment[b'main'], equipment[b'sub'] = main, sub
        env[b'status_change'](b'Engaged')
        assert _latest_gear(host)[b'body'] == expected_body


def test_sam_ranged_precast_routes_to_flurry0(lua):
    host = _wave1_host(lua, 'SAM', {
        ('idle',): {'head': 'SamIdleHead'},
        ('precast', 'RA', 'Flurry0'): {'head': 'SamPreRaHead'},
        ('midcast', 'RA'): {'head': 'SamMidRaHead'},
    })
    env = host[b'env']
    ra = _mk_spell(lua, 'Ranged', action_type='Ranged Attack', prefix='/range')
    env[b'precast'](ra)
    assert _last_paths(host) == [(b'precast', b'RA', b'Flurry0')]
    assert _latest_gear(host)[b'head'] == b'SamPreRaHead'
    env[b'midcast'](ra)
    assert _last_paths(host) == [(b'midcast', b'RA')]
    assert _latest_gear(host)[b'head'] == b'SamMidRaHead'
    env[b'aftercast'](ra)


def test_nin_ranged_precast_and_midcast_sange(lua):
    host = _wave1_host(lua, 'NIN', {
        ('idle',): {'head': 'NinIdleHead'},
        ('precast', 'RA'): {'head': 'NinPreRaHead'},
        ('midcast', 'RA'): {'head': 'NinMidRaHead'},
        ('midcast', 'RA', 'Sange'): {'ammo': 'SangeAmmo'},
    })
    env = host[b'env']
    ra = _mk_spell(lua, 'Ranged', action_type='Ranged Attack', prefix='/range')
    env[b'precast'](ra)
    assert _last_paths(host) == [(b'precast', b'RA')]
    assert _latest_gear(host)[b'head'] == b'NinPreRaHead'
    host[b'buffactive'][b'sange'] = True
    env[b'midcast'](ra)
    assert _last_paths(host) == [(b'midcast', b'RA'), (b'midcast', b'RA', b'Sange')]
    assert _latest_gear(host) == {b'head': b'NinMidRaHead', b'ammo': b'SangeAmmo'}
    env[b'aftercast'](ra)


def test_dnc_closed_position_overlays_when_engaged_and_enabled(lua):
    host = _wave1_host(lua, 'DNC', {
        ('idle',): {'head': 'DncIdleHead'},
        ('engaged',): {'head': 'DncEngHead'},
        ('utility', 'ClosedPosition'): {'feet': 'DncCpFeet'},
    }, settings_lua="return {schema=1,kind='settings',shared={},jobs={DNC={features={dnc={closed_position=true}}}}}")
    env = host[b'env']
    env[b'status_change'](b'Idle')
    assert b'feet' not in _latest_gear(host)

    host[b'player'][b'status'] = b'Engaged'
    env[b'status_change'](b'Engaged')
    assert (b'utility', b'ClosedPosition') in _last_paths(host)
    assert _latest_gear(host)[b'feet'] == b'DncCpFeet'

    host_off = _wave1_host(lua, 'DNC', {
        ('engaged',): {'head': 'DncEngHead'},
        ('utility', 'ClosedPosition'): {'feet': 'DncCpFeet'},
    })
    host_off[b'player'][b'status'] = b'Engaged'
    host_off[b'env'][b'status_change'](b'Engaged')
    assert (b'utility', b'ClosedPosition') not in _last_paths(host_off)


def test_rng_precast_ra_velocity_overlays_with_velocity_shot(lua):
    host = _wave1_host(lua, 'RNG', {
        ('idle',): {'head': 'RngIdleHead'},
        ('precast', 'RA'): {'head': 'RngPreRaHead', 'body': 'RngPreRaBody'},
        ('precast', 'RA', 'Velocity'): {'body': 'RngVelBody'},
    })
    env = host[b'env']
    ra = _mk_spell(lua, 'Ranged', action_type='Ranged Attack', prefix='/range')

    env[b'precast'](ra)
    assert _last_paths(host) == [(b'precast', b'RA')]
    assert _latest_gear(host)[b'body'] == b'RngPreRaBody'
    env[b'aftercast'](ra)

    host[b'buffactive'][371] = True
    env[b'precast'](ra)
    assert _last_paths(host) == [(b'precast', b'RA'), (b'precast', b'RA', b'Velocity')]
    assert _latest_gear(host) == {b'head': b'RngPreRaHead', b'body': b'RngVelBody'}
    env[b'aftercast'](ra)


def test_cor_fold_double_bust_overlays_on_two_busts(lua):
    host = _wave1_host(lua, 'COR', {
        ('idle',): {'head': 'CorIdleHead'},
        ('precast', 'JA', 'Fold'): {'head': 'CorFoldHead', 'hands': 'CorFoldHands'},
        ('precast', 'JA', 'Fold', 'DoubleBust'): {'hands': 'CorDoubleBustHands'},
    })
    env = host[b'env']
    fold = _mk_spell(lua, 'Fold', action_type='Ability', type='JobAbility', prefix='/jobability')

    env[b'precast'](fold)
    assert _last_paths(host) == [(b'precast', b'JA', b'Fold')]
    assert _latest_gear(host) == {b'head': b'CorFoldHead', b'hands': b'CorFoldHands'}
    env[b'aftercast'](fold)

    host[b'buffactive'][309] = 1
    env[b'precast'](fold)
    assert _last_paths(host) == [(b'precast', b'JA', b'Fold')]
    env[b'aftercast'](fold)

    host[b'buffactive'][309] = True
    env[b'precast'](fold)
    assert _last_paths(host) == [(b'precast', b'JA', b'Fold')]
    env[b'aftercast'](fold)

    host[b'buffactive'][309] = 2
    env[b'precast'](fold)
    assert _last_paths(host) == [(b'precast', b'JA', b'Fold'), (b'precast', b'JA', b'Fold', b'DoubleBust')]
    assert _latest_gear(host) == {b'head': b'CorFoldHead', b'hands': b'CorDoubleBustHands'}
    env[b'aftercast'](fold)


def test_bst_engaged_killer_dw_overlays_when_dual_wielding(lua):
    host = _wave1_host(lua, 'BST', {
        ('idle',): {'head': 'BstIdleHead'},
        ('engaged',): {'head': 'BstEngHead'},
        ('engaged', 'Killer'): {'body': 'BstKillerBody'},
        ('engaged', 'KillerDW'): {'ear1': 'BstKillerDwEar'},
        ('utility', 'Killer'): {'neck': 'BstKillerNeck'},
    }, sub_job='NIN', sub_job_id=13)
    env, player = host[b'env'], host[b'player']
    player[b'status'] = b'Engaged'
    host[b'buffactive'][b'killer instinct'] = True

    env[b'status_change'](b'Engaged')
    assert (b'engaged', b'Killer') in _last_paths(host)
    assert (b'engaged', b'KillerDW') in _last_paths(host)
    assert _latest_gear(host)[b'ear1'] == b'BstKillerDwEar'

    env[b'self_command'](b'ps mode wield Single')
    assert (b'engaged', b'Killer') in _last_paths(host)
    assert (b'engaged', b'KillerDW') not in _last_paths(host)
    assert b'ear1' not in _latest_gear(host)

    env[b'self_command'](b'ps mode wield Auto')
    player[b'sub_job'], player[b'sub_job_id'] = b'WAR', 1
    env[b'sub_job_change']()
    assert (b'engaged', b'Killer') in _last_paths(host)
    assert (b'engaged', b'KillerDW') not in _last_paths(host)


def test_pup_overload_and_oil_ja_overlays(lua):
    host = _wave1_host(lua, 'PUP', {
        ('idle',): {'head': 'PupIdleHead'},
        ('precast', 'JA', 'Activate'): {'head': 'ActHead', 'body': 'ActBody'},
        ('precast', 'JA', 'Activate', 'Overload'): {'body': 'OverloadBody'},
        ('precast', 'JA', 'Deus Ex Automata'): {'head': 'DeaHead', 'body': 'DeaBody'},
        ('precast', 'JA', 'Deus Ex Automata', 'Overload'): {'body': 'DeaOverloadBody'},
        ('precast', 'JA', 'Repair'): {'head': 'RepHead', 'ammo': 'RepAmmo'},
        ('precast', 'JA', 'Repair', 'Oil'): {'ammo': 'OilAmmo'},
        ('precast', 'JA', 'Maintenance'): {'head': 'MaintHead', 'ammo': 'MaintAmmo'},
        ('precast', 'JA', 'Maintenance', 'Oil'): {'ammo': 'MaintOilAmmo'},
        ('precast', 'JA', 'Deploy'): {'head': 'DeployHead'},
    })
    env = host[b'env']
    for ja, expected_paths, expected_gear in [
        ('Activate', [(b'precast', b'JA', b'Activate'), (b'precast', b'JA', b'Activate', b'Overload')],
         {b'head': b'ActHead', b'body': b'OverloadBody'}),
        ('Deus Ex Automata', [(b'precast', b'JA', b'Deus Ex Automata'), (b'precast', b'JA', b'Deus Ex Automata', b'Overload')],
         {b'head': b'DeaHead', b'body': b'DeaOverloadBody'}),
        ('Repair', [(b'precast', b'JA', b'Repair'), (b'precast', b'JA', b'Repair', b'Oil')],
         {b'head': b'RepHead', b'ammo': b'OilAmmo'}),
        ('Maintenance', [(b'precast', b'JA', b'Maintenance'), (b'precast', b'JA', b'Maintenance', b'Oil')],
         {b'head': b'MaintHead', b'ammo': b'MaintOilAmmo'}),
        ('Deploy', [(b'precast', b'JA', b'Deploy')], {b'head': b'DeployHead'}),
    ]:
        sp = _mk_spell(lua, ja, action_type='Ability', type='JobAbility', prefix='/jobability')
        env[b'precast'](sp)
        assert _last_paths(host) == expected_paths
        assert _latest_gear(host) == expected_gear
        env[b'aftercast'](sp)


def test_rdm_enfeebling_without_a_base_set_matches_1_2_21(lua):
    # the owner's real RDM has stat/mode Enfeebling sets but no base midcast.Enfeebling (Claude, 1.2.22 review).
    host = _wave1_host(lua, 'RDM', {
        ('idle',): {'head': 'RdmIdleHead'},
        ('midcast', 'Enfeebling', 'MND'): {'head': 'RdmMndHead'},
        ('midcast', 'Enfeebling', 'Duration'): {'ring1': 'RdmDurRing'},
    })
    env = host[b'env']
    before = len(host[b'messages'])
    para = _mk_spell(lua, 'Paralyze II', skill='Enfeebling Magic')
    env[b'midcast'](para)
    assert _latest_gear(host)[b'head'] == b'RdmMndHead'
    env[b'aftercast'](para)
    env[b'self_command'](b'ps mode enfeebling Duration')
    env[b'midcast'](para)
    assert _latest_gear(host)[b'ring1'] == b'RdmDurRing'
    env[b'aftercast'](para)
    new = [host[b'messages'][i] for i in range(before + 1, len(host[b'messages']) + 1)]
    assert not any(b'Enfeebling' in m and (b'missing' in m or b'no ' in m) for m in new), new


def test_rdm_quick_magic_precast_utility_and_not_burst(lua):
    sets = {
        ('idle',): {'head': 'RdmIdleHead'},
        ('precast', 'FC'): {'head': 'RdmFcHead', 'back': 'RdmFcBack'},
        ('precast', 'FC', 'QuickMagic'): {'back': 'RdmQmBack'},
    }
    host = _wave1_host(lua, 'RDM', sets)
    env = host[b'env']

    for name, skill in [('Raise', 'Healing Magic'), ('Paralyna', 'Healing Magic'),
                        ('Erase', 'Enhancing Magic'), ('Dispel', 'Enfeebling Magic')]:
        sp = _mk_spell(lua, name, skill=skill)
        env[b'precast'](sp)
        assert (b'precast', b'FC', b'QuickMagic') in _last_paths(host), name
        assert _latest_gear(host)[b'back'] == b'RdmQmBack', name
        env[b'aftercast'](sp)

    nuke = _mk_spell(lua, 'Fire V', skill='Elemental Magic')
    env[b'precast'](nuke)
    assert (b'precast', b'FC', b'QuickMagic') not in _last_paths(host)
    assert _latest_gear(host)[b'back'] == b'RdmFcBack'
    env[b'aftercast'](nuke)

    # Never on Magic Bursts (Burst = On).
    env[b'self_command'](b'ps mode burst On')
    sp = _mk_spell(lua, 'Dispel', skill='Enfeebling Magic')
    env[b'precast'](sp)
    assert (b'precast', b'FC', b'QuickMagic') not in _last_paths(host)
    env[b'aftercast'](sp)

    # Setting off disables Quick Magic.
    off_settings = "return {schema=1, kind='settings', shared={}, jobs={RDM={features={rdm={quick_magic=false}}}}}"
    host_off = _wave1_host(lua, 'RDM', sets, settings_lua=off_settings)
    env_off = host_off[b'env']
    sp = _mk_spell(lua, 'Raise', skill='Healing Magic')
    env_off[b'precast'](sp)
    assert (b'precast', b'FC', b'QuickMagic') not in _last_paths(host_off)
    env_off[b'aftercast'](sp)


def test_rdm_self_phalanx_ii_becomes_phalanx(lua):
    sets = {
        ('idle',): {'head': 'RdmIdleHead'},
        ('precast', 'FC'): {'head': 'RdmFcHead'},
        ('midcast', 'Phalanx'): {'body': 'RdmPhalanxBody'},
    }
    # Default: off, does not cancel self-cast Phalanx II.
    host_default = _wave1_host(lua, 'RDM', sets)
    env_d = host_default[b'env']
    ph2_self = _mk_spell(lua, 'Phalanx II', skill='Enhancing Magic', target_type='SELF')
    env_d[b'precast'](ph2_self)
    assert host_default[b'cancel_state'][b'count'] == 0
    assert not any(b'Phalanx' in cmd for cmd in host_default[b'sent'].values())
    env_d[b'aftercast'](ph2_self)

    # Setting on: self-cast Phalanx II cancels and casts Phalanx on <me>.
    on_settings = "return {schema=1, kind='settings', shared={}, jobs={RDM={features={rdm={self_phalanx_upgrade=true}}}}}"
    host = _wave1_host(lua, 'RDM', sets, settings_lua=on_settings)
    env = host[b'env']
    env[b'precast'](ph2_self)
    assert host[b'cancel_state'][b'count'] == 1
    assert any(b'input /ma "Phalanx" <me>' == cmd for cmd in host[b'sent'].values())

    # Casting Phalanx II on another player is untouched.
    ph2_other = _mk_spell(lua, 'Phalanx II', skill='Enhancing Magic', target_type='PLAYER')
    before_cancels = host[b'cancel_state'][b'count']
    env[b'precast'](ph2_other)
    assert host[b'cancel_state'][b'count'] == before_cancels
    env[b'aftercast'](ph2_other)

    # Casting Phalanx on self is untouched.
    ph1_self = _mk_spell(lua, 'Phalanx', skill='Enhancing Magic', target_type='SELF')
    env[b'precast'](ph1_self)
    assert host[b'cancel_state'][b'count'] == before_cancels
    env[b'aftercast'](ph1_self)


def test_rdm_enfeebling_timers_bars(lua):
    sets = {
        ('idle',): {'head': 'RdmIdleHead'},
        ('precast', 'FC'): {'head': 'RdmFcHead'},
        ('midcast', 'Enfeebling'): {'head': 'RdmEnfHead'},
    }
    def _mk_mob_spell(name, interrupted=False):
        sp = _mk_spell(lua, name, skill='Enfeebling Magic')
        sp[b'target'] = lua.table_from({b'type': b'MONSTER', b'name': b'Apex Crab'})
        if interrupted:
            sp[b'interrupted'] = True
        return sp

    # Default: off, sends no timers command.
    host_default = _wave1_host(lua, 'RDM', sets)
    env_d = host_default[b'env']
    sp = _mk_mob_spell('Sleep II')
    env_d[b'midcast'](sp)
    env_d[b'aftercast'](sp)
    assert not any(b'timers ' in cmd for cmd in host_default[b'sent'].values())

    # Setting on: Sleep, Bind, Break, Gravity send Timers bars counting Saboteur & Composure.
    on_settings = "return {schema=1, kind='settings', shared={}, jobs={RDM={features={rdm={enfeeble_timers=true}}}}}"
    host = _wave1_host(lua, 'RDM', sets, settings_lua=on_settings)
    env = host[b'env']

    sp = _mk_mob_spell('Sleep II')
    env[b'midcast'](sp)
    env[b'aftercast'](sp)
    assert any(b'timers c "Sleep II [Apex Crab]" 90 down' == cmd for cmd in host[b'sent'].values())

    # Saboteur active at midcast, consumed before aftercast -> 60 * 2 = 120s.
    host[b'buffactive'][454] = True
    sp_sleep = _mk_mob_spell('Sleep')
    env[b'midcast'](sp_sleep)
    host[b'buffactive'][454] = None
    env[b'aftercast'](sp_sleep)
    assert any(b'timers c "Sleep [Apex Crab]" 120 down' == cmd for cmd in host[b'sent'].values())

    # Composure active -> Bind 60 * 1.2 = 72s.
    host[b'buffactive'][419] = True
    sp_bind = _mk_mob_spell('Bind')
    env[b'midcast'](sp_bind)
    env[b'aftercast'](sp_bind)
    assert any(b'timers c "Bind [Apex Crab]" 72 down' == cmd for cmd in host[b'sent'].values())

    # Saboteur + Composure -> Gravity II 120 * 2 * 1.2 = 288s.
    host[b'buffactive'][454] = True
    sp_grav = _mk_mob_spell('Gravity II')
    env[b'midcast'](sp_grav)
    env[b'aftercast'](sp_grav)
    assert any(b'timers c "Gravity II [Apex Crab]" 288 down' == cmd for cmd in host[b'sent'].values())
    _clear_lua_table(host[b'buffactive'])

    # Interrupted Break sends no timer.
    before = len(host[b'sent'])
    sp_break = _mk_mob_spell('Break', interrupted=True)
    env[b'midcast'](sp_break)
    env[b'aftercast'](sp_break)
    sent_after = [host[b'sent'][i] for i in range(before + 1, len(host[b'sent']) + 1)]
    assert not any(b'timers ' in cmd for cmd in sent_after)

    # Non-timed enfeeble (Paralyze II) sends no timer.
    sp_para = _mk_mob_spell('Paralyze II')
    env[b'midcast'](sp_para)
    env[b'aftercast'](sp_para)
    sent_after = [host[b'sent'][i] for i in range(before + 1, len(host[b'sent']) + 1)]
    assert not any(b'timers ' in cmd for cmd in sent_after)


def test_sch_sublimation_lays_over_refresh_not_defensive(lua):
    host = _wave1_host(lua, 'SCH', {
        ('idle',): {'head': 'SchIdleHead', 'body': 'SchIdleBody', 'waist': 'SchIdleWaist'},
        ('idle', 'Refresh'): {'body': 'SchRefreshBody'},
        ('idle', 'Defensive'): {'head': 'SchDefHead', 'body': 'SchDefBody', 'waist': 'SchDefWaist'},
        ('idle', 'Sublimation'): {'head': 'SchSubHead', 'waist': 'SchSubWaist'},
    })
    env = host[b'env']
    host[b'buffactive'][187] = True

    env[b'status_change'](b'Idle')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'Sublimation')]
    assert _latest_gear(host)[b'head'] == b'SchSubHead'

    env[b'self_command'](b'ps mode idle Refresh')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'Refresh'), (b'idle', b'Sublimation')]
    assert _latest_gear(host) == {b'head': b'SchSubHead', b'body': b'SchRefreshBody', b'waist': b'SchSubWaist'}

    env[b'self_command'](b'ps mode idle Defensive')
    assert _last_paths(host) == [(b'idle',), (b'idle', b'Defensive')]
    assert _latest_gear(host)[b'head'] == b'SchDefHead'
    assert _latest_gear(host)[b'waist'] == b'SchDefWaist'


def test_all_jobs_belt_blu_dark_divine_and_run_lunge(lua):
    # BLU nuke (Tenebral Crush, Dark element) on Dark weather -> Hachirin.
    blu_host = _wave1_host(lua, 'BLU', {
        ('idle',): {'head': 'BluIdleHead'},
        ('midcast', 'BlueMagic', 'Magical'): {'head': 'BluNukeHead', 'waist': 'BaseWaist'},
        ('overlay', 'Hachirin'): {'waist': 'Hachirin-no-Obi'},
    })
    blu_host[b'info'][b'day'] = 7
    tenebral = _mk_spell(lua, 'Tenebral Crush', skill='Blue Magic', element='Dark')
    blu_host[b'env'][b'midcast'](tenebral)
    assert (b'overlay', b'Hachirin') in _last_paths(blu_host)
    assert _latest_gear(blu_host)[b'waist'] == b'Hachirin-no-Obi'
    blu_host[b'env'][b'aftercast'](tenebral)

    # Dark Magic (Drain III, Aspir II, Absorb-TP) on Dark day -> Hachirin.
    rdm_host = _wave1_host(lua, 'RDM', {
        ('idle',): {'head': 'RdmIdleHead'},
        ('midcast', 'Dark'): {'head': 'DarkHead', 'waist': 'BaseWaist'},
        ('overlay', 'Hachirin'): {'waist': 'Hachirin-no-Obi'},
    })
    rdm_host[b'info'][b'day'] = 7
    for name in ('Drain III', 'Aspir II', 'Absorb-TP'):
        sp = _mk_spell(lua, name, skill='Dark Magic')
        rdm_host[b'env'][b'midcast'](sp)
        assert (b'overlay', b'Hachirin') in _last_paths(rdm_host), name
        rdm_host[b'env'][b'aftercast'](sp)

    # Divine Magic (Banish III, Holy II) on Light day -> Hachirin.
    whm_host = _wave1_host(lua, 'WHM', {
        ('idle',): {'head': 'WhmIdleHead'},
        ('midcast', 'Divine'): {'head': 'DivHead', 'waist': 'BaseWaist'},
        ('overlay', 'Hachirin'): {'waist': 'Hachirin-no-Obi'},
    })
    whm_host[b'info'][b'day'] = 6
    for name in ('Banish III', 'Holy II'):
        sp = _mk_spell(lua, name, skill='Divine Magic')
        whm_host[b'env'][b'midcast'](sp)
        assert (b'overlay', b'Hachirin') in _last_paths(whm_host), name
        whm_host[b'env'][b'aftercast'](sp)

    # RUN Lunge & Swipe (precast JA) with Ignis rune on Fire day -> Hachirin.
    run_host = _wave1_host(lua, 'RUN', {
        ('idle',): {'head': 'RunIdleHead'},
        ('precast', 'JA', 'Lunge'): {'head': 'LungeHead', 'waist': 'BaseWaist'},
        ('precast', 'JA', 'Swipe'): {'head': 'SwipeHead', 'waist': 'BaseWaist'},
        ('overlay', 'Hachirin'): {'waist': 'Hachirin-no-Obi'},
    })
    run_host[b'info'][b'day'] = 0  # Fire day
    run_host[b'buffactive'][523] = True  # Ignis
    for name in ('Lunge', 'Swipe'):
        sp = _mk_spell(lua, name, action_type='Ability', type='JobAbility', prefix='/jobability')
        run_host[b'env'][b'precast'](sp)
        assert (b'overlay', b'Hachirin') in _last_paths(run_host), name
        run_host[b'env'][b'aftercast'](sp)


def test_all_jobs_moonshade_warcry_fencer_and_sekkanoki(lua):
    # WAR with 2H weapon (no Fencer): Warcry (+500) pushes 2300 TP -> 2800 >= 2750 -> MaxTP.
    war_host = _wave1_host(lua, 'WAR', {
        ('idle',): {'head': 'WarIdleHead'},
        ('precast', 'WS'): {'ear1': 'Moonshade Earring', 'ear2': 'Ishvara Earring'},
        ('overlay', 'MaxTP'): {'ear1': 'Thrud Earring'},
    })
    war_host[b'env'][b'gearswap'][b'res'][b'items'][20001] = lua.table_from({
        b'id': 20001, b'en': b'Chango', b'enl': b'Chango', b'category': b'Weapon', b'skill': 6,
    })
    war_host[b'env'][b'gearswap'][b'res'][b'items'][20002] = lua.table_from({
        b'id': 20002, b'en': b'Naegling', b'enl': b'Naegling', b'category': b'Weapon', b'skill': 3,
    })
    war_host[b'env'][b'gearswap'][b'res'][b'items'][20003] = lua.table_from({
        b'id': 20003, b'en': b'Blurred Shield +1', b'enl': b'Blurred Shield +1', b'category': b'Armor', b'shield_size': 2,
    })
    war_host[b'env'][b'gearswap'][b'res'][b'items'][20004] = lua.table_from({
        b'id': 20004, b'en': b'Gleti Knife', b'enl': b'Gleti Knife', b'category': b'Weapon', b'skill': 2,
    })
    war_host[b'player'][b'tp'] = 2300
    war_host[b'player'][b'equipment'] = lua.table_from({b'main': b'Chango', b'sub': b'Utu Grip'})
    ws = _mk_spell(lua, 'Savage Blade', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')
    war_host[b'env'][b'precast'](ws)
    assert _latest_gear(war_host)[b'ear1'] == b'Moonshade Earring'
    war_host[b'env'][b'aftercast'](ws)

    # Warcry active -> +500 -> MaxTP.
    war_host[b'buffactive'][68] = True
    war_host[b'env'][b'precast'](ws)
    assert _latest_gear(war_host)[b'ear1'] == b'Thrud Earring'
    war_host[b'env'][b'aftercast'](ws)
    _clear_lua_table(war_host[b'buffactive'])

    # Fencer (1H + shield on WAR -> +450 -> 2750 >= 2750 -> MaxTP); dual-wield offhand -> no Fencer.
    war_host[b'player'][b'equipment'] = lua.table_from({b'main': b'Naegling', b'sub': b'Blurred Shield +1'})
    war_host[b'env'][b'precast'](ws)
    assert _latest_gear(war_host)[b'ear1'] == b'Thrud Earring'
    war_host[b'env'][b'aftercast'](ws)

    war_host[b'player'][b'equipment'] = lua.table_from({b'main': b'Naegling', b'sub': b'Gleti Knife'})
    war_host[b'env'][b'precast'](ws)
    assert _latest_gear(war_host)[b'ear1'] == b'Moonshade Earring'
    war_host[b'env'][b'aftercast'](ws)

    # SAM with Sekkanoki (+1000) at 1800 TP -> 2800 >= 2750 -> MaxTP.
    sam_host = _wave1_host(lua, 'SAM', {
        ('idle',): {'head': 'SamIdleHead'},
        ('precast', 'WS'): {'ear1': 'Moonshade Earring', 'ear2': 'Ishvara Earring'},
        ('overlay', 'MaxTP'): {'ear1': 'Thrud Earring'},
    })
    sam_host[b'player'][b'tp'] = 1800
    sam_host[b'env'][b'precast'](ws)
    assert _latest_gear(sam_host)[b'ear1'] == b'Moonshade Earring'
    sam_host[b'env'][b'aftercast'](ws)

    sam_host[b'buffactive'][408] = True
    sam_host[b'env'][b'precast'](ws)
    assert _latest_gear(sam_host)[b'ear1'] == b'Thrud Earring'
    sam_host[b'env'][b'aftercast'](ws)


def test_all_jobs_dw_tier_auto_buff_haste_fallback(lua):
    host = _wave1_host(lua, 'RDM', {
        ('idle',): {'head': 'RdmIdleHead'},
        ('engaged',): {'head': 'EngHead', 'body': 'EngBody'},
        ('engaged', 'DW', 'DWCap'): {'body': 'DwCapBody'},
        ('engaged', 'DW', 'DW35'): {'body': 'Dw35Body'},
        ('engaged', 'DW', 'DW30'): {'body': 'Dw30Body'},
        ('engaged', 'DW', 'DW15'): {'body': 'Dw15Body'},
    }, sub_job='NIN', sub_job_id=13)
    env = host[b'env']
    host[b'player'][b'status'] = b'Engaged'
    env[b'self_command'](b'ps mode dwtier Auto')

    # No haste buffs (/NIN 25% trait) -> needs ~48% DW -> DWCap.
    assert _latest_gear(host)[b'body'] == b'DwCapBody'

    # Haste (30%) -> needs ~31% DW -> DW35.
    host[b'buffactive'][33] = True
    env[b'buff_change'](b'Haste', True)
    assert _latest_gear(host)[b'body'] == b'Dw35Body'

    # Haste + March (capped 43.75%) -> needs 11% DW -> DW15.
    host[b'buffactive'][214] = True
    env[b'buff_change'](b'March', True)
    assert _latest_gear(host)[b'body'] == b'Dw15Body'

    # Embrava (25%) + Mighty Guard (15%) -> 40% magic haste -> needs ~18% DW -> DW30.
    _clear_lua_table(host[b'buffactive'])
    host[b'buffactive'][228] = True
    host[b'buffactive'][604] = True
    env[b'buff_change'](b'Mighty Guard', True)
    assert _latest_gear(host)[b'body'] == b'Dw30Body'


def test_all_jobs_fotia_overlay_on_physical_ws_only(lua):
    host = _wave1_host(lua, 'RDM', {
        ('idle',): {'head': 'RdmIdleHead'},
        ('precast', 'WS'): {'head': 'WsHead', 'neck': 'WsNeck', 'waist': 'WsWaist'},
        ('overlay', 'Fotia'): {'neck': 'Fotia Gorget', 'waist': 'Fotia Belt'},
    })
    env = host[b'env']

    phys = _mk_spell(lua, 'Savage Blade', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')
    env[b'precast'](phys)
    assert (b'overlay', b'Fotia') in _last_paths(host)
    assert _latest_gear(host)[b'neck'] == b'Fotia Gorget'
    assert _latest_gear(host)[b'waist'] == b'Fotia Belt'
    env[b'aftercast'](phys)

    mag = _mk_spell(lua, 'Sanguine Blade', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')
    env[b'precast'](mag)
    assert (b'overlay', b'Fotia') not in _last_paths(host)
    assert _latest_gear(host)[b'neck'] == b'WsNeck'
    env[b'aftercast'](mag)


def test_all_jobs_ps_unpack_setting_and_command(lua):
    sets = {('idle',): {'head': 'RdmIdleHead'}}
    host_off = _wave1_host(lua, 'RDM', sets)
    host_off[b'env'][b'self_command'](b'ps unpack Toolbag (Shihe)')
    assert not any(b'/item' in cmd for cmd in host_off[b'sent'].values())

    on_settings = "return {schema=1, kind='settings', shared={features={unpack={enabled=true}}}, jobs={}}"
    host_on = _wave1_host(lua, 'RDM', sets, settings_lua=on_settings)
    host_on[b'env'][b'self_command'](b'ps unpack Toolbag (Shihe)')
    assert any(b'input /item "Toolbag (Shihe)" <me>' == cmd for cmd in host_on[b'sent'].values())


def test_blm_death_mode_idle_and_single_auto_reset(lua):
    host = _wave1_host(lua, 'BLM', {
        ('idle',): {'head': 'BlmIdleHead', 'body': 'BlmIdleBody'},
        ('idle', 'Death'): {'head': 'BlmDeathIdleHead', 'body': 'BlmDeathIdleBody'},
        ('idle', 'LatentRefresh'): {'body': 'BlmLatentRefBody'},
        ('precast', 'FC', 'Death'): {'head': 'BlmDeathFcHead'},
        ('midcast', 'Death'): {'head': 'BlmDeathMidHead'},
    })
    env = host[b'env']
    host[b'player'][b'mpp'] = 20

    # DeathMode = Single -> idle uses idle.Death and skips LatentRefresh.
    env[b'self_command'](b'ps mode deathmode Single')
    assert (b'idle', b'Death') in _last_paths(host)
    assert (b'idle', b'LatentRefresh') not in _last_paths(host)
    assert _latest_gear(host)[b'head'] == b'BlmDeathIdleHead'

    # Interrupted Death does NOT reset DeathMode = Single.
    death_int = _mk_spell(lua, 'Death', skill='Dark Magic', interrupted=True)
    env[b'precast'](death_int)
    env[b'aftercast'](death_int)
    assert (b'idle', b'Death') in _last_paths(host)

    # Completed Death resets DeathMode = Single -> Off and restores normal idle.
    death = _mk_spell(lua, 'Death', skill='Dark Magic')
    env[b'precast'](death)
    env[b'midcast'](death)
    env[b'aftercast'](death)
    assert (b'idle', b'Death') not in _last_paths(host)
    assert _latest_gear(host)[b'head'] == b'BlmIdleHead'

    # DeathMode = Lock stays locked after Death completes.
    env[b'self_command'](b'ps mode deathmode Lock')
    assert (b'idle', b'Death') in _last_paths(host)
    env[b'precast'](death)
    env[b'midcast'](death)
    env[b'aftercast'](death)
    assert (b'idle', b'Death') in _last_paths(host)


def test_blm_mana_wall_held_across_precast_cure_enhancing_and_hold_setting(lua):
    sets = {
        ('idle',): {'head': 'BlmIdleHead', 'feet': 'BlmIdleFeet'},
        ('precast', 'FC'): {'head': 'BlmFcHead', 'feet': 'BlmFcFeet'},
        ('precast', 'FC', 'Elemental'): {'head': 'BlmElFcHead', 'feet': 'BlmElFcFeet'},
        ('precast', 'WS', 'Myrkr'): {'head': 'MyrkrHead', 'feet': 'MyrkrFeet'},
        ('precast', 'JA', 'Cascade'): {'head': 'CascHead', 'feet': 'CascFeet'},
        ('midcast', 'Cure'): {'head': 'CureHead', 'feet': 'CureFeet'},
        ('midcast', 'Stoneskin'): {'head': 'SsHead', 'feet': 'SsFeet'},
        ('midcast', 'Aquaveil'): {'head': 'AqHead', 'feet': 'AqFeet'},
        ('midcast', 'Enhancing'): {'head': 'EnhHead', 'feet': 'EnhFeet'},
        ('buff', 'Mana Wall'): {'feet': 'Wicce Sabots +3', 'back': 'Taranus Cape'},
    }
    host = _wave1_host(lua, 'BLM', sets)
    env = host[b'env']
    host[b'buffactive'][437] = True  # Mana Wall

    for phase, name, skill in [
        (b'precast', 'Fire V', 'Elemental Magic'),
        (b'precast', 'Cure IV', 'Healing Magic'),
        (b'midcast', 'Cure IV', 'Healing Magic'),
        (b'midcast', 'Stoneskin', 'Enhancing Magic'),
        (b'midcast', 'Aquaveil', 'Enhancing Magic'),
        (b'midcast', 'Blink', 'Enhancing Magic'),
    ]:
        sp = _mk_spell(lua, name, skill=skill)
        env[phase](sp)
        assert (b'buff', b'Mana Wall') in _last_paths(host), (phase, name)
        assert _latest_gear(host)[b'feet'] == b'Wicce Sabots +3', (phase, name)
        env[b'aftercast'](sp)

    # Default mana_wall_hold = false: WS/JA precast doesn't force buff.Mana Wall.
    myrkr = _mk_spell(lua, 'Myrkr', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')
    env[b'precast'](myrkr)
    assert (b'buff', b'Mana Wall') not in _last_paths(host)
    env[b'aftercast'](myrkr)

    # mana_wall_hold = true: WS and JA precast hold buff.Mana Wall too.
    hold_settings = "return {schema=1, kind='settings', shared={}, jobs={BLM={features={blm={mana_wall_hold=true}}}}}"
    host_hold = _wave1_host(lua, 'BLM', sets, settings_lua=hold_settings)
    host_hold[b'buffactive'][437] = True
    host_hold[b'env'][b'precast'](myrkr)
    assert (b'buff', b'Mana Wall') in _last_paths(host_hold)
    assert _latest_gear(host_hold)[b'feet'] == b'Wicce Sabots +3'
    host_hold[b'env'][b'aftercast'](myrkr)


def test_blm_seidr_mpp_and_quick_magic(lua):
    sets = {
        ('idle',): {'head': 'BlmIdleHead'},
        ('precast', 'FC'): {'head': 'BlmFcHead', 'back': 'BlmFcBack'},
        ('precast', 'FC', 'QuickMagic'): {'back': 'BlmQmBack'},
        ('midcast', 'Elemental'): {'head': 'BlmNukeHead', 'body': 'BlmNukeBody'},
        ('midcast', 'Elemental', 'Seidr'): {'body': 'Seidr Cotehardie'},
    }
    seidr_settings = "return {schema=1, kind='settings', shared={}, jobs={BLM={features={blm={seidr_mpp=50}}}}}"
    host = _wave1_host(lua, 'BLM', sets, settings_lua=seidr_settings)
    env = host[b'env']

    # Seidr body below threshold, not above threshold, not in DeathMode.
    fire = _mk_spell(lua, 'Fire V', skill='Elemental Magic')
    host[b'player'][b'mpp'] = 45
    env[b'midcast'](fire)
    assert (b'midcast', b'Elemental', b'Seidr') in _last_paths(host)
    assert _latest_gear(host)[b'body'] == b'Seidr Cotehardie'
    env[b'aftercast'](fire)

    host[b'player'][b'mpp'] = 70
    env[b'midcast'](fire)
    assert (b'midcast', b'Elemental', b'Seidr') not in _last_paths(host)
    assert _latest_gear(host)[b'body'] == b'BlmNukeBody'
    env[b'aftercast'](fire)

    # Quick Magic on non-burst utility casts, never on Elemental or Burst=On.
    sp = _mk_spell(lua, 'Raise', skill='Healing Magic')
    env[b'precast'](sp)
    assert (b'precast', b'FC', b'QuickMagic') in _last_paths(host)
    assert _latest_gear(host)[b'back'] == b'BlmQmBack'
    env[b'aftercast'](sp)

    env[b'self_command'](b'ps mode burst On')
    env[b'precast'](sp)
    assert (b'precast', b'FC', b'QuickMagic') not in _last_paths(host)
    env[b'aftercast'](sp)


def test_whm_quick_status_removal_skips_erase_and_divine_caress(lua):
    host = _wave1_host(lua, 'WHM', {
        ('idle',): {'head': 'WhmIdleHead'},
        ('precast', 'FC', 'StatusRemoval'): {'head': 'SrFcHead', 'back': 'SrFcBack'},
        ('precast', 'FC', 'QuickStatusRemoval'): {'back': 'QmSrBack'},
    })
    env = host[b'env']

    for name in ('Paralyna', 'Silena', 'Poisona', 'Blindna', 'Stona', 'Viruna'):
        sp = _mk_spell(lua, name, skill='Healing Magic')
        env[b'precast'](sp)
        assert (b'precast', b'FC', b'QuickStatusRemoval') in _last_paths(host), name
        assert _latest_gear(host)[b'back'] == b'QmSrBack', name
        env[b'aftercast'](sp)

    # Skipped on Erase.
    erase = _mk_spell(lua, 'Erase', skill='Enhancing Magic')
    env[b'precast'](erase)
    assert (b'precast', b'FC', b'QuickStatusRemoval') not in _last_paths(host)
    env[b'aftercast'](erase)

    # Skipped while Divine Caress (453) is active.
    host[b'buffactive'][453] = True
    para = _mk_spell(lua, 'Paralyna', skill='Healing Magic')
    env[b'precast'](para)
    assert (b'precast', b'FC', b'QuickStatusRemoval') not in _last_paths(host)
    assert _latest_gear(host)[b'back'] == b'SrFcBack'
    env[b'aftercast'](para)


def test_whm_cure_mode_melee_holds_weapons_while_idle_and_engaged_dw(lua):
    host = _wave1_host(lua, 'WHM', {
        ('idle',): {'main': 'RefreshStaff', 'head': 'WhmIdleHead'},
        ('engaged',): {'head': 'WhmEngHead', 'body': 'WhmEngBody'},
        ('engaged', 'DW'): {'ear1': 'Suppanomimi'},
        ('midcast', 'Cure'): {'main': 'CureClub', 'body': 'CureBody'},
    }, sub_job='NIN', sub_job_id=13)
    env = host[b'env']

    # Normal CureMode while idle swaps weapons normally.
    cure = _mk_spell(lua, 'Cure IV', skill='Healing Magic')
    env[b'midcast'](cure)
    assert _latest_gear(host)[b'main'] == b'CureClub'
    env[b'aftercast'](cure)
    assert _latest_gear(host)[b'main'] == b'RefreshStaff'

    # CureMode = Melee keeps weapons locked on Cure and Idle even while idle.
    env[b'self_command'](b'ps mode curemode Melee')
    assert b'main' not in _latest_gear(host)
    env[b'midcast'](cure)
    assert b'main' not in _latest_gear(host)
    assert _latest_gear(host)[b'body'] == b'CureBody'
    env[b'aftercast'](cure)
    assert b'main' not in _latest_gear(host)

    # Engaged on /NIN lays engaged.DW over engaged; on /SCH it does not.
    host[b'player'][b'status'] = b'Engaged'
    env[b'status_change'](b'Engaged')
    assert _last_paths(host) == [(b'engaged',), (b'engaged', b'DW')]
    assert _latest_gear(host)[b'ear1'] == b'Suppanomimi'

    host[b'player'][b'sub_job'], host[b'player'][b'sub_job_id'] = b'SCH', 20
    env[b'sub_job_change']()
    assert _last_paths(host) == [(b'engaged',)]
    assert b'ear1' not in _latest_gear(host)


def test_whm_paralyna_no_swap_and_devotion_min_hpp(lua):
    sets = {
        ('idle',): {'head': 'WhmIdleHead'},
        ('precast', 'FC', 'StatusRemoval'): {'head': 'SrFcHead'},
        ('midcast', 'StatusRemoval'): {'head': 'SrMidHead'},
        ('precast', 'JA', 'Devotion'): {'head': 'DevHead'},
    }
    on_settings = (
        "return {schema=1, kind='settings', shared={}, "
        "jobs={WHM={features={whm={paralyna_no_swap=true, devotion_min_hpp=50}}}}}"
    )
    host = _wave1_host(lua, 'WHM', sets, settings_lua=on_settings)
    env = host[b'env']

    # While paralyzed (buff 4), Paralyna suppresses gear swaps on precast and midcast.
    host[b'buffactive'][4] = True
    para = _mk_spell(lua, 'Paralyna', skill='Healing Magic')
    before_swaps = len(host[b'equipped'])
    env[b'precast'](para)
    env[b'midcast'](para)
    assert len(host[b'equipped']) == before_swaps
    env[b'aftercast'](para)

    # Without paralysis, Paralyna swaps normally.
    _clear_lua_table(host[b'buffactive'])
    env[b'precast'](para)
    assert len(host[b'equipped']) > before_swaps
    env[b'aftercast'](para)

    # Devotion below 50% HP is cancelled; at or above 50% HP is allowed.
    dev = _mk_spell(lua, 'Devotion', action_type='Ability', type='JobAbility', prefix='/jobability')
    host[b'player'][b'hpp'] = 40
    env[b'precast'](dev)
    assert host[b'cancel_state'][b'count'] == 1

    host[b'player'][b'hpp'] = 60
    env[b'precast'](dev)
    assert host[b'cancel_state'][b'count'] == 1
    assert _latest_gear(host)[b'head'] == b'DevHead'
    env[b'aftercast'](dev)


def test_tier1_lookup_item_caches_hits_and_misses_across_weapon_skills(lua):
    host = _wave1_host(lua, 'RDM', {
        ('idle',): {'head': 'IdleHead'},
        ('precast', 'WS'): {'head': 'WsHead', 'ear1': 'Moonshade Earring'},
        ('overlay', 'MaxTP'): {'ear1': 'Ishvara Earring'},
    })
    env = host[b'env']
    host[b'player'][b'sub_job'] = b'WAR'
    env[b'sub_job_change'](b'WAR', b'NIN')
    host[b'player'][b'tp'] = 2600
    counts = lua.eval("""
        function(res_items)
            local c = {scans = 0}
            local function wrap(data)
                return setmetatable({}, {
                    __index = function(_, k)
                        if k == 'en' then c.scans = c.scans + 1 end
                        return data[k]
                    end
                })
            end
            res_items[9001] = wrap({id=9001, en='Naegling', skill=3, category='Weapon'})
            res_items[9002] = wrap({id=9002, en='Blurred Shield +1', shield_size=2, category='Armor'})
            return c
        end
    """)(env[b'gearswap'][b'res'][b'items'])

    ws = _mk_spell(lua, 'Savage Blade', action_type='WeaponSkill')
    # Hit case: two weapon skills in a row scan res.items once per name.
    host[b'player'][b'equipment'] = lua.table_from({b'main': b'Naegling', b'sub': b'Blurred Shield +1'})
    env[b'precast'](ws)
    assert _latest_gear(host).get(b'ear1') == b'Ishvara Earring'
    env[b'aftercast'](ws)
    scans_after_first = counts[b'scans']
    assert scans_after_first > 0

    env[b'precast'](ws)
    assert _latest_gear(host).get(b'ear1') == b'Ishvara Earring'
    env[b'aftercast'](ws)
    assert counts[b'scans'] == scans_after_first

    # Miss case: unknown names are also cached so a second WS does not rescan.
    host[b'player'][b'equipment'] = lua.table_from({b'main': b'Missing Blade', b'sub': b'Missing Shield'})
    env[b'precast'](ws)
    env[b'aftercast'](ws)
    scans_after_miss = counts[b'scans']
    assert scans_after_miss > scans_after_first

    env[b'precast'](ws)
    env[b'aftercast'](ws)
    assert counts[b'scans'] == scans_after_miss


def test_blu_fast_recast_secondary_stats_stun_accuracy_and_engaged_dw(lua):
    host = _wave1_host(lua, 'BLU', {
        ('idle',): {'head': 'BluIdleHead'},
        ('engaged',): {'head': 'BluEngHead', 'ear1': 'BaseEar'},
        ('engaged', 'DW'): {'ear1': 'DwEar', 'body': 'DwBody'},
        ('engaged', 'DW', 'DW30'): {'body': 'Dw30Body'},
        ('midcast', 'BlueMagic', 'MagicAccuracy'): {'head': 'MaccHead'},
        ('midcast', 'BlueMagic', 'FastRecast'): {'legs': 'FastRecastLegs'},
        ('midcast', 'BlueMagic', 'Physical'): {'head': 'PhysBase'},
        ('midcast', 'BlueMagic', 'Physical', 'INT'): {'head': 'PhysInt'},
        ('midcast', 'BlueMagic', 'Physical', 'MND'): {'head': 'PhysMnd'},
        ('midcast', 'BlueMagic', 'Physical', 'CHR'): {'head': 'PhysChr'},
        ('midcast', 'BlueMagic', 'Physical', 'HP'): {'head': 'PhysHp'},
        ('midcast', 'BlueMagic', 'Magical'): {'head': 'MagBase'},
        ('midcast', 'BlueMagic', 'Magical', 'MND'): {'head': 'MagMnd'},
        ('midcast', 'BlueMagic', 'Magical', 'CHR'): {'head': 'MagChr'},
        ('midcast', 'BlueMagic', 'Magical', 'VIT'): {'head': 'MagVit'},
        ('midcast', 'BlueMagic', 'Magical', 'DEX'): {'head': 'MagDex'},
        ('midcast', 'BlueMagic', 'Stun'): {'head': 'StunBase', 'neck': 'StunNeck'},
        ('midcast', 'BlueMagic', 'Stun', 'Accuracy'): {'head': 'StunAcc'},
    })
    env = host[b'env']

    # FastRecast overlays MagicAccuracy for Feather Tickle, Reaving Wind, Osmosis.
    for spell_name in ('Feather Tickle', 'Reaving Wind', 'Osmosis'):
        sp = _mk_spell(lua, spell_name, skill='Blue Magic', type='BlueMagic')
        env[b'midcast'](sp)
        gear = _latest_gear(host)
        assert gear[b'head'] == b'MaccHead'
        assert gear[b'legs'] == b'FastRecastLegs'
        env[b'aftercast'](sp)

    # Secondary Physical stat sets.
    for spell_name, expected in (
        ('Mandibular Bite', b'PhysInt'),
        ('Ram Charge', b'PhysMnd'),
        ('Bludgeon', b'PhysChr'),
        ('Final Sting', b'PhysHp'),
    ):
        sp = _mk_spell(lua, spell_name, skill='Blue Magic', type='BlueMagic')
        env[b'midcast'](sp)
        assert _latest_gear(host)[b'head'] == expected
        env[b'aftercast'](sp)

    # Secondary Magical stat sets.
    for spell_name, expected in (
        ('Mind Blast', b'MagMnd'),
        ('Mysterious Light', b'MagChr'),
        ('Thermal Pulse', b'MagVit'),
        ('Charged Whisker', b'MagDex'),
    ):
        sp = _mk_spell(lua, spell_name, skill='Blue Magic', type='BlueMagic')
        env[b'midcast'](sp)
        assert _latest_gear(host)[b'head'] == expected
        env[b'aftercast'](sp)

    # Stun.Accuracy overlays Stun in Casting = Accuracy mode.
    stun = _mk_spell(lua, 'Frypan', skill='Blue Magic', type='BlueMagic')
    env[b'midcast'](stun)
    assert _latest_gear(host)[b'head'] == b'StunBase'
    env[b'aftercast'](stun)

    env[b'self_command'](b'ps mode Casting Accuracy')
    env[b'midcast'](stun)
    assert _latest_gear(host)[b'head'] == b'StunAcc'
    assert _latest_gear(host)[b'neck'] == b'StunNeck'
    env[b'aftercast'](stun)

    # engaged.DW on /NIN, and alongside DWTier = DW30.
    host[b'player'][b'sub_job'] = b'NIN'
    env[b'sub_job_change'](b'NIN', b'WAR')
    host[b'player'][b'status'] = b'Engaged'
    env[b'status_change'](b'Engaged', b'Idle')
    assert _latest_gear(host)[b'ear1'] == b'DwEar'
    assert _latest_gear(host)[b'body'] == b'DwBody'

    env[b'self_command'](b'ps mode DWTier DW30')
    assert _latest_gear(host)[b'ear1'] == b'DwEar'
    assert _latest_gear(host)[b'body'] == b'Dw30Body'

    # Native BLU DW trait (trait 18) on /WAR also activates engaged.DW.
    env[b'self_command'](b'ps mode DWTier Manual')
    host[b'player'][b'sub_job'] = b'WAR'
    env[b'sub_job_change'](b'WAR', b'NIN')
    env[b'windower'][b'ffxi'][b'get_abilities'] = lua.eval('function() return {job_traits = {18}} end')
    env[b'status_change'](b'Engaged', b'Idle')
    assert _latest_gear(host)[b'ear1'] == b'DwEar'


def test_blu_replace_stoneskin_and_crowd_control_timers(lua):
    sets = {
        ('idle',): {'head': 'BluIdleHead'},
        ('midcast', 'BlueMagic', 'Skill'): {'head': 'SkillHead'},
        ('midcast', 'BlueMagic', 'MagicAccuracy'): {'head': 'MaccHead'},
        ('midcast', 'BlueMagic', 'Magical', 'Earth'): {'head': 'EarthHead'},
    }
    # Defaults: both off.
    off_host = _wave1_host(lua, 'BLU', sets)
    off_packets = lua.table()
    off_host[b'env'][b'windower'][b'packets'][b'inject_outgoing'] = lua.eval(
        b'function(out) return function(id,data) out[#out+1]={id,data} end end'
    )(off_packets)
    off_host[b'buffactive'][37] = True
    dh = _mk_spell(lua, 'Diamondhide', skill='Blue Magic', type='BlueMagic')
    off_host[b'env'][b'midcast'](dh)
    assert len(list(off_packets.values())) == 0
    off_host[b'env'][b'aftercast'](dh)

    target_mob = lua.table_from({b'name': b'Apex Crab'})
    df = _mk_spell(lua, 'Dream Flower', skill='Blue Magic', type='BlueMagic', target=target_mob)
    off_host[b'env'][b'midcast'](df)
    off_host[b'env'][b'aftercast'](df)
    assert not any(b'timers c' in cmd for cmd in off_host[b'sent'].values())

    # Enabled: Stoneskin cancelled on Diamondhide and Magic Barrier; CC timers sent on aftercast.
    on_settings = (
        "return {schema=1, kind='settings', shared={}, "
        "jobs={BLU={features={blu={replace_stoneskin=true, crowd_control_timers=true}}}}}"
    )
    host = _wave1_host(lua, 'BLU', sets, settings_lua=on_settings)
    env = host[b'env']
    packets = lua.table()
    env[b'windower'][b'packets'][b'inject_outgoing'] = lua.eval(
        b'function(out) return function(id,data) out[#out+1]={id,data} end end'
    )(packets)
    host[b'buffactive'][37] = True
    env[b'midcast'](dh)
    assert len(list(packets.values())) == 1
    env[b'aftercast'](dh)

    mb = _mk_spell(lua, 'Magic Barrier', skill='Blue Magic', type='BlueMagic')
    env[b'midcast'](mb)
    assert len(list(packets.values())) == 2
    env[b'aftercast'](mb)

    for spell_name in ('Dream Flower', 'Soporific', 'Sheep Song', 'Yawn', 'Entomb'):
        sp = _mk_spell(lua, spell_name, skill='Blue Magic', type='BlueMagic', target=target_mob)
        env[b'midcast'](sp)
        env[b'aftercast'](sp)
    timer_cmds = [cmd for cmd in host[b'sent'].values() if b'timers c' in cmd]
    assert len(timer_cmds) == 5
    assert any(b'Dream Flower [Apex Crab]' in cmd for cmd in timer_cmds)
    assert any(b'Entomb [Apex Crab]' in cmd for cmd in timer_cmds)

    # Interrupted cast sends no timer.
    interrupted = _mk_spell(lua, 'Sheep Song', skill='Blue Magic', type='BlueMagic',
                            target=target_mob, interrupted=True)
    env[b'aftercast'](interrupted)
    assert len([cmd for cmd in host[b'sent'].values() if b'timers c' in cmd]) == 5


BLU_SPELLSET_MACROS = (
    "return {schema=1, kind='settings', shared={controls=true, features={macros={enabled=false}}}, "
    "jobs={BLU={features={blu={spellset_macros={aoe={book=5, set=3}}}}}}}"
)


@pytest.mark.parametrize(('message', 'mapped'), [
    (b'AzureSets: aoe has been equipped.', True),
    (b'\x1e\xcfAzureSets:\x1e\x01 AOE was already equipped.\x1e\x01', True),
    (b'AzureSets: unmapped has been equipped.', False),
    (b'AzureSets: Starting to set aoe.', False),
])
def test_blu_spellset_macros_on_azuresets_confirmation(lua, message, mapped):
    host = _wave1_host(lua, 'BLU', {('idle',): {'head': 'BluIdleHead'}},
                       settings_lua=BLU_SPELLSET_MACROS)
    sent = host[b'sent']
    before = len(sent)
    host[b'events'][b'incoming text'](message)
    host[b'events'][b'prerender']()
    host[b'set_time'](4)
    host[b'events'][b'prerender']()
    expected = [b'input /macro book 5', b'input /macro set 3'] if mapped else []
    assert list(sent.values())[before:] == expected


def test_spellset_macro_observer_is_blu_only(lua):
    host = _wave1_host(lua, 'RDM', {('idle',): {'head': 'IdleHead'}},
                       settings_lua=BLU_SPELLSET_MACROS)
    assert host[b'events'][b'incoming text'] is None


def test_blu_spellset_macros_switch_once_on_g13_load(lua):
    controls_lua = """
        return {
            schema = 1, kind = 'controls',
            shared = {
                M1 = {
                    [1] = {command = 'addon', args = {'azuresets.load', 'aoe'}, label = 'AoE Set'},
                },
            },
        }
    """
    host = _wave1_host(lua, 'BLU', {('idle',): {'head': 'BluIdleHead'}},
                       settings_lua=BLU_SPELLSET_MACROS, controls_lua=controls_lua)
    sent = host[b'sent']
    before = len(sent)
    tick = host[b'events'][b'prerender']

    host[b'env'][b'self_command'](b'ps key M1 1')
    tick()
    host[b'set_time'](3)
    tick()
    assert list(sent.values())[before:] == [b'lua c azuresets set aoe']

    host[b'events'][b'incoming text'](b'AzureSets: aoe has been equipped.')
    tick()
    host[b'set_time'](6)
    tick()
    assert list(sent.values())[before:] == [
        b'lua c azuresets set aoe', b'input /macro book 5', b'input /macro set 3',
    ]


def test_brd_sird_mode_and_battle_mode_engaged_weapons(lua):
    host = _wave1_host(lua, 'BRD', {
        ('idle',): {'head': 'BrdIdleHead'},
        ('engaged',): {'main': 'Naegling', 'sub': 'Centovente', 'head': 'BrdEngHead'},
        ('midcast', 'Song', 'Duration'): {
            'main': 'Carnwenhan', 'sub': 'Kali', 'range': 'Gjallarhorn', 'head': 'DurHead', 'body': 'DurBody',
        },
        ('midcast', 'SIRD'): {'body': 'SirdBody', 'legs': 'SirdLegs'},
    })
    env = host[b'env']
    song = _mk_spell(lua, 'Victory March', skill='Singing', type='BardSong')

    # SIRD mode Off by default: DurBody equipped; SIRD mode On: midcast.SIRD lays over song set.
    env[b'midcast'](song)
    assert _latest_gear(host)[b'head'] == b'DurHead'
    assert _latest_gear(host)[b'body'] == b'DurBody'
    env[b'aftercast'](song)

    env[b'self_command'](b'ps mode SIRD On')
    env[b'midcast'](song)
    assert _latest_gear(host)[b'head'] == b'DurHead'
    assert _latest_gear(host)[b'body'] == b'SirdBody'
    assert _latest_gear(host)[b'legs'] == b'SirdLegs'
    env[b'aftercast'](song)

    # While engaged in BattleMode = PreserveTP (default), main/sub do not swap, range instrument still equips.
    host[b'player'][b'status'] = b'Engaged'
    env[b'status_change'](b'Engaged', b'Idle')
    env[b'midcast'](song)
    gear = _latest_gear(host)
    assert b'main' not in gear
    assert b'sub' not in gear
    assert gear[b'range'] == b'Gjallarhorn'
    env[b'aftercast'](song)

    # BattleMode = Normal allows song-duration weapons to swap in while engaged.
    env[b'self_command'](b'ps mode BattleMode Normal')
    env[b'midcast'](song)
    gear = _latest_gear(host)
    assert gear[b'main'] == b'Carnwenhan'
    assert gear[b'sub'] == b'Kali'
    env[b'aftercast'](song)


def test_brd_auto_pianissimo_precast_intercept(lua):
    sets = {
        ('idle',): {'head': 'BrdIdleHead'},
        ('precast', 'FC', 'Song'): {'head': 'SongFc'},
        ('midcast', 'Song', 'Duration'): {'head': 'SongMid'},
    }
    party_target = lua.table_from({b'name': b'Tank', b'type': b'PLAYER', b'in_party': True})
    self_target = lua.table_from({b'name': b'Tester', b'type': b'SELF', b'in_party': True})
    ballad = _mk_spell(lua, "Mage's Ballad III", skill='Singing', type='BardSong', target=party_target)
    self_ballad = _mk_spell(lua, "Mage's Ballad III", skill='Singing', type='BardSong', target=self_target)
    lullaby = _mk_spell(lua, 'Foe Lullaby II', skill='Singing', type='BardSong',
                        target=lua.table_from({b'name': b'Apex Crab', b'type': b'MONSTER'}))

    # Default off: no cancel, no Pianissimo command.
    off_host = _wave1_host(lua, 'BRD', sets)
    off_host[b'env'][b'precast'](ballad)
    assert off_host[b'cancel_state'][b'count'] == 0
    assert not any(b'Pianissimo' in cmd for cmd in off_host[b'sent'].values())

    # Enabled: cancels buff song on party member, uses Pianissimo, then re-sings.
    on_settings = (
        "return {schema=1, kind='settings', shared={}, "
        "jobs={BRD={features={brd={auto_pianissimo=true}}}}}"
    )
    host = _wave1_host(lua, 'BRD', sets, settings_lua=on_settings)
    env = host[b'env']
    recasts = lua.table_from({112: 0})
    env[b'windower'][b'ffxi'][b'get_ability_recasts'] = lua.eval('function(r) return function() return r end end')(recasts)

    env[b'precast'](ballad)
    assert host[b'cancel_state'][b'count'] == 1
    sent = list(host[b'sent'].values())
    assert any(b'/ja "Pianissimo" <me>' in cmd and b'/ma "Mage\'s Ballad III" Tank' in cmd for cmd in sent)

    # Self-target, debuff song, or Pianissimo already up -> no cancel.
    env[b'precast'](self_ballad)
    env[b'precast'](lullaby)
    host[b'buffactive'][409] = True
    env[b'precast'](ballad)
    assert host[b'cancel_state'][b'count'] == 1
    _clear_lua_table(host[b'buffactive'])

    # Amnesia -> no cancel.
    host[b'buffactive'][16] = True
    env[b'precast'](ballad)
    assert host[b'cancel_state'][b'count'] == 1
    _clear_lua_table(host[b'buffactive'])

    # Pianissimo on recast -> no cancel.
    recasts[112] = 5
    env[b'precast'](ballad)
    assert host[b'cancel_state'][b'count'] == 1


def test_brd_song_timers_counts_troubadour_soul_voice_marcato_and_instrument(lua):
    sets = {
        ('idle',): {'head': 'BrdIdleHead'},
        ('midcast', 'Song', 'Duration'): {'head': 'DurHead'},
    }
    song = _mk_spell(lua, 'Victory March', skill='Singing', type='BardSong',
                     target=lua.table_from({b'name': b'Tester', b'type': b'SELF'}))

    # Default off: no timers sent.
    off_host = _wave1_host(lua, 'BRD', sets)
    off_host[b'env'][b'midcast'](song)
    off_host[b'env'][b'aftercast'](song)
    assert not any(b'timers c' in cmd for cmd in off_host[b'sent'].values())

    on_settings = (
        "return {schema=1, kind='settings', shared={}, "
        "jobs={BRD={features={brd={song_timers=true}}}}}"
    )
    host = _wave1_host(lua, 'BRD', sets, settings_lua=on_settings)
    env = host[b'env']

    # Gjallarhorn (+40% -> 168s) + Troubadour (x2 -> 336s) + Soul Voice + Marcato.
    host[b'player'][b'equipment'] = lua.table_from({b'range': b'Gjallarhorn'})
    host[b'buffactive'][348] = True  # Troubadour
    host[b'buffactive'][52] = True   # Soul Voice
    host[b'buffactive'][231] = True  # Marcato
    env[b'midcast'](song)
    env[b'aftercast'](song)
    cmds = [cmd for cmd in host[b'sent'].values() if b'timers c' in cmd]
    assert len(cmds) == 1
    assert b'336 down' in cmds[0]
    assert b'[SV]' in cmds[0]
    assert b'[Marcato]' in cmds[0]

    # Marsyas (+50% -> 180s) without Troubadour.
    _clear_lua_table(host[b'buffactive'])
    host[b'player'][b'equipment'] = lua.table_from({b'range': b'Marsyas'})
    hm = _mk_spell(lua, 'Honor March', skill='Singing', type='BardSong',
                   target=lua.table_from({b'name': b'Tester', b'type': b'SELF'}))
    env[b'midcast'](hm)
    env[b'aftercast'](hm)
    cmds = [cmd for cmd in host[b'sent'].values() if b'timers c' in cmd]
    assert len(cmds) == 2
    assert b'180 down' in cmds[1]


def test_geo_indi_idle_blaze_hold_and_locked_enfeebles(lua):
    sets = {
        ('idle',): {'head': 'GeoIdleHead', 'body': 'GeoIdleBody'},
        ('idle', 'Pet'): {'head': 'GeoPetHead', 'body': 'GeoPetBody'},
        ('idle', 'Indi'): {'legs': 'IndiLegs'},
        ('idle', 'Pet', 'Indi'): {'legs': 'PetIndiLegs'},
        ('buff', 'Blaze of Glory'): {'hands': 'Bagua Mitaines +3'},
        ('midcast', 'Enfeebling'): {'body': 'Cohort Cloak +1', 'head': 'EnfHead'},
        ('utility', 'LockedEnfeebles'): {'body': 'FallbackEnfBody', 'legs': 'FallbackEnfLegs'},
    }
    on_settings = (
        "return {schema=1, kind='settings', shared={}, "
        "jobs={GEO={features={geo={blaze_hold=true}}}}}"
    )
    host = _wave1_host(lua, 'GEO', sets, settings_lua=on_settings)
    env = host[b'env']

    # Colure Active (612) without Luopan -> idle.Indi lays over idle.
    host[b'buffactive'][612] = True
    env[b'status_change'](b'Idle', b'Idle')
    assert _latest_gear(host)[b'head'] == b'GeoIdleHead'
    assert _latest_gear(host)[b'legs'] == b'IndiLegs'

    # Colure Active with Luopan -> idle.Pet.Indi lays over idle.Pet.
    env[b'pet'][b'isvalid'] = True
    env[b'status_change'](b'Idle', b'Idle')
    assert _latest_gear(host)[b'head'] == b'GeoPetHead'
    assert _latest_gear(host)[b'legs'] == b'PetIndiLegs'

    # Blaze of Glory (569) with blaze_hold=true holds Bagua Mitaines in idle until buff drops.
    env[b'pet'][b'isvalid'] = False
    host[b'buffactive'][569] = True
    env[b'status_change'](b'Idle', b'Idle')
    assert _latest_gear(host)[b'hands'] == b'Bagua Mitaines +3'
    host[b'buffactive'][569] = None
    env[b'status_change'](b'Idle', b'Idle')
    assert b'hands' not in _latest_gear(host)

    # LockedEnfeebles overlays Enfeebling when head slot is disabled.
    enf = _mk_spell(lua, 'Paralyze', skill='Enfeebling Magic')
    env[b'midcast'](enf)
    assert _latest_gear(host)[b'body'] == b'Cohort Cloak +1'
    env[b'aftercast'](enf)

    env[b'gearswap'][b'slot_map'] = lua.table_from({b'head': 4})
    env[b'gearswap'][b'disable_table'] = lua.table_from({4: True})
    env[b'midcast'](enf)
    assert _latest_gear(host)[b'body'] == b'FallbackEnfBody'
    assert _latest_gear(host)[b'legs'] == b'FallbackEnfLegs'
    env[b'aftercast'](enf)


def test_geo_entrust_self_guard_luopan_notice_and_engaged_dw(lua):
    sets = {
        ('idle',): {'head': 'GeoIdleHead'},
        ('engaged',): {'head': 'GeoEngHead', 'ear1': 'BaseEar'},
        ('engaged', 'DW'): {'ear1': 'DwEar'},
        ('midcast', 'Indicolure'): {'head': 'IndiHead'},
        ('midcast', 'Geomancy'): {'head': 'GeoHead'},
        ('precast', 'FC', 'Geomancy'): {'head': 'GeoFc'},
    }
    host = _wave1_host(lua, 'GEO', sets)
    env = host[b'env']

    # Default entrust_self_guard=true cancels self-targeted Indi- while Entrust (584) is active.
    host[b'buffactive'][584] = True
    self_indi = _mk_spell(lua, 'Indi-Haste', skill='Geomancy',
                          target=lua.table_from({b'name': b'Fictional', b'type': b'SELF'}))
    party_indi = _mk_spell(lua, 'Indi-Haste', skill='Geomancy',
                           target=lua.table_from({b'name': b'Tank', b'type': b'PLAYER'}))
    env[b'precast'](self_indi)
    assert host[b'cancel_state'][b'count'] == 1
    assert any(b'Entrust cannot target yourself' in m for m in host[b'messages'].values())

    # Party target is allowed.
    env[b'precast'](party_indi)
    assert host[b'cancel_state'][b'count'] == 1
    env[b'aftercast'](party_indi)
    host[b'buffactive'][584] = None

    # active_luopan_notice warns when Luopan is already out or > pet_max_distance (default 50).
    env[b'pet'][b'isvalid'] = True
    env[b'pet'][b'distance'] = 10
    geo_spell = _mk_spell(lua, 'Geo-Frailty', skill='Geomancy')
    env[b'precast'](geo_spell)
    assert any(b'Luopan is already active' in m for m in host[b'messages'].values())
    env[b'aftercast'](geo_spell)

    env[b'pet'][b'distance'] = 55
    env[b'precast'](geo_spell)
    assert any(b'55 yalms' in m for m in host[b'messages'].values())
    env[b'aftercast'](geo_spell)

    # engaged.DW on /NIN and /DNC, not /WHM.
    host[b'player'][b'status'] = b'Engaged'
    env[b'status_change'](b'Engaged', b'Idle')
    assert _latest_gear(host)[b'ear1'] == b'BaseEar'

    host[b'player'][b'sub_job'] = b'NIN'
    env[b'sub_job_change'](b'NIN', b'WHM')
    env[b'status_change'](b'Engaged', b'Idle')
    assert _latest_gear(host)[b'ear1'] == b'DwEar'

    host[b'player'][b'sub_job'] = b'DNC'
    env[b'sub_job_change'](b'DNC', b'NIN')
    env[b'status_change'](b'Engaged', b'Idle')
    assert _latest_gear(host)[b'ear1'] == b'DwEar'


def test_smn_physical_am3_and_astral_flow_overlays(lua):
    host = _wave1_host(lua, 'SMN', {
        ('idle',): {'head': 'SmnIdleHead'},
        ('pet_midcast', 'Physical'): {'head': 'PhysHead', 'body': 'PhysBody'},
        ('pet_midcast', 'Physical', 'AM3'): {'body': 'Am3Body'},
        ('pet_midcast', 'Magical'): {'head': 'MagHead', 'legs': 'MagLegs'},
        ('pet_midcast', 'Rage', 'AstralFlow'): {'legs': 'AfLegs'},
    })
    env = host[b'env']
    env[b'pet'][b'isvalid'] = True
    env[b'pet'][b'name'] = b'Ifrit'

    # Physical pact without Nirvana AM3 -> base Physical only.
    volt = _mk_spell(lua, 'Volt Strike', action_type='Ability', type='BloodPactRage')
    env[b'pet_midcast'](volt)
    assert _latest_gear(host)[b'body'] == b'PhysBody'
    env[b'pet_aftercast'](volt)

    # With Nirvana + Aftermath: Lv.3 (buff 272) -> Physical.AM3 overlays Physical.
    host[b'player'][b'equipment'] = lua.table_from({b'main': b'Nirvana'})
    host[b'buffactive'][272] = True
    env[b'pet_midcast'](volt)
    assert _latest_gear(host)[b'head'] == b'PhysHead'
    assert _latest_gear(host)[b'body'] == b'Am3Body'
    env[b'pet_aftercast'](volt)

    # Astral Flow pact (Inferno) -> Rage.AstralFlow overlays pet_midcast.
    inferno = _mk_spell(lua, 'Inferno', action_type='Ability', type='BloodPactRage')
    env[b'pet_midcast'](inferno)
    assert _latest_gear(host)[b'legs'] == b'AfLegs'
    env[b'pet_aftercast'](inferno)


def test_smn_lag_retry_reapplies_pet_midcast_once_while_pending(lua):
    sets = {
        ('idle',): {'head': 'SmnIdleHead'},
        ('pet_midcast', 'Physical'): {'head': 'PhysHead'},
    }
    volt = _mk_spell(lua, 'Volt Strike', action_type='Ability', type='BloodPactRage')

    # Default off: no retry command after 0.5s.
    off_host = _wave1_host(lua, 'SMN', sets)
    off_host[b'env'][b'pet_midcast'](volt)
    off_host[b'set_time'](0.6)
    off_host[b'events'][b'prerender']()
    assert not any(b'route-pet-retry' in cmd for cmd in off_host[b'sent'].values())
    off_host[b'env'][b'pet_aftercast'](volt)

    # Enabled: schedules one retry at +0.5s while pact is still pending.
    on_settings = (
        "return {schema=1, kind='settings', shared={}, "
        "jobs={SMN={features={smn={lag_retry=true}}}}}"
    )
    host = _wave1_host(lua, 'SMN', sets, settings_lua=on_settings)
    env = host[b'env']
    tick = host[b'events'][b'prerender']

    env[b'pet_midcast'](volt)
    before_equips = len(host[b'equipped'])
    host[b'set_time'](0.3)
    tick()
    assert not any(b'route-pet-retry' in cmd for cmd in host[b'sent'].values())

    host[b'set_time'](0.6)
    tick()
    retry_cmds = [cmd for cmd in host[b'sent'].values() if b'route-pet-retry' in cmd]
    assert len(retry_cmds) == 1
    env[b'self_command'](b'ps route-pet-retry')
    assert len(host[b'equipped']) == before_equips + 1
    assert _latest_gear(host)[b'head'] == b'PhysHead'

    # Does not fire a second time.
    host[b'set_time'](1.5)
    tick()
    assert len([cmd for cmd in host[b'sent'].values() if b'route-pet-retry' in cmd]) == 1
    env[b'pet_aftercast'](volt)

    # If pet_aftercast arrives before 0.5s, retry does not fire.
    host[b'set_time'](2.0)
    env[b'pet_midcast'](volt)
    env[b'pet_aftercast'](volt)
    host[b'set_time'](2.6)
    tick()
    assert len([cmd for cmd in host[b'sent'].values() if b'route-pet-retry' in cmd]) == 1


def test_pet_pages_follow_the_live_pet_during_an_action(lua):
    host = _wave1_host(lua, 'BST', {
        ('idle',): {'head': 'IdleHead'},
        ('precast', 'FC'): {'head': 'CastHead'},
    }, settings_lua="return {schema=1,kind='settings',shared={controls=true}}", controls_lua="""
        return {schema=1,kind='controls',shared={M1={[4]={command='follow',args={'Shared'}}}},
            jobs={BST={
                all={M1={[1]={command='follow',args={'Job'}},[2]={command='follow',args={'Job'}}}},
                subjobs={NIN={M1={[1]={command='follow',args={'Subjob'}}}}},
                pets={['Sample Pet']={M1={
                    [1]={command='follow',args={'Pet'}},[2]={remove=true}
                }}}
            }}
        }
    """, sub_job='NIN', sub_job_id=13)
    env, pet, controls = host[b'env'], host[b'pet'], host[b'controls']
    key = env[b'self_command']

    def labels():
        state = controls[b'overlay_state'](True, False)
        return {k: v[b'label'] for k, v in state[b'labels'].items()}

    assert labels() == {1: b'Follow Subjob', 2: b'Follow Job', 4: b'Follow Shared'}
    pet[b'name'], pet[b'isvalid'] = b'sAMPLE pET', True
    env[b'pet_change'](pet, True)
    assert labels() == {1: b'Follow Pet', 4: b'Follow Shared'}
    key(b'ps key M1 1')
    assert host[b'sent'][1] == b'input /follow Pet'
    key(b'ps key M1 2')
    assert len(host[b'sent']) == 1

    spell = _mk_spell(lua, 'Utsusemi: Ichi')
    env[b'precast'](spell)
    session = host[b'session']
    assert session[b'in_action']
    equipped = len(host[b'equipped'])
    pet[b'name'] = b'Unlisted Pet'
    env[b'pet_change'](pet, True)
    assert session[b'in_action'] and len(host[b'equipped']) == equipped
    assert labels()[1] == b'Follow Subjob'
    env[b'aftercast'](spell)

    # The throttled overlay poll also catches a changed target before any GearSwap pet event.
    pet[b'name'] = b'Sample Pet'
    assert labels()[1] == b'Follow Pet'
    pet[b'isvalid'] = False
    key(b'ps key M1 1')
    assert host[b'sent'][2] == b'input /follow Subjob'
    assert labels()[2] == b'Follow Job'
    env[b'pet_change'](pet, False)
    assert host[b'live'][len(host[b'live'])][b'controls'][b'labels'][b'1'] == b'Follow Subjob'


def test_ready_labels_dispatch_the_same_live_move_and_use_its_recast(lua):
    names = ('Bite', 'Pecking Flurry', 'Fireball', 'Corrosive Ooze', 'Sweeping Gouge', 'Wild Carrot')
    rows = {710+i: lua.table_from({b'en': name.encode(), b'type': b'Monster', b'recast_id': 100+i})
            for i, name in enumerate(names)}
    rows[709] = lua.table_from({b'en': b'Fight', b'type': b'PetCommand', b'recast_id': 40})
    menu = lua.table_from([709, *range(710, 716)])
    args = ('pEcKiNg fLuRrY', '2', '711', 'Physical', 'MultiHit', 'Magic', 'MagicAccuracy',
            'PhysicalDebuff', 'Support', 'Missing Move', 'default', 'Debuff')
    bindings = ','.join(f"[{i}]={{command='ps.ready',args={{'{arg}'}}}}" for i, arg in enumerate(args, 1))
    host = _wave1_host(lua, 'BST', {('idle',): {'head': 'IdleHead'}},
                       settings_lua="return {schema=1,kind='settings',shared={controls=true}}",
                       controls_lua="return {schema=1,kind='controls',shared={M1={" + bindings + "}}}",
                       extra_res={b'job_abilities': lua.table_from(rows),
                                  b'learned_abilities': lua.table_from({b'pet_commands': menu})})
    env, pet, controls = host[b'env'], host[b'pet'], host[b'controls']
    overlay = controls[b'overlay_state']
    key = env[b'self_command']
    assert not overlay(True, False)[b'labels'][1][b'available']
    key(b'ps key M1 1')
    assert b'active pet' in host[b'messages'][len(host[b'messages'])]
    assert len(host[b'sent']) == 0

    pet[b'isvalid'], pet[b'name'] = True, b'Sample Pet'
    env[b'pet_change'](pet, True)
    for i in range(len(names)):
        host[b'ability_recasts'][100+i] = 0
    snapshot = overlay(True, False)
    labels = snapshot[b'labels']
    ffxi = env[b'windower'][b'ffxi']
    count = lua.table_from({b'calls': 0})
    wrap = lua.eval("function(read, count) return function() count.calls=count.calls+1; return read() end end")
    ffxi[b'get_abilities'] = wrap(ffxi[b'get_abilities'], count)
    assert lua.eval('rawequal')(snapshot, overlay(True, False))
    assert count[b'calls'] == 1
    for i, name in enumerate((names[1], names[1], names[1], *names, None, names[0], names[3]), 1):
        key(f'ps key M1 {i}'.encode())
        if name is None:
            assert not labels[i][b'available']
            assert b'No matching Ready move' in host[b'messages'][len(host[b'messages'])]
        else:
            assert labels[i][b'label'] == name.encode()
            assert host[b'sent'][len(host[b'sent'])] == f'input /pet "{name}" <me>'.encode()
    assert len(host[b'sent']) == len(args)-1
    key(b'ps ready MagicAccuracy')
    assert host[b'sent'][len(host[b'sent'])] == b'input /pet "Corrosive Ooze" <me>'

    host[b'ability_recasts'][101] = 3.25
    recasts = controls[b'overlay_recasts'](lua.table_from({1: labels[1], 4: labels[4]}))
    assert list(recasts.values()) == [4]
    sent = len(host[b'sent'])
    key(b'ps key M1 1')
    assert len(host[b'sent']) == sent
    assert b'on recast' in host[b'messages'][len(host[b'messages'])]
    host[b'ability_recasts'][101] = 0
    menu[2], menu[3] = menu[3], menu[2]
    key(b'ps key M1 2')
    assert host[b'sent'][sent+1] == b'input /pet "Pecking Flurry" <me>'
    assert overlay(True, False)[b'labels'][2][b'label'] == b'Bite'
    menu[2] = 709
    key(b'ps key M1 1')
    assert len(host[b'sent']) == sent+1
    assert b'no longer in the Ready menu' in host[b'messages'][len(host[b'messages'])]
    assert not overlay(True, False)[b'labels'][1][b'available']
    menu[2] = 711
    key(b'ps key M1 1')
    assert host[b'sent'][sent+2] == b'input /pet "Pecking Flurry" <me>'


def test_controls_without_pet_pages_or_ready_do_not_poll_pet_state(lua):
    host = _wave1_host(lua, 'BST', {('idle',): {'head': 'IdleHead'}},
                       settings_lua="return {schema=1,kind='settings',shared={controls=true}}",
                       controls_lua="""return {schema=1,kind='controls',shared={
                           M1={[1]={command='follow',args={'Sample'}}}
                       }}""")
    env, controls = host[b'env'], host[b'controls']
    ffxi = env[b'windower'][b'ffxi']
    ffxi[b'get_mob_by_target'] = lua.eval("function() error('unexpected pet poll') end")
    ffxi[b'get_abilities'] = lua.eval("function() error('unexpected Ready poll') end")
    assert controls[b'overlay_state'](True, False)[b'labels'][1][b'label'] == b'Follow Sample'
    env[b'self_command'](b'ps key M1 1')
    assert list(host[b'sent'].values()) == [b'input /follow Sample']


@pytest.mark.parametrize('avatar_macros', ["{Ifrit={book=7,set=2}}", "{}", None])
def test_smn_release_returns_to_the_main_book_when_avatar_macros_are_configured(lua, avatar_macros):
    smn = f"avatar_macros={avatar_macros}" if avatar_macros is not None else ''
    settings = ("return {schema=1,kind='settings',shared={features={macros={enabled=false}}},"
                "jobs={SMN={macros={book=3,set=4},features={smn={" + smn + "}}}}}")
    host = _wave1_host(lua, 'SMN', {('idle',): {'head': 'IdleHead'}}, settings_lua=settings)
    env, pet = host[b'env'], host[b'pet']
    pet[b'isvalid'], pet[b'name'] = True, b'Ifrit'
    env[b'pet_change'](pet, True)
    tick = host[b'events'][b'prerender']
    tick()
    host[b'set_time'](1)
    tick()
    before = len(host[b'sent'])
    pet[b'isvalid'] = False
    env[b'pet_change'](pet, False)
    host[b'set_time'](3)
    tick()
    host[b'set_time'](4)
    tick()
    expected = [b'input /macro book 3', b'input /macro set 4'] if avatar_macros and avatar_macros != '{}' else []
    assert list(host[b'sent'].values())[before:] == expected


def test_smn_avatar_macros_and_manual_ps_siphon_command(lua):
    sets = {('idle',): {'head': 'SmnIdleHead'}}
    # Default: ps siphon refused when siphon_command is off.
    off_host = _wave1_host(lua, 'SMN', sets)
    off_host[b'env'][b'self_command'](b'ps siphon')
    assert any(b'turned off' in m for m in off_host[b'messages'].values())
    assert not any(b'Elemental Siphon' in cmd for cmd in off_host[b'sent'].values())

    # Enabled: avatar_macros switches macro page on summon, ps siphon summons spirit -> Siphon -> Release.
    on_settings = (
        "return {schema=1, kind='settings', shared={features={macros={enabled=false}}}, "
        "jobs={SMN={features={smn={avatar_macros={Ifrit={book=7, set=2}}, siphon_command=true}}}}}"
    )
    host = _wave1_host(lua, 'SMN', sets, settings_lua=on_settings)
    env = host[b'env']
    tick = host[b'events'][b'prerender']

    env[b'pet_change'](lua.table_from({b'name': b'Ifrit', b'isvalid': True}), True)
    tick()
    assert b'input /macro book 7' in list(host[b'sent'].values())
    host[b'set_time'](1)
    tick()
    assert b'input /macro set 2' in list(host[b'sent'].values())

    # There is no main book configured in this profile.
    before = len(list(host[b'sent'].values()))
    env[b'pet_change'](lua.table_from({b'name': b'Ifrit', b'isvalid': False}), False)
    host[b'set_time'](4)
    tick()
    assert len(list(host[b'sent'].values())) == before

    # ps siphon picks spirit matching weather (Fire = 0 -> Fire Spirit), uses Elemental Siphon, releases.
    env[b'world'][b'weather_element'] = b'Fire'
    env[b'world'][b'day_element'] = b'Earth'
    env[b'pet'][b'isvalid'] = False
    env[b'self_command'](b'ps siphon')
    cmds = list(host[b'sent'].values())[before:]
    assert len(cmds) == 1
    assert b'/ma "Fire Spirit" <me>' in cmds[0]
    assert b'/ja "Elemental Siphon" <me>' in cmds[0]
    assert b'/pet "Release" <me>' in cmds[0]


def test_war_stance_cancel_swaps_berserk_and_defender(lua):
    sets = {
        ('idle',): {'head': 'WarIdleHead'},
        ('precast', 'JA', 'Berserk'): {'body': 'BerserkBody'},
        ('precast', 'JA', 'Defender'): {'hands': 'DefenderHands'},
    }
    berserk = _mk_spell(lua, 'Berserk', action_type='Ability', prefix='/jobability')
    defender = _mk_spell(lua, 'Defender', action_type='Ability', prefix='/jobability')

    # Default off: no 0x0F1 cancel packet.
    off_host = _wave1_host(lua, 'WAR', sets)
    off_packets = lua.table()
    off_host[b'env'][b'windower'][b'packets'][b'inject_outgoing'] = lua.eval(
        b'function(out) return function(id,data) out[#out+1]={id,data} end end'
    )(off_packets)
    off_host[b'buffactive'][56] = True
    off_host[b'env'][b'precast'](defender)
    assert len(list(off_packets.values())) == 0
    off_host[b'env'][b'aftercast'](defender)

    # Enabled: Defender cancels Berserk (56), Berserk cancels Defender (57), neither cancels itself.
    on_settings = (
        "return {schema=1, kind='settings', shared={}, "
        "jobs={WAR={features={war={stance_cancel=true}}}}}"
    )
    host = _wave1_host(lua, 'WAR', sets, settings_lua=on_settings)
    env = host[b'env']
    packets = lua.table()
    env[b'windower'][b'packets'][b'inject_outgoing'] = lua.eval(
        b'function(out) return function(id,data) out[#out+1]={id,data} end end'
    )(packets)

    host[b'buffactive'][56] = True
    env[b'precast'](defender)
    assert len(list(packets.values())) == 1
    assert packets[1][1] == 0x0F1
    assert packets[1][2][4] == 56
    assert host[b'cancel_state'][b'count'] == 0
    env[b'aftercast'](defender)

    _clear_lua_table(host[b'buffactive'])
    host[b'buffactive'][57] = True
    env[b'precast'](berserk)
    assert len(list(packets.values())) == 2
    assert packets[2][1] == 0x0F1
    assert packets[2][2][4] == 57
    assert host[b'cancel_state'][b'count'] == 0
    env[b'aftercast'](berserk)

    # Pressing Berserk when Berserk is active does not cancel Berserk.
    _clear_lua_table(host[b'buffactive'])
    host[b'buffactive'][56] = True
    env[b'precast'](berserk)
    assert len(list(packets.values())) == 2
    env[b'aftercast'](berserk)


def test_drg_spirit_bond_cancel_on_second_press(lua):
    sets = {
        ('idle',): {'head': 'DrgIdleHead'},
        ('precast', 'JA'): {'hands': 'DrgJaHands'},
    }
    sb = _mk_spell(lua, 'Spirit Bond', action_type='Ability', prefix='/jobability')

    # Default off: no cancel packet and spell not cancelled.
    off_host = _wave1_host(lua, 'DRG', sets)
    off_packets = lua.table()
    off_host[b'env'][b'windower'][b'packets'][b'inject_outgoing'] = lua.eval(
        b'function(out) return function(id,data) out[#out+1]={id,data} end end'
    )(off_packets)
    off_host[b'buffactive'][619] = True
    off_host[b'env'][b'precast'](sb)
    assert len(list(off_packets.values())) == 0
    assert off_host[b'cancel_state'][b'count'] == 0
    off_host[b'env'][b'aftercast'](sb)

    # Enabled: pressing Spirit Bond while inactive lets it go through.
    on_settings = (
        "return {schema=1, kind='settings', shared={}, "
        "jobs={DRG={features={drg={spirit_bond_cancel=true}}}}}"
    )
    host = _wave1_host(lua, 'DRG', sets, settings_lua=on_settings)
    env = host[b'env']
    packets = lua.table()
    env[b'windower'][b'packets'][b'inject_outgoing'] = lua.eval(
        b'function(out) return function(id,data) out[#out+1]={id,data} end end'
    )(packets)

    env[b'precast'](sb)
    assert len(list(packets.values())) == 0
    assert host[b'cancel_state'][b'count'] == 0
    env[b'aftercast'](sb)

    # Pressing Spirit Bond while active (buff 619) cancels buff 619 AND cancels the JA so it won't reapply.
    host[b'buffactive'][619] = True
    env[b'precast'](sb)
    assert len(list(packets.values())) == 1
    assert packets[1][1] == 0x0F1
    assert packets[1][2][4] == (619 % 256)
    assert packets[1][2][5] == (619 // 256)
    assert host[b'cancel_state'][b'count'] == 1
    # Restored to idle gear immediately after cancel.
    assert _latest_gear(host)[b'head'] == b'DrgIdleHead'


def test_pld_blue_magic_enmity_and_rampart_sird_skip(lua):
    sets = {
        ('idle',): {'head': 'PldIdleHead'},
        ('midcast', 'Enmity'): {'head': 'EnmityHead', 'body': 'EnmityBody'},
        ('midcast', 'Phalanx'): {'head': 'PhalHead', 'body': 'PhalBody'},
        ('midcast', 'Phalanx', 'SIRD'): {'hands': 'PhalSirdHands'},
        ('midcast', 'SIRD'): {'body': 'SirdBody'},
    }
    host = _wave1_host(lua, 'PLD', sets)
    env = host[b'env']

    # #7: Blue Magic hate spells use midcast.Enmity in Normal casting mode.
    for spell_name in ('Jettatura', 'Blank Gaze', 'Geist Wall', 'Sheep Song', 'Soporific'):
        sp = _mk_spell(lua, spell_name, skill='Blue Magic', type='BlueMagic')
        env[b'midcast'](sp)
        assert _last_paths(host) == [(b'midcast', b'Enmity')]
        assert _latest_gear(host)[b'head'] == b'EnmityHead'
        env[b'aftercast'](sp)

    # In SIRD mode, SIRD layers over Enmity.
    env[b'self_command'](b'ps mode casting SIRD')
    jet = _mk_spell(lua, 'Jettatura', skill='Blue Magic', type='BlueMagic')
    env[b'midcast'](jet)
    assert _last_paths(host) == [(b'midcast', b'Enmity'), (b'midcast', b'SIRD')]
    assert _latest_gear(host)[b'head'] == b'EnmityHead'
    assert _latest_gear(host)[b'body'] == b'SirdBody'
    env[b'aftercast'](jet)

    # #9 default off: Rampart active still uses SIRD.
    host[b'buffactive'][623] = True
    phal = _mk_spell(lua, 'Phalanx', skill='Enhancing Magic')
    env[b'midcast'](phal)
    assert (b'midcast', b'SIRD') in _last_paths(host)
    assert (b'midcast', b'Phalanx', b'SIRD') in _last_paths(host)
    env[b'aftercast'](phal)

    # #9 enabled: Rampart active skips both SIRD layers.
    on_settings = (
        "return {schema=1, kind='settings', shared={}, "
        "jobs={PLD={features={pld={rampart_sird_merits=true}}}}}"
    )
    host2 = _wave1_host(lua, 'PLD', sets, settings_lua=on_settings)
    env2 = host2[b'env']
    env2[b'self_command'](b'ps mode casting SIRD')
    host2[b'buffactive'][623] = True
    env2[b'midcast'](phal)
    assert _last_paths(host2) == [(b'midcast', b'Phalanx')]
    assert _latest_gear(host2)[b'body'] == b'PhalBody'
    env2[b'aftercast'](phal)

    env2[b'midcast'](jet)
    assert _last_paths(host2) == [(b'midcast', b'Enmity')]
    env2[b'aftercast'](jet)


def test_pld_cure_cheat_latch_holds_max_hp_until_expiry(lua):
    sets = {
        ('idle',): {'head': 'PldIdleHead', 'body': 'PldIdleBody'},
        ('idle', 'MaxHP'): {'body': 'MaxHpIdleBody'},
        ('engaged',): {'head': 'PldEngHead', 'body': 'PldEngBody'},
        ('engaged', 'MaxHP'): {'body': 'MaxHpEngBody'},
        ('midcast', 'Cure'): {'head': 'CureHead'},
        ('midcast', 'Cure', 'Self'): {'hands': 'CureSelfHands'},
        ('midcast', 'Cure', 'Self', 'MaxHP'): {'body': 'CureMaxHpBody'},
    }
    host = _wave1_host(lua, 'PLD', sets)
    env = host[b'env']
    tick = host[b'events'][b'prerender']
    self_target = lua.table_from({b'type': b'SELF', b'id': 1})
    other_target = lua.table_from({b'type': b'PLAYER', b'id': 2})

    # CureCheat Off: self-Cure does not latch MaxHP.
    cure = _mk_spell(lua, 'Cure IV', skill='Healing Magic', target=self_target)
    env[b'midcast'](cure)
    env[b'aftercast'](cure)
    assert _latest_gear(host)[b'body'] == b'PldIdleBody'

    # CureCheat Latch: interrupted self-Cure does not latch.
    env[b'self_command'](b'ps mode curecheat Latch')
    cure_int = _mk_spell(lua, 'Cure IV', skill='Healing Magic', target=self_target)
    cure_int[b'interrupted'] = True
    env[b'midcast'](cure_int)
    env[b'aftercast'](cure_int)
    assert _latest_gear(host)[b'body'] == b'PldIdleBody'

    # CureCheat Latch: Cure on another player does not latch.
    cure_other = _mk_spell(lua, 'Cure IV', skill='Healing Magic', target=other_target)
    env[b'midcast'](cure_other)
    env[b'aftercast'](cure_other)
    assert _latest_gear(host)[b'body'] == b'PldIdleBody'

    # CureCheat Latch: uninterrupted self-Cure latches idle.MaxHP for latch_seconds (default 8s).
    host[b'set_time'](10.0)
    env[b'midcast'](cure)
    env[b'aftercast'](cure)
    assert _latest_gear(host)[b'body'] == b'MaxHpIdleBody'

    # Still held at +5s, and swaps to engaged.MaxHP if engaged.
    host[b'set_time'](15.0)
    tick()
    host[b'player'][b'status'] = 1
    env[b'status_change'](b'Engaged')
    assert _latest_gear(host)[b'body'] == b'MaxHpEngBody'

    # At +8.1s, tick expires the latch and requests status restore.
    host[b'set_time'](18.1)
    tick()
    assert any(b'route-status' in cmd for cmd in host[b'sent'].values())
    env[b'self_command'](b'ps route-status')
    assert _latest_gear(host)[b'body'] == b'PldEngBody'


def test_run_vivacious_pulse_status_and_rune_cycle(lua):
    sets = {
        ('idle',): {'head': 'RunIdleHead'},
        ('precast', 'JA', 'Vivacious Pulse'): {'head': 'VpBaseHead', 'body': 'VpBody'},
        ('precast', 'JA', 'Vivacious Pulse', 'Status'): {'head': 'ErilazGalea'},
    }
    host = _wave1_host(lua, 'RUN', sets)
    env = host[b'env']
    vp = _mk_spell(lua, 'Vivacious Pulse', action_type='Ability', prefix='/jobability')

    # #11: Curse (9/20), Plague (31), Disease (8), Petrification (7) all trigger Status hood.
    for buff_id in (7, 8, 9, 20, 31):
        _clear_lua_table(host[b'buffactive'])
        host[b'buffactive'][buff_id] = True
        env[b'precast'](vp)
        assert _latest_gear(host)[b'head'] == b'ErilazGalea', f'buff {buff_id}'
        assert _latest_gear(host)[b'body'] == b'VpBody'
        env[b'aftercast'](vp)

    # Without ailments, Status hood is not equipped.
    _clear_lua_table(host[b'buffactive'])
    env[b'precast'](vp)
    assert _latest_gear(host)[b'head'] == b'VpBaseHead'
    env[b'aftercast'](vp)

    # #12: ps rune cycle steps Ignis -> ... -> Tenebrae -> Ignis without sending /ja.
    expected_order = [b'Ignis', b'Gelus', b'Flabra', b'Tellus', b'Sulpor', b'Unda', b'Lux', b'Tenebrae', b'Ignis']
    before_sent = len(host[b'sent'])
    for expected in expected_order:
        env[b'self_command'](b'ps rune cycle')
        assert len(host[b'sent']) == before_sent
        assert b'Selected rune: ' + expected + b' (resists ' in host[b'messages'][len(host[b'messages'])]

    # Applying after cycling casts the selected rune (Ignis).
    env[b'self_command'](b'ps rune apply')
    assert host[b'sent'][len(host[b'sent'])] == b'input /ja "Ignis" <me>'


@pytest.mark.parametrize(('sub', 'sub_id'), [('RUN', 22), ('NIN', 13)])
def test_rune_commands_on_run_subjob(lua, sub, sub_id):
    controls = """
        return {schema=1, kind='controls', shared={
            M1={
                [1]={command='run.rune.cycle', label='Next rune'},
                [2]={command='run.rune.apply', label='Apply rune'},
            },
        }}
    """
    host = _wave1_host(lua, 'RDM', {('idle',): {'head': 'IdleHead'}}, sub, sub_id,
                       controls_lua=controls)
    command = host[b'env'][b'self_command']
    command(b'ps controls on')
    sent, messages = host[b'sent'], host[b'messages']
    before = len(sent)
    command(b'ps rune select gelus')
    if sub == 'RUN':
        assert messages[len(messages)].endswith(b'Selected rune: Gelus (resists Wind: Silence, Gravity, Choke).')
        command(b'ps key M1 1')
        assert messages[len(messages)].endswith(b'Selected rune: Flabra (resists Earth: Slow, Petrify, Rasp).')
        assert len(sent) == before
        command(b'ps key M1 2')
        assert list(sent.values())[before:] == [b'input /ja "Flabra" <me>']
    else:
        assert b'Selected rune:' not in messages[len(messages)]
        command(b'ps rune cycle')
        command(b'ps rune apply')
        assert not any(b'Selected rune:' in msg for msg in messages.values())
        assert len(sent) == before


@pytest.mark.parametrize(('job', 'sub', 'sub_id', 'works'), [
    ('RUN', 'NIN', 13, True), ('RDM', 'RUN', 22, True), ('RDM', 'NIN', 13, False)])
def test_rune_hotkeys_select_then_use(lua, job, sub, sub_id, works):
    hotkeys = """
        return {schema=1, kind='hotkeys', shared={}, jobs={%s={
            ['^~%%r']={command='run.rune.cycle'},
            ['^~%%t']={command='run.rune.apply'},
        }}}
    """ % job
    host = _wave1_host(lua, job, {('idle',): {'head': 'IdleHead'}}, sub, sub_id, hotkeys_lua=hotkeys)
    command, sent = host[b'env'][b'self_command'], host[b'sent']
    binds = [line for line in sent.values() if line.startswith(b'bind ')]
    assert len(binds) == (2 if works else 0)
    before = len(sent)
    command(b'ps hotkey ^~%r')
    assert len(sent) == before                       # selecting never uses a rune
    command(b'ps hotkey ^~%t')
    assert list(sent.values())[before:] == ([b'input /ja "Ignis" <me>'] if works else [])


def test_run_rayke_and_gambit_timers_and_defeat_clear(lua):
    sets = {
        ('idle',): {'head': 'RunIdleHead'},
        ('precast', 'JA', 'Rayke'): {'feet': 'Futhark Boots +3'},
        ('precast', 'JA', 'Gambit'): {'hands': 'Runeist Mitons +3'},
    }
    mob = lua.table_from({b'id': 4242, b'name': b'Apex Eft'})
    rayke = _mk_spell(lua, 'Rayke', action_type='Ability', prefix='/jobability', target=mob)
    gambit = _mk_spell(lua, 'Gambit', action_type='Ability', prefix='/jobability', target=mob)

    # Default off: no timers command.
    off_host = _wave1_host(lua, 'RUN', sets)
    off_host[b'env'][b'aftercast'](rayke)
    off_host[b'env'][b'aftercast'](gambit)
    assert not any(b'timers c' in cmd for cmd in off_host[b'sent'].values())

    # Enabled: starts countdown bars on aftercast and clears them on target defeat (action message 6).
    on_settings = (
        "return {schema=1, kind='settings', shared={}, "
        "jobs={RUN={features={run={rayke_gambit_timers=true}}}}}"
    )
    host = _wave1_host(lua, 'RUN', sets, settings_lua=on_settings)
    env = host[b'env']

    host[b'player'][b'equipment'] = lua.table_from({b'feet': b'Futhark Boots +3', b'hands': b'Runeist Mitons +3'})
    env[b'aftercast'](rayke)
    env[b'aftercast'](gambit)
    sent_cmds = list(host[b'sent'].values())
    assert b'timers c "Rayke [Apex Eft]" 35 down' in sent_cmds
    assert b'timers c "Gambit [Apex Eft]" 76 down' in sent_cmds

    # Unrelated target defeat does not clear 4242's timers.
    host[b'events'][b'action message'](1, 9999, 1, 2, 6, 0)
    assert not any(b'timers d' in cmd for cmd in host[b'sent'].values())

    # Target 4242 defeated (message 6) clears both timers.
    host[b'events'][b'action message'](1, 4242, 1, 2, 6, 0)
    sent_cmds = list(host[b'sent'].values())
    assert b'timers d "Rayke [Apex Eft]"' in sent_cmds
    assert b'timers d "Gambit [Apex Eft]"' in sent_cmds


def test_drk_drain_and_aspir_auto_downgrade(lua):
    sets = {
        ('idle',): {'head': 'DrkIdleHead'},
        ('precast', 'FC'): {'head': 'DrkFcHead'},
    }
    mob = lua.table_from({b'id': 500, b'raw': b'<t>', b'name': b'Apex Crab'})
    drain3 = _mk_spell(lua, 'Drain III', skill='Dark Magic', target=mob)
    aspir2 = _mk_spell(lua, 'Aspir II', skill='Dark Magic', target=mob)

    # Default off: no downgrade even when Drain III is on recast.
    off_host = _wave1_host(lua, 'DRK', sets)
    off_host[b'env'][b'windower'][b'ffxi'][b'get_spell_recasts'] = lua.eval(
        b'function() return {[880]=120, [246]=0, [245]=0} end'
    )
    off_host[b'env'][b'precast'](drain3)
    assert off_host[b'cancel_state'][b'count'] == 0
    assert not any(b'Drain II' in cmd for cmd in off_host[b'sent'].values())
    off_host[b'env'][b'aftercast'](drain3)

    # Enabled: Drain III -> Drain II -> Drain; Aspir II -> Aspir; untouched when ready or all on recast.
    on_settings = (
        "return {schema=1, kind='settings', shared={}, "
        "jobs={DRK={features={drk={drain_aspir_downgrade=true}}}}}"
    )
    host = _wave1_host(lua, 'DRK', sets, settings_lua=on_settings)
    env = host[b'env']

    # Ready: Drain III goes through untouched.
    env[b'windower'][b'ffxi'][b'get_spell_recasts'] = lua.eval(
        b'function() return {[880]=0, [246]=0, [245]=0} end'
    )
    env[b'precast'](drain3)
    assert host[b'cancel_state'][b'count'] == 0
    assert len(list(host[b'sent'].values())) == 0
    env[b'aftercast'](drain3)

    # Drain III on recast, Drain II ready -> cancels and casts Drain II.
    env[b'windower'][b'ffxi'][b'get_spell_recasts'] = lua.eval(
        b'function() return {[880]=90, [246]=0, [245]=0} end'
    )
    env[b'precast'](drain3)
    assert host[b'cancel_state'][b'count'] == 1
    assert host[b'sent'][len(host[b'sent'])] == b'input /ma "Drain II" <t>'

    # Drain III and Drain II on recast, Drain ready -> via filtered_action, cancels and casts Drain.
    env[b'windower'][b'ffxi'][b'get_spell_recasts'] = lua.eval(
        b'function() return {[880]=90, [246]=40, [245]=0} end'
    )
    env[b'filtered_action'](drain3)
    assert host[b'cancel_state'][b'count'] == 2
    assert host[b'sent'][len(host[b'sent'])] == b'input /ma "Drain" <t>'

    # All Drain tiers on recast -> let original go through untouched.
    env[b'windower'][b'ffxi'][b'get_spell_recasts'] = lua.eval(
        b'function() return {[880]=90, [246]=40, [245]=10} end'
    )
    before_sent = len(host[b'sent'])
    env[b'precast'](drain3)
    assert host[b'cancel_state'][b'count'] == 2
    assert len(host[b'sent']) == before_sent
    env[b'aftercast'](drain3)

    # Aspir II on recast, Aspir ready -> cancels and casts Aspir.
    env[b'windower'][b'ffxi'][b'get_spell_recasts'] = lua.eval(
        b'function() return {[248]=5, [247]=0} end'
    )
    env[b'precast'](aspir2)
    assert host[b'cancel_state'][b'count'] == 3
    assert host[b'sent'][len(host[b'sent'])] == b'input /ma "Aspir" <t>'


def test_sam_meikyo_hold_and_low_tp_cancel(lua):
    sets = {
        ('idle',): {'head': 'SamIdleHead', 'feet': 'SamIdleFeet'},
        ('engaged',): {'head': 'SamEngHead', 'feet': 'SamEngFeet'},
        ('precast', 'WS', 'Tachi: Fudo'): {'head': 'FudoHead', 'feet': 'FudoFeet'},
        ('utility', 'Meikyo'): {'feet': 'Sakonji Sune-ate +3'},
    }
    fudo = _mk_spell(lua, 'Tachi: Fudo', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')

    # Default: meikyo_hold is ON (gear-only), meikyo_cancel_low_tp is OFF.
    host = _wave1_host(lua, 'SAM', sets)
    env = host[b'env']
    packets = lua.table()
    env[b'windower'][b'packets'][b'inject_outgoing'] = lua.eval(
        b'function(out) return function(id,data) out[#out+1]={id,data} end end'
    )(packets)

    host[b'buffactive'][54] = True
    env[b'status_change'](b'Engaged')
    assert _latest_gear(host)[b'feet'] == b'Sakonji Sune-ate +3'

    env[b'precast'](fudo)
    assert _latest_gear(host)[b'head'] == b'FudoHead'
    assert _latest_gear(host)[b'feet'] == b'Sakonji Sune-ate +3'
    host[b'player'][b'tp'] = 500
    env[b'aftercast'](fudo)
    assert len(list(packets.values())) == 0

    # With meikyo_cancel_low_tp enabled: cancels buff 54 only when TP < 1000 after uninterrupted WS.
    on_settings = (
        "return {schema=1, kind='settings', shared={}, "
        "jobs={SAM={features={sam={meikyo_hold=false, meikyo_cancel_low_tp=true}}}}}"
    )
    host2 = _wave1_host(lua, 'SAM', sets, settings_lua=on_settings)
    env2 = host2[b'env']
    packets2 = lua.table()
    env2[b'windower'][b'packets'][b'inject_outgoing'] = lua.eval(
        b'function(out) return function(id,data) out[#out+1]={id,data} end end'
    )(packets2)
    host2[b'buffactive'][54] = True

    # meikyo_hold=false does not force utility.Meikyo.
    env2[b'status_change'](b'Engaged')
    assert _latest_gear(host2)[b'feet'] == b'SamEngFeet'

    # TP >= 1000 after WS -> keep Meikyo.
    host2[b'player'][b'tp'] = 1000
    env2[b'aftercast'](fudo)
    assert len(list(packets2.values())) == 0

    # TP < 1000 after WS -> cancel buff 54 via 0x0F1.
    host2[b'player'][b'tp'] = 750
    env2[b'aftercast'](fudo)
    assert len(list(packets2.values())) == 1
    assert packets2[1][1] == 0x0F1
    assert packets2[1][2][4] == 54


def test_sam_ws_attack_capped_mode_layers_over_base(lua):
    sets = {
        ('idle',): {'head': 'SamIdleHead'},
        ('precast', 'WS'): {'head': 'WsHead', 'body': 'WsBody'},
        ('precast', 'WS', 'AttackCapped'): {'body': 'GenericPdlBody'},
        ('precast', 'WS', 'Tachi: Fudo'): {'head': 'FudoHead', 'body': 'FudoBody', 'hands': 'FudoHands'},
        ('precast', 'WS', 'Tachi: Fudo', 'AttackCapped'): {'body': 'FudoPdlBody'},
        ('precast', 'WS', 'Tachi: Shoha'): {'head': 'ShohaHead', 'body': 'ShohaBody'},
    }
    host = _wave1_host(lua, 'SAM', sets)
    env = host[b'env']
    fudo = _mk_spell(lua, 'Tachi: Fudo', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')
    shoha = _mk_spell(lua, 'Tachi: Shoha', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')

    # Default WS mode is Normal.
    env[b'precast'](fudo)
    assert _latest_gear(host)[b'body'] == b'FudoBody'
    env[b'aftercast'](fudo)

    # Switch to AttackCapped: named AttackCapped layers over named base.
    env[b'self_command'](b'ps mode ws AttackCapped')
    env[b'precast'](fudo)
    assert _latest_gear(host)[b'head'] == b'FudoHead'
    assert _latest_gear(host)[b'hands'] == b'FudoHands'
    assert _latest_gear(host)[b'body'] == b'FudoPdlBody'
    env[b'aftercast'](fudo)

    # Named WS without a named AttackCapped set still gets generic precast.WS.AttackCapped over base.
    env[b'precast'](shoha)
    assert _latest_gear(host)[b'head'] == b'ShohaHead'
    assert _latest_gear(host)[b'body'] == b'GenericPdlBody'
    env[b'aftercast'](shoha)


def test_drg_healing_breath_trigger_midcast_and_armet_thresholds(lua):
    # With midcast.HB_Trigger filled, mage sub threshold is 65% (not 50%) and HB_Trigger equips on midcast.
    sets = {
        ('idle',): {'head': 'DrgIdleHead'},
        ('precast', 'FC'): {'head': 'DrgFcHead'},
        ('precast', 'FC', 'HealingBreath'): {'head': 'DrgHbFcHead'},
        ('midcast', 'HB_Trigger'): {'head': 'Vishap Armet +3'},
    }
    host = _wave1_host(lua, 'DRG', sets, sub_job='WHM', sub_job_id=3)
    env = host[b'env']
    env[b'pet'][b'isvalid'] = True
    dia = _mk_spell(lua, 'Dia', skill='Enfeebling Magic')

    # At 60% HP with WHM sub and HB_Trigger filled -> triggers (<= 65%) on both FC and midcast.
    host[b'player'][b'hpp'] = 60
    env[b'precast'](dia)
    assert _latest_gear(host)[b'head'] == b'DrgHbFcHead'
    env[b'midcast'](dia)
    assert _latest_gear(host)[b'head'] == b'Vishap Armet +3'
    env[b'aftercast'](dia)

    # At 70% HP -> above 65%, uses normal FC and does not equip HB_Trigger.
    host[b'player'][b'hpp'] = 70
    env[b'precast'](dia)
    assert _latest_gear(host)[b'head'] == b'DrgFcHead'
    env[b'midcast'](dia)
    assert _latest_gear(host)[b'head'] == b'DrgFcHead'
    env[b'aftercast'](dia)

    # Hybrid sub (PLD) with HB_Trigger filled -> 45% threshold.
    host_hyb = _wave1_host(lua, 'DRG', sets, sub_job='PLD', sub_job_id=7)
    host_hyb[b'env'][b'pet'][b'isvalid'] = True
    host_hyb[b'player'][b'hpp'] = 44
    host_hyb[b'env'][b'midcast'](dia)
    assert _latest_gear(host_hyb)[b'head'] == b'Vishap Armet +3'
    host_hyb[b'env'][b'aftercast'](dia)


def test_drg_dismiss_guard_and_stardiver_day_bonus(lua):
    sets = {
        ('idle',): {'head': 'DrgIdleHead'},
        ('precast', 'JA'): {'hands': 'DrgJaHands'},
        ('precast', 'WS', 'Stardiver'): {'head': 'StarHead', 'body': 'StarBody'},
        ('precast', 'WS', 'Stardiver', 'DayBonus'): {'head': 'Gavialis Helm'},
    }
    dismiss = _mk_spell(lua, 'Dismiss', action_type='Ability', prefix='/jobability')
    stardiver = _mk_spell(lua, 'Stardiver', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')

    # #22 default off: Dismiss allowed even when wyvern is hurt.
    off_host = _wave1_host(lua, 'DRG', sets)
    off_host[b'env'][b'pet'][b'isvalid'] = True
    off_host[b'env'][b'pet'][b'hpp'] = 80
    off_host[b'env'][b'precast'](dismiss)
    assert off_host[b'cancel_state'][b'count'] == 0
    off_host[b'env'][b'aftercast'](dismiss)

    # #22 enabled: blocks Dismiss when wyvern < 100% HP with chat warning; allows at 100%.
    on_settings = (
        "return {schema=1, kind='settings', shared={}, "
        "jobs={DRG={features={drg={dismiss_guard=true}}}}}"
    )
    host = _wave1_host(lua, 'DRG', sets, settings_lua=on_settings)
    env = host[b'env']
    env[b'pet'][b'isvalid'] = True
    env[b'pet'][b'hpp'] = 85
    env[b'precast'](dismiss)
    assert host[b'cancel_state'][b'count'] == 1
    assert any(b'Dismiss blocked' in m for m in host[b'messages'].values())

    env[b'pet'][b'hpp'] = 100
    env[b'precast'](dismiss)
    assert host[b'cancel_state'][b'count'] == 1
    env[b'aftercast'](dismiss)

    # #23: Stardiver.DayBonus overlays on Earth (3), Light (6), Dark (7) days, not Fire (0).
    env[b'gearswap'][b'res'][b'days'][3] = lua.table_from({b'element': 3})
    for day_id, expected_head in [(0, b'StarHead'), (3, b'Gavialis Helm'), (6, b'Gavialis Helm'), (7, b'Gavialis Helm')]:
        host[b'info'][b'day'] = day_id
        env[b'precast'](stardiver)
        assert _latest_gear(host)[b'head'] == expected_head, f'day {day_id}'
        assert _latest_gear(host)[b'body'] == b'StarBody'
        env[b'aftercast'](stardiver)


def test_mnk_boost_grace_hold_and_warcry_warning(lua):
    sets = {
        ('idle',): {'head': 'MnkIdleHead', 'waist': 'MnkIdleWaist'},
        ('idle', 'Boost'): {'waist': 'Ask Sash +1'},
        ('engaged',): {'head': 'MnkEngHead', 'waist': 'MnkEngWaist'},
        ('engaged', 'Boost'): {'waist': 'Ask Sash +1'},
        ('precast', 'JA', 'Boost'): {'waist': 'Ask Sash +1'},
    }
    boost = _mk_spell(lua, 'Boost', action_type='Ability', prefix='/jobability')
    warcry = _mk_spell(lua, 'Warcry', action_type='Ability', prefix='/jobability')

    # Default: boost_grace=3 holds Ask Sash +1 for 3s without buffactive; boost_warcry_guard is off.
    host = _wave1_host(lua, 'MNK', sets)
    env = host[b'env']
    tick = host[b'events'][b'prerender']

    host[b'set_time'](20.0)
    host[b'buffactive'][68] = True  # Warcry active
    env[b'precast'](boost)
    env[b'aftercast'](boost)
    assert _latest_gear(host)[b'waist'] == b'Ask Sash +1'
    assert not any(b'Warcry' in m for m in host[b'messages'].values())

    # Still held at +2.0s.
    host[b'set_time'](22.0)
    tick()
    assert not any(b'route-status' in cmd for cmd in host[b'sent'].values())

    # Expires at +3.1s and requests status restore to drop back to normal idle waist.
    host[b'set_time'](23.1)
    tick()
    assert any(b'route-status' in cmd for cmd in host[b'sent'].values())
    env[b'self_command'](b'ps route-status')
    assert _latest_gear(host)[b'waist'] == b'MnkIdleWaist'

    # Interrupted Boost does not arm grace.
    boost_int = _mk_spell(lua, 'Boost', action_type='Ability', prefix='/jobability')
    boost_int[b'interrupted'] = True
    host[b'set_time'](30.0)
    env[b'aftercast'](boost_int)
    assert _latest_gear(host)[b'waist'] == b'MnkIdleWaist'

    # With boost_warcry_guard enabled: warns when Boost used under Warcry or Warcry under Boost (never cancels).
    on_settings = (
        "return {schema=1, kind='settings', shared={}, "
        "jobs={MNK={features={mnk={boost_warcry_guard=true}}}}}"
    )
    host2 = _wave1_host(lua, 'MNK', sets, settings_lua=on_settings)
    env2 = host2[b'env']
    host2[b'buffactive'][68] = True
    env2[b'aftercast'](boost)
    assert any(b'Warcry' in m for m in host2[b'messages'].values())
    assert host2[b'cancel_state'][b'count'] == 0

    _clear_lua_table(host2[b'buffactive'])
    host2[b'buffactive'][45] = True
    before_msgs = len(host2[b'messages'])
    env2[b'aftercast'](warcry)
    assert len(host2[b'messages']) > before_msgs
    assert b'Boost' in host2[b'messages'][len(host2[b'messages'])]
    assert host2[b'cancel_state'][b'count'] == 0


def test_pld_duban_low_hp_fallback_covers_draining_stages_only(lua):
    sets = {
        ('idle',): {'head': 'PldIdleHead', 'sub': 'DefaultShield'},
        ('engaged',): {'head': 'PldEngHead', 'sub': 'DefaultShield'},
        ('idle', 'Shield', 'Duban'): {'sub': 'Duban'},
        ('idle', 'Shield', 'Priwen'): {'sub': 'Priwen'},
        ('utility', 'FallbackShield'): {'sub': 'Priwen'},
    }
    on_settings = (
        "return {schema=1, kind='settings', shared={}, "
        "jobs={PLD={features={pld={duban_fallback_hp=30}}}}}"
    )

    def _run_stage(item_id, shield_name='Duban', setting_lua=on_settings, hpp=25, mode='Duban'):
        host = _wave1_host(lua, 'PLD', sets, settings_lua=setting_lua)
        env = host[b'env']
        state = lua.table_from({b'sub_id': item_id})
        env[b'windower'][b'ffxi'][b'get_items'] = lua.eval(b'''function(state)
            return function(bag, index)
                if bag=='equipment' then return {sub=1, sub_bag=0} end
                if bag==nil then return {equipment={sub=1, sub_bag=0}} end
                if bag==0 and index==1 then return {id=state.sub_id, count=1} end
            end
        end''')(state)
        host[b'player'][b'equipment'][b'sub'] = shield_name.encode()
        host[b'player'][b'hpp'] = hpp
        env[b'self_command'](f'ps mode shield {mode}'.encode())
        return host, state

    # Default duban_fallback_hp = 0 (off): Stage 2 Duban (26492) stays equipped even at 15% HP.
    host_off, _ = _run_stage(26492, setting_lua=None, hpp=15)
    assert _latest_gear(host_off)[b'sub'] == b'Duban'
    assert (b'utility', b'FallbackShield') not in _last_paths(host_off)

    # Stage 1 Prime Shield (26491) and Stage 2 Duban (26492) have HP drain -> swap at <=30% HP.
    for drain_id, sname in [(26491, 'Prime Shield'), (26492, 'Duban')]:
        host, state = _run_stage(drain_id, shield_name=sname, hpp=30)
        assert (b'utility', b'FallbackShield') in _last_paths(host)
        assert _latest_gear(host)[b'sub'] == b'Priwen'

        # Once Priwen is equipped at 25% HP, re-evaluating status must NOT oscillate back to Duban.
        state[b'sub_id'] = 28648
        host[b'player'][b'equipment'][b'sub'] = b'Priwen'
        host[b'player'][b'hpp'] = 25
        host[b'env'][b'status_change'](b'Engaged', b'Idle')
        assert (b'utility', b'FallbackShield') in _last_paths(host)
        assert _latest_gear(host)[b'sub'] == b'Priwen'

        # Recovering above 30% HP restores Duban.
        host[b'player'][b'hpp'] = 50
        host[b'env'][b'status_change'](b'Idle', b'Engaged')
        assert (b'utility', b'FallbackShield') not in _last_paths(host)
        assert _latest_gear(host)[b'sub'] == b'Duban'

    # Stages 3-5 Duban (26493, 26494, 26495) have no HP drain -> stay on Duban even at 15% HP.
    for safe_id in (26493, 26494, 26495):
        host_safe, _ = _run_stage(safe_id, hpp=15)
        assert (b'utility', b'FallbackShield') not in _last_paths(host_safe)
        assert _latest_gear(host_safe)[b'sub'] == b'Duban'


def test_sam_proc_ws_overlays_regular_ws_when_filled_and_falls_back_when_empty(lua):
    # Empty Proc set: Proc=On uses regular WS gear.
    sets_empty = {
        ('idle',): {'head': 'SamIdleHead'},
        ('precast', 'WS'): {'head': 'WsHead', 'body': 'WsBody', 'hands': 'WsHands'},
        ('precast', 'WS', 'Tachi: Fudo'): {'head': 'FudoHead', 'body': 'FudoBody'},
    }
    host_empty = _wave1_host(lua, 'SAM', sets_empty)
    env_e = host_empty[b'env']
    env_e[b'self_command'](b'ps mode proc On')
    fudo = _mk_spell(lua, 'Tachi: Fudo', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')
    env_e[b'precast'](fudo)
    assert _latest_gear(host_empty)[b'head'] == b'FudoHead'
    assert _latest_gear(host_empty)[b'body'] == b'FudoBody'
    env_e[b'aftercast'](fudo)

    # Filled sparse Proc set: lays over regular WS gear when Proc=On, ignored when Proc=Off.
    sets_filled = dict(sets_empty)
    sets_filled[('precast', 'WS', 'Proc')] = {'body': 'LowDmgBody'}
    host = _wave1_host(lua, 'SAM', sets_filled)
    env = host[b'env']

    # Proc=Off (default): no Proc overlay.
    env[b'precast'](fudo)
    assert (b'precast', b'WS', b'Proc') not in _last_paths(host)
    assert _latest_gear(host)[b'body'] == b'FudoBody'
    env[b'aftercast'](fudo)

    # Proc=On: Proc lays over regular WS gear.
    env[b'self_command'](b'ps mode proc On')
    env[b'precast'](fudo)
    assert (b'precast', b'WS', b'Proc') in _last_paths(host)
    assert _latest_gear(host)[b'head'] == b'FudoHead'
    assert _latest_gear(host)[b'body'] == b'LowDmgBody'
    env[b'aftercast'](fudo)


def test_mnk_impetus_hit_streak_gates_crit_ws_overlay(lua):
    sets = {
        ('idle',): {'head': 'MnkIdleHead'},
        ('engaged',): {'body': 'MnkEngBody'},
        ('engaged', 'Impetus'): {'body': 'Bhikku Cyclas +3'},
        ('precast', 'WS'): {'body': 'WsBody', 'head': 'WsHead'},
        ('precast', 'WS', 'Victory Smite'): {'body': 'VSmiteBody', 'head': 'VSmiteHead'},
        ('precast', 'WS', "Ascetic's Fury"): {'body': 'AFuryBody', 'head': 'AFuryHead'},
        ('precast', 'WS', 'Howling Fist'): {'body': 'HFistBody', 'head': 'HFistHead'},
        ('precast', 'WS', 'Impetus'): {'body': 'Bhikku Cyclas +3'},
    }
    host = _wave1_host(lua, 'MNK', sets)
    env = host[b'env']
    host[b'player'][b'id'] = 1001
    host[b'buffactive'][461] = True  # Impetus

    def _melee(messages):
        acts = [lua.table_from({b'message': m}) for m in messages]
        action = lua.table_from({
            b'actor_id': 1001,
            b'category': 1,
            b'targets': lua.table_from([lua.table_from({b'id': 2002, b'actions': lua.table_from(acts)})]),
        })
        host[b'events'][b'action'](action)

    vsmite = _mk_spell(lua, 'Victory Smite', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')
    afury = _mk_spell(lua, "Ascetic's Fury", action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')
    hfist = _mk_spell(lua, 'Howling Fist', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')

    # 5 hits (< 6): Victory Smite does NOT get Impetus body.
    _melee([1, 1, 67, 1, 1])
    env[b'precast'](vsmite)
    assert (b'precast', b'WS', b'Impetus') not in _last_paths(host)
    assert _latest_gear(host)[b'body'] == b'VSmiteBody'
    env[b'aftercast'](vsmite)

    # 6th hit: Victory Smite and Ascetic's Fury get Impetus body; Howling Fist does NOT.
    _melee([1])
    env[b'precast'](vsmite)
    assert (b'precast', b'WS', b'Impetus') in _last_paths(host)
    assert _latest_gear(host)[b'body'] == b'Bhikku Cyclas +3'
    env[b'aftercast'](vsmite)

    env[b'precast'](afury)
    assert (b'precast', b'WS', b'Impetus') in _last_paths(host)
    assert _latest_gear(host)[b'body'] == b'Bhikku Cyclas +3'
    env[b'aftercast'](afury)

    env[b'precast'](hfist)
    assert (b'precast', b'WS', b'Impetus') not in _last_paths(host)
    assert _latest_gear(host)[b'body'] == b'HFistBody'
    env[b'aftercast'](hfist)

    # In WS=Accuracy mode: requires 9 hits (6 is not enough, 9 is).
    env[b'self_command'](b'ps mode ws Accuracy')
    env[b'precast'](vsmite)
    assert (b'precast', b'WS', b'Impetus') not in _last_paths(host)
    env[b'aftercast'](vsmite)

    _melee([1, 67, 1])  # now 9 hits
    env[b'precast'](vsmite)
    assert (b'precast', b'WS', b'Impetus') in _last_paths(host)
    env[b'aftercast'](vsmite)

    # A miss (message 15) resets the streak to 0.
    _melee([15])
    env[b'self_command'](b'ps mode ws Normal')
    env[b'precast'](vsmite)
    assert (b'precast', b'WS', b'Impetus') not in _last_paths(host)
    env[b'aftercast'](vsmite)


def test_thf_critical_sata_and_attack_capped_physical_ws(lua):
    sets = {
        ('idle',): {'head': 'ThfIdleHead'},
        ('precast', 'WS'): {'head': 'WsHead', 'body': 'WsBody', 'hands': 'WsHands', 'legs': 'WsLegs'},
        ('precast', 'WS', "Rudra's Storm"): {'head': 'RudraHead', 'body': 'RudraBody'},
        ('precast', 'WS', 'Aeolian Edge'): {'head': 'AeolianHead', 'body': 'AeolianBody'},
        ('precast', 'WS', 'Critical'): {'body': 'CritBody', 'hands': 'CritHands'},
        ('precast', 'WS', 'Sneak Attack'): {'hands': 'SaHands'},
        ('precast', 'WS', 'AttackCapped'): {'legs': 'PdlLegs'},
    }
    host = _wave1_host(lua, 'THF', sets)
    env = host[b'env']
    rudra = _mk_spell(lua, "Rudra's Storm", action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')
    aeolian = _mk_spell(lua, 'Aeolian Edge', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')
    shark = _mk_spell(lua, 'Shark Bite', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')

    # SA active: WS.Critical layers over Rudra's Storm, and WS['Sneak Attack'] layers over WS.Critical.
    host[b'buffactive'][65] = True  # Sneak Attack
    env[b'precast'](rudra)
    assert (b'precast', b'WS', b'Critical') in _last_paths(host)
    assert (b'precast', b'WS', b'Sneak Attack') in _last_paths(host)
    assert _latest_gear(host)[b'head'] == b'RudraHead'
    assert _latest_gear(host)[b'body'] == b'CritBody'
    assert _latest_gear(host)[b'hands'] == b'SaHands'
    env[b'aftercast'](rudra)
    _clear_lua_table(host[b'buffactive'])

    # WS=AttackCapped: applies to named and unnamed physical WSs, NOT magical Aeolian Edge.
    env[b'self_command'](b'ps mode ws AttackCapped')
    env[b'precast'](rudra)
    assert (b'precast', b'WS', b'AttackCapped') in _last_paths(host)
    assert _latest_gear(host)[b'head'] == b'RudraHead'
    assert _latest_gear(host)[b'legs'] == b'PdlLegs'
    env[b'aftercast'](rudra)

    env[b'precast'](shark)
    assert _latest_gear(host)[b'legs'] == b'PdlLegs'
    env[b'aftercast'](shark)

    env[b'precast'](aeolian)
    assert (b'precast', b'WS', b'AttackCapped') not in _last_paths(host)
    assert _latest_gear(host)[b'head'] == b'AeolianHead'
    assert b'legs' not in _latest_gear(host)
    env[b'aftercast'](aeolian)


def test_thf_utsusemi_fc_and_midcast_sird(lua):
    sets = {
        ('idle',): {'head': 'ThfIdleHead'},
        ('precast', 'FC'): {'head': 'FcHead', 'body': 'FcBody'},
        ('precast', 'FC', 'Utsusemi'): {'body': 'UtsuFcBody'},
        ('midcast', 'Utsusemi'): {'head': 'UtsuSirdHead'},
        ('midcast', 'Enmity'): {'head': 'EnmityHead'},
    }
    host = _wave1_host(lua, 'THF', sets)
    env = host[b'env']
    ni = _mk_spell(lua, 'Utsusemi: Ni', action_type='Magic', skill='Ninjutsu')
    env[b'precast'](ni)
    assert (b'precast', b'FC', b'Utsusemi') in _last_paths(host)
    assert _latest_gear(host)[b'head'] == b'FcHead'
    assert _latest_gear(host)[b'body'] == b'UtsuFcBody'
    env[b'midcast'](ni)
    assert (b'midcast', b'Utsusemi') in _last_paths(host)
    assert _latest_gear(host)[b'head'] == b'UtsuSirdHead'
    env[b'aftercast'](ni)


def test_thf_sata_feint_and_manual_ambush_mode(lua):
    sets = {
        ('idle',): {'head': 'ThfIdleHead'},
        ('engaged',): {'head': 'ThfEngHead', 'body': 'ThfEngBody', 'hands': 'ThfEngHands'},
        ('engaged', 'Ambush'): {'body': 'Plunderer Vest +3'},
        ('utility', 'TH'): {'hands': 'Plun. Armlets +3'},
    }
    host = _wave1_host(lua, 'THF', sets)
    env = host[b'env']
    host[b'player'][b'status'] = b'Engaged'
    host[b'player'][b'target'] = lua.table_from({b'id': 9001, b'type': b'MONSTER', b'spawn_type': 16})
    host[b'buffactive'][343] = True  # Feint

    # Default sata_feint=false: TH=SATA does not equip TH on Feint alone.
    env[b'self_command'](b'ps mode th SATA')
    assert _latest_gear(host)[b'hands'] == b'ThfEngHands'

    # Default Ambush=Off: engaged.Ambush not active.
    assert _latest_gear(host)[b'body'] == b'ThfEngBody'
    # Manual Ambush=On layers engaged.Ambush while engaged.
    env[b'self_command'](b'ps mode ambush On')
    assert (b'engaged', b'Ambush') in _last_paths(host)
    assert _latest_gear(host)[b'body'] == b'Plunderer Vest +3'

    # With sata_feint=true: TH=SATA equips TH when Feint is active.
    on_settings = "return {schema=1, kind='settings', shared={}, jobs={THF={features={thf={sata_feint=true}}}}}"
    host2 = _wave1_host(lua, 'THF', sets, settings_lua=on_settings)
    host2[b'player'][b'status'] = b'Engaged'
    host2[b'player'][b'target'] = lua.table_from({b'id': 9001, b'type': b'MONSTER', b'spawn_type': 16})
    host2[b'buffactive'][343] = True
    host2[b'env'][b'self_command'](b'ps mode th SATA')
    assert _latest_gear(host2)[b'hands'] == b'Plun. Armlets +3'


def test_nin_ni_cancel_only_cancels_one_or_two_shadows_when_enabled(lua):
    sets = {
        ('idle',): {'head': 'NinIdleHead'},
        ('midcast', 'Utsusemi', 'Ni'): {'head': 'NiHead'},
    }
    ni = _mk_spell(lua, 'Utsusemi: Ni', action_type='Magic', skill='Ninjutsu')

    def _capture(host):
        packets = lua.table()
        host[b'env'][b'windower'][b'packets'][b'inject_outgoing'] = lua.eval(
            b'function(out) return function(id,data) out[#out+1]={id,data} end end'
        )(packets)
        return packets

    # Default ni_cancel=false: does not cancel 1 shadow.
    host_off = _wave1_host(lua, 'NIN', sets)
    pkts_off = _capture(host_off)
    host_off[b'buffactive'][66] = True
    host_off[b'env'][b'midcast'](ni)
    assert len(pkts_off) == 0
    host_off[b'env'][b'aftercast'](ni)

    # With ni_cancel=true: cancels 1 shadow (66) and 2 shadows (444), leaves 3 shadows (445) alone.
    on_settings = "return {schema=1, kind='settings', shared={}, jobs={NIN={features={nin={ni_cancel=true}}}}}"
    host = _wave1_host(lua, 'NIN', sets, settings_lua=on_settings)
    env = host[b'env']
    pkts = _capture(host)

    host[b'buffactive'][66] = True
    env[b'midcast'](ni)
    assert len(pkts) == 1 and pkts[1][1] == 0x0F1
    assert pkts[1][2][4] + pkts[1][2][5] * 256 == 66
    env[b'aftercast'](ni)

    _clear_lua_table(host[b'buffactive'])
    host[b'buffactive'][444] = True
    env[b'midcast'](ni)
    assert len(pkts) == 2 and pkts[2][1] == 0x0F1
    assert pkts[2][2][4] + pkts[2][2][5] * 256 == 444
    env[b'aftercast'](ni)

    _clear_lua_table(host[b'buffactive'])
    host[b'buffactive'][445] = True  # 3 shadows -> do not cancel
    env[b'midcast'](ni)
    assert len(pkts) == 2
    env[b'aftercast'](ni)


def test_nin_proc_ws_overlays_regular_ws_when_filled_and_falls_back_when_empty(lua):
    sets_empty = {
        ('idle',): {'head': 'NinIdleHead'},
        ('precast', 'WS'): {'head': 'WsHead', 'body': 'WsBody'},
        ('precast', 'WS', 'Blade: Shun'): {'head': 'ShunHead', 'body': 'ShunBody'},
    }
    shun = _mk_spell(lua, 'Blade: Shun', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')

    # Empty Proc set: Proc=On uses regular WS gear.
    host_e = _wave1_host(lua, 'NIN', sets_empty)
    host_e[b'env'][b'self_command'](b'ps mode proc On')
    host_e[b'env'][b'precast'](shun)
    assert _latest_gear(host_e)[b'head'] == b'ShunHead'
    assert _latest_gear(host_e)[b'body'] == b'ShunBody'
    host_e[b'env'][b'aftercast'](shun)

    # Filled sparse Proc set: lays over regular WS gear when Proc=On.
    sets_filled = dict(sets_empty)
    sets_filled[('precast', 'WS', 'Proc')] = {'body': 'NinProcBody'}
    host = _wave1_host(lua, 'NIN', sets_filled)
    env = host[b'env']
    env[b'precast'](shun)
    assert (b'precast', b'WS', b'Proc') not in _last_paths(host)
    assert _latest_gear(host)[b'body'] == b'ShunBody'
    env[b'aftercast'](shun)

    env[b'self_command'](b'ps mode proc On')
    env[b'precast'](shun)
    assert (b'precast', b'WS', b'Proc') in _last_paths(host)
    assert _latest_gear(host)[b'head'] == b'ShunHead'
    assert _latest_gear(host)[b'body'] == b'NinProcBody'
    env[b'aftercast'](shun)


def test_dnc_stance_cancel_saber_on_waltz_and_fan_on_samba(lua):
    sets = {
        ('idle',): {'head': 'DncIdleHead'},
        ('precast', 'JA', 'Waltz'): {'body': 'WaltzBody'},
        ('precast', 'JA', 'Samba'): {'body': 'SambaBody'},
    }
    waltz = _mk_spell(lua, 'Curing Waltz III', action_type='Ability', type='Waltz', prefix='/jobability')
    samba = _mk_spell(lua, 'Haste Samba', action_type='Ability', type='Samba', prefix='/jobability')

    def _capture(host):
        packets = lua.table()
        host[b'env'][b'windower'][b'packets'][b'inject_outgoing'] = lua.eval(
            b'function(out) return function(id,data) out[#out+1]={id,data} end end'
        )(packets)
        return packets

    # Default stance_cancel=false: does not cancel Saber Dance on Waltz.
    host_off = _wave1_host(lua, 'DNC', sets)
    pkts_off = _capture(host_off)
    host_off[b'buffactive'][410] = True
    host_off[b'env'][b'precast'](waltz)
    assert len(pkts_off) == 0
    host_off[b'env'][b'aftercast'](waltz)

    # With stance_cancel=true: cancels Saber Dance (410) on Waltz and Fan Dance (411) on Samba.
    on_settings = "return {schema=1, kind='settings', shared={}, jobs={DNC={features={dnc={stance_cancel=true}}}}}"
    host = _wave1_host(lua, 'DNC', sets, settings_lua=on_settings)
    env = host[b'env']
    pkts = _capture(host)

    host[b'buffactive'][410] = True
    env[b'precast'](waltz)
    assert len(pkts) == 1 and pkts[1][1] == 0x0F1
    assert pkts[1][2][4] + pkts[1][2][5] * 256 == 410
    env[b'aftercast'](waltz)

    _clear_lua_table(host[b'buffactive'])
    host[b'buffactive'][411] = True
    env[b'precast'](samba)
    assert len(pkts) == 2 and pkts[2][1] == 0x0F1
    assert pkts[2][2][4] + pkts[2][2][5] * 256 == 411
    env[b'aftercast'](samba)


def test_dnc_flourish_skillchain_ws_and_low_hp_waltz_safe(lua):
    sets = {
        ('idle',): {'head': 'DncIdleHead'},
        ('precast', 'WS', "Rudra's Storm"): {'head': 'RudraHead', 'legs': 'RudraLegs'},
        ('precast', 'WS', 'Skillchain'): {'legs': 'ScBonusLegs'},
        ('precast', 'JA', 'Waltz'): {'body': 'WaltzBody', 'feet': 'WaltzFeet'},
        ('precast', 'JA', 'Waltz', 'Self'): {'head': 'WaltzSelfHead'},
        ('precast', 'JA', 'Waltz', 'Safe'): {'feet': 'WaltzSafeFeet'},
        ('precast', 'JA', 'Wild Flourish'): {'hands': 'WfHands'},
    }
    host = _wave1_host(lua, 'DNC', sets)
    env = host[b'env']
    rudra = _mk_spell(lua, "Rudra's Storm", action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')
    wf = _mk_spell(lua, 'Wild Flourish', action_type='Ability', prefix='/jobability')
    waltz = _mk_spell(lua, 'Curing Waltz III', action_type='Ability', type='Waltz', prefix='/jobability',
                      target=lua.table_from({b'type': b'SELF', b'id': 1}))

    # Normal WS without flourish: no Skillchain overlay.
    env[b'precast'](rudra)
    assert (b'precast', b'WS', b'Skillchain') not in _last_paths(host)
    env[b'aftercast'](rudra)

    # Building Flourish active -> WS.Skillchain overlays Rudra's Storm.
    host[b'buffactive'][375] = True
    env[b'precast'](rudra)
    assert (b'precast', b'WS', b'Skillchain') in _last_paths(host)
    assert _latest_gear(host)[b'legs'] == b'ScBonusLegs'
    env[b'aftercast'](rudra)
    _clear_lua_table(host[b'buffactive'])

    # Wild Flourish completed -> arms next WS within window, then consumes on WS completion.
    host[b'set_time'](100.0)
    env[b'precast'](wf)
    env[b'aftercast'](wf)
    host[b'set_time'](104.0)
    env[b'precast'](rudra)
    assert (b'precast', b'WS', b'Skillchain') in _last_paths(host)
    assert _latest_gear(host)[b'legs'] == b'ScBonusLegs'
    env[b'aftercast'](rudra)

    # Second WS after Wild Flourish is no longer armed.
    env[b'precast'](rudra)
    assert (b'precast', b'WS', b'Skillchain') not in _last_paths(host)
    env[b'aftercast'](rudra)

    # Waltz.Safe: off at 51% HP, on at 50% HP.
    host[b'player'][b'hpp'] = 51
    env[b'precast'](waltz)
    assert (b'precast', b'JA', b'Waltz', b'Safe') not in _last_paths(host)
    assert _latest_gear(host)[b'feet'] == b'WaltzFeet'
    env[b'aftercast'](waltz)

    host[b'player'][b'hpp'] = 50
    env[b'precast'](waltz)
    assert (b'precast', b'JA', b'Waltz', b'Safe') in _last_paths(host)
    assert _latest_gear(host)[b'feet'] == b'WaltzSafeFeet'
    env[b'aftercast'](waltz)


def test_dnc_waltz_full_hp_guard_blocks_curing_waltz_only_at_100_hpp(lua):
    sets = {
        ('idle',): {'head': 'DncIdleHead'},
        ('precast', 'JA', 'Waltz'): {'body': 'WaltzBody'},
    }
    self_tgt = lua.table_from({b'type': b'SELF', b'id': 1})
    other_full = lua.table_from({b'type': b'PLAYER', b'id': 2, b'hpp': 100})
    other_hurt = lua.table_from({b'type': b'PLAYER', b'id': 2, b'hpp': 85})
    other_unknown = lua.table_from({b'type': b'PLAYER', b'id': 2})

    cw_self = _mk_spell(lua, 'Curing Waltz III', action_type='Ability', type='Waltz', prefix='/jobability', target=self_tgt)
    cw_full = _mk_spell(lua, 'Curing Waltz III', action_type='Ability', type='Waltz', prefix='/jobability', target=other_full)
    cw_hurt = _mk_spell(lua, 'Curing Waltz III', action_type='Ability', type='Waltz', prefix='/jobability', target=other_hurt)
    cw_unk = _mk_spell(lua, 'Curing Waltz III', action_type='Ability', type='Waltz', prefix='/jobability', target=other_unknown)
    hw = _mk_spell(lua, 'Healing Waltz', action_type='Ability', type='Waltz', prefix='/jobability', target=self_tgt)
    dw = _mk_spell(lua, 'Divine Waltz', action_type='Ability', type='Waltz', prefix='/jobability', target=self_tgt)

    # Default waltz_full_hp_guard=false: allows Curing Waltz at 100% HP.
    host_off = _wave1_host(lua, 'DNC', sets)
    host_off[b'player'][b'hpp'] = 100
    host_off[b'env'][b'precast'](cw_self)
    assert host_off[b'cancel_state'][b'count'] == 0
    host_off[b'env'][b'aftercast'](cw_self)

    # Enabled: blocks Curing Waltz on 100% self or 100% other; allows hurt, unknown HP, Healing Waltz, Divine Waltz.
    on_settings = "return {schema=1, kind='settings', shared={}, jobs={DNC={features={dnc={waltz_full_hp_guard=true}}}}}"
    host = _wave1_host(lua, 'DNC', sets, settings_lua=on_settings)
    env = host[b'env']
    host[b'player'][b'hpp'] = 100

    env[b'precast'](cw_self)
    assert host[b'cancel_state'][b'count'] == 1
    env[b'precast'](cw_full)
    assert host[b'cancel_state'][b'count'] == 2

    env[b'precast'](cw_hurt)
    assert host[b'cancel_state'][b'count'] == 2
    env[b'aftercast'](cw_hurt)

    env[b'precast'](cw_unk)
    assert host[b'cancel_state'][b'count'] == 2
    env[b'aftercast'](cw_unk)

    env[b'precast'](hw)
    assert host[b'cancel_state'][b'count'] == 2
    env[b'aftercast'](hw)

    env[b'precast'](dw)
    assert host[b'cancel_state'][b'count'] == 2
    env[b'aftercast'](dw)


def test_rng_and_cor_shared_true_shot_distance_helper_and_band_setting(lua):
    rng_sets = {
        ('idle',): {'head': 'RngIdleHead'},
        ('midcast', 'RA'): {'body': 'RaBody', 'legs': 'RaLegs'},
        ('midcast', 'RA', 'TrueShot'): {'body': 'TrueShotBody'},
    }
    cor_sets = {
        ('idle',): {'head': 'CorIdleHead'},
        ('midcast', 'RA'): {'body': 'CorRaBody', 'legs': 'CorRaLegs'},
        ('midcast', 'RA', 'TrueShot'): {'body': 'CorTrueShotBody'},
    }
    ra = _mk_spell(lua, 'Ranged', action_type='Ranged Attack', type='Ranged Attack', prefix='/range')

    # Default true_shot=false: RNG does not equip TrueShot even inside Bow sweet spot (7.5y).
    host_off = _wave1_host(lua, 'RNG', rng_sets)
    host_off[b'env'][b'gearswap'][b'res'][b'items'][19409] = lua.table_from({b'en': b'Gandiva', b'range_type': b'Bow', b'skill': 25})
    host_off[b'player'][b'equipment'][b'range'] = b'Gandiva'
    ra_bow_ok = _mk_spell(lua, 'Ranged', action_type='Ranged Attack', type='Ranged Attack', prefix='/range',
                          target=lua.table_from({b'distance': 7.5 ** 2}))
    host_off[b'env'][b'midcast'](ra_bow_ok)
    assert (b'midcast', b'RA', b'TrueShot') not in _last_paths(host_off)
    host_off[b'env'][b'aftercast'](ra_bow_ok)

    # RNG with true_shot=true: Bow sweet spot (5.9-9.5y) equips TrueShot at 7.5y, not at 3.5y.
    rng_on = "return {schema=1, kind='settings', shared={}, jobs={RNG={features={rng={true_shot=true}}}}}"
    host_rng = _wave1_host(lua, 'RNG', rng_sets, settings_lua=rng_on)
    host_rng[b'env'][b'gearswap'][b'res'][b'items'][19409] = lua.table_from({b'en': b'Gandiva', b'range_type': b'Bow', b'skill': 25})
    host_rng[b'player'][b'equipment'][b'range'] = b'Gandiva'
    host_rng[b'env'][b'midcast'](ra_bow_ok)
    assert (b'midcast', b'RA', b'TrueShot') in _last_paths(host_rng)
    assert _latest_gear(host_rng)[b'body'] == b'TrueShotBody'
    host_rng[b'env'][b'aftercast'](ra_bow_ok)

    ra_close = _mk_spell(lua, 'Ranged', action_type='Ranged Attack', type='Ranged Attack', prefix='/range',
                         target=lua.table_from({b'distance': 3.5 ** 2}))
    host_rng[b'env'][b'midcast'](ra_close)
    assert (b'midcast', b'RA', b'TrueShot') not in _last_paths(host_rng)
    host_rng[b'env'][b'aftercast'](ra_close)

    # COR with true_shot=true and custom distance band (5.0-6.5y) overrides Gun default (3.0-4.3y).
    cor_on = (
        "return {schema=1, kind='settings', shared={}, "
        "jobs={COR={features={cor={true_shot=true, true_shot_min=5.0, true_shot_max=6.5}}}}}"
    )
    host_cor = _wave1_host(lua, 'COR', cor_sets, settings_lua=cor_on)
    host_cor[b'env'][b'gearswap'][b'res'][b'items'][21482] = lua.table_from({b'en': b'Fomalhaut', b'range_type': b'Gun', b'skill': 26})
    host_cor[b'player'][b'equipment'][b'range'] = b'Fomalhaut'
    ra_mid = _mk_spell(lua, 'Ranged', action_type='Ranged Attack', type='Ranged Attack', prefix='/range',
                       target=lua.table_from({b'distance': 5.5 ** 2}))
    host_cor[b'env'][b'midcast'](ra_mid)
    assert (b'midcast', b'RA', b'TrueShot') in _last_paths(host_cor)
    assert _latest_gear(host_cor)[b'body'] == b'CorTrueShotBody'
    host_cor[b'env'][b'aftercast'](ra_mid)

    host_cor[b'env'][b'midcast'](ra_close)  # 3.5y is outside custom 5.0-6.5y
    assert (b'midcast', b'RA', b'TrueShot') not in _last_paths(host_cor)
    host_cor[b'env'][b'aftercast'](ra_close)


def test_rng_critical_ws_overlay_and_shadowbind_timer(lua):
    sets = {
        ('idle',): {'head': 'RngIdleHead'},
        ('precast', 'WS', "Jishnu's Radiance"): {'head': 'JishnuHead', 'body': 'JishnuBody'},
        ('precast', 'WS', 'Last Stand'): {'head': 'LsHead', 'body': 'LsBody'},
        ('precast', 'WS', 'Critical'): {'body': 'CritWsBody'},
        ('precast', 'JA', 'Shadowbind'): {'hands': 'SbHands'},
    }
    on_settings = "return {schema=1, kind='settings', shared={}, jobs={RNG={features={rng={shadowbind_timer=true}}}}}"
    host = _wave1_host(lua, 'RNG', sets, settings_lua=on_settings)
    env = host[b'env']
    jishnu = _mk_spell(lua, "Jishnu's Radiance", action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')
    ls = _mk_spell(lua, 'Last Stand', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')
    sb = _mk_spell(lua, 'Shadowbind', action_type='Ability', prefix='/jobability',
                   target=lua.table_from({b'name': b'Apex Crab', b'id': 500}))

    # Normal Ranged mode without Armageddon AM3 -> no WS.Critical.
    env[b'precast'](jishnu)
    assert (b'precast', b'WS', b'Critical') not in _last_paths(host)
    env[b'aftercast'](jishnu)

    # Ranged=Crit -> Jishnu's Radiance gets WS.Critical, Last Stand does not.
    env[b'self_command'](b'ps mode ranged Crit')
    env[b'precast'](jishnu)
    assert (b'precast', b'WS', b'Critical') in _last_paths(host)
    assert _latest_gear(host)[b'body'] == b'CritWsBody'
    env[b'aftercast'](jishnu)

    env[b'precast'](ls)
    assert (b'precast', b'WS', b'Critical') not in _last_paths(host)
    env[b'aftercast'](ls)

    # Ranged=Normal + Armageddon AM3 -> Jishnu's Radiance gets WS.Critical.
    env[b'self_command'](b'ps mode ranged Normal')
    host[b'player'][b'equipment'][b'range'] = b'Armageddon'
    host[b'buffactive'][272] = True
    env[b'precast'](jishnu)
    assert (b'precast', b'WS', b'Critical') in _last_paths(host)
    env[b'aftercast'](jishnu)

    # Shadowbind timer (42s) sent on completed Shadowbind.
    env[b'precast'](sb)
    env[b'aftercast'](sb)
    assert b'timers c "Shadowbind [Apex Crab]" 42 down' in host[b'sent'].values()


def test_cor_roll_gear_ws_modes_auto_flurry_and_light_shot_timer(lua):
    sets = {
        ('idle',): {'head': 'CorIdleHead'},
        ('precast', 'RA'): {'body': 'Flurry0Body'},
        ('precast', 'RA', 'Flurry1'): {'body': 'Flurry1Body'},
        ('precast', 'RA', 'Flurry2'): {'body': 'Flurry2Body'},
        ('precast', 'JA', 'Phantom Roll'): {'head': 'RollHead', 'hands': 'RollHands'},
        ('precast', 'JA', 'Phantom Roll', 'Duration'): {'hands': 'DurHands'},
        ('precast', 'JA', 'Phantom Roll', 'Recast'): {'hands': 'RecastHands'},
        ('precast', 'WS', 'Savage Blade'): {'head': 'SbHead', 'legs': 'SbLegs'},
        ('precast', 'WS', 'HighBuff'): {'legs': 'HighBuffLegs'},
        ('precast', 'WS', 'PDL'): {'legs': 'PdlLegs'},
    }
    on_settings = "return {schema=1, kind='settings', shared={}, jobs={COR={features={cor={light_shot_timer=true}}}}}"
    host = _wave1_host(lua, 'COR', sets, settings_lua=on_settings)
    env = host[b'env']
    host[b'player'][b'id'] = 1001

    ra = _mk_spell(lua, 'Ranged', action_type='Ranged Attack', type='Ranged Attack', prefix='/range')
    roll = _mk_spell(lua, "Samurai Roll", action_type='Ability', type='CorsairRoll', prefix='/jobability')
    dup = _mk_spell(lua, 'Double-Up', action_type='Ability', type='CorsairRoll', prefix='/jobability')
    savage = _mk_spell(lua, 'Savage Blade', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')

    # Flurry defaults to Auto (detects Flurry II); Flurry0 forces 0-Flurry gear even with Flurry II active.
    host[b'buffactive'][581] = True
    env[b'precast'](ra)
    assert _latest_gear(host)[b'body'] == b'Flurry2Body'
    env[b'aftercast'](ra)

    env[b'self_command'](b'ps mode flurry Flurry0')
    env[b'precast'](ra)
    assert _latest_gear(host)[b'body'] == b'Flurry0Body'
    env[b'aftercast'](ra)
    _clear_lua_table(host[b'buffactive'])

    # RollGear defaults to Normal (no Duration/Recast overlay).
    env[b'precast'](roll)
    assert _latest_gear(host)[b'hands'] == b'RollHands'
    env[b'aftercast'](roll)

    # RollGear=Duration applies to both roll and Double-Up.
    env[b'self_command'](b'ps mode rollgear Duration')
    env[b'precast'](roll)
    assert _latest_gear(host)[b'hands'] == b'DurHands'
    env[b'aftercast'](roll)
    env[b'precast'](dup)
    assert _latest_gear(host)[b'hands'] == b'DurHands'
    env[b'aftercast'](dup)

    # RollGear=Recast applies to opening roll ONLY, NOT Double-Up.
    env[b'self_command'](b'ps mode rollgear Recast')
    env[b'precast'](roll)
    assert _latest_gear(host)[b'hands'] == b'RecastHands'
    env[b'aftercast'](roll)
    env[b'precast'](dup)
    assert _latest_gear(host)[b'hands'] == b'RollHands'
    env[b'aftercast'](dup)

    # WS=HighBuff and WS=PDL layer over named WS.
    env[b'self_command'](b'ps mode ws HighBuff')
    env[b'precast'](savage)
    assert _latest_gear(host)[b'head'] == b'SbHead'
    assert _latest_gear(host)[b'legs'] == b'HighBuffLegs'
    env[b'aftercast'](savage)

    env[b'self_command'](b'ps mode ws PDL')
    env[b'precast'](savage)
    assert _latest_gear(host)[b'legs'] == b'PdlLegs'
    env[b'aftercast'](savage)

    # Light Shot timer: fires 60s bar only when Light Shot lands (message 320), not on resist (85).
    host[b'player'][b'target'] = lua.table_from({b'id': 3003, b'name': b'Apex Bats'})
    resist_act = lua.table_from({
        b'actor_id': 1001, b'category': 6, b'param': 131,
        b'targets': lua.table_from([lua.table_from({b'id': 3003, b'actions': lua.table_from([lua.table_from({b'message': 85, b'param': 2})])})]),
    })
    host[b'events'][b'action'](resist_act)
    assert not any(b'Light Shot' in cmd for cmd in host[b'sent'].values())

    landed_act = lua.table_from({
        b'actor_id': 1001, b'category': 6, b'param': 131,
        b'targets': lua.table_from([lua.table_from({b'id': 3003, b'actions': lua.table_from([lua.table_from({b'message': 320, b'param': 2})])})]),
    })
    host[b'events'][b'action'](landed_act)
    assert b'timers c "Light Shot [Apex Bats]" 60 down' in host[b'sent'].values()


def test_bst_single_fallback_shield_and_mekira_day_overlay(lua):
    sets = {
        ('idle',): {'head': 'BstIdleHead', 'sub': 'DefaultSub'},
        ('engaged',): {'head': 'BstEngHead', 'sub': 'DefaultSub'},
        ('utility', 'FallbackShield'): {'sub': 'Adapa Shield'},
        ('precast', 'WS', 'Decimation'): {'head': 'DeciHead', 'body': 'DeciBody'},
        ('precast', 'WS', 'Mekira'): {'head': 'Mekira-oto +1'},
    }
    deci = _mk_spell(lua, 'Decimation', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')

    # Default single_fallback_shield=false: no FallbackShield even when single-wielding (/WAR).
    host_off = _wave1_host(lua, 'BST', sets)
    host_off[b'player'][b'sub_job'] = b'WAR'
    host_off[b'player'][b'sub_job_level'] = 49
    host_off[b'env'][b'status_change'](b'Engaged', b'Idle')
    assert (b'utility', b'FallbackShield') not in _last_paths(host_off)

    # Mekira day overlay is gear-only (on when filled): Decimation matches Fire (0), Water (5), Light (6), not Earth (3).
    host_off[b'info'][b'day'] = 0  # Firesday
    host_off[b'env'][b'precast'](deci)
    assert (b'precast', b'WS', b'Mekira') in _last_paths(host_off)
    assert _latest_gear(host_off)[b'head'] == b'Mekira-oto +1'
    host_off[b'env'][b'aftercast'](deci)

    host_off[b'info'][b'day'] = 3  # Earthsday
    host_off[b'env'][b'precast'](deci)
    assert (b'precast', b'WS', b'Mekira') not in _last_paths(host_off)
    assert _latest_gear(host_off)[b'head'] == b'DeciHead'
    host_off[b'env'][b'aftercast'](deci)

    # With single_fallback_shield=true: equips FallbackShield on /WAR, NOT on /NIN (dual wield).
    on_settings = "return {schema=1, kind='settings', shared={}, jobs={BST={features={bst={single_fallback_shield=true}}}}}"
    host = _wave1_host(lua, 'BST', sets, settings_lua=on_settings)
    host[b'player'][b'sub_job'] = b'WAR'
    host[b'player'][b'sub_job_level'] = 49
    host[b'env'][b'status_change'](b'Engaged', b'Idle')
    assert (b'utility', b'FallbackShield') in _last_paths(host)
    assert _latest_gear(host)[b'sub'] == b'Adapa Shield'

    host[b'player'][b'sub_job'] = b'NIN'
    host[b'player'][b'sub_job_level'] = 49
    host[b'env'][b'status_change'](b'Idle', b'Engaged')
    assert (b'utility', b'FallbackShield') not in _last_paths(host)
    assert _latest_gear(host)[b'sub'] == b'DefaultSub'


def test_bst_jug_item_id_hq_preference_and_loyalty_call_beast_fallback(lua):
    sets = {
        ('idle',): {'head': 'BstIdleHead'},
        ('precast', 'JA', 'Bestial Loyalty'): {'hands': 'Ankusa Gloves +3'},
        ('precast', 'JA', 'Call Beast'): {'hands': 'Ankusa Gloves +3'},
    }
    on_settings = (
        "return {schema=1, kind='settings', shared={}, "
        "jobs={BST={features={bst={jug_item_id=17860, jug_prefer_hq=true, loyalty_call_beast_fallback=true}}}}}"
    )
    extra_items = {
        17860: lua.table_from({
            b'id': 17860, b'en': b'Carrot Broth', b'slots': lua.table_from({3: True}),
            b'jobs': lua.table_from({9: True}), b'damage': 257,
        }),
        17861: lua.table_from({
            b'id': 17861, b'en': b'F. Carrot Broth', b'slots': lua.table_from({3: True}),
            b'jobs': lua.table_from({9: True}), b'damage': 258,
        }),
    }
    host = _wave1_host(lua, 'BST', sets, settings_lua=on_settings, extra_items=extra_items)
    env = host[b'env']
    env[b'windower'][b'ffxi'][b'get_items'] = lua.eval(
        b'function(bag) if bag==0 then return {{id=17860,count=5},{id=17861,count=2}} end end'
    )
    recasts = lua.table_from({94: 0, 104: 0})
    env[b'windower'][b'ffxi'][b'get_ability_recasts'] = lua.eval(b'function(r) return function() return r end end')(recasts)

    loyalty = _mk_spell(lua, 'Bestial Loyalty', action_type='Ability', prefix='/jobability')
    call = _mk_spell(lua, 'Call Beast', action_type='Ability', prefix='/jobability')

    # JugMode=Selected: Bestial Loyalty equips HQ broth (F. Carrot Broth); Call Beast equips NQ (Carrot Broth).
    env[b'self_command'](b'ps mode jugmode Selected')
    env[b'precast'](loyalty)
    assert host[b'equipped'][len(host[b'equipped'])][b'ammo'] == b'F. Carrot Broth'
    env[b'aftercast'](loyalty)

    env[b'precast'](call)
    assert host[b'equipped'][len(host[b'equipped'])][b'ammo'] == b'Carrot Broth'
    env[b'aftercast'](call)

    # Loyalty on cooldown (94 > 0) and Call Beast ready (104 == 0): cancels Loyalty and sends Call Beast.
    recasts[94] = 120
    recasts[104] = 0
    env[b'precast'](loyalty)
    assert host[b'cancel_state'][b'count'] == 1
    assert b'input /ja "Call Beast" <me>' in host[b'sent'].values()


def test_pup_pet_role_idle_and_proactive_pet_ws_gear_with_inhibitor(lua):
    sets = {
        ('idle',): {'head': 'PupIdleHead', 'hands': 'PupIdleHands'},
        ('engaged',): {'head': 'PupEngHead', 'hands': 'PupEngHands'},
        ('idle', 'Pet', 'Engaged', 'Ranged'): {'head': 'RangedPetHead'},
        ('idle', 'Pet', 'Engaged', 'Magic'): {'head': 'MagicPetHead'},
        ('idle', 'Pet', 'Engaged', 'Nuke'): {'head': 'NukePetHead'},
        ('idle', 'PetWSGear'): {'hands': 'PetWsHands'},
        ('engaged', 'PetWSGear'): {'hands': 'PetWsHands'},
        ('precast', 'WS', 'Victory Smite'): {'body': 'VSmiteBody'},
    }
    host = _wave1_host(lua, 'PUP', sets)
    env = host[b'env']
    host[b'set_time'](10.0)

    # Role-aware idle.Pet.Engaged: Sharpshot -> Ranged, Stormwaker -> Magic, Spiritreaver -> Nuke.
    host[b'pet'][b'isvalid'] = True
    host[b'pet'][b'status'] = b'Engaged'
    host[b'pet'][b'head'] = b'Sharpshot Head'
    host[b'pet'][b'frame'] = b'Sharpshot Frame'
    host[b'pet'][b'tp'] = 500
    env[b'status_change'](b'Idle', b'Engaged')
    assert (b'idle', b'Pet', b'Engaged', b'Ranged') in _last_paths(host)
    assert _latest_gear(host)[b'head'] == b'RangedPetHead'

    host[b'pet'][b'head'] = b'Spiritreaver Head'
    host[b'pet'][b'frame'] = b'Stormwaker Frame'
    env[b'status_change'](b'Idle', b'Engaged')
    assert (b'idle', b'Pet', b'Engaged', b'Nuke') in _last_paths(host)
    assert _latest_gear(host)[b'head'] == b'NukePetHead'

    # PetWSGear=Auto: equips at >=1000 TP when no Inhibitor/Speedloader.
    env[b'self_command'](b'ps mode petwsgear Auto')
    host[b'pet'][b'tp'] = 1000
    env[b'status_change'](b'Idle', b'Engaged')
    assert (b'idle', b'PetWSGear') in _last_paths(host)
    assert _latest_gear(host)[b'hands'] == b'PetWsHands'

    # With Inhibitor attached: holds off PetWSGear until master uses a WS.
    host[b'pet'][b'attachments'] = lua.table_from({b'Inhibitor': True})
    env[b'status_change'](b'Idle', b'Engaged')
    assert (b'idle', b'PetWSGear') not in _last_paths(host)

    vsmite = _mk_spell(lua, 'Victory Smite', action_type='WeaponSkill', type='WeaponSkill', prefix='/weaponskill')
    env[b'precast'](vsmite)
    env[b'aftercast'](vsmite)
    assert (b'idle', b'PetWSGear') in _last_paths(host)
    assert _latest_gear(host)[b'hands'] == b'PetWsHands'


def test_pup_observed_strobe_flashbulb_enmity_windows(lua):
    sets = {
        ('idle',): {'head': 'PupIdleHead', 'body': 'PupIdleBody'},
        ('idle', 'PetEnmityGear'): {'body': 'PetEnmityBody'},
        ('engaged', 'PetEnmityGear'): {'body': 'PetEnmityBody'},
    }
    host = _wave1_host(lua, 'PUP', sets)
    env = host[b'env']
    host[b'pet'][b'isvalid'] = True
    host[b'pet'][b'id'] = 7001
    host[b'pet'][b'attachments'] = lua.table_from({b'Strobe': True, b'Flashbulb': True})
    env[b'self_command'](b'ps mode petenmitygear Observe')

    # Observe Strobe (Provoke = 1945) at t=100. Default strobe_seconds=23 -> window opens at t=123.
    host[b'set_time'](100.0)
    host[b'buffactive'][300] = True  # Fire Maneuver
    strobe_act = lua.table_from({b'actor_id': 7001, b'category': 11, b'param': 1945})
    host[b'events'][b'action'](strobe_act)

    # At t=120 (< 123): window not open yet.
    host[b'set_time'](120.0)
    env[b'status_change'](b'Idle', b'Engaged')
    assert (b'idle', b'PetEnmityGear') not in _last_paths(host)

    # At t=124 (>= 123) with Fire Maneuver: PetEnmityGear equips.
    host[b'set_time'](124.0)
    env[b'status_change'](b'Idle', b'Engaged')
    assert (b'idle', b'PetEnmityGear') in _last_paths(host)
    assert _latest_gear(host)[b'body'] == b'PetEnmityBody'

    # Drop Fire Maneuver -> PetEnmityGear no longer active.
    _clear_lua_table(host[b'buffactive'])
    env[b'status_change'](b'Idle', b'Engaged')
    assert (b'idle', b'PetEnmityGear') not in _last_paths(host)


def test_pup_oil_item_id_on_repair_and_maintenance(lua):
    sets = {
        ('idle',): {'head': 'PupIdleHead'},
        ('precast', 'JA', 'Repair'): {'feet': 'Foire Bab. +3'},
        ('precast', 'JA', 'Maintenance'): {'feet': 'Foire Bab. +3'},
    }
    on_settings = "return {schema=1, kind='settings', shared={}, jobs={PUP={features={pup={oil_item_id=19185}}}}}"
    extra_items = {
        19185: lua.table_from({
            b'id': 19185, b'en': b'Automat. Oil +3', b'slots': lua.table_from({3: True}),
            b'jobs': lua.table_from({18: True}),
        }),
    }
    host = _wave1_host(lua, 'PUP', sets, settings_lua=on_settings, extra_items=extra_items)
    env = host[b'env']
    env[b'windower'][b'ffxi'][b'get_items'] = lua.eval(
        b'function(bag) if bag==0 then return {{id=19185,count=12}} end end'
    )
    host[b'player'][b'equipment'][b'ammo'] = b'Animator P +1'
    repair = _mk_spell(lua, 'Repair', action_type='Ability', prefix='/jobability')
    env[b'precast'](repair)
    assert host[b'equipped'][len(host[b'equipped'])][b'ammo'] == b'Automat. Oil +3'
    env[b'aftercast'](repair)
    # Prior ammo restored because idle has no ammo slot.
    assert any(eq[b'ammo'] == b'Animator P +1' for eq in host[b'equipped'].values())


def test_pup_manual_maneuver_command_refreshes_shortest_and_guards_three(lua):
    sets = {('idle',): {'head': 'PupIdleHead'}}

    # Default maneuver_command=false: refuses cleanly.
    host_off = _wave1_host(lua, 'PUP', sets)
    host_off[b'env'][b'self_command'](b'ps maneuver')
    assert any(b'turned off' in m for m in host_off[b'messages'].values())
    assert len(host_off[b'sent']) == 0

    on_settings = "return {schema=1, kind='settings', shared={}, jobs={PUP={features={pup={maneuver_command=true}}}}}"
    host = _wave1_host(lua, 'PUP', sets, settings_lua=on_settings)
    env = host[b'env']

    # No 0x063 timers yet: refuses cleanly.
    env[b'self_command'](b'ps maneuver')
    assert any(b'No active maneuver' in m for m in host[b'messages'].values())
    assert len(host[b'sent']) == 0

    def _pack_063(entries):
        # 4-byte header + order=9 + 3 padding + 32*2 buff IDs + 32*4 expiries
        buf = bytearray(200)
        buf[4] = 9
        for i, (bid, exp) in enumerate(entries):
            buf[8 + i * 2] = bid & 0xFF
            buf[9 + i * 2] = (bid >> 8) & 0xFF
            buf[72 + i * 4] = exp & 0xFF
            buf[73 + i * 4] = (exp >> 8) & 0xFF
            buf[74 + i * 4] = (exp >> 16) & 0xFF
            buf[75 + i * 4] = (exp >> 24) & 0xFF
        return bytes(buf)

    # 2 active maneuvers: Fire (300, exp=5000) and Light (306, exp=2000) -> refreshes Light Maneuver.
    pkt2 = _pack_063([(300, 5000), (306, 2000)])
    host[b'events'][b'incoming chunk'](0x063, pkt2, pkt2, False, False)
    env[b'self_command'](b'ps maneuver')
    assert b'input /ja "Light Maneuver" <me>' in host[b'sent'].values()

    # 3 active maneuvers: refuses to avoid unsafe 4th maneuver overload.
    before_sent = len(host[b'sent'])
    pkt3 = _pack_063([(300, 5000), (306, 2000), (302, 4000)])
    host[b'events'][b'incoming chunk'](0x063, pkt3, pkt3, False, False)
    env[b'self_command'](b'ps maneuver')
    assert len(host[b'sent']) == before_sent
    assert any(b'Three maneuvers' in m for m in host[b'messages'].values())


@pytest.mark.parametrize('bag', [b'inventory', b'satchel', b'sack', b'case'])
def test_profile_item_hotkey_counts_field_bags(create_host, lua, bag):
    host = create_host()
    host[b'sources'][b'Hotkeys.lua'] = (
        b"return {schema=1,kind='hotkeys',shared={['^e']={command='item',args={'Echo Drops','<me>'}}},jobs={}}"
    )
    add_resource(lua, host, b'Echo Drops', 0, 5)
    items = host[b'env'][b'gearswap'][b'res'][b'items']
    echo_id = next(key for key, row in items.items() if row[b'en'] == b'Echo Drops')
    host[b'inventory'] = lua.table_from({
        b'inventory': lua.table(),
        b'temporary': lua.table(),
        b'satchel': lua.table(),
        b'sack': lua.table(),
        b'case': lua.table(),
    })
    host[b'inventory'][bag][1] = lua.table_from({b'id': echo_id, b'count': 5})
    env = host[b'env']
    env[b'get_sets']()
    env[b'self_command'](b'ps hotkey ^e')
    assert b'input /item "Echo Drops" <me>' in host[b'sent'].values()
    assert not any(b'out of stock' in m for m in host[b'messages'].values())


def test_profile_item_hotkey_out_of_stock_when_absent_from_all_field_bags(create_host, lua):
    host = create_host()
    host[b'sources'][b'Hotkeys.lua'] = (
        b"return {schema=1,kind='hotkeys',shared={['^e']={command='item',args={'Echo Drops','<me>'}}},jobs={}}"
    )
    add_resource(lua, host, b'Echo Drops', 0, 5)
    host[b'inventory'] = lua.table_from({
        b'inventory': lua.table(),
        b'temporary': lua.table(),
        b'satchel': lua.table(),
        b'sack': lua.table(),
        b'case': lua.table(),
    })
    env = host[b'env']
    env[b'get_sets']()
    env[b'self_command'](b'ps hotkey ^e')
    assert b'Echo Drops is out of stock.' in host[b'messages'][len(host[b'messages'])]
    assert list(host[b'sent'].values()) == [b'bind ^e gs c ps hotkey ^e']


def test_i17_empty_kiting_set_counts_as_missing_and_filled_toggles(create_host, lua):
    # Empty utility.Kiting (slots={}) refuses toggle with the S3 message instead of toggling on.
    host = create_host()
    extend_sets(host, b"utilityKiting={path={'utility','Kiting'},slots={}},")
    host[b'sources'][b'Hotkeys.lua'] = (
        b"return {schema=1,kind='hotkeys',shared={['@k']={command='ps.toggle',args={'kiting'}}},jobs={}}"
    )
    env = host[b'env']
    env[b'get_sets']()
    expected = (
        b'RDM has no Kiting set, so movement-speed gear cannot be turned on. '
        b"Add a Kiting set (Utility > Kiting) in Vana'diel Nexus."
    )
    assert any(expected in m for m in host[b'messages'].values())
    assert b'bind @k gs c ps hotkey @k' not in host[b'sent'].values()
    env[b'self_command'](b'ps toggle kiting')
    assert expected in host[b'messages'][len(host[b'messages'])]
    assert not any(b'Kiting on.' in m for m in host[b'messages'].values())

    # Filled utility.Kiting toggles on and off normally.
    host2 = _wave1_host(
        lua, 'RDM',
        {('idle',): {'head': 'Idle'}, ('utility', 'Kiting'): {'feet': 'Windstep Boots'}},
    )
    env2 = host2[b'env']
    env2[b'self_command'](b'ps toggle kiting')
    assert b'Kiting on.' in host2[b'messages'][len(host2[b'messages'])]
    assert _latest_gear(host2).get(b'feet') == b'Windstep Boots'
    env2[b'self_command'](b'ps toggle kiting')
    assert b'Kiting off.' in host2[b'messages'][len(host2[b'messages'])]


def test_i17_empty_cp_set_counts_as_missing_and_filled_toggles(lua):
    expected = (
        b'RDM has no Capacity Point set, so CP gear cannot be turned on. '
        b"Add a CP set (Utility > CP) in Vana'diel Nexus."
    )
    host = _wave1_host(
        lua, 'RDM',
        {('idle',): {'head': 'Idle'}, ('utility', 'CP'): {}},
        settings_lua=_tier_settings('cp={enabled=true}'),
    )
    env = host[b'env']
    env[b'self_command'](b'ps toggle cp')
    assert expected in host[b'messages'][len(host[b'messages'])]
    assert not any(b'CP mode on.' in m for m in host[b'messages'].values())

    host2 = _wave1_host(
        lua, 'RDM',
        {('idle',): {'head': 'Idle'}, ('utility', 'CP'): {'back': 'Mecisto. Mantle'}},
        settings_lua=_tier_settings('cp={enabled=true}'),
    )
    env2 = host2[b'env']
    env2[b'self_command'](b'ps toggle cp')
    assert b'CP mode on.' in host2[b'messages'][len(host2[b'messages'])]
    assert _latest_gear(host2).get(b'back') == b'Mecisto. Mantle'
    env2[b'self_command'](b'ps toggle cp')
    assert b'CP mode off.' in host2[b'messages'][len(host2[b'messages'])]


def test_i17_missing_kiting_set_is_silent_on_movement_without_load_warning(lua):
    host = _wave1_host(
        lua, 'WAR',
        {('idle',): {'head': 'Idle'}},
        settings_lua=_tier_settings('kiting={movement_detect=true}'),
    )
    assert not any(b'utility.Kiting has no declared set' in m for m in host[b'messages'].values())


def test_i19_chat_colours_separate_status_207_and_problems_123(create_host, lua):
    # Core: status/mode change -> 207; problem -> 123.
    host = create_host()
    env = host[b'env']
    env[b'get_sets']()
    env[b'self_command'](b'ps cycle idle')
    assert host[b'colours'][len(host[b'messages'])] == 207
    env[b'self_command'](b'ps bogus')
    assert host[b'colours'][len(host[b'messages'])] == 123

    # Controls: Controls on/page -> 207; unknown page / disabled key -> 123.
    env[b'self_command'](b'ps controls on')
    assert b'Controls on (M1).' in host[b'messages'][len(host[b'messages'])]
    assert host[b'colours'][len(host[b'messages'])] == 207
    env[b'self_command'](b'ps page M2')
    assert b'Controls page M2.' in host[b'messages'][len(host[b'messages'])]
    assert host[b'colours'][len(host[b'messages'])] == 207
    env[b'self_command'](b'ps page M9')
    assert b'Unknown controls page' in host[b'messages'][len(host[b'messages'])]
    assert host[b'colours'][len(host[b'messages'])] == 123
    env[b'self_command'](b'ps controls off')
    assert host[b'colours'][len(host[b'messages'])] == 207
    env[b'self_command'](b'ps key M1 1')
    assert b'Controls are disabled.' in host[b'messages'][len(host[b'messages'])]
    assert host[b'colours'][len(host[b'messages'])] == 123

    # Job module (SCH): already-active status -> 207; unknown shortcut -> 123.
    sch = _wave1_host(lua, 'SCH', {('idle',): {'head': 'Idle'}})
    sch[b'buffactive'][401] = 1
    sch[b'env'][b'self_command'](b'ps scholar light')
    assert b'Addendum: White is already active.' in sch[b'messages'][len(sch[b'messages'])]
    assert sch[b'colours'][len(sch[b'messages'])] == 207
    sch[b'env'][b'self_command'](b'ps scholar bogus')
    assert b'Unknown scholar shortcut' in sch[b'messages'][len(sch[b'messages'])]
    assert sch[b'colours'][len(sch[b'messages'])] == 123


def test_s15_all_eight_runes_report_resists_ailments_in_normal_colour(lua):
    expected = [
        (b'Ignis', b'Selected rune: Ignis (resists Ice: Paralyze, Bind, Frost).'),
        (b'Gelus', b'Selected rune: Gelus (resists Wind: Silence, Gravity, Choke).'),
        (b'Flabra', b'Selected rune: Flabra (resists Earth: Slow, Petrify, Rasp).'),
        (b'Tellus', b'Selected rune: Tellus (resists Thunder: Stun, Shock).'),
        (b'Sulpor', b'Selected rune: Sulpor (resists Water: Poison, Drown).'),
        (b'Unda', b'Selected rune: Unda (resists Fire: Amnesia, Addle, Plague, Burn).'),
        (b'Lux', b'Selected rune: Lux (resists Dark: Sleep, Blind, Curse, Doom, Bio).'),
        (b'Tenebrae', b'Selected rune: Tenebrae (resists Light: Charm, Lullaby, Repose, Dia).'),
    ]
    host = _wave1_host(lua, 'RUN', {('idle',): {'head': 'RunIdle'}})
    env = host[b'env']

    # Cycle visits all eight runes with the exact resist line in normal status colour (207).
    for _, line in expected:
        env[b'self_command'](b'ps rune cycle')
        idx = len(host[b'messages'])
        assert line in host[b'messages'][idx]
        assert host[b'colours'][idx] == 207

    # Select produces the same line and normal status colour (207) for every rune.
    for rune, line in expected:
        env[b'self_command'](b'ps rune select ' + rune.lower())
        idx = len(host[b'messages'])
        assert line in host[b'messages'][idx]
        assert host[b'colours'][idx] == 207























def test_new_and_custom_modes_are_reachable_and_empty_sets_fall_back(lua):
    host = _wave1_host(lua, 'NIN', {
        ('idle',): {'head': 'IdleHead'},
        ('engaged',): {'head': 'EngagedHead'},
        ('engaged', 'StoreTP'): {},
        ('engaged', 'Campaign'): {'hands': 'CampaignHands'},
        ('precast', 'WS'): {'head': 'WSHead'},
        ('precast', 'WS', 'Blade: Hi'): {'body': 'NamedWSBody'},
        ('precast', 'WS', 'PDL'): {'hands': 'PDLHands'},
        ('midcast', 'Utsusemi'): {'head': 'UtsusemiHead'},
        ('midcast', 'SIRD'): {'body': 'SIRDBody'},
    }, settings_lua="""return {schema=1,kind='settings',shared={},jobs={
        NIN={custom_modes={Engaged={'Campaign'}},removed_custom_modes={Engaged={'OldMode'}}}}}""")
    env = host[b'env']
    host[b'player'][b'status'] = b'Engaged'
    env[b'self_command'](b'ps mode Engaged StoreTP')
    assert _latest_gear(host)[b'head'] == b'EngagedHead'
    env[b'self_command'](b'ps mode Engaged Campaign')
    assert _latest_gear(host)[b'head'] == b'EngagedHead'
    assert _latest_gear(host)[b'hands'] == b'CampaignHands'
    env[b'self_command'](b'ps mode Engaged OldMode')
    assert b'not one of the choices' in host[b'messages'][len(host[b'messages'])]
    env[b'self_command'](b'ps mode WS PDL')
    ws = _mk_spell(lua, 'Blade: Hi', action_type='WeaponSkill', prefix='/weaponskill')
    env[b'precast'](ws)
    assert _latest_gear(host)[b'body'] == b'NamedWSBody'
    assert _latest_gear(host)[b'hands'] == b'PDLHands'
    env[b'aftercast'](ws)
    env[b'self_command'](b'ps mode Casting SIRD')
    env[b'midcast'](_mk_spell(lua, 'Utsusemi: Ni', skill='Ninjutsu', type='Ninjutsu'))
    assert _latest_gear(host)[b'head'] == b'UtsusemiHead'
    assert _latest_gear(host)[b'body'] == b'SIRDBody'

