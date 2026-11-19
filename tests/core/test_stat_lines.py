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
    # "Breath damage taken" isn't "Damage taken"; "Song effect duration" isn't anything we read.
    read = read_description('Song effect duration +17%\nBreath damage taken-5%')
    assert totals(read) == {'breath_dt': -5}
    assert [u.raw for u in read.unknown] == ['Song effect duration +17%']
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
    assert not read.effects and not read.complete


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
    read = read_description('HP+10\nPet: "Fancy Thing"+3')
    assert [(u.recipient, u.raw) for u in read.unknown] == [('pet', '"Fancy Thing"+3')]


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
    assert [u.raw for u in read.unknown] == ['"Vallation" and "Valiance" effect duration +15']
    assert [(s.stat, s.value) for s in read.effects] == [('str', 3)]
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
