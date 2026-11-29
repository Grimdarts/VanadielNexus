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
