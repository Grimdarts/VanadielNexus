"""Capture the player guide's 2.12 pictures: overlay cards, Combat Parser, Skillchain Calculator, G13, map, themes.

    py -3 tools/screenshot_guide_extras.py <output folder>

Everything shown is made up: the Adventurer profile from tools/guide_demo, invented party names and invented numbers.
No player data is read and nothing is sent to the game.
"""
import json
import math
import os
import sys
import tempfile
import time
from pathlib import Path

from screenshot_pages import _load_capture_fonts, _stage_demo

CARDS = {
    "party_bars": "party-bars",
    "stats_overlay": "stats-overlay",
    "bag_overlay": "bag-readout",
    "loot_popups": "loot-popups",
    "combat_parser": "parser-board",
}
WEAPON_SKILLS = (
    (34, "Red Lotus Blade", 3, "Liquefaction", "Detonation"),
    (42, "Savage Blade", 3, "Fragmentation", "Scission"),
    (155, "Tachi: Shoha", 10, "Fragmentation", "Compression"),
    (156, "Tachi: Fudo", 10, "Light", "Distortion"),
    (221, "Last Stand", 26, "Fusion", "Reverberation"),
)
WEAPONS = (
    (21621, "Naegling", 3, 65535, 3),
    (21954, "Masamune", 10, 4096, 1),
    (21485, "Fomalhaut", 26, 131072, 4),
)


def _stage_skillchains(res):
    (res / "jobs.lua").write_text("return {\n" + "".join(
        f'    [{i}] = {{id={i},en="{name}",ens="{short}"}},\n'
        for i, name, short in ((5, "Red Mage", "RDM"), (12, "Samurai", "SAM"), (17, "Corsair", "COR"))
    ) + "}\n", encoding="utf-8")
    (res / "weapon_skills.lua").write_text("return {\n" + "".join(
        f'    [{i}] = {{id={i},en="{name}",prefix="/weaponskill",skill={skill},skillchain_a="{a}",skillchain_b="{b}"}},\n'
        for i, name, skill, a, b in WEAPON_SKILLS
    ) + "}\n", encoding="utf-8")
    items = res / "items.lua"
    text = items.read_text(encoding="utf-8").rstrip().removesuffix("}")
    kept = "".join(line for line in text.splitlines(True)
                   if not any(line.lstrip().startswith(f"[{w[0]}]") for w in WEAPONS))
    items.write_text(kept + "".join(
        f'    [{i}] = {{id={i},en="{name}",category="Weapon",skill={skill},jobs={jobs},level=99,slots={slots}}},\n'
        for i, name, skill, jobs, slots in WEAPONS
    ) + "}\n", encoding="utf-8")


def _player(number, name, **damage):
    kinds = dict.fromkeys(("melee", "ranged", "weapon_skills", "spells", "abilities", "skillchains", "magic_bursts"), 0)
    kinds.update(damage)
    total = sum(kinds.values())
    skills = [(42, 36, .84, 18410, 44980), (34, 14, .16, 9120, 21400)] if kinds["weapon_skills"] else []
    return {
        "id": number, "name": name, "total_damage": total, "dps": total / 374,
        "hits": 412 - number * 20, "misses": 12 + number, "crits": 98 - number * 5, "melee_rounds": 184,
        "melee_hits_per_round": [{"strikes": n, "rounds": r} for n, r in ((0, 4), (1, 52), (2, 74), (3, 38), (4, 16))],
        "melee_attempts_per_round": [{"strikes": n, "rounds": r} for n, r in ((1, 48), (2, 78), (3, 42), (4, 16))],
        "damage": kinds,
        "abilities": {"spells": [], "weapon_skills": [
            {"id": i, "count": count, "total": int(kinds["weapon_skills"] * share),
             "average": int(kinds["weapon_skills"] * share / count), "min": low, "max": high}
            for i, count, share, low, high in skills]},
        "defense": {"total_damage": 14280, "damage": dict.fromkeys(kinds, 0) | {"melee": 10000, "weapon_skills": 4280},
                    "hits": 42, "crits": 2, "evades": 9, "parries": 6, "blocks": 0, "guards": 0,
                    "blocks_or_guards": 3, "shadows_absorbed": 12},
    }


