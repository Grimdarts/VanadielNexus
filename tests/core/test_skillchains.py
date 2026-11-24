import pytest

from vanadiel_nexus.core.skillchains import PartyAction, WeaponSkill, skillchain_routes, weapon_skills


def test_weapon_skill_catalog_keeps_resource_ids_and_property_order(tmp_path):
    assert weapon_skills(str(tmp_path)) == ()
    resources = tmp_path / 'res'
    resources.mkdir()
    (resources / 'weapon_skills.lua').write_text(
        '''return {
    [42] = {id=42,en="Savage Blade",prefix="/weaponskill",skill=3,skillchain_a="Fragmentation",skillchain_b="Scission"},
    [221] = {id=221,en="Last Stand",prefix="/weaponskill",skill=26,skillchain_a="Fusion",skillchain_b="Reverberation"},
    [47] = {id=47,en="Sanguine Blade",prefix="/weaponskill",skill=3,skillchain_a=""},
    [249] = {id=249,en="Netherspikes",prefix="/weaponskill",skillchain_a="Scission"},
}
''', encoding='utf-8',
    )

    assert weapon_skills(str(tmp_path)) == (
        WeaponSkill(42, 'Savage Blade', 3, ('Fragmentation', 'Scission')),
        WeaponSkill(221, 'Last Stand', 26, ('Fusion', 'Reverberation')),
    )


def test_target_and_explore_modes_agree_for_same_party():
    savage = PartyAction('RDM', 'Savage Blade', ('Fragmentation', 'Scission'))
    last_stand = PartyAction('COR', 'Last Stand', ('Fusion', 'Reverberation'))
    fudo = PartyAction('SAM', 'Tachi: Fudo', ('Light', 'Distortion'))
    party = (savage, last_stand, fudo)

    all_routes = list(skillchain_routes(party, max_steps=3))
    light_routes = list(skillchain_routes(party, max_steps=3, target='Light'))
    assert light_routes == [route for route in all_routes if route[-1].result == 'Light']
    assert {tuple(step.action for step in route) for route in light_routes} == {
        (savage, last_stand), (last_stand, savage), (fudo, last_stand, savage),
    }
    route = next(route for route in all_routes if tuple(step.action for step in route) == (savage, last_stand, fudo))
    assert [step.result for step in route] == [None, 'Light', 'Double Light']
    assert route[-1].burst_elements == ('Fire', 'Wind', 'Lightning', 'Light')


def test_terminal_result_is_not_continued_or_counted_as_ordinary_darkness():
    rudra = PartyAction('THF', "Rudra's Storm", ('Darkness', 'Distortion'))
    routes = list(skillchain_routes((rudra,), max_steps=6))

    assert len(routes) == 1
    assert [step.action for step in routes[0]] == [rudra, rudra]
    assert routes[0][-1].result == 'Double Darkness'
    assert list(skillchain_routes((rudra,), max_steps=6, target='Darkness')) == []


def test_multistep_routes_keep_distinct_players_and_respect_step_limit():
    liquefaction = PartyAction('WAR', 'Red Lotus Blade', ('Liquefaction', 'Detonation'))
    impaction = PartyAction('MNK', 'Combo', ('Impaction',))
    shoha = PartyAction('SAM', 'Tachi: Shoha', ('Fragmentation', 'Compression'))
    savage = PartyAction('RDM', 'Savage Blade', ('Fragmentation', 'Scission'))
    party = (liquefaction, impaction, shoha, savage)

    assert list(skillchain_routes(party, max_steps=2, target='Light')) == []
    light = list(skillchain_routes(party, max_steps=3, target='Light'))
    assert {tuple(step.action for step in route) for route in light} == {
        (liquefaction, impaction, shoha), (liquefaction, impaction, savage),
    }
    assert all(route[1].result == 'Fusion' for route in light)


@pytest.mark.parametrize('options', [{'max_steps': 1}, {'max_steps': 7}, {'max_steps': 2, 'target': 'Fire'}])
def test_invalid_search_options_raise(options):
    with pytest.raises(ValueError):
        list(skillchain_routes((), **options))

