"""Unit tests for vanadiel_nexus.core.g13_details (S59 option 1 details card)."""
from pathlib import Path

from vanadiel_nexus.core import g13_details, hotkey_profile, skillchains


def _write_res(windower: Path) -> None:
    res = windower / 'res'
    res.mkdir(parents=True, exist_ok=True)
    (res / 'spells.lua').write_text(
        '\n'.join([
            'return {',
            '    [4] = {id=4,en="Cure IV",cast_time=2.5,mp_cost=88,recast=8,levels={[3]=41,[5]=48},prefix="/magic",targets=63,type="WhiteMagic"},',
            '    [106] = {id=106,en="Phalanx",levels={[5]=33,[22]=68},prefix="/magic",targets=1,type="WhiteMagic"},',
            '    [338] = {id=338,en="Utsusemi: Ichi",cast_time=4,mp_cost=0,recast=30,levels={[13]=12},prefix="/ninjutsu",targets=1,type="Ninjutsu"},',
            '    [840] = {id=840,en="Foil",cast_time=1,mp_cost=48,recast=45,levels={[22]=58},prefix="/magic",targets=1,type="WhiteMagic"},',
            '    [999] = {id=999,en="Long Buff",cast_time=3,mp_cost=60,recast=150,levels={[5]=99},prefix="/magic",targets=1,type="WhiteMagic"},',
            '}',
        ]),
        encoding='utf-8',
    )
    (res / 'job_abilities.lua').write_text(
        '\n'.join([
            'return {',
            '    [35] = {id=35,en="Provoke",mp_cost=0,tp_cost=0,prefix="/jobability",targets=32,type="JobAbility"},',
            '    [192] = {id=192,en="Curing Waltz III",mp_cost=0,tp_cost=500,prefix="/jobability",targets=63,type="Waltz"},',
            '    [358] = {id=358,en="Ignis",mp_cost=1,tp_cost=0,prefix="/jobability",targets=1,type="Rune"},',
            '    [526] = {id=526,en="Holy Mist",mp_cost=152,tp_cost=0,prefix="/pet",targets=32,type="BloodPactRage"},',
            '}',
        ]),
        encoding='utf-8',
    )
    (res / 'weapon_skills.lua').write_text(
        '\n'.join([
            'return {',
            '    [22] = {id=22,en="Energy Drain",prefix="/weaponskill",skill=2,skillchain_a="",skillchain_b="",skillchain_c="",targets=32},',
            '    [42] = {id=42,en="Savage Blade",prefix="/weaponskill",skill=3,skillchain_a="Fragmentation",skillchain_b="Scission",skillchain_c="",targets=32},',
            '    [61] = {id=61,en="Dimidiation",prefix="/weaponskill",skill=4,skillchain_a="Light",skillchain_b="Fragmentation",skillchain_c="",targets=32},',
            '}',
        ]),
        encoding='utf-8',
    )


def test_cost_recast_text_truthful_and_omits_unknown(tmp_path):
    windower = tmp_path / 'Windower4'
    _write_res(windower)
    w = str(windower)

    assert g13_details.cost_recast_text({'command': 'ma', 'args': ['Cure IV', '<stpc>']}, w) == '88 MP · 2.5s cast · 8s recast'
    assert g13_details.cost_recast_text({'command': 'ma', 'args': ['Foil', '<me>']}, w) == '48 MP · 1s cast · 45s recast'
    assert g13_details.cost_recast_text({'command': 'ma', 'args': ['Utsusemi: Ichi']}, w) == '4s cast · 30s recast'
    assert g13_details.cost_recast_text({'command': 'ma', 'args': ['Long Buff']}, w) == '60 MP · 3s cast · 2m 30s recast'

    # Spell without cost/recast fields in res -> absent, never guessed
    assert g13_details.cost_recast_text({'command': 'ma', 'args': ['Phalanx']}, w) == ''

    # Job abilities: real TP cost and Blood Pact MP cost shown; Rune charge count (mp_cost=1) & Provoke omitted
    assert g13_details.cost_recast_text({'command': 'ja', 'args': ['Curing Waltz III']}, w) == '500 TP'
    assert g13_details.cost_recast_text({'command': 'pet', 'args': ['Holy Mist']}, w) == '152 MP'
    assert g13_details.cost_recast_text({'command': 'ja', 'args': ['Ignis']}, w) == ''
    assert g13_details.cost_recast_text({'command': 'ja', 'args': ['Provoke']}, w) == ''

    # Weapon skills and addons have no resource cost/recast -> omitted
    assert g13_details.cost_recast_text({'command': 'ws', 'args': ['Dimidiation']}, w) == ''
    assert g13_details.cost_recast_text({'command': 'addon', 'args': ['checkparam.self']}, w) == ''
    assert g13_details.cost_recast_text({'remove': True}, w) == ''


