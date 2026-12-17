"""Weapon Sets rework and the two bugs found in the 2026-12-06 live test (framework 1.2.18).

The owner, 2026-12-06: set weapons swap by default; Win+F8 cycles Default > Weapon Sets that fit the subjob;
picking a set locks it on; Default unlocks; Win+W is one shared lock (locked -> Default, unlocked -> freeze
what is held). F6: a DW set is laid over the engaged set. F7: CP gear comes off when CP goes off.
"""
from test_framework_runtime import _wave1_host, _last_paths, _latest_gear, _mk_spell

SETTINGS_CP = (
    "return {schema=1,kind='settings',shared={features={town_idle=true,cp={enabled=true},"
    "no_swap_gear={enabled=true,items={'Mecistopins Mantle','Warp Ring'}}}}}"
)


def _said(host, command):
    start = len(host[b'messages'])
    host[b'env'][b'self_command'](command)
    return [host[b'messages'][i].split(b'] ', 1)[1] for i in range(start + 1, len(host[b'messages']) + 1)]


def _mark_weapon(host, name, skill=3):
    """The harness item rows carry no weapon data; give one the category and skill of a sword."""
    for row in host[b'env'][b'gearswap'][b'res'][b'items'].values():
        if row[b'en'] == name:
            row[b'category'] = b'Weapon'
            row[b'skill'] = skill
            return
    raise AssertionError(name)


def _rdm(lua, sub='WHM', extra=None):
    sets = {
        ('idle',): {'head': 'Idle Hat'},
        ('engaged',): {'main': 'Naegling', 'sub': 'Genmei Shield', 'body': 'Melee Body'},
        ('engaged', 'Accuracy'): {'main': 'Naegling', 'sub': 'Genmei Shield', 'body': 'Accuracy Body'},
        ('engaged', 'DW'): {'neck': 'DW Neck'},
        ('engaged', 'DW', 'Accuracy'): {'neck': 'DW Accuracy Neck'},
        ('midcast', 'Cure'): {'main': 'Cure Club', 'head': 'Cure Hat'},
        ('weapons', 'Magic'): {'main': 'Nibiru Cudgel', 'sub': 'Ammurapi Shield'},
        ('weapons', 'Naegling'): {'main': 'Naegling', 'sub': 'Genmei Shield'},
        ('weapons', 'NaeglingDW'): {'main': 'Naegling', 'sub': 'Demers. Degen +1'},
    }
    sets.update(extra or {})
    ids = {'WHM': 3, 'NIN': 13, 'SCH': 20, 'DNC': 19, 'BLM': 4}
    host = _wave1_host(lua, 'RDM', sets, sub_job=sub, sub_job_id=ids[sub])
    _mark_weapon(host, b'Demers. Degen +1')
    return host


def _set_sub(host, sub, sub_id):
    host[b'player'][b'sub_job'], host[b'player'][b'sub_job_id'] = sub.encode(), sub_id
    host[b'env'][b'sub_job_change']()


def _engage(host):
    host[b'player'][b'status'] = b'Engaged'
    host[b'env'][b'status_change'](b'Engaged', b'Idle')


def _cycle(host, times, command=b'ps cycle weapon'):
    seen = []
    for _ in range(times):
        line = _said(host, command)[0]
        seen.append(line.split(b': ', 1)[1].split(b' (')[0].split(b',')[0])
    return seen


def test_cycle_starts_and_ends_on_default_and_offers_only_sets_that_fit_the_subjob(lua):
    host = _rdm(lua, 'WHM')
    assert _cycle(host, 3) == [b'Magic', b'Naegling', b'Default']      # NaeglingDW needs /NIN or /DNC
    _set_sub(host, 'NIN', 13)
    assert _cycle(host, 3) == [b'Magic', b'Naegling', b'Default']      # Win+F8: single-weapon sets only
    assert _said(host, b'ps weapon next')[0].startswith(b'Weapon Set: Magic')   # the G13 action cycles too


def test_dual_wield_sets_cycle_on_their_own_key(lua):
    # the owner, 2026-12-06 (live test 0c, B4): single-weapon and DW sets mixed in one list was confusing, so
    # Win+F8 cycles the single-weapon sets and Win+Shift+F8 ("ps cycle weapondw") the DW ones.
    host = _rdm(lua, 'NIN', {('weapons', 'EnspellDW'): {'main': 'Demers. Degen +1', 'sub': 'Naegling'}})
    _mark_weapon(host, b'Naegling')
    dw = b'ps cycle weapondw'
    assert _cycle(host, 3, dw) == [b'EnspellDW', b'NaeglingDW', b'Default']
    _cycle(host, 1, dw)                                                  # EnspellDW picked
    assert _cycle(host, 1) == [b'Magic']                                 # Win+F8 from a DW pick starts its own list
    assert _said(host, b'ps weapon nextdw')[0].startswith(b'Weapon Set: EnspellDW')   # G13 "Next DW Weapon Set"
    _set_sub(host, 'WHM', 3)
    assert _said(host, dw) == [b"/WHM cannot dual wield, so none of RDM's dual-wield Weapon Sets fit. "
                               b'Change to /NIN or /DNC.']


