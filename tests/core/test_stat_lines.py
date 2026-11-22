"""General description reader (plan A5 / section 6, D2). Fictional descriptions; totals checked by hand."""
from vanadiel_nexus.core.stat_lines import read_description


def totals(read, recipient='master'):
    out = {}
    for e in read.effects:
        if e.recipient == recipient:
            out[e.stat] = out.get(e.stat, 0) + e.value
    return out


def test_flat_and_percent_stats_on_one_item():
    # Hand count: HP 50, MP 30, STR 10+2 (two lines), Accuracy 15, Haste 4%, Fast Cast 6%, DT -3%, DEF 90.
    text = ('DEF:90 HP+50 MP+30 STR+10\nAccuracy+15 Haste+4%\n"Fast Cast"+6% STR+2\nDamage taken-3%')
    read = read_description(text)
    assert totals(read) == {'defense': 90, 'hp': 50, 'mp': 30, 'str': 12, 'accuracy': 15, 'haste': 4,
                            'fast_cast': 6, 'dt': -3}
    assert read.complete and not read.unknown and not read.conditional


def test_specific_labels_win_over_their_suffixes():
    read = read_description('Magic Accuracy+20 Ranged Accuracy+7 Accuracy+3\n'
                            'Magic Damage taken-4% Physical damage taken-2% Damage taken-1%\nMagic Damage+9')
    assert totals(read) == {'magic_accuracy': 20, 'ranged_accuracy': 7, 'accuracy': 3,
                            'mdt': -4, 'pdt': -2, 'dt': -1, 'magic_damage': 9}
    assert read.complete


def test_unknown_label_does_not_borrow_a_shorter_one():
    # "Breath damage taken" isn't "Damage taken"; "Lullaby effect range" isn't anything we read.
    read = read_description('Lullaby effect range +17%\nBreath damage taken-5%')
    assert totals(read) == {'breath_dt': -5}
    assert [u.raw for u in read.unknown] == ['Lullaby effect range +17%']
    assert not read.complete


def test_quoted_names_and_skills():
    read = read_description('"Magic Atk. Bonus"+12 "Magic Def. Bonus"+3\n"Store TP"+5 "Dual Wield"+4\n'
                            '"Double Attack"+2% "Triple Attack"+1% Critical hit rate+3%\n'
                            'Enhancing magic skill +10 Sword skill +6\n"Conserve MP"+4 Enmity-5\n'
                            '"Refresh"+1 "Regen"+2 Weapon skill damage +4%\n"Cure" potency +8%\n'
                            'Spell interruption rate down 10%')
    assert totals(read) == {'mab': 12, 'mdb': 3, 'store_tp': 5, 'dual_wield': 4, 'double_attack': 2,
                            'triple_attack': 1, 'critical_rate': 3, 'enhancing_magic_skill': 10,
                            'sword_skill': 6, 'conserve_mp': 4, 'enmity': -5, 'refresh': 1, 'regen': 2,
                            'wsd': 4, 'cure_potency': 8, 'spell_interruption': -10}
    assert read.complete


def test_double_attack_damage_is_not_double_attack():
    read = read_description('"Double Attack" damage+20%')
    # I-32: it counts under its own name, never as Double Attack.
    assert [(s.stat, s.value) for s in read.effects] == [('double_attack_damage', 20)]


def test_recipient_prefix_carries_to_the_end_of_its_block():
    # Hand count: master Accuracy 10; pet Accuracy 20 + Magic Accuracy 5 (next line, same block);
    # avatar Attack 7 (new block).
    read = read_description('Accuracy+10\nPet: Accuracy+20\nMagic Accuracy+5\nAvatar: Attack+7')
    assert totals(read) == {'accuracy': 10}
    assert totals(read, 'pet') == {'accuracy': 20, 'magic_accuracy': 5}
    assert totals(read, 'avatar') == {'attack': 7}
    assert read.complete


