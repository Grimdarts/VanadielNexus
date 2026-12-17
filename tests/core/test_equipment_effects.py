"""Independent T1 arithmetic/text oracles, entirely fictional selected snapshots."""
from dataclasses import replace
import hashlib
from pathlib import Path
from types import MappingProxyType

import pytest

from vanadiel_nexus.core import equipment_effects as e
from vanadiel_nexus.core.equipment_matching import SLOTS
from vanadiel_nexus.core.item_res import Item, SLOT_BITS

STIKINI = 'MND+8 Magic Accuracy+11\nAll magic skills +8\n"Refresh"+1'
EPONA = '"Double Attack"+3% "Triple Attack"+3%'
DEFENDING = 'Damage taken-10%'
NYAME = ('DEF:156 HP+91 MP+59 STR+26 DEX+25\nVIT+24 AGI+23 INT+28 MND+26 CHR+24\n'
         'Accuracy+40 Attack+30\nRanged Accuracy+40\nRanged Attack+30\nMagic Accuracy+40\n'
         '"Magic Atk. Bonus"+30\nEvasion+91 Magic Evasion+123\n"Magic Def. Bonus"+5 Haste+6%\n'
         'Magic burst damage +5\n"Skillchain Bonus"+5\nDamage taken-7%\nPet: Accuracy+50\n'
         'Ranged Accuracy+50\nMagic Accuracy+50')
AVATAR = ('DEF:165 HP+107 MP+91 STR+34\nDEX+31 VIT+36 AGI+33 INT+52\nMND+42 CHR+40\nMagic Accuracy+42\n'
          '"Magic Atk. Bonus"+40\nMagic Damage+22\nEvasion+87 Magic Evasion+110\n"Magic Def. Bonus"+10\n'
          'Haste+3% Enmity-10\n"Fast Cast"+10%\nDamage taken-6%\nAvatar: Accuracy+42\n'
          'Ranged Accuracy+42\nMagic Accuracy+42\nCritical hit rate+8%')
ASSIDUITY = ('DEF:105 HP+43 MP+29 STR+25 VIT+12\nAGI+17 INT+36 MND+26 CHR+19\nEvasion+27 Magic Evasion+107\n'
             '"Magic Def. Bonus"+6 Haste+5%\nEnmity-6\nAvatar perpetuation cost-3\nUnity Ranking: "Refresh"+1～2')
INY = {
    25577: 'DEF:101 HP+45 MP+50 STR+10 DEX+10\nVIT+18 INT+34 MND+33 CHR+32\nMagic Accuracy+44\nEvasion+33 Magic Evasion+114\n"Magic Def. Bonus"+8\nHaste+4% "Regen" potency +14%\nMagic Damage taken-5%\nSet: Enhances "Refresh" effect',
    25793: 'DEF:129 HP+85 MP+90 STR+16 DEX+19\nVIT+24 AGI+23 INT+48 MND+43 CHR+42\nMagic Accuracy+46\nEvasion+38 Magic Evasion+120\n"Magic Def. Bonus"+11\nHaste+2% "Fast Cast"+14%\nMagic Damage taken-8%\nSet: Enhances "Refresh" effect',
    25831: 'DEF:88 HP+35 MP+40 STR+3 DEX+23\nVIT+28 AGI+9 INT+34 MND+47 CHR+32\nMagic Accuracy+43\nEvasion+19 Magic Evasion+77\n"Magic Def. Bonus"+5\nHaste+4% Magic skills +20\nMagic Damage taken-4%\nSet: Enhances "Refresh" effect',
    25882: 'DEF:110 HP+55 MP+60 STR+19 VIT+14\nAGI+20 INT+51 MND+38 CHR+32\nMagic Accuracy+45\nEvasion+24 Magic Evasion+147\n"Magic Def. Bonus"+9\nHaste+4% Song effect duration +17%\nMagic Damage taken-6%\nSet: Enhances "Refresh" effect',
    25949: 'DEF:70 HP+25 MP+30 STR+6 DEX+6\nVIT+14 AGI+33 INT+32 MND+33 CHR+46\nMagic Accuracy+42\nEvasion+60 Magic Evasion+147\n"Magic Def. Bonus"+8\nHaste+2% Magic Damage taken-3%\nAvatar: "Blood Pact" damage +9\nSet: Enhances "Refresh" effect',
    26207: 'DEF:6 Magic Accuracy+6\nMagic Evasion+12\nMagic Damage taken-2%\nSet: Enhances "Refresh" effect',
}


