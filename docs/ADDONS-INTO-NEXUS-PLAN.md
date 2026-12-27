# Plan: bringing running addons into Vana'diel Nexus (after the current update)

Written 2026-12-11 by Claude at the owner's request. **Starts after the current update ships**, so the live test
doesn't grow. Nothing here is built yet.

## Goal

The owner is making Vana'diel Nexus the one place for his FFXI tools and turns addons off as Nexus takes them over.
Players should get the same thing: fewer addons to find, install and configure, and one Settings page with plain
on/off switches. Next up is Skillchains: a better calculator in the app and a better overlay in game.

## The approach: one Nexus overlay, many switches

Don't write one new addon per feature. Everything that shows in game lives in **one Nexus addon**
(`VanadielNexus.lua`, or a companion overlay module it loads), and each feature is:

- a switch on the app's **Settings** page (plain name, one-line hint, off by default unless the player turned
  the old addon off for it),
- a box the player can drag on the **Layout** page (it already positions overlays per job),
- its own small piece of addon code that does nothing while it's switched off.

When a Nexus feature replaces an addon, the **Addons** page says so on that addon's row ("Nexus does this now:
Skillchains overlay") and offers to stop starting it with the game. It never removes the addon's files.

Ground rules:

- The repo is public: we write our own code and art. No copied addon code, icons or text. Ideas and game
  facts (skillchain tables, element lists) are fine.
- Each slice is small, player-visible and tested in game before the next, with a release at most every day or two.
- Before editing anything in the Windower folder: back up to `FFXI-Backups` (CLAUDE.md).

## What runs today (2026-12-11)

Startup comes from the global `<autoload>` in `Windower4/settings.xml` plus the `lua load` lines in
`scripts/init.txt`. (`scripts/autoload/autoload.txt` is a 2024 leftover that Windower no longer uses.)

