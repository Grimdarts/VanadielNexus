"""The Setup checklist shown from the top bar: what a new player still needs to do."""
import os
import re
from pathlib import Path

from . import windower
from .paths import resource_path


def bundled_addon_lua() -> str:
    with open(resource_path("VanadielNexus.lua"), "r", encoding="utf-8") as f:
        return f.read()


def _overlay_files():
    root = Path(resource_path("nexus_overlay"))
    return ((path, Path("nexus_overlay") / path.relative_to(root))
            for path in sorted(root.rglob("*")) if path.is_file())


def _same_file(source: Path, destination: Path) -> bool:
    return destination.is_file() and source.read_bytes() == destination.read_bytes()


def run_checks(windower_dir: str, running=()) -> list:
    """Each step: {id, label, detail, ok, fix}. 'fix' names the action the UI offers, or None.
    A newer addon than this app carries is fine as it is: ok, with going back to the older one as its 'fix'.

    `running` holds (character, addon version) for the characters in game: installing the addon changes the
    files, but each game window keeps the one it loaded until it is reloaded there."""
    found = windower.is_windower_dir(windower_dir)
    steps = [{
        "id": "windower",
        "label": "Windower folder found",
        "detail": windower_dir if found else "Choose the folder that contains windower.exe.",
        "ok": found,
        "fix": "choose_windower",
    }]

    want = _addon_version(bundled_addon_lua()) or "the latest"
    lua_path = windower.addon_lua_path(windower_dir) if found else ""
    installed = found and os.path.isfile(lua_path)
    current = False
    have = ""
    if installed:
        with open(lua_path, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()
        current = text == bundled_addon_lua()
        have = _addon_version(text)
        current = current and all(_same_file(source, Path(lua_path).parent / name)
                                  for source, name in _overlay_files())
    steps.append({
        "id": "addon",
        "label": "Nexus addon installed and up to date",
        # Owner 2026-12-18 (B1): say which versions, so the player knows what Install changes.
        "detail": (f"Installed ({want})." if current
                   else f"Version {have or 'unknown'} is installed; this app installs {want}.") if installed
        else f"Lets the app see your character, job and inventory. Installs version {want}.",
        "ok": current,
        "fix": "install_addon",
    })
    if installed and is_newer(have, want):
        steps[-1].update(ok=True, fix="install_older_addon", label="Nexus addon is newer than this app", detail=(
            f"Version {have} is installed, and this app only has the older {want}. You can leave it. "
            "Updating the app is the best way to match them."))

    autoload = found and windower.ADDON_NAME.lower() in windower.autoloads(windower_dir)["addons"]
    old = [name for name, version in running if version != want] if current else []
    if old:
        other = "a different" if any(is_newer(version, want) for _name, version in running) else "an older"
        steps[-1].update(ok=False, fix=None, label="Reload the Nexus addon in game", detail=(
            f"Version {want} is installed, but {_names(old)} still {'run' if len(old) > 1 else 'runs'} {other} "
            "one. Type //lua reload vanadielnexus in " + ("each of those game windows." if len(old) > 1
                                                          else "that game window.")))
    steps.append({
        "id": "autoload",
        "label": "Addon starts with the game",
        "detail": "Adds 'lua load VanadielNexus' to scripts/init.txt (a backup is kept)." if not autoload
        else "Listed in scripts/init.txt.",
        "ok": autoload,
        "fix": "enable_autoload",
    })
    return steps


def _names(names: list) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def _addon_version(lua_text: str) -> str:
    """The `_addon.version` an addon file declares, or ""."""
    match = re.search(r"_addon\.version\s*=\s*['\"]([^'\"]+)['\"]", lua_text or "")
    return match.group(1) if match else ""


def is_newer(version: str, than: str) -> bool:
    """Compared as numbers, so 1.24.10 is newer than 1.24.9. False when either can't be read as one."""
    if not all(re.fullmatch(r"[0-9]+(\.[0-9]+)*", text or "") for text in (version, than)):
        return False
    a, b = ([int(part) for part in text.split(".")] for text in (version, than))
    size = max(len(a), len(b))
    return a + [0] * (size - len(a)) > b + [0] * (size - len(b))


def newer_addon_installed(windower_dir: str) -> tuple | None:
    """(installed version, this app's version) when installing would put an older addon over a newer one."""
    try:
        text = Path(windower.addon_lua_path(windower_dir)).read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return None
    have, want = _addon_version(text), _addon_version(bundled_addon_lua())
    return (have, want) if is_newer(have, want) else None


def install_addon(windower_dir: str, *, replace_newer: bool = False) -> bool:
    """True when files changed. A newer addon is left alone unless the player said to replace it."""
    if not replace_newer and newer_addon_installed(windower_dir):
        return False
    main = Path(windower.addon_lua_path(windower_dir))
    changed = False
    for source, name in _overlay_files():
        destination = main.parent / name
        if not _same_file(source, destination):
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(source.read_bytes())
            changed = True
    return windower.write_if_changed(str(main), bundled_addon_lua()) or changed


def summary(steps: list) -> tuple:
    done = sum(1 for s in steps if s["ok"])
    return done, len(steps)