@pytest.fixture
def source():
    descriptions = {26184: STIKINI, 11651: EPONA, 13566: DEFENDING, 23761: NYAME, 24155: AVATAR, 28135: ASSIDUITY, **INY}
    # Fictional resource eligibility: arithmetic tests do not claim a game-ready composition.
    items = {i: Item(i, f'Fictional item {i}', slots=0xffff, jobs=1 << 3,
                     flags=0x8000 if i in {11651, 13566, 26207} else 0) for i in descriptions}
    return e.SourceSnapshot('fictional', (), 'fictional-resources-v1', MappingProxyType(items), MappingProxyType(descriptions))


def selected(slot, item_id, **requirements):
    return {'slot': slot, 'state': 'selected', 'item_id': item_id, 'requirements': requirements}


def calc(source, slots, **kwargs):
    return e.evaluate(slots, source, job='WHM', **kwargs)


def test_flat_pair_and_refresh_are_distinct_keys_and_units(source):
    result = calc(source, [selected('ring1', 26184), selected('ring2', 26184)])
    assert result.get('mnd').known == 16
    assert result.get('magic_accuracy').known == 22
    assert result.get('all_magic_skills').known == 16
    assert result.get('refresh').known == 2
    assert result.get('refresh').unit == 'MP per 3-second tick'
    assert result.get('refresh').complete
    assert result.partial and result.mode == 'planning'
    assert {t.slot for t in result.get('refresh').trace} == {'ring1', 'ring2'}


def test_owned_shortage_does_not_sum_target_rows(source):
    slots = [selected('ring1', 26184), selected('ring2', 26184)]
    observed = [{'item_id': 26184, 'character_key': 'alice', 'bag_id': 8, 'count': 1}]
    result = calc(source, slots, mode='owned', inventory=observed, character='alice', snapshot_available=True)
    assert result.get('refresh').known == 1
    assert not result.get('refresh').complete
    assert any('copy unavailable' in u.reason for u in result.unresolved)
    result = calc(source, slots, mode='owned', inventory=observed, character='alice', snapshot_available=False)
    assert result.get('refresh') is None
    assert len(result.unresolved) == 2


def test_master_pet_and_avatar_do_not_merge(source):
    nyame = calc(source, [selected('head', 23761)])
    assert nyame.get('accuracy').known == 40
    assert nyame.get('accuracy', 'pet').known == 50
    assert nyame.get('magic_accuracy').known == 40
    assert nyame.get('magic_accuracy', 'pet').known == 50
    avatar = calc(source, [selected('body', 24155)])
    assert avatar.get('magic_accuracy').known == 42
    assert avatar.get('magic_accuracy', 'avatar').known == 42
    assert avatar.get('critical_rate', 'avatar').known == 8
    assert avatar.get('critical_rate') is None
    assert avatar.get('fast_cast').known == 10
    assert avatar.get('dt').known == -6
    assert avatar.get('dt', 'avatar') is None
    # Every line of this fictional body is now read (D2), so its totals are complete.
    assert avatar.get('magic_accuracy').complete and avatar.get('hp').known == 107


@pytest.mark.parametrize('count,expected', [(0, 0), (1, 0), (2, 1), (3, 2), (4, 3), (5, 4), (6, 4)])
def test_inyanga_count_once_with_six_piece_cap(source, count, expected):
    ids = list(INY)[:count]
    slots = [selected(s, i) for s, i in zip(('head', 'body', 'hands', 'legs', 'feet', 'ring1'), ids)]
    slots += [{'slot': s, 'state': 'empty'} for s in SLOTS if s not in {r['slot'] for r in slots}]
    result = calc(source, slots)
    refresh = result.get('refresh')
    assert (refresh.known if refresh else 0) == expected
    if count:
        assert len(refresh.trace) == 1
        assert refresh.trace[0].rule_id == 'refresh.inyanga.loadout.v1'
        assert refresh.recipient == 'master'