def test_shortest_first_preserves_routes_and_orders_by_action_count():
    actions = (
        PartyAction('Red Mage', 'Savage Blade', ('Fragmentation', 'Scission')),
        PartyAction('Corsair', 'Last Stand', ('Fusion', 'Reverberation')),
        PartyAction('Samurai', 'Tachi: Fudo', ('Light', 'Distortion')),
    )
    for target in (None, 'Light', 'Double Light', 'Double Darkness'):
        original = set(skillchain_routes(actions, max_steps=4, target=target))
        ranked = list(skillchain_routes(actions, max_steps=4, target=target, shortest_first=True))
        assert set(ranked) == original
        assert list(map(len, ranked)) == sorted(map(len, ranked))


def test_party_catalog_requires_compatible_exact_weapons_and_confirmed_skills(tmp_path):
    from vanadiel_nexus.core.skillchain_party import PartyCatalog, PartyMember

    resources = tmp_path / 'res'
    resources.mkdir()
    (resources / 'weapon_skills.lua').write_text(
        '[42] = {id=42,en="Savage Blade",prefix="/weaponskill",skill=3,skillchain_a="Fragmentation"},\n'
        '[221] = {id=221,en="Last Stand",prefix="/weaponskill",skill=26,skillchain_a="Fusion"},\n',
        encoding='utf-8',
    )
    (resources / 'items.lua').write_text(
        '[21621] = {id=21621,en="Naegling",category="Weapon",skill=3,jobs=2,level=99,slots=3},\n'
        '[21485] = {id=21485,en="Fomalhaut",category="Weapon",skill=26,jobs=2,level=99,slots=4},\n'
        '[22143] = {id=22143,en="Fomalhaut",category="Weapon",skill=26,jobs=4,level=99,slots=4},\n',
        encoding='utf-8',
    )
    catalog = PartyCatalog(str(tmp_path))
    assert [weapon.id for weapon in catalog.weapons_for(1, 99, 'range')] == [21485]
    assert [weapon.id for weapon in catalog.weapons_for(2, 99, 'range')] == [22143]
    assert catalog.weapons_for(1, 98, 'range') == ()
    assert catalog.actions(PartyMember('Corsair', 1, 99, (21621, 21485), (221,))) == (
        PartyAction('Corsair', 'Last Stand', ('Fusion',)),
    )
    with pytest.raises(ValueError, match='does not match'):
        catalog.actions(PartyMember('Corsair', 1, 99, (21621,), (221,)))
    with pytest.raises(ValueError, match='cannot equip'):
        catalog.actions(PartyMember('Corsair', 1, 99, (22143,), (221,)))
    with pytest.raises(ValueError, match='at least one weapon skill'):
        catalog.actions(PartyMember('Corsair', 1, 99, (21621,), ()))


def test_prime_skill_checks_exact_item_and_sortie_scope(tmp_path):
    from vanadiel_nexus.core.skillchain_party import PartyCatalog, PartyMember

    resources = tmp_path / 'res'
    resources.mkdir()
    (resources / 'weapon_skills.lua').write_text(
        '[62] = {id=62,en="Fimbulvetr",prefix="/weaponskill",skill=4,skillchain_a="Distortion"}\n',
        encoding='utf-8',
    )
    (resources / 'items.lua').write_text(
        ''.join(
            f'[{item_id}] = {{id={item_id},en="Helheim",category="Weapon",skill=4,jobs=2,level=99,slots=1}},\n'
            for item_id in (21651, 21652, 21653)
        ),
        encoding='utf-8',
    )
    (resources / 'item_descriptions.lua').write_text(
        '[21651] = {id=21651,en="Slowly devours your soul"},\n'
        '[21652] = {id=21652,en="DMG:306\\nSortie: Fimbulvetr\\nAftermath: Physical damage limit+"},\n'
        '[21653] = {id=21653,en="DMG:318\\nFimbulvetr\\nAftermath: Physical damage limit+"},\n',
        encoding='utf-8',
    )
    catalog = PartyCatalog(str(tmp_path))
    assert catalog.skill_candidates((21651,), in_sortie=True) == ()
    assert catalog.skill_candidates((21652,)) == ()
    assert [skill.id for skill in catalog.skill_candidates((21652,), in_sortie=True)] == [62]
    assert [skill.id for skill in catalog.skill_candidates((21653,))] == [62]

    member = PartyMember('Warrior', 1, 99, (21652,), (62,))
    with pytest.raises(ValueError, match='grants it in this area'):
        catalog.actions(member)
    assert catalog.actions(member, in_sortie=True) == (PartyAction('Warrior', 'Fimbulvetr', ('Distortion',)),)