def test_partners_use_effective_bindings_and_calculator_aftermath(tmp_path):
    _write_res(tmp_path)
    resource = tmp_path / 'res' / 'weapon_skills.lua'
    resource.write_text(resource.read_text(encoding='utf-8').replace(
        'skillchain_a="Fragmentation",skillchain_b="Scission"',
        'skillchain_a="Distortion",skillchain_b="Scission"',
    ), encoding='utf-8')
    ws = lambda name: {'command': 'ws', 'args': [name]}
    picked = ws('Dimidiation')
    blade = ws('Savage Blade')
    controls = {'shared': {'M1': {1: picked, 2: blade}},
                'jobs': {'RUN': {'subjobs': {'WAR': {'M1': {2: {'remove': True}}}}}}}
    query = lambda **kw: g13_details.skillchain_partners(
        picked, str(tmp_path), controls, main_job='RUN', **kw,
    )
    assert query(sub_job='WAR') == ()
    assert query() == (g13_details.SkillchainPartner('Savage Blade', 'Distortion', None),)
    doc = hotkey_profile.HotkeysDoc(shared={'^%f3': hotkey_profile.HotkeyEntry('ws', ('Savage Blade',))})
    planned = (skillchains.PartyAction('Player', 'Savage Blade', ('Light',), 3),)
    assert query(sub_job='WAR', hotkeys_doc=doc, planned_actions=planned) == (
        g13_details.SkillchainPartner('Savage Blade', 'Radiance', 'Double Light'),
    )


def test_can_use_distinguishes_level_subjob_and_unconfirmed_unlocks(tmp_path):
    _write_res(tmp_path)
    get = lambda command, name, **kwargs: g13_details.can_use_action(
        {'command': command, 'args': [name]}, str(tmp_path), main_job='RUN', main_level=99, **kwargs,
    )
    assert get('ja', 'Provoke', sub_job='WAR', sub_level=15).status == 'yes'
    too_low = get('ja', 'Provoke', sub_job='WAR', sub_level=4)
    assert too_low.status == 'no' and 'subjob' in too_low.reason
    assert get('ja', 'Provoke', sub_job='WAR').status == 'unknown'
    assert get('ma', 'Foil').status == 'unknown'
    assert get('ma', 'Foil', learned_spell_ids={840}).status == 'yes'
    assert get('ma', 'Utsusemi: Ichi').status == 'no'
    assert get('ws', 'Dimidiation', combat_skills={4: 0}).status == 'unknown'
    assert get('ws', 'Dimidiation', available_weapon_skill_ids={61}).status == 'yes'


def test_can_use_checks_weapon_skill_access_on_both_active_jobs(tmp_path):
    _write_res(tmp_path)
    entry = {'command': 'ws', 'args': ['Savage Blade']}

    def availability(**kwargs):
        return g13_details.can_use_action(entry, str(tmp_path), main_job='WHM', main_level=99, **kwargs)

    unavailable = g13_details.ActionAvailability('no', 'Requires a job with Sword skill.')
    assert availability(sub_job='BLM', sub_level=49) == unavailable
    assert availability(available_weapon_skill_ids={42}) == unavailable
    assert availability(sub_job='RDM', sub_level=49).status == 'unknown'
    assert availability(sub_job='RDM', sub_level=49, available_weapon_skill_ids={42}).status == 'yes'


