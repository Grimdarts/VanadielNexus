import pytest

from vanadiel_nexus.core import jse_accessories as jse
from vanadiel_nexus.core.jse_armor import JOBS


def inventory_row(item_id, bag='Inventory', character='Alice', **fields):
    return dict(item_id=item_id, character=character, bag=bag, **fields)


def test_catalog_covers_each_job_and_tier_once():
    assert tuple(jse.CATALOG) == JOBS
    assert all(tuple(tiers) == jse.TIERS
               for job in jse.CATALOG.values() for tiers in job.values())
    ids = [item['item_id'] for job in jse.CATALOG.values()
           for tiers in job.values() for item in tiers.values()]
    assert ids == list(range(25417, 25549))
    assert jse.CATALOG['PLD']['neck']['+1']['item_id'] == 25454
    assert jse.CATALOG['SCH']['earring']['+1']['name'] == 'Arbatel Earring +1'
    assert [jse.TOTAL_RP_AT_RANK[cap] for cap in jse.NECK_RANK_CAPS.values()] == [5950, 13060, 25150]


def test_character_tiers_copies_and_direct_acquisition():
    rows = [
        inventory_row(25441),
        inventory_row(25442, 'Wardrobe 8', jse_neck=dict(rank=13, path='A', rp_earned=20)),
        inventory_row(25443, character='Bob'),
        inventory_row(25444, augments='System: 1 ID: 1676 Val: 0, Accuracy+7, Mag. Acc.+7'),
        inventory_row(25445, 'Mog Safe 2', jse_earring_augments=['Accuracy+11', 'Mag. Acc.+11']),
        inventory_row(25445, 'Wardrobe 6', jse_earring_augments=['Accuracy+15', 'Mag. Acc.+15']),
    ]
    neck, earring = jse.progress('rdm', rows, ' ALICE ').values()
    assert neck['owned_tier'] == '+1'
    assert set(neck['copies_by_tier']) == {'NQ', '+1'}
    assert neck['copies_by_tier']['+1'] == [
        dict(item_id=25442, name='Dls. Torque +1', bag='Wardrobe 8', path='A',
             rank=13, rank_cap=20, rp_to_next=840, rp_to_cap=8930),
    ]
    assert neck['next_step']['item_id'] == 25443 and 'HQ2' in neck['next_step']['instructions']
    assert earring['owned_tier'] == '+1'
    assert earring['copies_by_tier']['NQ'][0]['augment_lines'] == ('Accuracy+7', 'Mag. Acc.+7')
    assert [(copy['bag'], copy['augment_lines']) for copy in earring['copies_by_tier']['+1']] == [
        ('Mog Safe 2', ('Accuracy+11', 'Mag. Acc.+11')), ('Wardrobe 6', ('Accuracy+15', 'Mag. Acc.+15')),
    ]
    assert 'Old Case +2' in earring['next_step']['instructions']
    assert jse.progress('RDM', rows, 'Bob')['neck']['next_step'] is None
    assert jse.progress('RDM', rows, '')['neck']['owned_tier'] is None


@pytest.mark.parametrize(('fields', 'rank', 'to_next', 'to_cap'), [
    ({'augments': 'Rank 20, Path: A'}, 20, None, None),
    ({'augments': 'Rank 25, Path: A'}, 25, 0, 0),
    ({'augments': 'Rank 13, Path: A', 'jse_neck': {}}, None, None, None),
    ({'jse_neck': dict(rank=26, path='A', rp_earned=0)}, None, None, None),
    ({'jse_neck': dict(rank=13, path='B', rp_earned=0)}, None, None, None),
    ({'jse_neck': dict(rank=13, path='A', rp_earned=860)}, 13, None, None),
    ({'jse_neck': dict(rank=20, path='A', rp_earned=0)}, 20, 1960, 12090),
    ({'jse_neck': dict(rank=24, path='A', rp_earned=2909)}, 24, 1, 1),
])
def test_rank_rp_known_only_for_valid_observations(fields, rank, to_next, to_cap):
    result = jse.progress('RDM', [inventory_row(25443, **fields)], 'Alice')
    copy = result['neck']['copies_by_tier']['+2'][0]
    assert (copy['rank'], copy['rp_to_next'], copy['rp_to_cap']) == (rank, to_next, to_cap)


def test_unresolved_roll_and_missing_tiers():
    rows = [inventory_row(25444, jse_earring_augments=['System: 1 ID: 1676 Val: 0'])]
    result = jse.progress('RDM', rows, 'Alice')
    assert result['earring']['copies_by_tier']['NQ'][0]['augment_lines'] is None
    assert result['neck']['owned_tier'] is None
    assert result['neck']['next_step']['item_id'] == 25441
    assert not jse.progress('UNKNOWN', rows, 'Alice')