@pytest.mark.parametrize(('level', 'minimum'), [(1, 4), (2, 3), (3, 2)])
def test_active_aeonic_aftermath_applies_the_closers_minimum_action_count(level, minimum):
    actions = (
        PartyAction('Warrior', 'Red Lotus Blade', ('Liquefaction',)),
        PartyAction('Monk', 'Combo', ('Impaction',)),
        PartyAction('Red Mage', 'Savage Blade', ('Fragmentation', 'Scission')),
        PartyAction('Corsair', 'Last Stand', ('Fusion', 'Reverberation', 'Light'), level),
    )
    for shortest_first in (False, True):
        routes = list(skillchain_routes(actions, max_steps=4, target='Radiance', shortest_first=shortest_first))
        assert min(map(len, routes)) == minimum
        assert all(route[-1].action.member == 'Corsair' and route[-1].result == 'Radiance' for route in routes)
        assert routes[0][-1].burst_elements == ('Fire', 'Wind', 'Lightning', 'Light')
    if minimum > 2:
        assert any(len(route) == 2 for route in skillchain_routes(actions, max_steps=2, target='Double Light'))


def test_umbra_depends_on_closer_aftermath_and_ends_the_route():
    active = PartyAction('Thief', "Rudra's Storm", ('Darkness', 'Distortion'), 3)
    inactive = PartyAction('Dancer', "Rudra's Storm", ('Darkness', 'Distortion'))
    routes = list(skillchain_routes((active, inactive), max_steps=6, shortest_first=True))
    assert len(routes) == 4
    assert all(len(route) == 2 for route in routes)
    assert {route[-1].result for route in routes if route[-1].action == inactive} == {'Double Darkness'}
    for route in routes:
        if route[-1].action == active:
            assert route[-1].result == 'Umbra'
            assert route[-1].burst_elements == ('Ice', 'Earth', 'Water', 'Dark')


def test_exact_aeonic_item_supplies_aftermath_to_the_corresponding_weapon_type(tmp_path):
    from vanadiel_nexus.core.skillchain_party import AeonicAftermath, PartyCatalog, PartyMember

    resources = tmp_path / 'res'
    resources.mkdir()
    (resources / 'weapon_skills.lua').write_text(
        '[42] = {id=42,en="Savage Blade",prefix="/weaponskill",skill=3,skillchain_a="Fragmentation"},\n'
        '[221] = {id=221,en="Last Stand",prefix="/weaponskill",skill=26,skillchain_a="Fusion"},\n',
        encoding='utf-8',
    )
    (resources / 'items.lua').write_text(
        '[21621] = {id=21621,en="Naegling",category="Weapon",skill=3,jobs=2,level=99,slots=3},\n'
        '[22143] = {id=22143,en="Fomalhaut",category="Weapon",skill=26,jobs=2,level=99,slots=4},\n',
        encoding='utf-8',
    )
    (resources / 'item_descriptions.lua').write_text(
        '[22143] = {id=22143,en="DMG:167\\n\\"Last Stand\\"\\nUltimate Skillchain"},\n',
        encoding='utf-8',
    )
    catalog = PartyCatalog(str(tmp_path))
    assert catalog.aeonic_grants == {22143: 221}
    assert catalog.actions(PartyMember('Corsair', 1, 99, (21621, 22143), (42, 221), AeonicAftermath(22143, 3))) == (
        PartyAction('Corsair', 'Savage Blade', ('Fragmentation',)),
        PartyAction('Corsair', 'Last Stand', ('Fusion', 'Light'), 3),
    )
    assert catalog.actions(PartyMember('Corsair', 1, 99, (22143,), (221,))) == (
        PartyAction('Corsair', 'Last Stand', ('Fusion',)),
    )
    with pytest.raises(ValueError, match='equipped Aeonic weapon'):
        catalog.actions(PartyMember('Corsair', 1, 99, (21621,), (42,), AeonicAftermath(22143, 3)))