def test_inyanga_partial_membership_and_unknown_versions_remain_uncertain(source):
    result = calc(source, [selected('head', 25577), selected('hands', 25831), selected('feet', 25949), selected('ring1', 26207)])
    assert result.get('refresh').known == 3
    assert not result.get('refresh').complete
    assert any('membership' in u.raw.lower() for u in result.unresolved)
    descriptions = dict(source.descriptions)
    descriptions[25577] += '\nNew uninspected effect'
    changed = replace(source, descriptions=MappingProxyType(descriptions), fingerprint='changed')
    result = calc(changed, [selected('head', 25577), selected('ring1', 26207)])
    assert result.get('refresh').known == 0
    assert not result.get('refresh').complete


@pytest.mark.parametrize('scenario,expected,bounds', [
    ({'unity_member': True, 'unity_verified': True, 'unity_rank': 1}, 2, None),
    ({'unity_member': True, 'unity_verified': True, 'unity_rank': 2}, 1, None),
    ({'unity_member': True}, None, (1, 2)), ({'unity_member': False}, None, None),
    ({'unity_member': True, 'unity_verified': True, 'unity_rank': 0}, None, (1, 2)),
])
def test_unity_standing_is_not_augmentation_rank(scenario, expected, bounds):
    result = e.interpret(28135, ASSIDUITY, 'fixture', scenario=scenario, augments=['Rank 15'])
    refresh = next(v for v in result.effects if v.stat == 'refresh')
    assert refresh.value == expected and refresh.bounds == bounds
    assert not any(u.raw == 'Rank 15' for u in result.unresolved)   # rank is copy identity, not a stat


def test_owned_augments_count_like_description_text():
    """I-24: Herculean Boots from the 2026-11-17 test (augments Attack+1, WSD+4%, STR+10, Accuracy+6) count."""
    effects, unknown, _ = e.read_augments(1, 'Attack+1, Weapon skill damage +4%, STR+10, Accuracy+6', 'f')
    assert {(x.stat, x.value) for x in effects} == {('attack', 1), ('wsd', 4), ('str', 10), ('accuracy', 6)}
    assert not unknown and all(x.rule_id == e.AUGMENT_RULE for x in effects)


@pytest.mark.parametrize('augment,expected', [
    ('Eva.+20 /Mag. Eva.+20', {('master', 'evasion', 20), ('master', 'magic_evasion', 20)}),
    ('Mag. Evasion+10', {('master', 'magic_evasion', 10)}),
    ('Phys. dmg. taken-10%', {('master', 'pdt', -10)}),
    ('"Mag.Atk.Bns."+20', {('master', 'mab', 20)}),
    ('Mag. Acc+20 /Mag. Dmg.+20', {('master', 'magic_accuracy', 20), ('master', 'magic_damage', 20)}),
    ('"Dbl.Atk."+3', {('master', 'double_attack', 3)}),
    ('"Triple Atk."+4', {('master', 'triple_attack', 4)}),
    ('Crit.hit rate+4', {('master', 'critical_rate', 4)}),
    ('"Fast Cast"+5', {('master', 'fast_cast', 5)}),
    ('DEF+18', {('master', 'defense', 18)}),
    ('Enha.mag. skill +10', {('master', 'enhancing_magic_skill', 10)}),
    ('Spell interruption rate down-10%', {('master', 'spell_interruption', -10)}),
    ('Pet: Acc.+20 Pet: R.Acc.+20 Pet: Atk.+20 Pet: R.Atk.+20',
     {('pet', 'accuracy', 20), ('pet', 'ranged_accuracy', 20), ('pet', 'attack', 20), ('pet', 'ranged_attack', 20)}),
    ('Pet: "Mag.Atk.Bns."+30', {('pet', 'mab', 30)}),
])
def test_augment_abbreviations_read_as_the_game_writes_them(augment, expected):
    effects, unknown, _ = e.read_augments(1, [augment], 'f')
    assert {(x.recipient, x.stat, x.value) for x in effects} == expected and not unknown