def test_mid_line_recipient_prefix_splits_the_line():
    read = read_description('Accuracy+10 Wyvern: Accuracy+30')
    assert totals(read) == {'accuracy': 10}
    assert totals(read, 'wyvern') == {'accuracy': 30}


def test_conditions_never_reach_totals():
    text = ('HP+20\nLatent effect: Accuracy+10\nAttack+5\nSet: MP+30\nAftermath: Haste+5%\n'
            'Unity Ranking: "Refresh"+1\nDarksday: INT+3')
    read = read_description(text)
    assert totals(read) == {'hp': 20}
    cond = {(e.condition, e.stat): e.value for e in read.conditional if hasattr(e, 'stat')}
    assert cond == {('Latent effect', 'accuracy'): 10, ('Latent effect', 'attack'): 5, ('Set', 'mp'): 30,
                    ('Aftermath', 'haste'): 5, ('Unity Ranking', 'refresh'): 1, ('Darksday', 'int'): 3}
    assert read.complete      # conditional text never makes the totals unknown


def test_mid_line_trigger_makes_the_line_and_rest_of_block_conditional():
    read = read_description('STR+5\nAccuracy+10 vs. undead\nAttack+4\nPet: Attack+2')
    assert totals(read) == {'str': 5}
    assert {e.stat for e in read.conditional if hasattr(e, 'stat')} == {'accuracy', 'attack'}
    assert [u.raw for u in read.conditional if not hasattr(u, 'stat')] == ['vs. undead']
    assert totals(read, 'pet') == {'attack': 2}   # a new block starts unconditional


def test_unknown_prefix_makes_its_block_unknown():
    read = read_description('HP+10\nDragoon: Accuracy+10\nAttack+5\nPet: Attack+3')
    assert totals(read) == {'hp': 10}
    assert totals(read, 'pet') == {'attack': 3}
    assert {u.raw for u in read.unknown} == {'Dragoon: Accuracy+10', 'Attack+5'}
    assert all(u.recipient == '*' for u in read.unknown)


def test_ranges_and_prose_stay_unknown():
    read = read_description('Accuracy+1～2\nEnhances "Refresh" effect')
    assert not read.effects
    assert len(read.unknown) == 2


def test_claimed_spans_are_never_read_twice():
    text = 'MND+8 HP+5\n"Refresh"+1'
    read = read_description(text, claimed={(0, 0, 5), (1, 0, 11)})
    assert totals(read) == {'hp': 5}
    assert read.complete


def test_unknown_in_a_pet_block_only_touches_the_pet():
    read = read_description('HP+10\nPet: Occasionally does a fancy thing')
    assert [(u.recipient, u.raw) for u in read.unknown] == [('pet', 'Occasionally does a fancy thing')]


def test_crafting_text_touches_no_stat():
    """I-29: Artificer's Ring's synthesis line is listed but never makes a combat stat unknown."""
    read = read_description('Increases rate of synthesis success by 1%')
    assert not read.effects and [u.recipient for u in read.unknown] == ['none']


def test_regain_reads_as_tp_per_tick():
    read = read_description('"Regain"+5')
    assert [(s.stat, s.value, s.unit) for s in read.effects] == [('regain', 5, 'TP per 3-second tick')]


def test_multi_attack_without_a_percent_sign_reads_as_percent():
    """I-32: Herculean Boots write '"Triple Attack"+2' without % (the game's own Japanese text says 2%)."""
    read = read_description('Haste+4% "Triple Attack"+2\n"Double Attack"+3')
    assert [(s.stat, s.value, s.unit) for s in read.effects] == [
        ('haste', 4, 'percentage points'), ('triple_attack', 2, 'percentage points'),
        ('double_attack', 3, 'percentage points')]
    assert read.complete