def test_win_shift_f8_says_so_when_a_job_has_no_dual_wield_sets(lua):
    host = _wave1_host(lua, 'RDM', {('idle',): {'head': 'Idle Hat'},
                                    ('weapons', 'Magic'): {'main': 'Nibiru Cudgel', 'sub': 'Ammurapi Shield'}},
                       sub_job='NIN', sub_job_id=13)
    assert _said(host, b'ps cycle weapondw') == [
        b'RDM has no dual-wield Weapon Sets (a Weapon Set with a weapon in the off-hand). '
        b'Next Weapon Set (Win+F8) cycles your other Weapon Sets.']


def test_spell_sets_keep_the_engaged_weapons_in_a_fight(lua):
    # the owner, 2026-12-06 (I1): on Default a spell set may name its own weapon, but while engaged the weapon
    # stays so TP is kept. Out of a fight the spell's weapon swaps in.
    host = _rdm(lua, 'WHM')
    env = host[b'env']
    cure = _mk_spell(lua, 'Cure', skill='Healing Magic', target_type='SELF')
    env[b'midcast'](cure)
    assert _latest_gear(host)[b'main'] == b'Cure Club'                 # idle: the Cure set's weapon goes on
    env[b'aftercast'](cure)
    _engage(host)
    env[b'midcast'](cure)
    gear = _latest_gear(host)
    assert b'main' not in gear and b'sub' not in gear and gear[b'head'] == b'Cure Hat'


def test_picking_a_set_locks_it_on_and_default_hands_weapons_back_to_the_sets(lua):
    host = _rdm(lua, 'WHM')
    env = host[b'env']
    assert _said(host, b'ps weapon Magic') == [
        b'Weapon Set: Magic (Nibiru Cudgel + Ammurapi Shield), locked on. Weapon Lock or the Default step unlocks it.']
    assert _latest_gear(host)[b'main'] == b'Nibiru Cudgel'
    host[b'player'][b'equipment'][b'main'] = b'Nibiru Cudgel'
    _engage(host)                                       # the engaged set names Naegling: the pick wins
    gear = _latest_gear(host)
    assert gear[b'main'] == b'Nibiru Cudgel' and gear[b'sub'] == b'Ammurapi Shield' and gear[b'body'] == b'Melee Body'
    cure = _mk_spell(lua, 'Cure', skill='Healing Magic', target_type='SELF')
    env[b'midcast'](cure)                               # a casting set's weapon does not swap in either
    gear = _latest_gear(host)
    assert b'main' not in gear and gear[b'head'] == b'Cure Hat'
    env[b'aftercast'](cure)
    assert _latest_gear(host)[b'main'] == b'Nibiru Cudgel'
    assert _said(host, b'ps weapon default') == [b'Weapon Set: Default (your sets choose your weapons).']
    gear = _latest_gear(host)
    assert gear[b'main'] == b'Naegling' and gear[b'sub'] == b'Genmei Shield'
    env[b'aftercast'](cure)
    host[b'player'][b'status'] = b'Idle'
    env[b'status_change'](b'Idle', b'Engaged')
    env[b'midcast'](cure)
    assert _latest_gear(host)[b'main'] == b'Cure Club'   # unlocked and out of a fight: sets swap weapons


def test_weapon_lock_is_one_lock_shared_with_the_cycle(lua):
    host = _rdm(lua, 'WHM')
    host[b'player'][b'equipment'][b'main'] = b'Nibiru Cudgel'
    _said(host, b'ps weapon Magic')
    assert _said(host, b'ps lock weapon') == [b'Weapon Set: Default (your sets choose your weapons).']
    assert _said(host, b'ps lock weapon') == [
        b'Weapons locked: your sets will not change the weapons you are holding until you press Weapon Lock again.']
    _engage(host)
    assert b'main' not in _latest_gear(host) and b'sub' not in _latest_gear(host)   # frozen
    assert _said(host, b'ps lock weapon') == [b'Weapon Set: Default (your sets choose your weapons).']
    assert _latest_gear(host)[b'main'] == b'Naegling'
    _said(host, b'ps lock weapon')                                                   # freeze again
    assert _cycle(host, 1) == [b'Magic']                 # cycling from a freeze picks the first set
    assert _latest_gear(host)[b'main'] == b'Nibiru Cudgel'


def test_a_picked_set_that_stops_fitting_the_subjob_falls_back_to_default(lua):
    host = _rdm(lua, 'NIN')
    _said(host, b'ps weapon NaeglingDW')
    start = len(host[b'messages'])
    _set_sub(host, 'WHM', 3)
    lines = [host[b'messages'][i] for i in range(start + 1, len(host[b'messages']) + 1)]
    assert any(b'Weapon Set NaeglingDW dual wields, and /WHM cannot dual wield (use /NIN or /DNC). '
               b'Weapon Set: Default (your sets choose your weapons).' in line for line in lines)
    _engage(host)
    assert _latest_gear(host)[b'main'] == b'Naegling' and _latest_gear(host)[b'sub'] == b'Genmei Shield'
    refused = _said(host, b'ps weapon NaeglingDW')
    assert refused == [b'Weapon Set NaeglingDW dual wields, and /WHM cannot dual wield (use /NIN or /DNC).']