def test_augment_identity_skipped_and_unknown_text_stays_unknown():
    effects, unknown, _ = e.read_augments(1, ['Rank 20', 'Path: A', 'Enhances "Battuta" effect'], 'f')
    assert not effects
    # I-32: an ability boost touches no counted stat; text nothing reads still touches every stat.
    assert [(u.raw, u.keys) for u in unknown] == [('Enhances "Battuta" effect', (('none', '*'),))]
    _, unknown, _ = e.read_augments(1, ['Occasionally absorbs damage'], 'f')
    assert [u.keys for u in unknown] == [(('master', '*'),)]
    _, unknown, _ = e.read_augments(1, ['Enhances "Fast Cast" effect'], 'f')
    assert [u.keys for u in unknown] == [(('master', 'fast_cast'),)]
    # A "Pet:" augment never carries into the next augment.
    effects, _, _ = e.read_augments(1, ['Pet: Attack+10', 'Attack+5'], 'f')
    assert {(x.recipient, x.value) for x in effects} == {('pet', 10), ('master', 5)}


def test_planned_augments_still_never_count(source):
    """Contract section 8: a planned piece's augments stay unknown, owned copies count theirs."""
    result = calc(source, [selected('head', 23761, augments=['STR+10'])])
    assert not any(t.rule_id == e.AUGMENT_RULE for c in result.contributions for t in c.trace)
    assert any('STR+10' in u.raw and 'Planned' in u.reason for u in result.unresolved)


def test_damage_categories_do_not_match_suffixes_or_effective_caps(source):
    result = calc(source, [selected('ring1', 13566), selected('head', 25577), selected('hands', 25831)])
    assert result.get('dt').known == -10
    assert result.get('mdt').known == -9
    assert all(c.stat not in ('effective_dt', 'cap', 'incoming_damage') for c in result.contributions)
    # I-32: "Regen" potency and "Magic skills" read now, so every line of these pieces is read and DT is whole.
    assert result.get('dt').complete and result.get('regen_potency').known == 14


def test_multiattack_rates_are_separate_not_damage_or_proc_model(source):
    result = calc(source, [selected('ring1', 11651)])
    assert result.get('double_attack').known == 3 and result.get('triple_attack').known == 3
    assert result.get('double_attack').complete
    assert [v.stat for v in e.interpret(11651, '"Double Attack" damage+20%', 'fixture').effects] == [
        'double_attack_damage']
    assert not e.interpret(26184, 'Enhances "Refresh" effect', 'fixture').effects


def test_uninspected_text_and_augments_cannot_supply_magnitudes(source):
    result = calc(source, [selected('ring1', 26184, rank=15, augments=['Refresh+8'])])
    assert result.get('refresh').known == 1 and not result.get('refresh').complete
    unknown = e.interpret(99999, None, 'fixture', augments=['A+1'])
    assert len(unknown.unresolved) == 2 and not unknown.effects
    # A changed description no longer matches its pin: the hash-pinned rule stays silent and the
    # general reader (D2) reads the text as written.
    mutated = e.interpret(26184, STIKINI.replace('+1', '+9'), 'new-source')
    assert {x.rule_id for x in mutated.effects} == {e.GENERAL_RULE}
    assert next(x.value for x in mutated.effects if x.stat == 'refresh') == 9


def test_illegal_rare_duplicates_and_alias_collisions_do_not_certify(source):
    result = calc(source, [selected('ring1', 13566), selected('ring2', 13566)])
    assert not result.contributions and result.diagnostics
    with pytest.raises(ValueError):
        calc(source, [selected('ring1', 26184), selected('left_ring', 26184)])


def test_owned_character_requirements_and_augment_uncertainty(source):
    slots = [selected('ring1', 26184, rank=15)]
    obs = [{'item_id': 26184, 'character_key': 'bob', 'augments': 'Rank 15'}]
    assert not calc(source, slots, mode='owned', inventory=obs, character='alice', snapshot_available=True).contributions
    obs[0]['character_key'] = 'alice'
    result = calc(source, slots, mode='owned', inventory=obs, character='alice', snapshot_available=True)
    assert result.get('refresh').known == 1 and result.get('refresh').complete   # 'Rank 15' touches no stat
    obs[0]['augments'] = 'Rank 15, Mystery+3'
    result = calc(source, slots, mode='owned', inventory=obs, character='alice', snapshot_available=True)
    assert not result.get('refresh').complete                                    # unread augment: partial