def test_a_line_that_ends_mid_phrase_joins_the_next_line():
    """I-32: wrapped description text is one unread line, not two broken halves."""
    read = read_description('DEF:10\nEnhances effect of "Protect" and\n"Shell" spells cast on wearer')
    assert [u.raw for u in read.unknown] == ['Enhances effect of "Protect" and "Shell" spells cast on wearer']
    read = read_description('"Vallation" and "Valiance" effect\nduration +15\nSTR+3')
    # Joined into one line, it now reads as a stat (I-32).
    assert not read.unknown
    assert [(s.stat, s.value) for s in read.effects] == [('vallation_valiance_duration', 15), ('str', 3)]
    read = read_description('Occasionally absorbs magic\ndamage taken')
    assert [u.raw for u in read.unknown] == ['Occasionally absorbs magic damage taken']


def test_joining_never_merges_separate_stat_lines_or_blocks():
    read = read_description('STR+5 DEX+3\nVIT+2\nPet: Accuracy+4')
    assert [(s.stat, s.recipient) for s in read.effects] == [('str', 'master'), ('dex', 'master'),
                                                              ('vit', 'master'), ('accuracy', 'pet')]
    read = read_description('Enhances "Protect" and\nLatent effect: STR+5')
    assert [u.raw for u in read.unknown] == ['Enhances "Protect" and']
    assert [(s.stat, s.condition) for s in read.conditional] == [('str', 'Latent effect')]


def test_joining_keeps_claimed_spans_on_their_own_lines():
    read = read_description('Some text and\nMND+5', claimed={(1, 0, 5)})
    assert not read.effects and [u.raw for u in read.unknown] == ['Some text and']


def test_joining_never_makes_a_counted_stat_conditional():
    """Review of I-32: a trigger word anywhere in the next line ("vs.", "when", ...) would turn the whole joined
    line conditional, so the first line's stats would stop counting. Such lines stay apart."""
    read = read_description('Accuracy+10 and\nAttack+5 vs. undead')
    assert [(s.stat, s.value) for s in read.effects] == [('accuracy', 10)]
    assert [s.stat for s in read.conditional if hasattr(s, 'stat')] == ['attack']


# I-32 (Jason 2026-11-22: "understand each stat line"). Fictional descriptions in the game's own wording.

def test_weapon_damage_with_plus_signs_is_not_a_heading():
    """'DMG:+10' isn't a 'Something:' heading: before, the whole description went unread for every stat."""
    read = read_description('DMG:+10 Delay:+54 VIT+1\nGuarding skill +2')
    assert totals(read) == {'vit': 1, 'guarding_skill': 2}
    assert [(u.raw, u.recipient) for u in read.unknown] == [('DMG:+10 Delay:+54', 'none')]


def test_weapon_damage_and_delay_are_listed_but_never_totalled():
    read = read_description('DMG:120 Delay:480\nSTR+10')
    assert totals(read) == {'str': 10}
    assert [(u.raw, u.recipient, u.reason) for u in read.unknown] == [
        ('DMG:120 Delay:480', 'none', 'Weapon damage and delay (not added to totals)')]


def test_stats_jason_asked_to_count():
    read = read_description('"Counter"+3 "Subtle Blow"+7 "Subtle Blow II"+5\nInquartata+4 Movement speed +12%\n'
                            '"Resist Silence"+15 Resistance to all status ailments +10\n'
                            'Fire+15 Lightning-5 Light+20 Dark+20\nResist all elements +6\n"Fast Cast"+2')
    assert totals(read) == {'counter': 3, 'subtle_blow': 7, 'subtle_blow_ii': 5, 'inquartata': 4,
                            'movement_speed': 12, 'resist_silence': 15, 'resist_all_status': 10,
                            'fire_resistance': 15, 'lightning_resistance': -5, 'light_resistance': 20,
                            'dark_resistance': 20, 'all_elements_resistance': 6, 'fast_cast': 2}
    assert read.complete
    assert {s.unit for s in read.effects if s.stat in ('counter', 'inquartata', 'fast_cast')} == {
        'percentage points'}


