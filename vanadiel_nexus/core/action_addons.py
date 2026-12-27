"""Windower addon requirements shared by the Hotkeys and G13 action editors."""
from collections.abc import Mapping

from . import g13_actions, windower


def addon_needed(action) -> str | None:
    """Display name required by an ActionSpec, HotkeyEntry, or Controls action dict."""
    if isinstance(action, Mapping):
        command = action.get('command')
        args = action.get('args') or ()
        target = action.get('target_character')
    else:
        command = action.command
        args = action.args
        target = getattr(action, 'target_character', '')
    if command == 'addon' and args:
        info = g13_actions.addon_operation_info(args[0])
        # G13 can display framework-declared operations beyond the app catalog.
        return info['addon_name'] if info else args[0].partition('.')[0].title() or None
    return 'Send' if target else None


def _store_key(addon: str) -> str:
    folder = next((entry['folder'] for entry in g13_actions.load_addon_catalog()['addons']
                   if entry['name'].casefold() == addon.casefold()), addon)
    return f'windower.{folder.casefold()}'


def addon_ticked(addon: str, character: str, *, store, windower_dir: str) -> bool:
    """Match the Addons page checkbox, including its Windower startup default."""
    key = _store_key(addon)
    default_on = bool(windower_dir and key.removeprefix('windower.') in windower.autoloads(windower_dir)['addons'])
    return store.enabled(key, character, default_on)


def tick_addon(addon: str, character: str, *, store) -> None:
    """Save the same per-character choice as ticking the box on Addons."""
    store.set_enabled(_store_key(addon), character, True)
