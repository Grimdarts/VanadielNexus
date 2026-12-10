"""S14: the next upgrade stage for what the scan says you own."""
from vanadiel_nexus.core import jse_armor, jse_upgrades


def _row(job, set_name, slot, inventory):
    by_id = jse_upgrades.owned_by_id(inventory)
    row = next(r for r in jse_armor.rows(job, inventory) if r['set'] == set_name and r['slot'] == slot)
    return jse_upgrades.apply(row, by_id)


def _stages(job, set_name, slot):
    return jse_upgrades.piece(job, set_name, slot)['stages']


def test_nothing_owned_starts_at_the_first_piece_you_can_get():
    row = _row('RDM', 'Empyrean', 'Legs', [])
    assert row['tier'] == 'None' and not row['owned']
    assert row['next_stage']['step'] == 'obtain'
    assert row['next_stage']['result']['name'] == "Estoqueur's Fuseau"
    assert row['next_step'].startswith("Get Estoqueur's Fuseau")


def test_an_old_pre_reforge_piece_is_followed_and_reforging_is_the_main_route():
    old_plus_one = next(s for s in _stages('RDM', 'Empyrean', 'Legs')
                        if s['result']['name'] == "Estoqueur's Fuseau +1")['result']['item_id']
    row = _row('RDM', 'Empyrean', 'Legs', [{'item_id': old_plus_one, 'bag': 'Mog Safe', 'count': 1}])
    assert (row['tier'], row['name'], row['location'], row['owned']) == ('Old', "Estoqueur's Fuseau +1",
                                                                         'Mog Safe', True)
    assert row['next_stage']['step'] == 'reforge'
    assert row['next_stage']['result']['name'] == 'Lethargy Fuseau'
    assert [s['result']['name'] for s in row['alternatives']] == ["Estoqueur's Fuseau +2"]
    assert {m['name'] for m in jse_upgrades.materials(row['next_stage'])} >= {"Rem's Tale Ch.4"}


def test_a_reforged_tier_leads_to_the_next_tier():
    ids = jse_armor.catalog()['RDM']['Empyrean']['Legs']['ids']
    row = _row('RDM', 'Empyrean', 'Legs', [{'item_id': ids['+2'][0], 'bag': 'Wardrobe 7', 'count': 1}])
    assert row['tier'] == '+2'
    assert row['next_stage']['result']['tier'] == '+3'
    assert row['next_stage']['needs_item_id'] == ids['+2'][0]
    assert not row['at_top']


def test_the_top_tier_has_nothing_left():
    ids = jse_armor.catalog()['RDM']['AF']['Body']['ids']
    row = _row('RDM', 'AF', 'Body', [{'item_id': ids['+4'][0], 'bag': 'Wardrobe', 'count': 1}])
    assert row['at_top'] and row['next_stage'] is None
    assert row['next_step'] == 'Fully upgraded'


def test_every_owned_tier_of_every_piece_has_a_way_forward():
    """No dead ends: every item a stage produces (below the top) has a next stage."""
    for job, sets in jse_upgrades.catalog().items():
        for set_name, slots in sets.items():
            top = jse_armor.max_tier(set_name)
            for slot, found in slots.items():
                assert jse_upgrades.next_stages(found), (job, set_name, slot)
                for stage in found['stages']:
                    result = stage['result']
                    if result['tier'] == top:
                        continue
                    tier = 'Old' if result['tier'] == 'old' else result['tier']
                    following = jse_upgrades.next_stages(found, result['item_id'], tier)
                    assert following, (job, set_name, slot, result['name'])