def test_more_numbered_stats():
    read = read_description('Magic Accuracy skill +248 Magic burst damage +10\nMagic burst damage II +5\n'
                            'Physical damage limit+6% "Snapshot"+8 "Rapid Shot"+5\nCritical hit damage +5%\n'
                            'Weapon Skill Accuracy+20 "Treasure Hunter"+1 "Conserve TP"+6\n'
                            '"Quadruple Attack"+3% "Skillchain Bonus"+8 "TP Bonus"+500\n'
                            'Magic Critical hit rate+5% HP+7% MP+4%\nEnhancing magic duration +10%')
    assert totals(read) == {'magic_accuracy_skill': 248, 'magic_burst_damage': 10, 'magic_burst_damage_ii': 5,
                            'pdl': 6, 'snapshot': 8, 'rapid_shot': 5, 'critical_hit_damage': 5,
                            'weapon_skill_accuracy': 20, 'treasure_hunter': 1, 'conserve_tp': 6,
                            'quadruple_attack': 3, 'skillchain_bonus': 8, 'tp_bonus': 500,
                            'magic_critical_rate': 5, 'hp_percent': 7, 'mp_percent': 4, 'enhancing_duration': 10}
    assert read.complete


def test_job_ability_stats():
    read = read_description('"Blood Pact" ability delay -5 "Blood Pact" damage +7\nAvatar perpetuation cost -3\n'
                            '"Waltz" potency +5% "Kick Attacks"+10 "Zanshin"+4\n"Cure" spellcasting time -8%')
    assert totals(read) == {'blood_pact_delay': -5, 'blood_pact_damage': 7, 'perpetuation_cost': -3,
                            'waltz_potency': 5, 'kick_attacks': 10, 'zanshin': 4, 'cure_casting_time': -8}
    assert read.complete


def test_short_forms_in_descriptions():
    read = read_description('Acc.+16 Mag. Acc.+18\nEva.+20 Mag. Eva.+22 Magic Acc.+3 Atk.+5')
    assert totals(read) == {'accuracy': 16, 'magic_accuracy': 21, 'evasion': 20, 'magic_evasion': 22,
                            'attack': 5}
    assert read.complete


def test_an_ability_name_heading_is_a_condition():
    """'"Hasso": Haste+5%' only applies while Hasso is up; it was counted all the time before."""
    read = read_description('STR+5\n"Hasso": Haste+5%\n"Yonin": "Counter"+4')
    assert totals(read) == {'str': 5}
    assert [(s.stat, s.condition) for s in read.conditional] == [('haste', 'Hasso'), ('counter', 'Yonin')]


def test_place_and_time_headings_are_conditions():
    # A heading carries to the end of its block, so the unconditional line comes first.
    read = read_description("HP+5\nIn areas under own nation's control: DEF:10\nDusk to dawn: Movement speed +12%")
    assert totals(read) == {'hp': 5}
    assert {s.stat for s in read.conditional} == {'defense', 'movement_speed'}
    assert read.complete


def test_a_line_about_one_stat_only_touches_that_stat():
    """Option 2: a line with no number that names a counted stat makes only that stat unknown."""
    read = read_description('Haste+5%\nEnhances "Fast Cast" effect\nAdds "Refresh" effect\nDecreases movement speed\n'
                            'Enhances "Resist Silence" effect\nIncreases critical hit damage')
    assert totals(read) == {'haste': 5}
    assert [(u.recipient, u.stats) for u in read.unknown] == [
        ('master', ('fast_cast',)), ('master', ('refresh',)), ('master', ('movement_speed',)),
        ('master', ('resist_silence',)), ('master', ('critical_hit_damage',))]


def test_lines_that_touch_no_counted_stat():
    """Option 2: on-hit effects, enchantments, granted weapon skills, slot rules and ability boosts are listed once
    as not counted and touch nothing."""
    read = read_description('Cannot Equip Handgear DEF:62\nAdditional effect: Fire damage\nEnchantment: "Teleport"\n'
                            '"Final Heaven"\nEnhances "Counterstance" effect\nConverts 50 HP to MP\n'
                            'This item cannot currently be equipped.')
    assert totals(read) == {'defense': 62}
    assert all(u.recipient == 'none' for u in read.unknown)
    assert len(read.unknown) == 7


