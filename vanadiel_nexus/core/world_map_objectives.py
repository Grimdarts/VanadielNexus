"""Endgame objective text, filters, and map locations shared by Qt and HTML."""
from html import escape

SORTIE_ZONE_ID = 275
ODYSSEY_ZONE_ID = 298
FILTERS = ("All", "Chest", "Casket", "Coffer", "Access", "Combat")
SORTIE_COLUMNS = "ABCDEFGHIJKLMOP"
SORTIE_MAPS = {
    "upper": "https://www.bg-wiki.com/ffxi/File:Sortie_Top_Map.jpg",
    "basement": "https://www.bg-wiki.com/ffxi/File:Sortie_Bottom_Map.jpg",
}
ODYSSEY_SOURCE = "https://www.bg-wiki.com/ffxi/Category:Odyssey"

# Descriptive names help players find a trigger even when guide numbering differs.
# Each row contains the reward, the trigger, and the location or caveat.
SORTIE_OBJECTIVES = {
    "A": (
        ("Brown chest · Key A", "Open an unlocked Gate #A. Ground-floor options are D-4, F-2, and H-2.", ""),
        ("Brown chest · Plate A", "Cast magic beside Diaphanous Device #A. A self-buff or Trust summon works.", "Device #A, I-5"),
        ("Brown chest · Sheet A", "Remove all equipment, then examine Diaphanous Bitzer #A.", "Unlocks access to Sector E."),
        ("Brown chest · Shard and Metal A", "Finish three regular Abject foes with a spell for the shard and six total for the metal.", "Damage over time does not count. For an area spell, only the primary target counts."),
        ("Blue casket · Five kills", "Defeat five regular Abject foes.", "Obdella is excluded."),
        ("Blue casket · Rest", "Use /heal and wait for one healing tick between Gate #A1 and the Abject Leeches.", "Just past Gate A-1 is a documented spot."),
        ("Red coffer · Obdella", "Defeat Abject Obdella.", "Roaming target."),
    ),
    "B": (
        ("Brown chest · Key B", "Open Gates B-1 through B-6 in numerical order.", ""),
        ("Brown chest · Plate B", "Use /hurray next to Diaphanous Device #B.", ""),
        ("Brown chest · Sheet B", "Reach and examine Diaphanous Bitzer #B without using a Device teleport.", "Unlocks access to Sector F."),
        ("Brown chest · Shard and Metal B", "Use a weapon skill on each of five Biune foes before killing them for the shard. Repeat on five more for the metal.", ""),
        ("Blue casket · Fast kills", "Defeat three Biune foes within 30 seconds of gaining enmity on them.", ""),
        ("Blue casket · Locked gate", "Open a Locked Gate #B.", "Ground floor: J-8, K-8, or M-8."),
        ("Red coffer · Porxie", "Complete the fast-kill casket objective, then defeat Biune Porxie.", ""),
    ),
    "C": (
        ("Brown chest · Key C", "Open Gate #C1 or #C2 before defeating enemies in Sector C.", ""),
        ("Brown chest · Shard and Metal C", "Magic Burst on each of three Cachaemic foes before defeating them for the shard. Repeat on three more for the metal.", ""),
        ("Blue casket · Fast kills", "Defeat three Cachaemic foes within 15 seconds of gaining enmity on them.", ""),
        ("Brown chest · Plate C", "Defeat a Cachaemic enemy next to Diaphanous Device #C.", ""),
        ("Brown chest · Sheet C", "Defeat an enemy in Sector C. Have one player use Materialize Foes at Device #C and then examine Bitzer #C.", "Unlocks access to Sector G. Respawning a defeated miniboss can affect the ground-floor Aurum objective."),
        ("Blue casket · Sector clear", "Defeat all regular enemies in Sector C.", ""),
        ("Red coffer · Bhoot", "Enter Sector C ready to find and defeat Cachaemic Bhoot immediately.", "Community guides report a window around five minutes. Start from entry and aim to finish well before that."),
    ),
    "D": (
        ("Brown chest · Key D", "Open Gates #D1 and #D2 within two minutes of one another. Either order works.", ""),
        ("Brown chest · Plate D", "Drop the Obsidian Wing beside Diaphanous Device #D.", "The game immediately supplies a replacement."),
        ("Brown chest · Shard and Metal D", "Land a four-step skillchain on each of three Demisang foes, then defeat them. Repeat on three more for the metal.", "The target must survive the skillchain."),
        ("Brown chest · Sheet D", "Defeat the regular Demisang foes, then examine Diaphanous Bitzer #D.", "Unlocks access to Sector H."),
        ("Blue casket · Job variety", "Defeat a Demisang foe of each of the six jobs.", ""),
        ("Blue casket · Job order", "Defeat six Demisang in this order: WAR → MNK → WHM → BLM → RDM → THF.", ""),
        ("Red coffer · Deleterious", "Defeat Demisang Deleterious, then defeat three more Demisang foes.", ""),
    ),
    "E": (
        ("Brown chest · Metal E", "Defeat Esurient Botulus with most of its damage dealt by weapon skills from behind.", "Skillchain damage does not count toward the rear damage requirement."),
        ("Blue casket · Flans", "Defeat all 15 Esurient Flans in Sector E.", ""),
        ("Blue casket · Bitzer room", "Defeat 12 Esurient foes in the exit Bitzer’s room group, including the connected corridors and side rooms.", "The exit Bitzer can appear in different rooms."),
        ("Red coffer · Naakual", "Wait in Sector E for the gate event, then defeat every Naakual on your side of the gate.", "The event starts about five minutes after entry at F/G-6. The timer resets if everyone leaves the sector."),
    ),
    "F": (
        ("Brown chest · Metal F", "Defeat Fetid Ixion after its horn breaks.", "The precise horn-break conditions are still being tested."),
        ("Blue casket · Empyrean armor", "Wear or lockstyle all five pieces of your current main job’s Empyrean armor, then examine the exit Bitzer.", "The armor must be visible. Drop Invisible before examining it."),
        ("Blue casket · Veela", "Defeat all Fetid Veela in Sector F.", ""),
        ("Red coffer · Naakual", "Have a party member return to Sector B and re-enter F, then defeat the Naakual on your side of the gate.", "Basement J-6."),
    ),
    "G": (
        ("Brown chest · Metal G", "Defeat Gyvewrapped Naraka.", ""),
        ("Blue casket · Dullahan", "Defeat 19 Gyvewrapped Dullahan.", ""),
        ("Red coffer · Naakual", "Clear both halves of the split room, then defeat the spawned Naakual in order: Bztavian → Rockfin → Gabbrath → Waktza → Yggdreant → Cehuetzi.", "Basement J-10."),
        ("Blue casket · Bitzer", "Target the exit Bitzer from within six yalms and stand still for 30 seconds.", "Keep the Bitzer targeted for the full wait."),
    ),
    "H": (
        ("Brown chest · Metal H (trigger unconfirmed)", "The chest is associated with defeating Haughty Tulittia.", "BG Wiki lists competing damage and weapon-skill theories. The exact condition is unresolved."),
        ("Blue casket · Paladins", "Defeat all Haughty Paladins.", ""),
        ("Red coffer · Naakual", "Defeat eight Haughty foes of different jobs. Then defeat the spawned Naakual in order: Bztavian → Cehuetzi → Gabbrath → Rockfin → Waktza → Yggdreant.", "Basement F-10."),
        ("Blue casket · Re-entry", "Return to Sector D through the exit Bitzer, then re-enter Sector H.", "Look for the casket at the Sector H entry point."),
    ),
}