def test_cache_eviction_source_rule_conditions_and_immutable_results(source, monkeypatch):
    cache = e.EvaluationCache(max_entries=2, max_bytes=100000)
    slots = [selected('ring1', 26184)]
    first = cache.evaluate(slots, source, job='WHM')
    assert cache.evaluate(slots, source, job='WHM') is first
    second = cache.evaluate(slots, replace(source, fingerprint='v2'), job='WHM')
    assert second is not first
    monkeypatch.setattr(e, 'RULE_VERSION', 'new-rules')
    assert cache.evaluate(slots, source, job='WHM') is not first
    assert len(cache._entries) == 2 and cache.retained_bytes < 100000
    cache.clear()
    assert cache.evaluate(slots, source, job='WHM') == first
    small = e.EvaluationCache(max_bytes=1)
    assert small.evaluate(slots, source, job='WHM') == first
    assert not small._entries and small.retained_bytes == 0


def write_source(root, *, duplicate=False):
    folder = root / 'res'
    folder.mkdir(parents=True)
    item = '[1] = {id=26184,en="Fictional Ring",slots=24576,jobs=8},\n'
    (folder / 'items.lua').write_text(item * (2 if duplicate else 1), encoding='utf-8')
    import json
    (folder / 'item_descriptions.lua').write_text('[1] = {id=26184,en=' + json.dumps(STIKINI) + '},\n', encoding='utf-8')
    return root


def test_preparation_is_detached_bounded_and_nonexecuting(tmp_path, monkeypatch):
    root = write_source(tmp_path / 'source')
    source = e.prepare_source(root)
    assert source.items[26184].en == 'Fictional Ring'
    assert source.descriptions[26184] == STIKINI
    with pytest.raises(TypeError):
        source.descriptions[1] = 'mutate'
    before = source.fingerprint
    with (root / 'res/items.lua').open('a') as stream:
        stream.write('-- data-only input; never execute Lua\n')
    assert e.prepare_source(root).fingerprint != before
    with pytest.raises(ValueError, match='cancelled'):
        e.prepare_source(root, lambda: True)
    monkeypatch.setattr(e, 'MAX_SOURCE_BYTES', 1)
    with pytest.raises(ValueError, match='size'):
        e.prepare_source(root)


def test_duplicate_and_missing_resources_reject(tmp_path):
    with pytest.raises(ValueError, match='duplicate'):
        e.prepare_source(write_source(tmp_path / 'duplicate', duplicate=True))
    with pytest.raises(OSError):
        e.prepare_source(tmp_path / 'missing')


def test_raw_categories_compatible_units_and_fast_cast_arithmetic():
    def effect(stat, value, unit='percentage points', recipient='master'):
        return e.Effect(stat, recipient, unit, value, 'fixture-only', None, 'fictional', 'Independent input')
    effects = (effect('dt', -10), effect('pdt', -5), effect('fast_cast', 10), effect('fast_cast', 5),
               effect('bdt', -2), effect('accuracy', 40, 'points'), effect('accuracy', 50, 'points', 'pet'))
    unsupported = (e.Unresolved('Unknown MDT augment', 'Breath interpretation unresolved', keys=(('master', 'bdt'),)),)
    result = {(c.recipient, c.stat): c for c in e.sum_effects(effects, unsupported)}
    assert result['master', 'dt'].known == -10 and result['master', 'pdt'].known == -5
    assert result['master', 'fast_cast'].known == 15
    assert result['master', 'accuracy'].known == 40 and result['pet', 'accuracy'].known == 50
    assert not result['master', 'bdt'].complete
    assert result['master', 'dt'].complete


def test_pdt_pin_cannot_be_counted_as_generic_dt():
    text = 'DEF:114 Accuracy+15 Attack+15\nShield skill +112 "Counter"+4\nChance of successful block +6\nPhysical Damage taken-10%'
    result = e.interpret(27645, text, 'fictional')
    assert ('pdt', -10) in [(v.stat, v.value) for v in result.effects]
    assert 'dt' not in {v.stat for v in result.effects}
    assert ('counter', 4) in [(v.stat, v.value) for v in result.effects]   # I-32: a counted stat now
    assert ('shield_block', 6) in [(v.stat, v.value) for v in result.effects]
    assert not result.unresolved