def test_unknown_prose_still_touches_everything():
    read = read_description('Occasionally absorbs magic damage taken')
    assert [(u.recipient, u.stats) for u in read.unknown] == [('master', ())]


def test_a_named_trait_with_a_number_counts_under_its_own_name():
    """'"Reward"+15' always means the named trait or ability gets +15: counted under that name."""
    read = read_description('"Charm"+5 "Reward"+15\n"Martial Arts"+10 "Slow"+4%\n"Jig" duration +10%\n'
                            '"Regen" potency +5% "Phalanx" received +3\n"Aggressor" duration +10')
    assert totals(read) == {'charm': 5, 'reward': 15, 'martial_arts': 10, 'slow': 4, 'jig_duration': 10,
                            'regen_potency': 5, 'phalanx_received': 3, 'aggressor_duration': 10}
    assert read.complete


def test_casting_time_and_recast_lines():
    read = read_description('Elemental magic casting time -8%\nSong spellcasting time -10%\nSong recast delay -2\n'
                            'Elemental magic recast delay -5%')
    assert totals(read) == {'elemental_magic_casting_time': -8, 'song_casting_time': -10, 'song_recast_delay': -2,
                            'elemental_magic_recast_delay': -5}
    assert read.complete


def test_other_wordings_of_known_stats():
    read = read_description('Potency of "Cure" effect received +7%\n"Cure" potency II +3%\nGeomancy skill +10\n'
                            'DEF+12 "M. Def. B."+3\nPhysical damage taken II -2% Magic damage taken II -3%\n'
                            'Chance of successful block +5 Enemy critical hit rate -4%')
    assert totals(read) == {'cure_received': 7, 'cure_potency_ii': 3, 'geomancy_skill': 10, 'defense': 12,
                            'mdb': 3, 'pdt_ii': -2, 'mdt_ii': -3, 'shield_block': 5, 'enemy_critical_rate': -4}
    assert read.complete


def test_crafting_headings_touch_no_stat():
    read = read_description('Experience point bonus: +100%\nHP+5')
    assert totals(read) == {'hp': 5}
    assert [u.recipient for u in read.unknown] == ['none']


def test_other_spellings_fold_into_the_stat_already_counted():
    read = read_description('"Quad Attack"+3% "M. Atk. Bon."+10\n"Mag. Def. Bonus"+4 "Refesh"+1\n'
                            '"Regen" effect duration +12 "Regen" duration +6')
    assert totals(read) == {'quadruple_attack': 3, 'mab': 10, 'mdb': 4, 'refresh': 1, 'regen_duration': 18}
    assert next(s.unit for s in read.effects if s.stat == 'refresh') == 'MP per 3-second tick'


def test_slot_and_mode_headings_are_conditions():
    """A bonus for one ear or the main hand, a Grimoire or Sphere bonus, an avatar's own bonus: never always on."""
    read = read_description('STR+2\nRight ear: Katana skill +10\nMain hand: "Savage Blade"\nGrimoire: Magic Accuracy+26\n'
                            'Sphere: "Magic Atk. Bonus"+5\nSet (Avatar): Increases Accuracy\nCarbuncle: Lv.+1\n'
                            'While in Adoulin: Movement speed +25%\nDepending on day or weather: HP+5')
    assert totals(read) == {'str': 2}
    assert not read.unknown
    assert {s.condition for s in read.conditional} >= {'Right ear', 'Grimoire', 'Sphere', 'While in Adoulin'}


def test_summoned_pet_is_a_recipient():
    read = read_description('Summoned Pet: Lv.+1')
    assert totals(read, 'summoned pet') == {'level': 1}


