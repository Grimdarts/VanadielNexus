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


def run_checks(windower_dir: str) -> list:
    """Each step: {id, label, detail, ok, fix}. 'fix' names the action the UI offers."""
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

    autoload = found and windower.ADDON_NAME.lower() in windower.autoloads(windower_dir)["addons"]
    steps.append({
        "id": "autoload",
        "label": "Addon starts with the game",
        "detail": "Adds 'lua load VanadielNexus' to scripts/init.txt (a backup is kept)." if not autoload
        else "Listed in scripts/init.txt.",
        "ok": autoload,
        "fix": "enable_autoload",
    })
    return steps


def _addon_version(lua_text: str) -> str:
    """The `_addon.version` an addon file declares, or ""."""
    match = re.search(r"_addon\.version\s*=\s*['\"]([^'\"]+)['\"]", lua_text or "")
    return match.group(1) if match else ""


def install_addon(windower_dir: str) -> bool:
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