def _fight(seconds):
    share = (seconds + 5 * math.sin(seconds / 18)) / 374   # damage only ever goes up, at a slightly uneven pace
    rows = (("Adventurer", dict(melee=568220, weapon_skills=1382400, skillchains=284660)),
            ("Marksman", dict(ranged=402300, weapon_skills=1120400, skillchains=96400)),
            ("Bladeward", dict(melee=498100, weapon_skills=903500, skillchains=151000)),
            ("Starcaller", dict(spells=380005, magic_bursts=723000)))
    players = [_player(n, name, **{k: int(v * share) for k, v in damage.items()})
               for n, (name, damage) in enumerate(rows, 1)]
    return {"version": 1, "run_id": 1, "mode": "running", "state": "running", "active_seconds": seconds,
            "players": players}


def main():
    out = Path(sys.argv[1]).resolve()
    out.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="vn-guide-extras-"))
    windower_dir = _stage_demo(tmp)
    _stage_skillchains(tmp / windower_dir / "res")
    settings = {
        "setup_dismissed": True, "job_filter": "RDM", "windower_dir": windower_dir, "my_addons_dir": "MyAddons",
        "inventory_updated": {"Adventurer": time.time()},
        "party_bars": True, "party_bars_layout": "stacked", "party_bars_casting": True,
        "party_job_icons": True, "party_buffs": True,
        "stats_overlay": True, "stats_style": "cards", "bag_overlay": True, "loot_popups": True,
        "parser_board_enabled": True, "g13_overlay": True,
    }
    (tmp / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
    os.environ["VN_DATA_DIR"] = str(tmp)

    from PySide6.QtWidgets import QApplication

    from vanadiel_nexus import __version__
    from vanadiel_nexus.core.parser_store import ParserStore
    from vanadiel_nexus.core.skillchain_party import PartyMember
    from vanadiel_nexus.core.skillchain_store import SavedParty
    from vanadiel_nexus.ui import context, theme
    from vanadiel_nexus.ui.main_window import MainWindow

    app = QApplication(sys.argv[:1])
    _load_capture_fonts(app)

    class DemoBridge(context.GameBridge):
        parser_character = "Adventurer"

        def __init__(self, parent):
            super().__init__(parent, listen_port=0)
            self._sock.close()
            self._sweep.stop()

        def _send_port(self, message, port):
            pass  # No game connection.

    context.GameBridge = DemoBridge
    ctx = context.AppContext(__version__)
    store = ParserStore()
    for seconds in range(14, 375, 12):
        store.update(_fight(seconds))
    ctx.bridge.parser_store = store
    theme.apply(app, 1.0)
    win = MainWindow(ctx)
    win.show()
    pages = {page.key: page for page in win.pages}

    def settle(seconds=.4):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            app.processEvents()
            time.sleep(.01)

    def save(widget, name):
        if not widget.grab().save(str(out / f"{name}.png")):
            raise SystemExit(f"Could not save {name}")

    def show(key, width=1600, height=1000):
        win.resize(width, height)
        win.show_page(key)
        settle(.6)
        return pages[key]

    show("parser", 1920, 1000)
    save(win, "parser")

    page = show("skillchains", 1600, 960)
    page._show_party(SavedParty((
        PartyMember("Adventurer", 5, 99, (21621,), (34, 42)),
        PartyMember("Marksman", 17, 99, (21485,), (221,)),
        PartyMember("Bladeward", 12, 99, (21954,), (155, 156)),
    )))
    page.no_back_to_back.setChecked(True)
    page._search()
    deadline = time.monotonic() + 15
    while page._pending_search is not None and time.monotonic() < deadline:
        settle(.1)
    settle()
    save(win, "skillchains")

    show("map", 1600, 960)
    save(win, "map")
    show("settings", 1600, 960)
    save(win, "settings")
    page = show("g13", 1600, 960)
    page.right_tabs.setCurrentIndex(1)
    settle()
    save(win, "g13")

    page = show("addons", 1440, 1400)
    for key, name in CARDS.items():
        bar = page._nexus_bars[key]
        bar.set_expanded(True)
        settle(.7)
        save(bar, name)
        bar.set_expanded(False)
    win.close()
    print(out)


if __name__ == "__main__":
    main()
