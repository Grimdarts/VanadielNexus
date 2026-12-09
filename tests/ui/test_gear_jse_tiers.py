"""JSE armor caps: Artifact and Relic go to +4, Empyrean stops at +3."""
from vanadiel_nexus.ui.pages.gear import JSE_TIERS, jse_at_max, jse_max_tier


def test_max_tier_by_set():
    assert jse_max_tier("AF") == "+4"
    assert jse_max_tier("Artifact") == "+4"
    assert jse_max_tier("Relic") == "+4"
    assert jse_max_tier("Empyrean") == "+3"
    assert jse_max_tier("empyrean ") == "+3"


def test_at_max_uses_the_set_cap():
    assert not jse_at_max({"set": "AF", "tier": "+3"})
    assert jse_at_max({"set": "AF", "tier": "+4"})
    assert jse_at_max({"set": "Relic", "tier": "+4"})
    assert jse_at_max({"set": "Empyrean", "tier": "+3"})
    assert not jse_at_max({"set": "Empyrean", "tier": "+2"})


def test_tier_choices_include_plus_four():
    assert JSE_TIERS[-1] == "+4"


def test_next_jse_name_uses_the_upgrade_after_the_scanned_tier():
    from vanadiel_nexus.core import jse_armor
    from vanadiel_nexus.ui.pages.gear import _next_jse_name

    catalog = jse_armor.catalog()['RDM']
    inventory = [{'item_id': catalog[set_name]['Head']['ids'][tier][0]}
                 for set_name, tier in [('Empyrean', '+2'), ('AF', '+3'), ('Relic', '+3')]]
    heads = [row for row in jse_armor.rows('RDM', inventory) if row['slot'] == 'Head']
    assert [_next_jse_name(row) for row in heads] == [
        'Atrophy Chapeau +4', 'Vitiation Chapeau +4', 'Lethargy Chappel +3',
    ]