SORTIE_REFERENCES = (
    ("BG Wiki floor maps (JP and NA)", "https://www.bg-wiki.com/ffxi/Category:Sortie#Maps"),
    ("BG Wiki objective tables", "https://www.bg-wiki.com/ffxi/Category:Sortie#Ground_Floor_Objectives"),
    ("Kylos’s Sortie guide", "https://www.ffxivpro.com/forum/topic/57533/ffxi-sortie-a-beginners-guide-to-locating-gems/2/"),
    ("FFXIAH floor maps", "https://www.ffxiah.com/node/469"),
)


# Map cells are documented by BG Wiki or the first-time FFXIAH guide.
SORTIE_GRIDS = {
    ("A", "Brown chest · Key A"): ("D-4", "F-2", "H-2"),
    ("A", "Brown chest · Plate A"): ("I-5",),
    ("A", "Blue casket · Rest"): ("D-4",),
    ("B", "Blue casket · Locked gate"): ("J-8", "K-8", "M-8"),
    ("E", "Red coffer · Naakual"): ("F-6", "G-6"),
    ("F", "Red coffer · Naakual"): ("J-6",),
    ("G", "Red coffer · Naakual"): ("J-10",),
    ("H", "Red coffer · Naakual"): ("F-10",),
}
SORTIE_SHARED = (
    ("upper", "Aurum Coffer · Floor 01", "Have Obdella, Porxie, Bhoot, and Deleterious defeated at the same time.", "If you rematerialize one before the coffer spawns, defeat it again."),
    ("basement", "Aurum Coffer · Basement", "Defeat 3 each of E’s Slimes, Slugs, and Flans; 2 each of F’s Baelfyr, Gefyrst, Ungeweder, Byrgen, and Veela; 3 each of G’s Hounds, Dullahan, and Vampyrs; and 8 Haughty foes of different jobs in H.", ""),
    ("E", "Brown chest · Seal G", "Defeat Botulus, Ixion, Naraka, and Tulittia. A player holding all four Ra’Kaznar Fragments then examines Diaphanous Gadget #? in Sector E, west of the room with 12 Esurient Flans.", ""),
)
ODYSSEY_FLOORS = {"A": 7, "B": 6, "C": 4}
ODYSSEY_MAPS = {
    wing: {str(floor): f"https://www.bg-wiki.com/ffxi/File:Sheol_{wing}_Perdition_{wing}-{floor}_Map.png"
           for floor in range(1, count + 1)}
    for wing, count in ODYSSEY_FLOORS.items()
}


