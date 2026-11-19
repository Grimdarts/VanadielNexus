"""Item text as a player reads it (I-39). Pure, no Qt.

The game writes element icons in item descriptions as private-use characters that ordinary fonts don't have, so
they showed as boxes or random symbols ("Fire+20" appeared as a key glyph and "+20"). The code points were worked
out from Windower's res/item_descriptions.lua: each icon's English line pairs with the Japanese 耐<element>
(耐火 Fire, 耐氷 Ice, 耐風 Wind, 耐土 Earth, 耐雷 Lightning, 耐水 Water, 耐光 Light, 耐闇 Dark).
"""
ELEMENT_ICONS = {
    '': 'Fire', '': 'Ice', '': 'Wind', '': 'Earth',
    '': 'Lightning', '': 'Water', '': 'Light', '': 'Dark',
}
_TABLE = str.maketrans(ELEMENT_ICONS)


def readable(text):
    """The text with element icons written as words; anything else unchanged (None stays None)."""
    return text.translate(_TABLE) if text else text
