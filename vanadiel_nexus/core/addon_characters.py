"""Per-character choices layered on top of the existing addon defaults."""

_KEY = "addon_characters"


def enabled(settings, addon: str, character: str, default: bool = True) -> bool:
    """A saved choice, else `default` (a Windower addon's default is whether it starts with the game)."""
    return characters_for(settings, addon).get(character.casefold(), default)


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


# The Addons & Plugins page names each addon "nexus.<feature>" or "windower.<folder>".
# The in-game tools bar covers three Nexus switches at once.
_GROUPS = {"in_game_tools": ("azure_by_job", "accept_invites", "find_in_chat")}


class Store:
    """What the Addons & Plugins page calls: the functions above, keyed the way the page names addons."""

    def __init__(self, settings):
        self.settings = settings

    @staticmethod
    def _names(addon_key: str) -> tuple[str, ...]:
        name = addon_key.split(".", 1)[1] if addon_key.startswith(("nexus.", "windower.")) else addon_key
        return _GROUPS.get(name, (name,))

    def enabled(self, addon_key: str, character: str, default: bool = True) -> bool:
        return all(enabled(self.settings, name, character, default) for name in self._names(addon_key))

    def set_enabled(self, addon_key: str, character: str, on: bool) -> None:
        for name in self._names(addon_key):
            set_enabled(self.settings, name, character, on)

    def characters_for(self, addon_key: str) -> list[str]:
        # Saved names are case-folded; FFXI names are shown with a capital first letter.
        return sorted({c.capitalize() for name in self._names(addon_key)
                       for c in characters_for(self.settings, name)})
