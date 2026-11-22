"""I-39: the game writes element icons in item text as private-use characters (U+E000-U+E007). The mapping was
worked out from Windower's res/item_descriptions.lua, where each icon's English line pairs with 耐<element> in
the Japanese line (Fire 116 items, Ice 81, Wind 69, Earth 77, Lightning 53, Water 93, Light 95, Dark 128; no
item disagreed)."""
from vanadiel_nexus.core import equipment_effects as e
from vanadiel_nexus.core.item_text import ELEMENT_ICONS, readable

WARDERS_CHARM_1 = ('+20 +20 +20\n+20 +20 +20\nOccasionally absorbs magic\n'
                   'damage taken\nUnity Ranking: Enmity+1～8')


def test_each_icon_becomes_its_element_word():
    assert [ELEMENT_ICONS[chr(0xE000 + i)] for i in range(8)] == [
        'Fire', 'Ice', 'Wind', 'Earth', 'Lightning', 'Water', 'Light', 'Dark']
    assert readable(WARDERS_CHARM_1).splitlines()[:2] == ['Fire+20 Ice+20 Wind+20', 'Earth+20 Lightning+20 Water+20']
    assert readable('HP+20 MP-7 +15 -5') == 'HP+20 MP-7 Light+15 Dark-5'


def test_plain_text_and_empty_values_pass_through():
    assert readable('STR+5 DEX+3') == 'STR+5 DEX+3'
    assert readable('') == '' and readable(None) is None
    assert readable(readable(WARDERS_CHARM_1)) == readable(WARDERS_CHARM_1)


def test_unread_lines_quote_words_not_icons():
    read = e.interpret(1, 'STR+5 \ue000+20\nEnhances \ue000 spells', 'f')
    # I-32: Fire+20 is fire resistance now, so it counts; the prose line is still quoted in words.
    assert [(t.stat, t.value) for t in read.effects] == [('str', 5), ('fire_resistance', 20)]
    assert [u.raw for u in read.unresolved] == ['Enhances Fire spells']


def test_augment_text_with_an_icon_is_quoted_in_words():
    effects, unresolved, _ = e.read_augments(1, ['+10', ' spell potency+3'], 'f')
    assert [(x.stat, x.value) for x in effects] == [('water_resistance', 10)]
    assert [u.raw for u in unresolved] == ['Water spell potency+3']
