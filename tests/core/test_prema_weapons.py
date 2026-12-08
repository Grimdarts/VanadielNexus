"""S11: PREMA weapons read from the scan (Jason's call CLAUDE-20261208-01: owned at any stage + Add weapon)."""
from vanadiel_nexus.core import prema_weapons
from vanadiel_nexus.core.prema_weapons import TYPES, catalog, find, for_job, job_label, owned


def test_list_covers_every_type_with_ids_from_the_game():
    weapons = catalog()
    assert {w['type'] for w in weapons} == set(TYPES)
    assert len({w['name'] for w in weapons}) == len(weapons)
    ids = [i for w in weapons for i, _stage in w['stages']]
    assert len(ids) == len(set(ids))
    assert find('nirvana')['jobs'] == ['SMN'] and find('Tizona')['type'] == 'Mythic'
    assert all(w['jobs'] for w in weapons)


def test_best_stage_owned_for_the_chosen_character():
    nirvana = find('Nirvana')['stages']
    inventory = [{'character': 'Main', 'item_id': nirvana[0][0], 'bag': 'Safe'},
                 {'character': 'Main', 'item_id': nirvana[-1][0], 'bag': 'Wardrobe'},
                 {'character': 'Alt', 'item_id': find('Tizona')['stages'][0][0], 'bag': 'Safe'}]
    got = owned(inventory, 'Main')
    assert [(w['name'], w['stage'], w['location']) for w in got] == [('Nirvana', 'Item level 119', 'Wardrobe')]
    assert {w['name'] for w in owned(inventory)} == {'Nirvana', 'Tizona'}   # no character known: all


def test_add_weapon_list_is_the_jobs_own_weapons():
    names = [w['name'] for w in for_job('SMN')]
    assert 'Nirvana' in names and 'Tizona' not in names
    order = [TYPES.index(w['type']) for w in for_job('SMN')]
    assert order == sorted(order)                                  # Relic first, Prime last
    assert job_label({'jobs': ['RDM', 'PLD', 'BLU']}) == 'RDM/PLD/BLU'
    assert job_label({'jobs': ['WAR', 'PLD', 'DRK', 'RUN']}) == 'WAR/PLD +2'
    assert prema_weapons.find('Gaunab') is None