def test_preparation_rejects_overlong_rows_and_changes_during_parse(tmp_path, monkeypatch):
    root = write_source(tmp_path / 'huge')
    (root / 'res/items.lua').write_text('x' * 65537)
    with pytest.raises(ValueError, match='line exceeds'):
        e.prepare_source(root)
    root = write_source(tmp_path / 'change')
    signature = e.source_signature
    calls = []
    def changed(root):
        value = signature(root)
        calls.append(value)
        return value if len(calls) == 1 else value + (('different', 0, 0),)
    monkeypatch.setattr(e, 'source_signature', changed)
    with pytest.raises(ValueError, match='changed'):
        e.prepare_source(root)


def _one(item_id, text):
    items = {item_id: Item(item_id, 'Fictional piece', slots=0xffff, jobs=1 << 3)}
    return e.SourceSnapshot('fictional', (), 'fictional-general-v1', MappingProxyType(items),
                            MappingProxyType({item_id: text}))


def test_general_reader_keeps_conditions_out_of_totals():
    src = _one(90001, 'HP+30 Accuracy+5\nLatent effect: Accuracy+20')
    result = e.evaluate([selected('head', 90001)], src, job='WHM')
    assert result.get('accuracy').known == 5 and result.get('accuracy').complete
    assert [(slot, c.stat, c.value) for slot, _id, c in result.conditional] == [('head', 'accuracy', 20)]
    assert result.get('hp').trace[0].rule_id == e.GENERAL_RULE


def test_unknown_pet_line_leaves_master_totals_complete():
    src = _one(90002, 'MND+6\nPet: Accuracy+4 Occasionally does a fictional thing')
    result = e.evaluate([selected('head', 90002)], src, job='WHM')
    assert result.get('mnd').complete
    assert not result.get('accuracy', 'pet').complete


# ---------------------------------------------------------------- swap tally inputs (DT12, D35/D36/D43)

def owned_calc(source, slots, inventory, **kwargs):
    return calc(source, slots, mode='owned', inventory=inventory, character='alice', snapshot_available=True, **kwargs)


def test_planned_slots_count_base_stats_beside_owned_copies(source):
    slots = [selected('ring1', 26184), selected('ring2', 26184), selected('head', 23761, augments=['STR+10'])]
    observed = [{'item_id': 26184, 'character_key': 'alice', 'bag_id': 8, 'count': 1, 'augments': 'MND+3'}]
    before = owned_calc(source, slots, observed)
    assert before.get('accuracy') is None and before.planned == ()
    result = owned_calc(source, slots, observed, planned=['ring2', 'head'])
    assert result.planned == ('ring2', 'head')
    assert result.get('refresh').known == 2           # the one owned copy serves ring1; ring2 is planned
    assert result.get('accuracy').known == 40         # planned Nyame: base stats from its description
    assert [(t.value, t.raw) for t in result.get('mnd').trace if t.rule_id == e.AUGMENT_RULE] == [(3, 'Augment: MND+3')]   # I-24: the owned copy's own augment counts
    assert not any(u.raw == 'MND+3' for u in result.unresolved)
    planned_augments = [u for u in result.unresolved if u.item_id == 23761 and 'Planned' in u.reason]
    assert planned_augments and 'STR+10' in planned_augments[0].raw
    assert not any(u.reason == 'Distinct observed copy unavailable' for u in result.unresolved)


def test_slot_scoped_legality_skips_only_the_named_slots(source):
    slots = [selected('main', 11651), selected('sub', 13566), selected('ring1', 26184)]
    hands = {11651: 'one_handed', 13566: 'one_handed'}
    blocked = calc(source, slots, hand_types=hands)
    assert not blocked.contributions and blocked.diagnostics == ('main/sub: dual wield is unconfirmed',)
    result = calc(source, slots, hand_types=hands, slot_scoped_legality=True)
    assert result.diagnostics == ()
    assert result.not_counted == (('main', 'main/sub: dual wield is unconfirmed'),
                                  ('sub', 'main/sub: dual wield is unconfirmed'))
    assert result.get('refresh').known == 1 and result.get('double_attack') is None and result.get('dt') is None
    assert result.partial


