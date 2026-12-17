from vanadiel_nexus.core.gear_guides import equipment_status, is_item_wishlisted, set_rows, track_item, track_set


def test_same_name_is_not_proof_of_augmented_target():
    target = {'item_id': 1, 'name': 'Nyame Mail', 'augmentable': True}
    inventory = [{'id': 1, 'name': 'Nyame Mail', 'character': 'Me', 'count': 1}]
    assert equipment_status(target, inventory, 'Me')[0] == 'Verify augments'


def test_short_resource_name_and_character_identity():
    target = {'item_id': 1, 'name': 'Adhemar Wristbands +1', 'aliases': ['Adhemar Wrist. +1']}
    inventory = [{'name': 'Adhemar Wrist. +1', 'character': 'ME', 'count': 1}]
    assert equipment_status(target, inventory, 'Me')[0] == 'Owned'
    assert equipment_status(target, inventory, 'Other')[0] == 'Other character'


def test_requirements_must_be_on_same_physical_copy():
    target = {'item_id': 1, 'name': 'Cape', 'requirements': {'augments': ['STR+30', 'Weapon skill damage +10%']}}
    inventory = [{'id': 1, 'name': 'Cape', 'count': 1, 'augments': 'STR+30'},
                 {'id': 1, 'name': 'Cape', 'count': 1, 'augments': 'Weapon skill damage +10%'}]
    assert equipment_status(target, inventory)[0] == 'Upgrade / verify'


def test_rank_not_reported_cannot_complete_target():
    target = {'name': 'Nyame Mail', 'requirements': {'rank': 25, 'path': 'B'}}
    inventory = [{'name': 'Nyame Mail', 'count': 1, 'augments': 'Rank 25'}]
    assert equipment_status(target, inventory)[0] == 'Upgrade / verify'
    inventory[0]['path'] = 'B'
    assert equipment_status(target, inventory)[0] == 'Owned'


def test_two_ring_slots_require_two_copies():
    target = {'item_id': 1, 'name': 'Ring'}
    rows = set_rows({'items': [target, target]}, [{'id': 1, 'name': 'Ring', 'count': 1}])
    assert all(row['status'] == 'Missing' for row in rows)


def test_import_is_idempotent_and_preserves_personal_goals():
    original = {'id': 'mine', 'name': 'My item'}
    db = {'wishlist': [original]}
    target = {'id': '123', 'url': 'https://www.ffxiah.com/item-sets/123', 'items': [{'item_id': 1, 'name': 'Piece'}]}
    assert track_set(db, target, 'NIN') == 1
    assert track_set(db, target, 'NIN') == 0
    assert db['wishlist'][0] is original


def test_previous_tier_is_an_upgrade_not_completed_target():
    target={'item_id':2,'name':'Hat +3','tier_family':[{'item_id':1,'name':'Hat +2'}]}
    status,detail=equipment_status(target,[{'item_id':1,'name':'Hat +2','character':'Me','count':1}],'Me')
    assert status=='Upgrade tier'
    assert 'Hat +2' in detail


def test_set_names_show_ffxi_abbreviations_in_capitals():
    # Catalog targets were title-cased from GearSwap names: "Dt Idle" must read "DT Idle". The stored
    # target stays as it is (saved guide choices key on it); only the displayed name changes.
    from vanadiel_nexus.core.gear_guides import display_set_name
    assert display_set_name('Dt Idle') == 'DT Idle'
    assert display_set_name('Engaged Dt - low-support') == 'Engaged DT - low-support'
    assert display_set_name('Enmity Ja') == 'Enmity JA'
    assert display_set_name('Sird Completion') == 'SIRD Completion'
    assert display_set_name('Self Phalanx Sird') == 'Self Phalanx SIRD'
    assert display_set_name('Upheaval Wsd') == 'Upheaval WSD'
    assert display_set_name('Quick Draw Tp') == 'Quick Draw TP'
    assert display_set_name('Pet Ws') == 'Pet WS'
    for unchanged in ('MC SIRD', 'DT Idle — staff', 'Absorb', 'Idle Fencer', 'Low Acc TP', 'GEO Drain/Aspir'):
        assert display_set_name(unchanged) == unchanged


def test_no_displayed_catalog_target_keeps_a_title_cased_abbreviation():
    import re
    from vanadiel_nexus.core.gear_guides import display_set_name
    from vanadiel_nexus.core.paths import resource_path
    with open(resource_path('gear_guides.json'), encoding='utf-8') as source:
        targets = set(re.findall(r'"target": "([^"]*)"', source.read()))
    leftovers = [t for t in map(display_set_name, targets)
                 if re.search(r'\b(Dt|Pdt|Mdt|Bdt|Ja|Ws|Wsd|Tp|Fc|Sird|Mab|Hp|Mp)\b', t)]
    assert targets and not leftovers


