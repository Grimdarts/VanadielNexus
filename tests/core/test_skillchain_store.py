"""The Skillchain Calculator remembers its party, settings and named parties (decision CLAUDE-20261221-02, A and B)."""
import json

import pytest

from vanadiel_nexus.core.skillchain_party import AeonicAftermath, ExtraSelection, PartyMember
from vanadiel_nexus.core.skillchain_store import SavedParty, SkillchainStore

FULL = PartyMember('Vanguard', 1, 99, (21621, 21485), (34, 42), AeonicAftermath(21485, 3),
                   ExtraSelection((7, 8), 'Ifrit', True, 3), 2)
PLAIN = PartyMember('Blade', 12, 99, (21954,), (156,))


def test_everything_survives_a_restart(tmp_path):
    store = SkillchainStore(str(tmp_path))
    assert store.current == SavedParty() and store.settings == {} and store.saved == {}
    store.remember(SavedParty((FULL, PLAIN), True), {'steps': 5})
    store.save_party(' Omen group ', SavedParty((PLAIN,)))

    again = SkillchainStore(str(tmp_path))
    assert again.current == SavedParty((FULL, PLAIN), True)
    assert again.settings == {'steps': 5}
    assert again.saved == {'Omen group': SavedParty((PLAIN,))}


def test_saving_the_same_name_replaces_and_removing_keeps_the_rest(tmp_path):
    store = SkillchainStore(str(tmp_path))
    store.save_party('Omen', SavedParty((PLAIN,)))
    store.save_party('Sortie', SavedParty((PLAIN,), True))
    store.save_party('OMEN', SavedParty((FULL,)))
    assert store.saved['OMEN'].members == (FULL,) and 'Omen' not in store.saved
    store.remove_party('OMEN')
    assert list(SkillchainStore(str(tmp_path)).saved) == ['Sortie']
    with pytest.raises(ValueError):
        store.save_party('  ', SavedParty((PLAIN,)))


def test_damaged_rows_are_skipped_and_good_ones_kept(tmp_path):
    good = {'name': 'Blade', 'job_id': 12, 'level': 99, 'weapon_ids': [21954], 'confirmed_skill_ids': [156]}
    rows = [good, {}, 'text', None, {**good, 'name': 'X', 'job_id': 'SAM'}, {**good, 'name': 'Y', 'weapon_ids': 5},
            {**good, 'name': 'Z', 'aftermath': {'level': 3}}, {**good, 'name': 'blade'}, {**good, 'name': 'W', 'max_steps': 9}]
    (tmp_path / 'skillchain_parties.json').write_text(json.dumps({
        'current': {'members': rows}, 'settings': [], 'saved': {'Fine': {'members': [good]}, 'Empty': {'members': [{}]}, 'Bad': 3},
    }), encoding='utf-8')
    store = SkillchainStore(str(tmp_path))
    assert store.current.members == (PLAIN,)
    assert store.settings == {} and list(store.saved) == ['Fine']


def test_without_a_data_folder_nothing_is_written(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    store = SkillchainStore()
    store.remember(SavedParty((PLAIN,)), {})
    assert store.current.members == (PLAIN,) and not list(tmp_path.iterdir())
