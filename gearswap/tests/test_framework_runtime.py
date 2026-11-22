import re
import shutil
import time
from pathlib import Path

import pytest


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
local root, sources, use_windows = ...
local host={
    time=0, swaps={}, messages={}, events={}, event_id=0,
    player={name='Fictionalred',main_job_id=5,main_job_level=99,status=0},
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
    player={status='Idle'},world={},
    equip=function(gear) host.swaps[#host.swaps+1]=gear end,
}
env.windower={
    ffxi={
        get_player=function() return host.player end,
        get_info=function() return host.info end,
    },
    add_to_chat=function(_,text) host.messages[#host.messages+1]=text end,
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
    send_command=function() error('unexpected gameplay command') end,
}
env._G=env
if not use_windows then
    env.services={
        now=function() return host.time end,
        read_profile=function(profile_id,name,limit)
            assert(profile_id=='rdm_slice1' and limit==2097152)
            if host.on_read then host.on_read(name) end
            return sources[name]
        end,
    }
end
local entry=assert(loadstring([[
local data_root = lua_base_path .. 'data'
local bootstrap = dofile(data_root .. '/PlayerSystem/core/bootstrap.lua')
return bootstrap.install(_G, data_root, {
    profile_id = 'rdm_slice1', character = 'Fictionalred', server = 123, job = 'RDM',
}, services)
]]))
host.session=setfenv(entry,env)()
host.env=env
return host
"""


@pytest.fixture
def create_host(lua, sources, tmp_path):
    data = tmp_path / 'data'
    shutil.copytree(PAYLOAD, data / 'PlayerSystem')

    def create(use_windows=False):
        if use_windows:
            profile = data / 'PlayerProfiles' / 'rdm_slice1'
            for filename, source in sources.items():
                target = profile / filename.decode()
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(source)
        return lua.execute(HOST, tmp_path.as_posix().encode(), lua.table_from(sources), use_windows)

    return create


def spell(lua, action=b'Magic', spell_id=4):
    return lua.table_from({b'action_type': action, b'id': spell_id, b'name': b'localized display'})


def fire(host, event, *args):
    host[b'events'][event][b'fn'](*args)


def test_native_entry_and_casts_through_checked_windows_reads(lua, create_host):
    host = create_host(use_windows=True)
    env, swaps = host[b'env'], host[b'swaps']
    cure = spell(lua)
    env[b'get_sets']()
    assert host[b'session'][b'state'] == b'ready'
    assert len(swaps) == 0
    env[b'get_sets']()
    assert host[b'event_id'] == 2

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
    assert host[b'events'][b'prerender'] is None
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


def test_plain_reader_enforces_bound_names_and_file_type(lua, plain_reader):
    read, _, profile = plain_reader
    pcall = lua.eval(b'pcall')
    ok, message = pcall(read, b'rdm_live', b'Sets/RDM.lua', 63)
    assert not ok and b'exceeded bytes limit 63' in message
    for args in [(b'../rdm_live', b'Profile.lua'), (b'rdm_live', b'Sets/BLM.lua'), (b'rdm_live', b'../x.lua')]:
        ok, _ = pcall(read, *args, 2097152)
        assert not ok
    (profile / 'Equipment.lua').mkdir()
    ok, message = pcall(read, b'rdm_live', b'Equipment.lua', 2097152)
    assert not ok and b'cannot open rdm_live/Equipment.lua' in message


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