def _odyssey_key(wing, floor):
    return floor if wing == "A" else f"{wing}-{floor}"


ODYSSEY_A_OBJECTIVES = (
    ("7", "Access · Clear Sheol A", "Set Records of Eminence → Content → Odyssey → Sheol A before entering. On A-7, examine the Otherworldly Vortex before time expires.", "The RoE clear unlocks Sheol B."),
    ("7", "Access · Claim run rewards", "Examine the Otherworldly Vortex on A-7 to collect the run’s rewards. You can then use it to exit.", "Leave time to reach the vortex before the 30-minute limit."),
    ("1", "Access · Translocator #1", "Examine the Translocator near the start on A-1 to register it.", "You can warp between registered Translocators when the party is out of aggro."),
    ("3", "Access · Translocator #2", "Register the Translocator on the east side of the main area on A-3.", ""),
    ("5", "Access · Translocator #3", "Head south through the large doors and down the stairs on A-5 to register the Translocator.", ""),
    ("all", "Chest · Izzat treasure", "Spend Izzat on a Chest when you find one. The starting cost is 10 and decreases with repeated successful Izzat openings.", "Chest placement varies."),
    ("all", "Coffer · Higher tier treasure", "Opening a Chest can spawn a Coffer, and opening a Coffer can spawn an Aurum Strongbox. Check the cost before spending your Izzat.", ""),
    ("all", "Combat · Agon Halo", "Destroy the Halo and clear its accompanying Agon Beastmen. Examine the final vortex to claim the resulting box reward.", "Halos can appear on floors 1, 3, 5, and 7."),
    ("all", "Combat · Nostos kills", "Defeat Nostos for Moogle Segments and a chance at Lustreless Scales. Nostos kills also add to the run’s gil reward at the vortex.", ""),
)


ODYSSEY_OBJECTIVES = {
    "A": ODYSSEY_A_OBJECTIVES,
    "B": (
        ("5", "Access · Clear Sheol B", "Set Records of Eminence → Content → Odyssey → Sheol B. Examine the Otherworldly Vortex on B-5 to complete the objective and unlock Sheol C.", "Floor 6 has a Translocator but no exit. Return to floor 5 to claim rewards or leave."),
        ("1", "Access · Translocator #1", "Register the Translocator near the start of B-1.", ""),
        ("3", "Access · Translocator #2", "From the B-3 arrival, go south and follow the right wall to the Translocator.", ""),
        ("6", "Access · Translocator #3", "From the B-6 arrival, go north and follow the right wall to the Translocator.", ""),
        ("all", "Chest · Izzat treasure", "Spend Izzat to open a chest. The starting cost is 10 and falls as your Sheol B chest-opening total rises.", "Chest placement varies."),
        ("all", "Coffer · Higher tier treasure", "Opening a chest can spawn a Coffer. Opening a Coffer can spawn an Aurum Strongbox.", ""),
        ("all", "Combat · Agon Halo", "Destroy the Halo and clear its accompanying Agon Beastmen. Claim the Hide Box reward at the vortex.", "Halos can appear on B-1, B-3, B-5, and B-6."),
        ("all", "Combat · Nostos kills", "Defeat Nostos for Moogle Segments and a chance at Lustreless Hides.", "Nostos kills also contribute to the gil reward at the vortex."),
    ),
    "C": (
        ("4", "Access · Clear Sheol C", "Set Records of Eminence → Content → Odyssey → Sheol C. Examine the Otherworldly Vortex on C-4 to complete the objective and unlock Sheol Gaol.", "Use the vortex to claim run rewards and exit."),
        ("1", "Access · Translocator #1", "Register the Translocator near the start of C-1.", ""),
        ("2", "Access · Translocator #2", "From the C-2 arrival, go east then north. Follow the left wall up the stairs to the Translocator.", ""),
        ("all", "Chest · Izzat treasure", "Spend Izzat to open a chest. The starting cost is 10 and falls as your Sheol C chest-opening total rises.", "Chest placement varies."),
        ("all", "Coffer · Higher tier treasure", "Opening a chest can spawn a Coffer. Opening a Coffer can spawn an Aurum Strongbox.", ""),
        ("all", "Combat · Agon Halo", "Destroy the Halo and clear its accompanying Agon Beastmen. Claim the Wing Box reward at the vortex.", "Halos can appear on every floor."),
        ("all", "Combat · Nostos kills", "Defeat Nostos for Moogle Segments and a chance at Lustreless Wings.", "Nostos kills also contribute to the gil reward at the vortex."),
    ),
}