def test_lc7_owned_but_unmet_rows_say_why_in_plain_words():
    from vanadiel_nexus.core.gear_guides import revision_rows
    bags = ({'id': 10, 'en': 'Wardrobe 6', 'equippable': True},)
    stikini = {'slot': 'ring1', 'state': 'selected', 'item_id': 26184, 'requirements': {}}
    revision = {'slots': [stikini, {**stikini, 'slot': 'ring2'},
                          {'slot': 'back', 'state': 'selected', 'item_id': 26261,
                           'requirements': {'augments': ['"Dbl.Atk."+10']}}]}
    inventory = [{'character': 'Alice', 'item_id': 26184, 'bag_id': 10, 'count': 1},
                 {'character': 'Alice', 'item_id': 26261, 'bag_id': 10, 'augments': ['DEX+20']},
                 {'character': 'Alice', 'item_id': 26261, 'bag_id': 10, 'augments': ['INT+20']}]
    rows = {r['canonical_slot']: r for r in revision_rows(revision, inventory, 'Alice', bags=bags,
                                                          snapshot_available=True)}
    assert rows['ring1']['status'] == 'Ready' and rows['ring1']['detail'] == 'In Wardrobe 6.'
    assert rows['ring2']['detail'] == 'You own one; Ring 1 already uses it. This slot needs another copy.'
    assert rows['back']['detail'] == 'You own 2, but neither has what this set asks for: "Dbl.Atk."+10.'
    assert rows['head']['detail'] == "The guide doesn't say what goes here."
    text = ' '.join(r['detail'] for r in rows.values())
    for jargon in ('unreported', 'item ID', 'snapshot', 'allocated', 'Explicitly'):
        assert jargon not in text


def test_lc8_rows_use_player_words():
    """LC-8 / I-17: first wardrobe reads "Wardrobe 1", no "snapshot" status, no augment jargon on plain pieces."""
    from vanadiel_nexus.core.gear_guides import revision_rows
    bags = ({'id': 8, 'en': 'Wardrobe', 'equippable': True}, {'id': 5, 'en': 'Satchel', 'equippable': False})
    naegling = {'slot': 'main', 'state': 'selected', 'item_id': 21621, 'requirements': {}}
    sash = {'slot': 'waist', 'state': 'selected', 'item_id': 26335, 'requirements': {}}
    inventory = [{'character': 'Alice', 'item_id': 21621, 'bag_id': 8, 'count': 1},
                 {'character': 'Alice', 'item_id': 26335, 'bag_id': 5, 'count': 1}]
    rows = {r['canonical_slot']: r for r in revision_rows({'slots': [naegling, sash]}, inventory, 'Alice',
                                                          bags=bags, snapshot_available=True)}
    assert rows['main']['status'] == 'Ready' and rows['main']['detail'] == 'In Wardrobe 1.'
    assert rows['main']['requirement'] == 'Any copy'
    assert rows['waist']['status'] == 'Owned · not in a wardrobe'
    text = ' '.join(f"{r['status']} {r['detail']} {r['requirement']}" for r in rows.values())
    for jargon in ('snapshot', 'explicit', 'check bag'):
        assert jargon not in text


def test_track_item_preserves_augment_target_and_agrees_with_set_tracking():
    db = {'wishlist': []}
    item = {'item_id': 1, 'name': 'Cape', 'slot': 'Back',
            'requirements': {'rank': 15, 'path': 'A', 'augments': ['STR+30']},
            'requirement_note': 'Player target'}
    other_item = {'item_id': 2, 'name': 'Ring'}
    first = {'id': 'first', 'url': 'https://www.ffxiah.com/item-sets/1', 'items': [item]}
    second = {'id': 'second', 'url': 'https://www.ffxiah.com/item-sets/2', 'items': [item, other_item]}

    assert track_item(db, first, item, 'RDM')
    assert db['wishlist'] == [{
        'id': 'guide-RDM-first-1', 'name': 'Cape', 'job': 'RDM', 'slot': 'Back',
        'sourceType': 'Guide target', 'obtainHow': '', 'wikiUrl': first['url'],
        'guideSet': 'first', 'guideItemId': 1, 'guideTarget': item, 'pinned': False,
    }]
    assert not track_item(db, first, item, 'RDM')
    assert not track_item(db, second, item, 'RDM')
    assert track_set(db, second, 'RDM') == 1
    assert not track_item(db, first, other_item, 'RDM')
    assert track_item(db, second, item, 'BLM')


