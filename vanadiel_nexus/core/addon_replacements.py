"""Windower addons a switched-on Nexus feature now does the job of.

The Addons page says so on the addon's row, and the Layout manager never loads one of these on a job change
(Jason, 2026-12-16, I41: an old per-job layout loaded SkillChains and EnemyHUD back in after the swap)."""

# Info line readings: each one covers one small addon.
_INFO_LINE = {
    "zonetimer": ("info_zone_time", "Time in zone"),
    "speedchecker": ("info_speed", "Movement speed"),
    "distanceplus": ("info_distance", "Distance to target"),
}

_FEATURES = {
    "enemyhud": ("enemy_target_bar", "Enemy target bar"),
    "skillchains": ("skillchain_box", "Skillchain box"),
    "autojoin": ("accept_invites", "Accept invites from"),
    "findall": ("find_in_chat", "Find items in chat"),
    "tparty": ("party_bars", "Party Bars"),
    "xivbar": ("player_bars", "Player Bars"),
    "xivpetbar": ("player_bars", "Player Bars"),
}

# Nexus covers only part of these, so the Addons page keeps their startup switch as it is.
PARTIAL = frozenset({"findall", "distanceplus"})


def replacement(settings, name: str) -> str | None:
    """The Nexus feature (its Settings label) that does this addon's job right now, or None."""
    name = str(name or "").lower()
    if name in _INFO_LINE:
        setting, label = _INFO_LINE[name]
        on = settings.get("info_line") is True and settings.get(setting) is True
        return label if on else None
    setting, label = _FEATURES.get(name, (None, None))
    return label if setting and settings.get(setting) is True else None