def _sortie_target(area, cells=()):
    floor = area if area in SORTIE_MAPS else ("upper" if area in "ABCD" else "basement")
    label = "Floor 01" if floor == "upper" else "Basement"
    sector = area if area not in SORTIE_MAPS else ""
    return {
        "floor": floor, "label": label, "area": f"Sector {sector}" if sector else "",
        "sector": sector, "cells": cells, "url": SORTIE_MAPS[floor],
    }


SORTIE_TARGETS = {area: _sortie_target(area) for area in (*"ABCDEFGH", *SORTIE_MAPS)}
for (area, _), cells in SORTIE_GRIDS.items():
    SORTIE_TARGETS[f"{area}-{'_'.join(cells)}"] = _sortie_target(area, cells)

ENDGAME_MAP_TARGETS = {
    SORTIE_ZONE_ID: SORTIE_TARGETS,
    ODYSSEY_ZONE_ID: {
        _odyssey_key(wing, floor): {
            "floor": _odyssey_key(wing, floor) if floor != "all" else "",
            "label": f"Sheol {wing} · " + (f"Floor {floor}" if floor != "all" else "Multiple floors"),
            "area": "", "sector": "", "cells": (), "url": url,
        }
        for wing, maps in ODYSSEY_MAPS.items()
        for floor, url in (*maps.items(), ("all", f"{ODYSSEY_SOURCE}#Sheol_{wing}_Maps"))
    },
}


def _anchor(key, label):
    return f'<a href="#{escape(key)}">{escape(label)}</a>'


def _map_link(key, label="Show on map"):
    return _anchor(f"map-{key}", label)


def _objective_card(reward, trigger, note, target, filter_name):
    categories = [
        category for category in FILTERS[1:] if category.lower() in reward.split(" · ")[0].lower()
    ]
    if " · Sheet " in reward or " · Key " in reward or reward.endswith(" · Seal G"):
        categories.append("Access")
    if filter_name != "All" and filter_name not in categories:
        return ""
    location = f'<br><span class="objective-note">{escape(note)}</span>' if note else ""
    return (
        f'<p class="objective-card" data-categories="{",".join(categories)}"><strong>{escape(reward)}</strong>'
        f'<br>{escape(trigger)}{location}<br>{_map_link(target)}</p>'
    )


def map_location_html(target):
    """Render the selected floor and any verified grid cells as a schematic."""
    cells = target["cells"]
    location = " · ".join(value for value in (target["label"], target["area"], ", ".join(cells)) if value)
    precisions = (
        "Highlighted grid cells are the documented area."
        if cells else "Use the indicated sector or floor and look for the landmark in the objective."
    )
    grid = ""
    if cells:
        rows = ["<tr><th></th>" + "".join(f"<th>{col}</th>" for col in SORTIE_COLUMNS) + "</tr>"]
        for row in range(1, 16):
            markers = "".join(
                '<td bgcolor="#F2BA48" style="color:#18120B">◆</td>' if f"{col}-{row}" in cells else "<td>·</td>"
                for col in SORTIE_COLUMNS
            )
            rows.append(f"<tr><th>{row}</th>{markers}</tr>")
        grid = f'<table class="objective-grid" cellpadding="3">{"".join(rows)}</table>'
    return (
        f'<p><strong>{escape(location)}</strong><br>{precisions}</p>{grid}'
        f'<p><a href="{escape(target["url"])}">Open the reference map ↗</a> &nbsp; · &nbsp; {_anchor("objectives", "Back to objectives")}</p>'
    )