| Addon | What it does | Plan |
|---|---|---|
| **Skillchains** | Skillchain windows and resonance in game | **Phase 1** |
| AzureAuto (Claude for the owner) | Loads AzureSets only on BLU, or RUN/BLU | Phase 2: the framework does it |
| autojoin | Accepts party invites | Phase 2: Settings list of names |
| findAll | Typed item search across characters | Phase 2: `//vn find <item>` from the app's scans |
| zonetimer, SpeedChecker, DistancePlus | Time in zone, movement speed, distance to target | Phase 2: one Nexus info line with checkboxes |
| Treasury | Auto pass, lot and drop | Phase 3: Settings editor for its lists (keep the addon) |
| TParty | Party TP and target HP | Phase 4 |
| equipviewer | Equipped gear grid | **Keep, stays out of Nexus** (owner, 2026-12-13: he doesn't want to maintain its icons) |
| GearInfo (patched third-party) | Haste, dual wield and gear totals | **Keep, stays out of Nexus** (too much upkeep) |
| EnemyHUD + Timers plugin | Enemy HUD and debuff timers (S17) | Phase 5 |
| HUDToggle (owner's) | Hides and shows HUD addons | Fold into Layout's per-job "shown" switches when Phases 2-4 land |
| xivbar, XIVPetBar (owner's) | Player HP/MP/TP bars; pet bar in the same style | **Phase 4, as one feature** (owner, 2026-12-13) |
| TargetLines, anchor | Target lines; movement anchor | Keep (not sized yet) |
| GearSwap, XIPivot, battlemod, shortcuts, cancel, DressUp, ConsoleBG | Core, textures, chat, typing helpers | Keep |
| send, SendTarget, FastFollow, superwarp | Dual box | Keep (must stay low-level) |
| Plugins: Timers, DelayMeNot, Binder, Config, FFXIDB | Compiled plugins | Keep |

## Phase 1: the overlay foundation and the Skillchains overlay

The app already has `core/skillchains.py`, `skillchain_party.py`, `skillchain_actions.py` and the Skillchains
page. The overlay and live tracking were on hold for a design talk with the owner (LC-33, 2026-11-29). That talk
comes first.

1. **Design talk (owner + Claude): done 2026-12-12**, see `docs/designs/skillchain-overlay.md` (decisions and
   the slice order replace steps 2-5 below). what the overlay shows (open window, element, what closes it, timer bar,
   party WS ready), how big, where, which jobs. Mock-ups as pictures, not code. Decide whether it reads only
   your own weapon skills or the party's. Decision file in the Hub's `03 Decisions/Open/`.
2. **Foundation slice:** the feature-switch pattern (Settings switch → addon setting → overlay shows or not), a
   Layout box for it, and the Addons-page "Nexus does this now" line. Test with a trivial overlay.
3. **Live tracking slice:** the addon watches weapon skill and magic burst action packets, keeps the open
   window (element, level, time left) and draws it. Lua tests from recorded packets.
4. **Polish slice:** party WS readiness from the app's party data, sounds or colours from the design talk,
   130% text check.
5. **Swap:** the owner turns the Skillchains addon off from the Addons page, plays a few sessions, then release.

Testing: town for the switch and Layout, then field sessions with a party or trusts for live skillchains.

## Phase 2: quick-win batch (one release)

Small pieces that need little field testing:

- **AzureSets on and off by job:** the framework loads AzureSets on BLU main or /BLU and unloads it otherwise.
  Then AzureAuto comes out of `init.txt` (owner's OK first).
- **Accept invites from:** Settings list of names; the addon accepts their invites.
- **`//vn find <item>`:** answers in chat from the app's last scans of every character (which bag, how many,
  and how old the scan is).
- **Info line:** one small overlay with checkboxes for time in zone, movement speed and distance to target.
  Two looks, picked in Settings (owner, 2026-12-13): Look A (a box and icon per reading, the default) and Look B
  (one thin strip), both from Vesper's 2026-12-13 pictures.

## Phase 3: Treasury rules editor

Keep Treasury doing the looting; give its pass, lot and drop lists a plain editor in Settings with a warning
when a drop rule matches anything the player owns or has on a Wishlist. This also clears the known risk: its
AutoDrop is on and the 2019 drop list includes storage-slip pieces (proposed fix:
`Wardrobe-Plan/Treasury-settings.proposed.xml`, not applied).

## Phase 4: player, pet and party bars

Decided by the owner, 2026-12-13 (CLAUDE-20261213-01). No equipped-gear grid and no gear totals.

1. **Player and pet bars, one feature.** Build on xivbar (SirEdeonX, BSD) and XIVPetBar (owner's, BSD): HP, MP and TP,
   with the pet's bar and job line under it when a pet is out. Every setting is in the app: theme, size, full or
   compact, position per job on Layout, text, TP colors, job line on or off. Uses the Nexus overlay themes plus new
   ones made for the bars. Keep both BSD notices in `NOTICES.md`, and don't use "xivbar" as the feature's name.
   Carry over a player's current xivbar and XIVPetBar settings when they switch it on.
   **Looks (owner, 2026-12-13): all of them, picked in Settings.** None of the looks players use today is lost.
   - New: Look 1 (one framed strip), Look 2 (open bars, no box), Look 3 (wide HP, pet drawer), from Vesper's
     2026-12-13 Player Bars pictures. They use the nine Nexus overlay color themes.
   - Classic: xivbar's three looks (`ffxiv`, `ffxi`, `ffxiv-legacy`), full and compact, player and pet, drawn from
     the original images so they match what players see today. They keep their own colors.
   - Aether Crystal, Forged Brass and Carved Runestone were only drawn for Look 1. Start them there; extending them
     to Looks 2 and 3 needs more art (not decided).
   - Switching on Player Bars starts on the player's current xivbar look, size and position, not a new look.
2. **Party bars:** party TP and the target's HP (replaces TParty).
   **Looks (owner, 2026-12-13): all three, picked in Settings.** TParty's style is the default: TP numbers and target
   HP % drawn on the game's own party list, alliance included (TParty is BSD, Windower; keep its notice). Look A and
   Look B from Vesper's 2026-12-13 pictures are separate panels for your own party of six.

The owner picks the looks from Vesper's pictures before Nova builds either one.

## Phase 5: debuff timers (S17)

Nexus can beat EnemyHUD here, because the framework knows your duration gear, Saboteur, Composure and merits.
Needs the most field testing; plan it separately when we get there.

**Looks (owner, 2026-12-13): all three, picked in Settings.** Look A (icon over time, 7 per row, the default) and
Look B (time beside the icon, 4 per row) from Vesper's 2026-12-13 pictures, both with the 15 s and 5 s warnings; plus
EnemyHUD's style (small icons, time underneath, up to 10 in a row, no warnings).

## G13 overlay looks

**The owner, 2026-12-13: Look A (keycaps, the default) and Look B (flatter, smaller), picked in Settings.** Both from
Vesper's 2026-12-13 pictures. They replace today's text grid, which goes away when they ship.

## Addons page redesign (owner, 2026-12-13; design talk still to come)

The owner's ideas, to talk through after the current round of fixes. Nothing here is built or decided yet:

- Each addon built into Nexus gets **its own settings and theme buttons**, in one place for that addon.
- The **Addons page** is where all of that lives. The whole page needs a redesign from where it is today.
- Info line (owner, 2026-12-15): add a size setting and allow Time in zone, Movement speed, and Distance to target
  to be split into separately movable items. Do this when the Addons page gets settings for each addon.
  The owner, 2026-12-16: each reading gets a **Separate** checkbox. Ticked, it becomes its own small pill that can be
  dragged anywhere on screen; unticked, it stays in the shared line. Any mix works (e.g. speed alone, time and
  distance together).
- **Overlays per character (owner, 2026-12-16).** Choose which Nexus overlays each logged-in character shows, so an
  alt doesn't draw its own skillchain box, burst glow or bars when nobody watches its screen. Today the on/off
  switches are shared by every character; only box positions are saved per character. A multibox tester runs most of their
  party on one PC, so this matters most for him. Talk through whether "main shows everything, alts show nothing
  unless ticked" is the right default.
- **Character pills order (owner, 2026-12-16, polish).** The character pills at the top of the app sort by who
  connected first, so Tiny often comes before Smalls. Let the player mark one character as main (main first, alts
  after it) and drag pills into any order; keep that order between sessions.
- Where the on/off switches go is open. His first idea was the Settings page for switches only; his second was
  that they should live on the Addons page as well.

Claude's suggestion for the talk: put the switch on the Addons page, beside that addon's settings, so turning
something on and changing it happen in the same place. Settings then keeps only what applies to the whole app.

Until then, new options go on the Settings page with the others.

### DistancePlus features to bring into Nexus

Carry this into the Addons-page redesign. The existing Info line already reads the current target distance.
Windower exposes pet and target positions, and Nexus already reads spell and job ability resources. That gives
us a starting point for these optional readouts and modes.

- Player-to-pet distance (**built 2026-12-16**, addon 1.18.14: Pet reading on the Info line) and Beastmaster pet-command range.
- Height difference from the player to the target (**built 2026-12-16**, addon 1.18.14: Ht reading, shown with Distance).
- Job ability range list with in-range colors, plus magic and ninjutsu range.
- Gun, crossbow, and bow range, including True Shot and Square Shot bands.
- Job-based modes and optional extra decimal places.

Write the Nexus version in our own code. Verify the range rules in game with different target sizes and
distances near the cutoff, including pet commands and the ranged sweet spots, before treating them as reliable.
Keep the size control and independently movable Info line readings with the per-addon settings work.

### findAll coverage in the desktop app

| findAll capability | Current Nexus coverage | Follow-up |
|---|---|---|
| Search and list items across characters | Inventory has All characters, a single-character picker, counts, bag locations, storage slips, and category, text, bag, and augment search. Clearing the search lists a selected character's items. | Preserve that. Cover findAll-style inclusion of multiple characters and exclusions if the picker still cannot express them. Verify short and long item-name aliases against real item data. |
| Refresh and stored results | Inventory has Refresh from game and saves per-character scans. The addon also sends scans on load, job change, and zone. The desktop shows scan age. | Verify that both clients' scans stay fresh and that logged-out characters still show their saved results. findAll also refreshes from Windower without the app open. |
| Key item search | Key-item collection and search were not found in the current Inventory scan or UI. Storage-slip item support is separate. | Include per-character key items in the scan and make them searchable. |
| CSV | Inventory imports CSV. **Export built 2026-12-16:** Inventory → Export CSV saves the rows shown (Character, Bag, Item, Count, Augments), and Import CSV reads that file back. | Done; live check O12. |
| Item and bag-space tracker | JSE & PREMA can count a named item from scans, and Inventory marks wishlist and tracked gear. | Cover a general list of tracked item counts by bag or across bags, plus used, free, and total slots per bag. Track the optional persistent in-game display separately from desktop coverage. |

The `//vn find` chat command remains a quick lookup against saved scans while Nexus is open. Verify desktop
coverage for each row before deciding whether any additional chat shortcuts are needed.

## Font choices (owner, 2026-12-13; not built)

The owner wants a small set of fonts to pick from for the Nexus overlays and the app: one font everywhere, or a different
one per addon. Today the overlays use Segoe UI, the app uses Segoe UI Variable with Cinzel titles, and the classic
Player Bars keep the font from the player's old xivbar settings.

Claude's suggestion: work like the color themes do. One main font, and each overlay either follows it or has its own.
The app gets its own pick. Offer only fonts that come with Windows, so the overlays can use them without an install.

**The owner, 2026-12-13: all eight fonts, with room to add more later. Build it later, not in the current update.**
Segoe UI (today's font), Georgia, Cambria, Palatino Linotype, Trebuchet MS, Verdana, Bahnschrift, Consolas. Keep the
list in one place so adding a font is a one-line change. Font width changes text width, so recheck every box.

## The owner's answers (2026-12-12)

1. **Skillchain overlay: the whole party's** weapon skills. The skillchain window and overlay get their own
   full design talk before any build, so they're designed right from the start with no gaps.
2. **Every addon replacement has an on/off setting and is off by default.** This replaces "off by default unless
   the player turned the old addon off for it" above: it's off for everyone until they switch it on.
3. **Nothing new for Phase 2 yet.** But every overlay Nexus adds must be **polished, clean and themeable** (pick
   a theme). The G13 overlay is only "okay" and can be much better. So a **theme system for Nexus overlays**
   comes with the foundation slice in Phase 1, and every later overlay uses it.

Also decided 2026-12-12: the **enemy target bar moves up from Phase 5 into Phase 1**, built alongside the
skillchain overlay. It covers the target bar part of EnemyHUD (HP bar, name, status icons); debuff timers stay
in Phase 5. **HUDToggle** becomes a Nexus "clean screen" key that hides every Nexus overlay at once.
