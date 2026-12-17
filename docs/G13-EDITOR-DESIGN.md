# G13 Controls Editor — Design Specification

Status: **APPROVED by the owner (2026-11-22)** — aligned with Contract §11 (`71610c5`) and Nova's `78c3ca5` review  
Author / Lane Owner: **Vesper** (`%USERPROFILE%\Games\VN-g13`, branch `next/g13`)  
Visual System: [DESIGN.md](../DESIGN.md)  
Contract Reference: [GEARSWAP-FRAMEWORK-CONTRACT.md](GEARSWAP-FRAMEWORK-CONTRACT.md) (§5, §7, §10, §11)

---

## 1. Problem & Goal

Today, [g13.py](../vanadiel_nexus/ui/pages/g13.py) is a 72-line read-only grid that displays labels from `Nova-controls-live.json`. Players cannot edit key assignments in the app, browse what spells/abilities/commands are valid for their current job, or push changes live to their running FFXI session.

Meanwhile, Nova has already implemented the opt-in §11 runtime in `gearswap/PlayerSystem/modules/controls.lua`, where physical Logitech G13 keys map once to fixed Windower aliases (`g13_m1g1`..`g13_m3g22`) and `M1`/`M2`/`M3` page chords (`!^~f1`..`!^~f3`), and `Controls.lua` defines what every button actually does.

The goal of the **G13 Controls Editor** is to turn the G13 page into an interactive, visual, live-applying Logitech G13 editor:
1. Show the **official Logitech G13 hardware layout** (`M1` / `M2` / `M3`, staggered `G1`–`G22` keys, and quiet thumb-cluster silhouette).
2. Let the player click any key to assign an action from a **collapsed-by-default nested tree** with search, strict **Main/Subjob eligibility filtering**, and a **curated Windower Addon command catalog**.
3. **Save & Apply Now**: write edits safely to `Controls.lua` via the §5 held-handle writer and trigger §10 Apply Now over UDP so changes take effect in game immediately without `//gs r` or losing active modes/locks/M-page.

---

## 2. Lane Isolation & Coordination

To keep Claude, Nova, and Vesper out of each other's way:

| Lane | Agent | Worktree | Branch | Scope |
|---|---|---|---|---|
| Live Checkout | The owner | `%USERPROFILE%\Games\VanadielNexus` | `codex/sets-copy-fixes-review` | Untouched by agents during parallel work |
| App Integration | Claude | `%USERPROFILE%\Games\VN-app` | `next/app` | Sets, Guides, Skillchains, Bridge, App core |
| GearSwap Framework | Nova | `%USERPROFILE%\Games\VN-gearswap` | `next/gearswap` | `gearswap/` Lua runtime & fixtures |
| **G13 Editor** | **Vesper** | `%USERPROFILE%\Games\VN-g13` | `next/g13` | G13 UI, action catalog, `Controls.lua` editor, G13 tests & docs |

### Owned Files (Vesper `next/g13` lane)
- `docs/G13-EDITOR-DESIGN.md` & `docs/g13-editor-wireframe.html`
- `vanadiel_nexus/ui/pages/g13.py`
- `vanadiel_nexus/core/g13_actions.py` (Windower `res/` parsing, strict job/subjob filtering, live AzureSets/Homepoints pickers, nested tree builder)
- `vanadiel_nexus/core/controls_edit.py` (AST-span editor for `Controls.lua` + `framework_writer.py` integration + §10 Apply Now trigger)
- `vanadiel_nexus/core/lgs_profile.py` (Logitech Gaming Software XML reader/writer for typed-text keys such as FindAll `//findall `)
- `vanadiel_nexus/resources/addon_commands.json` (curated Windower default + vetted addon commands)
- `vanadiel_nexus/resources/job_action_rules.json` (main/subjob level & weapon-skill eligibility rules)
- `tests/core/test_g13_*.py`, `tests/core/test_lgs_profile.py`, `tests/ui/test_g13_page.py`

