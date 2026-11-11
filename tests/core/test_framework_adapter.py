"""B4: Nova's rdm_slice1 response as a JobRead with provenance."""
from pathlib import Path

import pytest

pytest.importorskip('lupa')

from vanadiel_nexus.core import framework_adapter, framework_read  # noqa: E402

FIXTURE = Path(__file__).resolve().parents[2] / 'gearswap' / 'tests' / 'fixtures' / 'rdm_slice1'


@pytest.fixture(scope='module')
def result():
    return framework_read.run({'profile_dir': str(FIXTURE)})


def adapt(result, **kw):
    return framework_adapter.to_job_read(result['response'], 'Fictionalred', kw.get('job', 'RDM'), '',
                                         str(FIXTURE), str(FIXTURE / 'Fictionalred_RDM.lua'), result['files'])


def test_definitions_become_sets_with_their_aliases(result):
    read = adapt(result)
    by_path = {s.path: s for s in read.sets}
    assert 'sets.midcast.Cure' in by_path and 'sets.midcast.Cure.LightDayWeather' in by_path
    cure = by_path['sets.midcast.Cure']
    assert cure.definition_id == 'cure' and cure.keys == ['midcast', 'Cure']
    assert 'sets.midcast.CureByTier[1]' in cure.aliases
    info = read.framework
    assert info.definition_by_path['sets.midcast.CureByTier[1]'] == 'cure'
    assert info.path_by_definition['lightCure'] == 'sets.midcast.Cure.LightDayWeather'
    assert info.layers == [{'action': 'cure_light_day_weather', 'definition_ids': ['cure', 'lightCure']}]
    assert set(info.hashes) == {'Profile.lua', 'Equipment.lua', 'Settings.lua', 'Hotkeys.lua', 'Sets/RDM.lua'}
    assert read.path.endswith('Fictionalred_RDM.lua') and not read.error


def test_slot_states_map_to_pieces_and_omitted(result):
    read = adapt(result)
    cure = next(s for s in read.sets if s.definition_id == 'cure')
    body, head, sub = cure.pieces['body'], cure.pieces['head'], cure.pieces['sub']
    assert body.name == 'Fableweave Coat' and body.augments == ['Cure potency +7%', 'Healing magic skill +3']
    assert not body.inherited_from                                   # set here
    assert head.name == 'Mendercloth Hood' and head.inherited_from.startswith('sets.')   # "From <set>"
    assert sub.empty and sub.inherited_from                          # an inherited unequip
    assert 'neck' in cure.omitted and 'neck' not in cure.pieces      # "Left empty"
    assert all(cure.pieces.get(s) is None for s in framework_adapter.SLOTS
               if read.framework.provenance[('cure', s)]['state'] == 'not_specified')
    light = next(s for s in read.sets if s.definition_id == 'lightCure')
    sash = light.pieces['waist']
    assert sash.name == 'Dayglass Sash' and sash.bag == 'Wardrobe 2' and sash.priority is not None


def test_unusable_responses_raise_with_the_reason(result):
    with pytest.raises(framework_adapter.AdapterError, match='no BLU sets'):
        adapt(result, job='BLU')
    with pytest.raises(framework_adapter.AdapterError, match='not supported'):
        framework_adapter.to_job_read({'response_version': 9, 'ok': True}, 'x', 'RDM', '', '', '')
    bad = framework_read.failure('exceeded depth limit 64', 'Sets/RDM.lua')
    with pytest.raises(framework_adapter.AdapterError, match='Sets/RDM.lua: exceeded depth'):
        framework_adapter.to_job_read(bad, 'x', 'RDM', '', '', '')
