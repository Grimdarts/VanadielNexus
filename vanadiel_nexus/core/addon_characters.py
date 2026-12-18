"""Per-character choices layered on top of the existing addon defaults."""

_KEY = "addon_characters"


def enabled(settings, addon: str, character: str) -> bool:
    return characters_for(settings, addon).get(character.casefold(), True)


def set_enabled(settings, addon: str, character: str, on: bool) -> None:
    choices = dict(settings.get(_KEY) or {})
    characters = characters_for(settings, addon)
    characters[character.casefold()] = on
    choices[addon.casefold()] = characters
    settings.set(_KEY, choices)


def characters_for(settings, addon: str) -> dict[str, bool]:
    """A copy of the explicit choices, keyed by case-folded character name."""
    return dict((settings.get(_KEY) or {}).get(addon.casefold(), {}))


def session_choices(settings, character: str) -> dict[str, bool]:
    """Only explicit choices manage a live session's addon load state."""
    character = character.casefold()
    return {addon: characters[character]
            for addon, characters in (settings.get(_KEY) or {}).items()
            if character in characters}