def test_more_short_forms_and_wordings():
    read = read_description('Ranged Acc.+50 Magic Eva.+150 Rng. Acc.+5\nFast Cast+2% TP Bonus +600\n'
                            'Magic Critical hit rate+15 Magic critical hit damage +9%\nAll elemental resistances +20\n'
                            'Res. all ele.+39 Magic skills +10\nSpell interruption rate -11%\nSong effect duration +17%\n'
                            'Enfeebling magic duration +10% Enfeebling magic effect +12\n"Drain" and "Aspir" potency +8\n'
                            '"Blood Pact" ability delay II -3 "Blood Pact" recast time II -7\n'
                            'Potency of "Regen" effects received +10 "Absorb" effect +5%\n"Efflux" TP Bonus +700\n'
                            'Converts 3% of damage taken to MP\nConverts damage taken to TP +20\n"Death" resistance +10\n'
                            'Occ. quickens spellcasting +3%\nPhysical damage limit+7%\nPhantom Roll+3')
    assert totals(read) == {
        'ranged_accuracy': 55, 'magic_evasion': 150, 'fast_cast': 2, 'tp_bonus': 600, 'magic_critical_rate': 15,
        'magic_critical_hit_damage': 9, 'all_elements_resistance': 59, 'all_magic_skills': 10,
        'spell_interruption': -11, 'song_duration': 17, 'enfeebling_duration': 10, 'enfeebling_effect': 12,
        'drain_aspir_potency': 8, 'blood_pact_delay_ii': -10, 'regen_received': 10, 'absorb_effect': 5,
        'efflux_tp_bonus': 700, 'damage_taken_to_mp': 3, 'damage_taken_to_tp': 20, 'resist_death': 10,
        'quick_magic': 3, 'pdl': 7, 'phantom_roll': 3}
    assert read.complete


def test_text_that_is_not_about_stats():
    read = read_description('A tiny bowl filled with water.\n"Teleport" (Ro\'Maeve)\n(Castle Zvahl Keep)\n'
                            'Dispense: Mog Pudding\nImproves mining and logging results\nAble to cast "Impact"\n'
                            'Cannot equip hand or footgear\nPhysical damage taken: "Death Spikes" effect\n'
                            'Magic skill gain rate +3\nLv. 119')
    assert not read.effects and not read.conditional
    assert [u.raw for u in read.unknown if u.recipient != 'none'] == []


def test_a_heading_in_the_middle_of_a_line_starts_its_own_block():
    """The game often writes 'DEF:18 Latent Effect:' or '"Refresh"+2 Sphere: "Refresh"+1' on one line."""
    read = read_description('DEF:18 Latent Effect:\nAccuracy+12')
    assert totals(read) == {'defense': 18}
    assert [(s.stat, s.condition) for s in read.conditional if hasattr(s, 'stat')] == [('accuracy', 'Latent Effect')]
    read = read_description('"Refresh"+2 Sphere: "Refresh"+1')
    assert totals(read) == {'refresh': 2} and [s.condition for s in read.conditional] == ['Sphere']
    read = read_description('DEF:2 Enchantment: "Teleport"\nCannot equip leggear\nDEF:2 Dispense: Meat')
    assert totals(read) == {'defense': 4} and all(u.recipient == 'none' for u in read.unknown)


def test_last_wordings_from_jasons_gear():
    read = read_description('Dark Elemental "Magic Atk. Bonus"+28 Magic Attack Bonus +5 Attack+5%\n'
                            'Weapon skill DEX +10% Sword enhancement spell damage+17\nAbsorbs magic damage taken +5%\n'
                            'Breath Damage dealt+20% "Efflux" TP bonus +250\n"Utsusemi" spellcasting time -10%\n'
                            '"Vallation" and "Valiance" effect duration +15\nElemental resistance spells +20\n'
                            'Summoning magic interruption rate down 100%\n"Killer" effects +5 Monster correlation effects +6')
    assert totals(read) == {'dark_mab': 28, 'mab': 5, 'attack_percent': 5, 'weapon_skill_dex': 10,
                            'enspell_damage': 17, 'magic_absorb': 5, 'breath_damage': 20, 'efflux_tp_bonus': 250,
                            'utsusemi_casting_time': -10, 'vallation_valiance_duration': 15,
                            'elemental_resistance_spells': 20, 'summoning_magic_interruption': -100,
                            'killer_effects': 5, 'monster_correlation': 6}
    assert read.complete