def test_skillchain_details_present_for_ws_with_properties_and_absent_otherwise(tmp_path):
    windower = tmp_path / 'Windower4'
    _write_res(windower)
    w = str(windower)

    dim = g13_details.skillchain_details({'command': 'ws', 'args': ['Dimidiation', '<t>']}, w)
    assert dim is not None
    assert dim.properties == ('Light', 'Fragmentation')
    assert dim.properties_text == 'Light / Fragmentation'
    assert ('Light', 'Double Light') in dim.closes
    assert ('Fusion', 'Light') in dim.closes
    assert 'Light → Double Light' in dim.closes_text()
    assert 'Fusion → Light' in dim.closes_text()

    # Weapon skill with empty skillchain properties -> None
    assert g13_details.skillchain_details({'command': 'ws', 'args': ['Energy Drain']}, w) is None
    # Non-WS action -> None
    assert g13_details.skillchain_details({'command': 'ma', 'args': ['Foil']}, w) is None


def test_other_bindings_finds_other_g13_keys_and_same_job_hotkeys():
    controls = {
        'shared': {
            'M3': {10: {'command': 'ps.cycle', 'args': ['idle'], 'label': 'Idle'}},
        },
        'jobs': {
            'RUN': {
                'all': {
                    'M1': {
                        1: {'command': 'ws', 'args': ['Dimidiation', '<t>'], 'label': 'Dimidiation'},
                        4: {'command': 'ma', 'args': ['Foil', '<me>'], 'label': 'Foil'},
                    },
                    'M2': {
                        5: {'command': 'ws', 'args': ['Dimidiation'], 'label': 'Dimidiation'},
                        6: {'command': 'ma', 'args': ['Foil', '<me>'], 'label': 'Foil'},
                    },
                },
                'subjobs': {
                    'WAR': {
                        'M2': {
                            6: {'remove': True},  # Disabled on RUN/WAR, must not appear in Also on!
                        },
                    },
                },
            },
        },
    }
    doc = hotkey_profile.HotkeysDoc(
        shared={
            '^%f3': hotkey_profile.HotkeyEntry('ws', ('Dimidiation', '<t>')),
            '^%f4': hotkey_profile.HotkeyEntry('ma', ('Foil', '<me>')),
        },
        jobs={
            'RUN': {
                '^%f4': hotkey_profile.HotkeyEntry(remove=True),  # Removed for RUN
                '!%1': hotkey_profile.HotkeyEntry('ps.cycle', ('idle',)),
            },
            'BLM': {
                '^%f5': hotkey_profile.HotkeyEntry('ws', ('Dimidiation',)),  # Other job: must not appear on RUN
            },
        },
    )

    dim_entry = controls['jobs']['RUN']['all']['M1'][1]
    refs = g13_details.other_bindings(
        controls, main_job='RUN', sub_job='WAR',
        current_bank='M1', current_key=1, current_entry=dim_entry, hotkeys_doc=doc,
    )
    assert [(r.kind, r.label) for r in refs] == [('g13', 'M2 G5'), ('hotkey', 'Ctrl+F3')]

    # Foil on RUN/WAR has M2 G6 disabled by tombstone and ^%f4 removed for RUN -> no other bindings!
    foil_entry = controls['jobs']['RUN']['all']['M1'][4]
    foil_refs = g13_details.other_bindings(
        controls, main_job='RUN', sub_job='WAR',
        current_bank='M1', current_key=4, current_entry=foil_entry, hotkeys_doc=doc,
    )
    assert foil_refs == ()

    # Shared Idle on M3 G10 matches RUN hotkey Alt+1
    idle_entry = controls['shared']['M3'][10]
    idle_refs = g13_details.other_bindings(
        controls, main_job='RUN', sub_job='WAR',
        current_bank='M3', current_key=10, current_entry=idle_entry, hotkeys_doc=doc,
    )
    assert [(r.kind, r.label) for r in idle_refs] == [('hotkey', 'Alt+1')]