def _map_panel(zone_id, target):
    content = map_location_html(ENDGAME_MAP_TARGETS[zone_id][target]) if target else ""
    title = '<h3><a name="objective-location">Map location</a></h3>' if target else ""
    hidden = "" if target else " hidden"
    return (
        f'<div id="objective-location"{hidden}>{title}'
        f'<div id="map-location-content">{content}</div></div>'
    )


def _filter_feedback(cards):
    return "" if 'class="objective-card"' in cards else "<p>No objectives in this category.</p>"


def sortie_guide_html(filter_name="All", target=""):
    selected_sector = SORTIE_TARGETS[target]["sector"] if target else ""
    floors = []
    for floor, label, sectors in (("upper", "Floor 01", "ABCD"), ("basement", "Basement", "EFGH")):
        cells = []
        for sector in sectors:
            active = ' bgcolor="#62491F"' if sector == selected_sector else ""
            cells.append(f'<td data-sector="{sector}"{active}>{_anchor(f"sector-{sector}", f"Sector {sector}")}</td>')
        floors.append(f"<tr><th>{_map_link(floor, label)}</th>{''.join(cells)}</tr>")

    sections = []
    for sector, counterpart in zip("ABCDEFGH", "EFGHABCD", strict=True):
        connection = (
            f"Sheet {sector} and Bitzer #{sector} lead to {_anchor(f'sector-{counterpart}', f'Sector {counterpart}')}."
            if sector in "ABCD"
            else f"The exit Bitzer returns you to {_anchor(f'sector-{counterpart}', f'Sector {counterpart}')}."
        )
        cards = []
        for reward, trigger, note in SORTIE_OBJECTIVES[sector]:
            cells = SORTIE_GRIDS.get((sector, reward))
            key = f"{sector}-{'_'.join(cells)}" if cells else sector
            cards.append(_objective_card(reward, trigger, note, key, filter_name))
        sections.append(
            f'<h3 id="sector-{sector}"><a name="sector-{sector}">Sector {sector}</a></h3>'
            f"<p>{connection} &nbsp; {_anchor('sector-overview', 'All sectors')}</p>{''.join(cards)}"
        )

    refs = " &nbsp; · &nbsp; ".join(
        f'<a href="{escape(url)}">{escape(label)}</a>' for label, url in SORTIE_REFERENCES
    )
    shared = "".join(_objective_card(reward, trigger, note, area, filter_name)
                     for area, reward, trigger, note in SORTIE_SHARED)
    empty = _filter_feedback(shared + "".join(sections))
    return (
        '<div class="endgame-guide"><h2>Sortie</h2><p>Outer Ra’Kaznar</p>'
        '<h3 id="sector-overview"><a name="sector-overview">Sector overview</a></h3>'
        f'<table class="sector-overview" cellpadding="7">{"".join(floors)}</table>'
        '<p>Use the upstairs Bitzer to enter its paired basement sector. Return upstairs to reach a different basement sector.</p>'
        f'{_map_panel(SORTIE_ZONE_ID, target)}<p>{refs}</p>'
        '<h3 id="objectives"><a name="objectives">Objectives</a></h3>'
        f'{empty}{shared}{"".join(sections)}</div>'
    )


def odyssey_guide_html(filter_name="All", target=""):
    sections = []
    all_cards = []
    for wing, maps in ODYSSEY_MAPS.items():
        floors = " · ".join(_map_link(_odyssey_key(wing, floor), f"{wing}-{floor}") for floor in maps)
        cards = "".join(_objective_card(reward, trigger, note, _odyssey_key(wing, floor), filter_name)
                        for floor, reward, trigger, note in ODYSSEY_OBJECTIVES[wing])
        all_cards.append(cards)
        sections.append(
            f'<h3 id="sheol-{wing}"><a name="sheol-{wing}">Sheol {wing}</a></h3>'
            f'<p>Floor maps &nbsp; {floors}</p>{cards}'
        )
    wings = " · ".join(_anchor(f"sheol-{wing}", f"Sheol {wing}") for wing in ODYSSEY_MAPS)
    return (
        '<div class="endgame-guide"><h2>Odyssey</h2>'
        f'<p>{wings}</p>{_map_panel(ODYSSEY_ZONE_ID, target)}'
        f'<p><a href="{ODYSSEY_SOURCE}">BG Wiki · Odyssey</a></p>'
        '<h3 id="objectives"><a name="objectives">Objectives</a></h3>'
        f'{_filter_feedback("".join(all_cards))}{"".join(sections)}</div>'
    )

ENDGAME_GUIDES = {SORTIE_ZONE_ID: sortie_guide_html, ODYSSEY_ZONE_ID: odyssey_guide_html}