def test_subjobs_field_narrows_a_weapon_set_and_is_only_allowed_on_weapon_sets(lua):
    host = _rdm(lua, 'WHM', {('weapons', 'Scholar'): {'main': 'Bolelabunga', 'sub': 'Genmei Shield'}})
    raw = host[b'sources'][b'Sets/RDM.lua']
    host[b'sources'][b'Sets/RDM.lua'] = raw.replace(b"path = {'weapons', 'Scholar'},",
                                                    b"path = {'weapons', 'Scholar'}, subjobs = {'SCH'},")
    host[b'env'][b'file_unload']()
    host[b'env'][b'get_sets']()
    assert host[b'session'][b'state'] == b'ready'
    _mark_weapon(host, b'Demers. Degen +1')
    assert b'Scholar' not in _cycle(host, 3)
    assert _said(host, b'ps weapon Scholar') == [
        b'Weapon Set Scholar is only for /SCH, and your subjob is /WHM.']
    _set_sub(host, 'SCH', 20)
    assert _said(host, b'ps weapon Scholar')[0].startswith(b'Weapon Set: Scholar')

    host[b'sources'][b'Sets/RDM.lua'] = raw.replace(b"path = {'idle'},", b"path = {'idle'}, subjobs = {'SCH'},")
    host[b'env'][b'file_unload']()
    host[b'env'][b'get_sets']()
    assert host[b'session'][b'state'] != b'ready'
    assert any(b'subjobs is only allowed on a Weapon Set' in m for m in host[b'messages'].values())


def test_f6_rdm_nin_engaged_weapons_swap_once_unlocked(lua):
    # the owner, 2026-12-06 (F6): RDM/NIN, Cudgel worn and locked, engage, F9 to Accuracy, unlock: the Cudgel
    # never changed because engaged.DW (neck only) replaced engaged. The DW set is now laid over it.
    host = _rdm(lua, 'NIN')
    host[b'player'][b'equipment'][b'main'] = b'Nibiru Cudgel'
    host[b'player'][b'equipment'][b'sub'] = b'Ammurapi Shield'
    _said(host, b'ps lock weapon')
    _engage(host)
    assert _last_paths(host) == [(b'engaged',), (b'engaged', b'DW')]
    assert b'main' not in _latest_gear(host)
    _said(host, b'ps mode engaged Accuracy')
    assert _last_paths(host) == [(b'engaged',), (b'engaged', b'Accuracy'), (b'engaged', b'DW', b'Accuracy')]
    _said(host, b'ps lock weapon')
    gear = _latest_gear(host)
    assert gear[b'main'] == b'Naegling' and gear[b'sub'] == b'Genmei Shield'
    assert gear[b'body'] == b'Accuracy Body' and gear[b'neck'] == b'DW Accuracy Neck'


def _sch_cp(lua):
    host = _wave1_host(lua, 'SCH', {
        ('idle',): {'head': 'Idle Hat', 'back': "Lugh's Cape"},
        ('idle', 'Town'): {'body': 'Town Body'},
        ('utility', 'CP'): {'back': 'Mecisto. Mantle'},
    }, sub_job='RDM', sub_job_id=5, settings_lua=SETTINGS_CP)
    for row in host[b'env'][b'gearswap'][b'res'][b'items'].values():
        if row[b'en'] == b'Mecisto. Mantle':
            row[b'enl'] = b'mecistopins mantle'     # GearSwap reports the short name; the list has the long one
    return host


def _cp_off_brings_the_idle_cape_back(lua, area):
    host = _sch_cp(lua)
    env, equipment = host[b'env'], host[b'player'][b'equipment']
    if area:
        host[b'world'][b'area'] = area
    env[b'status_change'](b'Idle')
    if area:
        assert _last_paths(host) == [(b'idle',), (b'idle', b'Town')]   # Town is laid over idle too
    equipment[b'back'] = b"Lugh's Cape"
    env[b'self_command'](b'ps toggle cp')
    assert _latest_gear(host)[b'back'] == b'Mecisto. Mantle'
    equipment[b'back'] = b'Mecisto. Mantle'
    env[b'self_command'](b'ps toggle cp')
    assert _latest_gear(host)[b'back'] == b"Lugh's Cape"
    return host


def test_f7_cp_off_takes_the_cp_mantle_off_in_the_field(lua):
    _cp_off_brings_the_idle_cape_back(lua, None)


def test_f7_cp_off_takes_the_cp_mantle_off_in_town(lua):
    _cp_off_brings_the_idle_cape_back(lua, b'Lower Jeuno')


def test_f7_a_mantle_worn_by_hand_with_cp_off_stays_on(lua):
    host = _cp_off_brings_the_idle_cape_back(lua, None)
    equipment = host[b'player'][b'equipment']
    equipment[b'back'] = b'Mecisto. Mantle'              # put on by hand after CP went off
    count = len(host[b'equipped'])
    host[b'env'][b'status_change'](b'Idle')
    assert len(host[b'equipped']) > count and b'back' not in _latest_gear(host)