Vesper makes **zero edits** to `gearswap/` (Nova's lane), Claude's Sets/Guides/Skillchains work in `VN-app`, or the owner's live `Windower4` folder.

### Why Design Doc + Clickable HTML Wireframe (Instead of Web QA / GStack Browser Tools)
Per [CLAUDE.md](../CLAUDE.md), web QA tools (`/browse`, `/qa`, `/canary`) apply to web apps, whereas Vana'diel Nexus is a **PySide6 desktop app** whose visual checks use:
1. A design specification + clickable HTML wireframe (like `docs/set-manager-wireframe.html` and `docs/world-map-wireframe.html`) for fast layout/UX review before writing Qt code.
2. `tools/screenshot_pages.py` and `pytest-qt` UI tests once implemented.
3. The owner's live in-game verification.

This avoids interrupting Claude or Nova's active lanes while still letting the owner click through and sign off on the exact layout and tree behavior upfront.

---

## 3. Visual System (`DESIGN.md` Compliance)

All G13 UI colors, typography, spacing, and interaction rules strictly follow [DESIGN.md](../DESIGN.md):
- **Palette:**
  - Window background `bg`: `#0B1020`
  - Cards / panels `surface`: `#121A2E`
  - Keycaps / inputs / hovered rows `surface-2`: `#18223A`
  - Borders `border`: `#26324D`
  - Primary text `text`: `#E6EAF2` | Muted labels `text-muted`: `#9AA6BF` | Faint hints `text-faint`: `#7D89A6`
  - Primary action / selection `accent`: `#22D3EE` (hover `#0EA5C6`, navy text on cyan fill)
  - Staged edit / owned progress `gold`: `#E0B04A`
  - Live / active `success`: `#34D399`
  - Unavailable / conflict `warning`: `#F59E0B`
  - Remove / destructive `danger`: `#F87171`
- **Typography:** Cinzel (22px, 600) for page title; Segoe UI Variable for section headings (16px, 600), body/controls (14px), and keycap badges/origins (≥ 12px — nothing smaller than 12px).
- **Single Primary Action Rule:** At most one bright cyan button on screen (`Save & Apply` in the bottom Action Footer when edits are staged; secondary/ghost styling for everything else).
- **Color Meaning Rule:** Cyan means interactive selection or primary apply; Gold means staged/unsaved change; Green means Live; Amber means unavailable on current job/subjob or conflict; Red means remove/clear override.

---

## 4. Official Logitech G13 Hardware Layout

### 4.1 Top Context & Mode Bar
- **Character / Profile Selector & Job Pill:** Displays active profile character and `MAIN/SUB` (e.g., `Someonesmall · RUN/WAR`) with live status badge (`Live` green, `Saved · waiting` amber, `Offline · editing profile` muted).
- **M-Bank Switcher:** Clickable hardware-style bank buttons `M1`, `M2`, `M3` plus a `Follow live` toggle:
  - When `Follow live` is ON and `.live/state.json` is fresh, the displayed bank automatically tracks the active M-layer in game.
  - Clicking `M1`, `M2`, or `M3` switches directly to that layer for editing.
- **Compact LCD Preview Strip:** Mirrors the physical G13 top LCD (`27 chars × 4 lines` feel) showing current `MAIN/SUB`, active GearSwap modes (`Offense`, `WS`, `Casting`, `Idle`), and locks (`Weapon Lock`, `Defense Lock`).

### 4.2 Staggered G13 Key Grid (`G1`–`G22`) + Thumb Cluster
The grid matches the actual physical geometry of the Logitech G13 gameboard (a 7-column layout where rows 3 and 4 center inward):

| Row | Physical Columns (7-col grid) | Keys |
|---|---|---|
| Row 1 | Cols 1–7 | `G1` `G2` `G3` `G4` `G5` `G6` `G7` |
| Row 2 | Cols 1–7 | `G8` `G9` `G10` `G11` `G12` `G13` `G14` |
| Row 3 | Cols 2–6 (centered under G2–G6) | `G15` `G16` `G17` `G18` `G19` |
| Row 4 | Cols 3–5 (centered under G3–G5) | `G20` `G21` `G22` |
| Thumb Cluster | Bottom-right / below Row 4 | Quiet non-editable outline showing **Thumb Stick**, **`G23`**, **`G24`** labelled *"Managed in Logitech Gaming Software"* |

Home-row tactile markers (`G4`, `G11`, or `G11`–`G12` subtle bottom notch) help orient finger positions at a glance.

### 4.3 Keycap Anatomy & Single-Channel States
Each G-key button displays three clear lines (all ≥ 12px):
1. **Top-left:** `G#` badge (`G1`..`G22`) + top-right tiny status marker if staged (`●` gold) or multibox (`→ Name`).
2. **Center:** Short action label (e.g., `Foil`, `Lunge`, `Savage`, `Weapon Lock`, `Pack Gear`, or `—` when unassigned).
3. **Bottom:** Origin / state caption in `text-muted` (`This job`, `Subjob`, `Shared`, `Disabled`, `Empty`, or `Unavailable`).

Keycap visual channels (never mixed ambiguously):
- **Selected:** `2px` solid `#22D3EE` (cyan) border.
- **Staged unsaved change:** `#E0B04A` (gold) corner badge + subtle gold border tint when not selected.
- **Unavailable / Conflict:** `#F59E0B` (amber) border/caption with plain reason in the inspector.
- **Removed override (`{remove = true}`):** Dimmed card with `"Disabled here"` caption so players see an inherited Shared/Main key was intentionally suppressed for this job/subjob. *(Derived from `Controls.lua` source provenance because `.live/state.json` omits tombstones.)*

---

## 5. Right-Side Action Picker Drawer (Starts 100% Collapsed)

Clicking any key (`G1`–`G22`) opens/focuses the right-side **Key Inspector & Action Picker** panel (closing/deselecting with `Esc`).

### 5.1 Key Inspector Header & Options
1. **Selected Key Summary:** e.g., `M1 · G4 — Currently: Foil (from RUN all subjobs)` and underlying Windower alias (`g13_m1g4`).
2. **Write Scope Selector & Override Preview** (matches §11 lookup precedence `Subjob → Main Job → Shared`):
   - `Shared (all jobs)` — serializes to literal `shared.<M>[key]`. Applies wherever Main-job and Subjob entries are absent. **Preview** flags both Main-job and Subjob overrides that will keep winning.
   - `<MAIN> (all subjobs)` — serializes to literal `jobs.<MAIN>.all.<M>[key]`. Wins over Shared, while existing Subjob entries (including `{remove = true}` tombstones and unavailable actions) still win. **Preview** lists every affected pairing and offers Contract D6's explicit *"also clear N overrides"* choice.
   - `<MAIN>/<SUB> (this combo)` — serializes to literal `jobs.<MAIN>.subjobs.<SUB>.<M>[key]`. Wins for that exact pair; a missing page/key inherits for that single key only.
   - *(Note: `managed_data.lua` reader projections expose AST spans under `pages.<M>.keys[key]`; `controls_edit.py` maps edits back to the literal paths above.)*
3. **Custom Short Label:** Optional override for the keycap/LCD text (defaults to action name).
4. **Target Selector:** `Auto`, `<me>`, `<t>`, `<bt>`, `<stpc>`, `<stnpc>`, `<stpt>`, `<stal>` (enabled for `ma`, `ja`, `ws`, `item`, `pet`).
5. **Multibox Target (§11):** `This character` (default, local), a specific character name (`^[A-Za-z]{3,15}$`), `@others`, or `@all`. *(Controlled by `SHOW_MULTIBOX_CONTROLS = False` in `ui/pages/g13.py` per resolved `CLAUDE-20261122-03` — hidden by default for this release; existing `target_character` entries in `Controls.lua` display read-only with a note rather than being dropped silently.)*
6. **Clear / Suppress Controls:**
   - `Clear entry` — deletes only the entry in the chosen scope, revealing the next applicable inherited entry below it (if any).
   - `Block inherited` — writes strictly `{ remove = true }` (with **no** `args`, `label`, or `target_character`) in `Main` or `Main+Sub` scope so lookup stops here cleanly and leaves the runtime slot empty. Never offered in `Shared` scope (which has no lower scope to block).

### 5.2 Nested Action Tree (100% Collapsed on Open)
Every top-level category and subcategory starts **collapsed** (`▸`) so the player immediately sees clean action categories rather than scrolling past hundreds of unrequested items.

- **Search Bar at top of Picker:** `"Search spells, abilities, weapon skills, items, or addons…"`
  - Typing any query dynamically filters items and **auto-expands** only categories/subgroups with matches.
  - Clearing the search box immediately restores the clean **all-collapsed** state.

**Category Tree Structure:**

```text
▸ GearSwap Controls
    ▸ Modes                     (Cycle Idle, Cycle Engaged, Cycle WS, Cycle Casting, …)
    ▸ Locks & Weapons           (Defense Lock, Weapon Lock, Select Weapon Set)
    ▸ Protections & Reactions   (Toggle Item Reactions, Status, Help)
    ▸ Job Specials              (shown only when active job has them, e.g. RUN Runes, SCH Stratagems)

▸ Spells                        (strictly active Main/Subjob + level; hidden when Scope = Shared)
    ▸ White Magic
    ▸ Black Magic
    ▸ Blue Magic
    ▸ Summoning
    ▸ Ninjutsu
    ▸ Songs
    ▸ Geomancy
    ▸ Trusts                    (universal spells usable on any job ≥ lvl 5)

▸ Job Abilities                 (strictly active Main/Subjob + level; hidden when Scope = Shared)
    ▸ Job Abilities
    ▸ Pet Commands
    ▸ Blood Pacts: Rage
    ▸ Blood Pacts: Ward
    ▸ Corsair Rolls
    ▸ Quick Draw
    ▸ Dancer Steps & Flourishes
    ▸ Waltzes & Sambas
    ▸ Stratagems
    ▸ Runes & Wards

▸ Weapon Skills                 (strictly weapons usable by active Main/Subjob; hidden when Scope = Shared)
    ▸ Hand-to-Hand / Dagger / Sword / Great Sword / Axe / Great Axe /
      Scythe / Polearm / Katana / Great Katana / Club / Staff / Archery / Marksmanship

▸ Items
    ▸ Medicines & Cures         (Remedy, Echo Drops, Holy Water, Eye Drops, Antidote, Panacea)
    ▸ Travel & Utility          (Instant Warp, Warp Ring, Warp Cudgel, Silent Oil, Prism Powder, Reraiser)
    ▸ Food                      (Common combat/mage foods)

▸ Party & Multibox
    ▸ Follow                    (Follow <Character>)

▸ Addons
    ▸ <Addon Name>              (Windower default addons + the owner's vetted installed addons)
        • <Command Name>        (plain-English label, concise description, command preview)
```

Empty subcategories are **never shown** (e.g., on `RUN/WAR`, `Blue Magic`, `Songs`, `Ninjutsu`, and `Blood Pacts` do not appear at all).

---

## 6. Strict Active-Job Filtering Rules

To guarantee players never accidentally bind an unusable spell or ability onto a job combo:

1. **Scope Gate (`Shared` vs Job-Specific):**
   - When Scope = **`Shared (all jobs)`**, job-dependent branches (`Spells`, `Job Abilities`, `Weapon Skills`, and `Job Specials`) are **hidden** with a one-line hint: *"Switch scope to a job or subjob to bind spells, job abilities, or weapon skills."*
   - When Scope = **`<MAIN>`** (all subjobs): filters strictly to actions usable by `<MAIN>` alone (at current main level, default 99).
   - When Scope = **`<MAIN>/<SUB>`**: filters to actions usable by `<MAIN>` (at main level, default 99) **OR** `<SUB>` (at subjob level, default `floor(main_lvl / 2)` = 49, or actual live `sub_job_lvl`).

2. **Spells (`res/spells.lua`):**
   - Parsed directly from Windower's `res/spells.lua` via `item_res.parse_rows()`.
   - Every spell carries `levels = { [job_id] = min_lvl }`.
   - Eligible iff `main_lvl >= levels[main_id]` OR `sub_lvl >= levels[sub_id]`.
   - Grouped strictly by `row.type` (`WhiteMagic`, `BlackMagic`, `BlueMagic`, `SummonerPact`, `Ninjutsu`, `BardSong`, `Geomancy`, `Trust`).
   - *Result:* On `RUN/WAR`, you see RUN's White/Enhancing magic (Flash, Foil, Temper, Crusade, Phalanx, Regen IV, etc.) + Trusts; switching to `RUN/NIN` dynamically adds Ninjutsu (`Utsusemi: Ichi`, `Tonko: Ichi`, etc.) without ever showing BLM/WHM/BLU spells.

3. **Job Abilities (`res/job_abilities.lua` + `job_action_rules.json`):**
   - Windower's `res/job_abilities.lua` does not include a uniform `levels` table on all entries, so `vanadiel_nexus/resources/job_action_rules.json` provides the deterministic mapping `(ability_name → job_id, min_level, main_only, group)`.
   - A subjob ability is shown **only** when `main_only == false` and `sub_lvl >= min_level` (e.g., `RUN/WAR` shows `Provoke`, `Berserk`, `Defender`, `Warcry`, `Aggressor`, never `Mighty Strikes` or `Retaliation`; `SMN/WHM` shows `Divine Seal` at sub ≤ 49, never `Benediction`).
   - Grouped into clean FFXI subtypes (`Job Abilities`, `Runes & Wards`, `Stratagems`, `Blood Pacts: Rage`, `Blood Pacts: Ward`, `Corsair Rolls`, `Quick Draw`, `Dancer Steps & Flourishes`, `Waltzes & Sambas`, `Pet Commands`).

4. **Weapon Skills (`res/weapon_skills.lua` + `job_action_rules.json`):**
   - Parsed from `res/weapon_skills.lua` (`skill` ID + `en`).
   - Filtered by which combat weapon skills `<MAIN>` or `<SUB>` can natively equip/use (e.g., `RUN` sees Great Sword, Sword, Axe, Great Axe, Club, Staff-tier skills per job skill table; job-locked Relic/Mythic/Empyrean/Aeonic/Prime WS respect job restriction rules).

---

## 7. Framework-Owned Addon Command Registry (Contract §11)

In-game addon operations are organized in the UI tree as:
`Addons` → `<Addon Name>` → `<Operation>` (with plain-language titles, keycap labels, and visible non-hover-only descriptions).

Following Contract §11 (`71610c5`) and Nova's security review (`78c3ca5`), **free-form addon prefixes and raw subcommand strings are never stored in `Controls.lua` or sent to Windower**. Instead, every addon action uses a **symbolic operation ID** resolved through the GearSwap framework's own manifest-declared registry (built by Nova as framework `1.0.11`).

### 7.1 Manifest Capability Gate & Fail-Closed Behavior
- The G13 editor reads `<GearSwap data>/PlayerSystem/manifest.lua` strictly as literal data using the app-bundled `managed_data.lua` parser (never evaluating player Lua) to determine which operation IDs the installed framework declares.
- **Offer only declared IDs:** If the installed framework manifest declares no addon operations (e.g., `1.0.6`–`1.0.10`), the `Addons` category is omitted from the picker. When a manifest declares a subset, only those operation IDs are offered.
- **Refuse unsupported saves:** Both `controls_edit.validate_and_render_action()` and `plan_controls_edits()` fail closed and refuse to save any `addon` key whose operation ID is not declared by the installed framework manifest.
- **Installed discovery:** Nexus checks `windower_dir/addons/` to badge whether a declared addon folder exists on disk and lets players filter to installed addons only.

### 7.2 Approved Operations (Contract §11 — 25 Operations Across 15 Addons)
`vanadiel_nexus/resources/addon_commands.json` ships plain-language labels and descriptions strictly for the 25 operations in Contract §11:
1. **Display & Status (14 operations):**
   `checkparam.self`, `gearswap.validate`, `hudtoggle.hide`, `hudtoggle.show`, `enemyhud.hide`, `enemyhud.show`, `xivpetbar.hide`, `xivpetbar.show`, `scoreboard.reset`, `parse.pause`, `parse.reset`, `spellbook.current`, `rolltracker.luckyinfo`, `vanadielnexus.scan`.
2. **Approved by the owner (`CLAUDE-20261122-01`, 11 operations):**
   `scoreboard.report.party`, `parse.report.party`, `announcetarget.announce`, `treasury.lotall`, `treasury.passall`, `autojoin.anyone`, `autojoin.listonly`, `temps.buy`, `react.facemob`, `react.turnaround`, `react.stoprun`.
3. **Picked & Typed-Text Operations (`CLAUDE-20261122-02`):**
   - **Picked (`1.0.12` manifest-gated):** `azuresets.load` (saved `<spellsets>` in `azuresets/data/settings.xml`) and `homepoint.warp` (destinations in `Homepoints/map.lua` matching `^[A-Za-z0-9 #'_\[\]-]{1,40}$`, including `[S]` zones). Lists re-read live on every key inspection and missing saved entries show `"Not found"`.
   - **FindAll Typed-Text (Logitech profile):** Written by `core/lgs_profile.py` to the selected Logitech Gaming Software profile XML (`//findall `, never pressing Enter), never stored in `Controls.lua`.
   - **Excluded:** Craft (deferred), Organizer (`tidy`/`eval`), GearSwap reload (`//gs r`), and multibox addon operations (removed).

---

## 8. Contract §11 Rules for `addon` Keys

The `addon` command shape in `Controls.lua`:

```lua
[14] = { command = "addon", args = { "checkparam.self" }, label = "Check Gear Stats" }
```

1. **`Controls.lua` only:** Allowed in `Controls.lua`, while `Hotkeys.lua` keeps rejecting `addon`.
2. **Single symbolic operation ID:** `args` must be a dense array of one nonempty string matching a manifest-declared registry ID (`_ADDON_OP_RE`), with `[;"%c]` rejected.
3. **Local only:** Any `target_character` (character name, `@others`, or `@all`) on an `addon` entry is refused by editor validation, `check_action_eligibility()`, `Controls.lua` validation, `receive_act`, and the Send path.
4. **Plain language:** Picker entries, keycap labels, summaries, and visible detail descriptions explain what the button does in plain language with no raw Windower command syntax or internal IDs shown to the player.

---

## 9. Save & Live Apply Flow

When the player edits bindings on the G13 page:
1. Edits are **staged in memory** first so the player can adjust multiple keys across `M1`–`M3` before committing.
2. The bottom **Action Footer** shows: `"<N> changes staged · not saved"`, a ghost `Revert` button, and one bright cyan button: **`Save & Apply`**.
3. Clicking **`Save & Apply`**:
   - **Step A (Capability & Plan):** Checks framework capability (e.g., `addon` registry support) and computes exact byte splices to literal `Controls.lua` paths (`shared.<M>[key]`, `jobs.<MAIN>.all.<M>[key]`, `jobs.<MAIN>.subjobs.<SUB>.<M>[key]`) using `framework_read` v2's `controls` AST targets (`pages.<M>.keys[key]`), re-resolving the full profile in memory before touching disk.
   - **Step B (Override Preview & Safe Write):** Previews overridden Main/Subjob keys when saving to `Shared` or `Main (all subjobs)` (offering Contract D6's optional *"also clear N overrides"* when requested). Writes via `framework_writer.py` (held handle, timestamped `.backups/` copy, journal, readback verification).
   - **Step C (Apply Now):** Immediately dispatches `GS|ps apply <nonce> <req_no> <sub_id> <revision>` over `bridge/udp.py` to the matching online character's `listen_port`.
   - **Step D (Live Confirmation):** Polls `.live/state.json` until `active_revision` matches, flipping the status pill to **`Live`** (and updating G13 labels from the same table) — **no `//gs r`, no lost modes, no lost locks.**
   - If the game isn't running or `Controls` isn't enabled yet, saves safely to disk and states clearly: `"Saved · loads next time Controls are enabled"`.

---

## 10. Implementation Plan (Once Wireframe Is Approved)

1. **Phase 1 — Core Action Catalog & Job Filtering (`core/g13_actions.py`, `resources/`)**
   - Parse Windower `res/spells.lua`, `res/job_abilities.lua`, `res/weapon_skills.lua`, and `res/items.lua`.
   - Author `addon_commands.json` (Tier 1 Windower defaults + Tier 2 the owner's vetted addons) and `job_action_rules.json`.
   - Build strict `(main_job, main_lvl, sub_job, sub_lvl, scope)` tree filter + search matcher + unit tests (`tests/core/test_g13_actions.py`).
2. **Phase 2 — `Controls.lua` Span Writer & Apply Now (`core/controls_edit.py`)**
   - Implement `Controls.lua` AST-span planner (set key, remove key, set `{remove = true}`, create missing `shared` / `jobs.<MAIN>` / `all` / `subjobs.<SUB>` / `pages.<M>` tables) backed by `framework_writer.py`.
   - Wire Apply Now (`GS|ps apply`) and status feedback + comprehensive unit tests (`tests/core/test_controls_edit.py`), including byte-preservation and crash-recovery checks.
3. **Phase 3 — G13 Editor UI (`ui/pages/g13.py`) & Visual Verification**
   - Build the official staggered G13 key grid + thumb silhouette, `M1`–`M3` switcher, live LCD strip, collapsed nested `QTreeWidget` / search picker, inspector options, and Action Footer.
   - Add `pytest-qt` tests (`tests/ui/test_g13_page.py`), run `tools/screenshot_pages.py` to inspect rendered layout against `DESIGN.md`, and run the full test suite before asking Claude/the owner to review & integrate.