def test_slot_scoped_legality_skips_a_piece_the_job_cannot_wear(source):
    items = dict(source.items)
    items[26184] = replace(items[26184], jobs=0)
    changed = replace(source, items=MappingProxyType(items))
    result = calc(changed, [selected('ring1', 26184), selected('head', 23761)], slot_scoped_legality=True)
    assert result.not_counted == (('ring1', 'ring1: item is ineligible for WHM'),)
    assert result.get('refresh') is None and result.get('accuracy').known == 40


def test_slot_scoped_legality_still_blocks_a_duplicate_rare(source):
    result = calc(source, [selected('ring1', 13566), selected('ring2', 13566), selected('head', 23761)],
                  slot_scoped_legality=True)
    assert not result.contributions and result.diagnostics == ('slots: duplicate Rare item',)
    assert result.not_counted == ()


def test_verified_unity_refresh_counts_with_its_rank_label(source):
    scenario = {'unity_member': True, 'unity_verified': True, 'unity_rank': 2}
    refresh = calc(source, [selected('body', 28135)], scenario=scenario).get('refresh')
    assert refresh.known == 1
    assert [t.condition for t in refresh.trace] == ['uses your Unity rank 2 (set by you)']
    unknown = calc(source, [selected('body', 28135)], scenario={'unity_member': True}).get('refresh')
    assert not unknown.complete and unknown.trace[0].condition == 'Unity standing unknown'


def test_a_pinned_copy_requirement_is_evaluated_but_never_valid_in_a_catalog(source):
    from vanadiel_nexus.core.guide_catalog import CatalogError, normalize_slots
    pinned = {'augments': ['MND+3'], 'exact': True, 'rank': None, 'path': '', 'bag_id': 8}
    slots = [{'slot': 'ring1', 'state': 'selected', 'item_id': 26184, 'requirements': pinned}]
    plain = {'item_id': 26184, 'character_key': 'alice', 'bag_id': 8, 'count': 1, 'augments': []}
    augmented = {**plain, 'augments': ['MND+3']}
    result = owned_calc(source, slots, [plain, augmented])
    assert result.get('refresh').known == 1                                # allocated to the pinned copy
    assert [(t.value, t.raw) for t in result.get('mnd').trace if t.rule_id == e.AUGMENT_RULE] == [(3, 'Augment: MND+3')]   # I-24: the owned copy's own augment counts
    missing = owned_calc(source, slots, [plain])
    assert missing.get('refresh') is None                                  # never another copy in its place
    with pytest.raises(CatalogError):
        normalize_slots(slots)


def test_cache_accepts_planned_slots_in_any_order(source):
    cache = e.EvaluationCache()
    slots = [selected('ring1', 26184), selected('head', 23761)]
    first = cache.evaluate(slots, source, job='WHM', mode='owned', planned={'head', 'ring1'})
    assert cache.evaluate(slots, source, job='WHM', mode='owned', planned=['ring1', 'head']) is first
    assert first.planned == ('ring1', 'head')


def test_every_rule_an_effect_can_carry_is_registered():
    """2026-11-18 test run: augment effects carried a rule missing from RULES, so the trace lookup in
    Compare swaps raised KeyError and the whole tab showed "Couldn't work out the totals"."""
    effects, _, _ = e.read_augments(1, ['Accuracy+6', 'Attack+1'], 'f')
    assert effects and all(t.rule_id in e.RULES for t in effects)
    assert e.AUGMENT_RULE in e.RULES


def test_augment_short_forms_seen_on_owners_gear():
    """I-32: augment wordings from the owner's inventory (Telchine, Apogee, Herculean, Vanya, Taeon)."""
    effects, unknown, _ = e.read_augments(1, ['Enh. Mag. eff. dur. +10', 'Blood Pact Dmg.+8', 'Crit. hit damage +5%',
                                              'Magic dmg. taken -3', 'Phalanx +3', 'Blood Pact ab. del. II -2'], 'f')
    assert [(x.stat, x.value) for x in effects] == [('enhancing_duration', 10), ('blood_pact_damage', 8),
                                                    ('critical_hit_damage', 5), ('mdt', -3), ('phalanx', 3),
                                                    ('blood_pact_delay_ii', -2)]
    assert not unknown