def test_wishlist_matches_older_rows_by_name_only_if_no_guide_item_id():
    target = {'item_id': 1, 'name': 'Test Cape'}
    old = {'id': 'personal', 'job': 'rdm', 'name': ' test cape '}
    db = {'wishlist': [old]}
    assert is_item_wishlisted(db, target, 'RDM')
    assert not is_item_wishlisted(db, target, 'BLM')
    assert not track_item(db, {'id': 'set'}, target, 'RDM')
    old['guideItemId'] = 2
    assert not is_item_wishlisted(db, target, 'RDM')


def test_s10_lower_tier_owned_says_upgrade_not_missing():
    """S10 (owner, 2026-12-08): guide wants Leth. Fuseau +3, he owns +2 → "Upgrade (have +2)", not Missing."""
    from types import SimpleNamespace
    from vanadiel_nexus.core.gear_guides import lower_tier_owned, revision_rows
    items = {1: SimpleNamespace(en='Leth. Fuseau +3'), 2: SimpleNamespace(en='Leth. Fuseau +2'),
             3: SimpleNamespace(en='Leth. Fuseau +1'), 4: SimpleNamespace(en='Atrophy Tights'),
             5: SimpleNamespace(en='Atrophy Tights +3'), 6: SimpleNamespace(en='Sroda Belt')}
    bags = ({'id': 8, 'en': 'Wardrobe', 'equippable': True},)
    revision = {'slots': [{'slot': 'legs', 'state': 'selected', 'item_id': 1, 'requirements': {}},
                          {'slot': 'feet', 'state': 'selected', 'item_id': 5, 'requirements': {}},
                          {'slot': 'waist', 'state': 'selected', 'item_id': 6, 'requirements': {}}]}
    inventory = [{'character': 'Alice', 'item_id': 3, 'bag_id': 8, 'count': 1},
                 {'character': 'Alice', 'item_id': 2, 'bag_id': 8, 'count': 1},
                 {'character': 'Alice', 'item_id': 4, 'bag_id': 8, 'count': 1},
                 {'character': 'Bob', 'item_id': 6, 'bag_id': 8, 'count': 1}]
    rows = {r['canonical_slot']: r for r in revision_rows(revision, inventory, 'Alice', items=items, bags=bags,
                                                          snapshot_available=True)}
    assert rows['legs']['status'] == 'Upgrade (have +2)'          # best lower tier wins over +1
    assert rows['legs']['detail'] == 'You have the +2 one; this set asks for Leth. Fuseau +3.'
    assert rows['feet']['status'] == 'Upgrade (have base)'
    assert rows['waist']['status'] == 'Missing'                     # Bob's copy doesn't count for Alice
    # A plain-named target has no lower tier; a higher tier owned is not a "lower" one
    assert lower_tier_owned('Atrophy Tights', [{'name': 'Atrophy Tights +1'}]) is None
    assert lower_tier_owned('Leth. Fuseau +2', [{'name': 'Leth. Fuseau +3'}]) is None
    assert lower_tier_owned('Leth. Fuseau +2', [{'name': 'Lethargy Fuseau +1'}]) is None  # different name


def test_wishlist_source_is_separate_from_guide_requirements():
    from vanadiel_nexus.core.gear_guides import track_item, wishlist_obtain_how

    db = {'wishlist': []}
    target = {'item_id': 1, 'name': 'Hat', 'requirement_note': 'Any copy'}
    assert track_item(db, {'id': 'guide', 'url': ''}, target, 'RDM')
    row = db['wishlist'][0]
    assert row['obtainHow'] == ''
    assert wishlist_obtain_how({**row, 'obtainHow': 'Any copy'}) == ''
    assert wishlist_obtain_how({**row, 'obtainHow': 'Buy with points'}) == 'Buy with points'
    assert track_item(db, {'id': 'guide', 'url': ''},
                      {**target, 'item_id': 2, 'obtainHow': 'Buy with points'}, 'RDM')
    assert db['wishlist'][1]['obtainHow'] == 'Buy with points'

def test_published_guide_labels_use_player_wording():
    import json
    import re
    from vanadiel_nexus.core import gear_guides
    from vanadiel_nexus.core.paths import resource_path

    with open(resource_path('gear_guides.json'), encoding='utf-8') as source:
        catalog = json.load(source)
    internal_terms = re.compile(
        r'sha-?256|observation|observed.copy assertion|exact.id|public base card|expanded path|explicitly listed',
        re.IGNORECASE,
    )
    for source in catalog['sources']:
        label = gear_guides.display_source(source)
        assert source['id'] in gear_guides._display_labels()['sources']
        assert not internal_terms.search(label), label
    assert any('Nyame Mail · Path B, rank 15' in gear_guides.display_source(source)
               for source in catalog['sources'])
    assert all(len(gear_guides.display_set_name(entry['target'])) <= 31 for entry in catalog['sets'])
