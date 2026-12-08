"""S11: every job's AF / Relic / Empyrean armour, tier read from the inventory scan by item ID."""
from vanadiel_nexus.core import jse_armor
from vanadiel_nexus.core.jse_armor import JOBS, NOT_OWNED, SETS, SLOTS, catalog, match_old_record, rows


def test_every_job_has_all_fifteen_pieces_with_every_tier():
    pieces = catalog()
    assert sorted(pieces) == sorted(JOBS)
    seen = set()
    for job in JOBS:
        for set_name in SETS:
            for slot in SLOTS:
                piece = pieces[job][set_name][slot]
                tiers = ['NQ', '+1', '+2', '+3'] + ([] if set_name == 'Empyrean' else ['+4'])
                assert list(piece['ids']) == tiers, (job, set_name, slot)
                for ids in piece['ids'].values():
                    assert ids and not seen & set(ids), (job, set_name, slot)  # no item in two places
                    seen |= set(ids)
    assert pieces['RDM']['AF']['Head']['name'] == 'Atrophy Chapeau'
    assert pieces['RDM']['Relic']['Legs']['name'] == 'Vitiation Tights'
    assert pieces['RDM']['Empyrean']['Legs']['name'] == 'Lethargy Fuseau'


def test_best_tier_and_its_bag_for_the_chosen_character_only():
    fuseau = catalog()['RDM']['Empyrean']['Legs']['ids']
    chapeau = catalog()['RDM']['AF']['Head']['ids']
    inventory = [{'character': 'Main', 'item_id': fuseau['+1'][0], 'bag': 'Safe'},
                 {'character': 'Main', 'item_id': fuseau['+2'][0], 'bag': 'Wardrobe 3'},
                 {'character': 'Alt', 'item_id': fuseau['+3'][0], 'bag': 'Wardrobe'},
                 {'character': 'Alt', 'item_id': chapeau['+4'][0], 'bag': 'Wardrobe'}]
    got = {r['id']: r for r in rows('RDM', inventory, 'Main')}
    assert len(got) == 15
    legs = got['rdm-empyrean-legs']
    assert (legs['tier'], legs['location'], legs['name']) == ('+2', 'Wardrobe 3', 'Lethargy Fuseau +2')
    assert legs['item_id'] == fuseau['+2'][0] and legs['owned'] and legs['max_tier'] == '+3'
    head = got['rdm-af-head']
    assert (head['tier'], head['owned'], head['name'], head['location']) == (NOT_OWNED, False, 'Atrophy Chapeau', '')
    assert head['max_tier'] == '+4'
    # No character known yet: every character's bags count
    assert {r['id']: r['tier'] for r in rows('RDM', inventory)}['rdm-empyrean-legs'] == '+3'


def test_race_versions_count_as_the_same_piece():
    """DNC head and body exist once per race; either copy is the piece."""
    ids = catalog()['DNC']['AF']['Head']['ids']['+3']
    assert len(ids) == 2
    got = {r['id']: r['tier'] for r in rows('DNC', [{'character': 'Me', 'item_id': ids[1], 'bag': 'Safe'}], 'Me')}
    assert got['dnc-af-head'] == '+3'


def test_hand_typed_records_find_their_piece():
    assert match_old_record('BLU', {'set': 'AF', 'slot': 'Head'}) == 'blu-af-head'
    assert match_old_record('RDM', {'set': 'Empyrean', 'slot': 'legs'}) == 'rdm-empyrean-legs'
    assert match_old_record('WAR', {'set': 'Empy', 'slot': 'Body'}) == 'war-empyrean-body'
    assert match_old_record('RDM', {'set': 'Odyssey', 'slot': 'Head'}) == ''
    assert match_old_record('RDM', {'set': 'AF', 'slot': 'Ring'}) == ''
    assert jse_armor.max_tier('Empyrean') == '+3' and jse_armor.max_tier('AF') == '+4'