@pytest.mark.parametrize('shortest_first', [False, True])
def test_action_budgets_apply_to_opener_and_closer_and_are_per_player(shortest_first):
    fire = PartyAction('Scholar', 'Fire', ('Liquefaction',), kind='Immanence', route_limit=1)
    thunder = PartyAction('Scholar', 'Thunder', ('Impaction',), kind='Immanence', route_limit=1)
    other_thunder = PartyAction('Other Scholar', 'Thunder', ('Impaction',), kind='Immanence', route_limit=1)
    options = dict(max_steps=2, target='Fusion', shortest_first=shortest_first)
    assert list(skillchain_routes((fire, thunder), **options)) == []
    route, = skillchain_routes((fire, thunder, other_thunder), **options)
    assert [step.action for step in route] == [fire, other_thunder]


def test_extra_catalog_filters_spell_levels_avatar_and_frame_and_shares_budgets(tmp_path):
    from vanadiel_nexus.core.skillchain_party import ExtraSelection, PartyCatalog, PartyMember

    resources = tmp_path / 'res'
    resources.mkdir()
    (resources / 'spells.lua').write_text(
        '[144] = {id=144,en="Fire",element=0,levels={[20]=5},type="BlackMagic"},\n'
        '[164] = {id=164,en="Thunder",element=4,levels={[20]=21},type="BlackMagic"},\n'
        '[892] = {id=892,en="Luminohelix II",element=6,levels={[20]=1200},type="BlackMagic"},\n'
        '[529] = {id=529,en="Bludgeon",levels={[16]=18},type="BlueMagic"},\n'
        '[623] = {id=623,en="Head Butt",levels={[16]=12},type="BlueMagic"},\n',
        encoding='utf-8',
    )
    (resources / 'job_abilities.lua').write_text(
        '[550] = {id=550,en="Flaming Crush",type="BloodPactRage",skillchain_a="Fusion"},\n'
        '[768] = {id=768,en="Tickling Tendrils",type="Monster",recast_id=102,mp_cost=1},\n'
        '[767] = {id=767,en="Pentapeck",type="Monster",recast_id=102,mp_cost=3},\n',
        encoding='utf-8',
    )
    (resources / 'monster_abilities.lua').write_text(
        '[2299] = {id=2299,en="Bone Crusher",skillchain_a="Fragmentation"},\n'
        '[3934] = {id=3934,en="Tickling Tendrils",skillchain_a="Impaction"},\n'
        '[3933] = {id=3933,en="Pentapeck",skillchain_a="Light",skillchain_b="Distortion"},\n',
        encoding='utf-8',
    )

    catalog = PartyCatalog(str(tmp_path))
    assert catalog.extra_candidates(20, 86) == ()
    assert {candidate.id for candidate in catalog.extra_candidates(20, 87)} == {144, 164}
    assert {candidate.id for candidate in catalog.extra_candidates(20, 99)} == {144, 164, 892}
    assert catalog.extra_candidates(15, 99, 'Titan') == ()
    assert catalog.extra_candidates(18, 99, 'Sharpshot') == ()
    assert catalog.extra_candidates(18, 99, 'Valoredge')[0].id == 2299

    def actions(name, job, ids, **settings):
        return catalog.actions(PartyMember(name, job, 99, (), (), extra=ExtraSelection(ids, **settings)))

    def routes(selected, target):
        return list(skillchain_routes(selected, max_steps=2, target=target, shortest_first=True))

    scholar = actions('Scholar', 20, (144, 164), charges=2)
    assert routes(scholar, 'Fusion')
    assert routes(actions('Blue Mage', 16, (529, 623)), 'Fusion') == []
    assert routes(actions('Blue Mage', 16, (529, 623), rapid=True), 'Fusion')
    ifrit = actions('Summoner', 15, (550,), pet='Ifrit')
    automaton = actions('Puppetmaster', 18, (2299,), pet='Valoredge')
    assert routes(automaton + ifrit, 'Light')
    assert routes(actions('Beastmaster', 9, (768,), charges=1) + scholar[:1], 'Fusion')
    with pytest.raises(ValueError, match='needs 3 charges'):
        actions('Beastmaster', 9, (767,), charges=2)
    with pytest.raises(ValueError, match='unavailable'):
        actions('Summoner', 15, (550,), pet='Titan')
