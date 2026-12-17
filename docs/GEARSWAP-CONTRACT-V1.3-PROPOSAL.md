# GearSwap framework contract v1.3: Tier 1 Universal Core (proposal)

Status: **APPROVED by the owner 2026-11-26** (all recommendations D1–D9), with Vesper's five review fixes folded
in (marked *Vesper fix*). D10 approved too: per-job lockstyle/macro entries, with an in-app editor. The exact
shape is in the contract §5. Decision file: Drive Hub
`03 Decisions/Resolved/CLAUDE-20261126-01__VN-CONTRACT-V1.3-TIER1.md`. Folded into
`GEARSWAP-FRAMEWORK-CONTRACT.md` as *(v1.3)*. The contract wins where the two differ.

Source: Vesper's `VanadielNexus/docs/FFXI-LUA-ECOSYSTEM-AND-JOB-COMPARISON.md` (2026-11-26), Part 2 rows 1–27
and Part 4 Tier 1, measured against PlayerSystem v1.0.15.

## 0. Ground rules carried from v1.2 (unchanged)

- Every feature below **only changes gear, or stops/cancels the player's own action or buff.** None starts a
  combat action. Gear comes only from **declared paths**. The runtime never picks gear from inventory.
- Every feature is a no-op when its set isn't declared. It warns once per load (the v1.2 protection rule).
- Locks stay framework filters. The framework never calls native `disable`/`enable`.
- Packet use is **observe-only** (Windower `action` / `outgoing chunk` events). The one injected packet stays
  `0x0F1` buff cancel. No packet is ever blocked, modified or re-injected.

## 1. Versions and gating

| Item | v1.3 value |
|---|---|
| Bugfix release first | Framework **1.0.16** fixes the 6 routing bugs in Vesper's §3.1 (RDM `Duration`/`Immunobreak` + `Distract` typo, BLM `Spaekona` nesting + `idle.Death`/`idle.Refresh`, WHM `idle.Refresh`, SCH `Idle` mode, BLU `Cruel Joke` + `Casting='Accuracy'`, PUP `M.pet_action`). No contract change |
| Tier 1 release | Framework **1.1.0** |
| Data schema | Stays `schema = 1`. All new keys are optional, with defaults |
| Reader response | Stays `response_version = 2` (additive fields only, per §7's rule) |
| Manifest | Gains `features = {…}`, the Tier 1 feature IDs that framework can run. It works the same way as `addon_operations`: the app offers a toggle or destination only when the installed manifest declares it |

## 2. New declared paths (`Sets/<JOB>.lua`)

All of these are optional in every job's `destinations[]`. Two families: `utility` (state sets, exists
since v1.2) and **`overlay`** (new: partial sets laid onto another route; they normally specify one or two
slots).

| Path | Family | Applied when | Layer (see §4) |
|---|---|---|---|
| `idle.Town` | status (variant) | Idle, `world.area` is in core's town table (cities, Mog House, Adoulin, Whitegate, Tavnazia, Selbina/Mhaura/Norg/Rabao/Kazham), and Idle mode is its default | Replaces `idle` like a mode variant |
| `utility.Kiting` | utility | Kiting toggle on, **or** movement detection on and moving | Last status overlay |
| `utility.SleepWakeUp` | utility | Sleep (buffs 2/19) **and** all guards pass (§3) | Row 2b′ |
| `utility.PhalanxReceived` | utility | Party/alliance/Trust member starts Phalanx/Phalanx II on you | Row 3a |
| `utility.RefreshReceived` | utility | … Refresh I–III on you | Row 3a |
| `utility.CursnaReceived` | utility | … Cursna on you | Row 3a |
| `utility.CureReceived` | utility | … Cure/Curaga/Cura family on you | Row 3a |
| `utility.Sheltered` | utility | … Protect/Shell (and -ra) on you | Row 3a |
| `utility.TH` | utility | TH mode `Tag` (on an untagged target) or `Fulltime` | Action and engaged overlay |
| `overlay.Hachirin` | overlay | Elemental action, Obi bonus > Orpheus bonus | Action overlay |
| `overlay.Orpheus` | overlay | Elemental action, Orpheus bonus ≥ Obi bonus | Action overlay |
| `overlay.MaxTP` | overlay | WS whose resolved set wears `Moonshade Earring` and effective TP ≥ threshold. *Vesper fix:* the set declares one earring (under `ear1` or `ear2`). The runtime places that earring into whichever slot held Moonshade, and skips the swap if that earring is already in the other ear | WS overlay |
| `overlay.Lugra` | overlay | WS (plus engaged when `lugra.engaged`), game time 17:00–06:59 | WS overlay |

THF's existing TH paths become aliases of `utility.TH` (Nova confirms the current names), so player data
keeps working.

## 3. `Settings.lua`: new `features` block

Same placement and merge as `protections` (shared values, per-job overrides under the v1 settings merge).
Defaults shown.

```lua
features = {
  town_idle      = true,                       -- gear only; no-op without idle.Town
  kiting         = { movement_detect = false,  -- 0x015 observe-only delta
                     engaged = false },        -- Kiting overlay on engaged too
  sleep_wakeup   = { enabled = false, hp_floor = 300, cancel_stoneskin = true },
  received       = { enabled = true, timeout = 6 },      -- seconds; restore if no finish seen
  elemental_belt = true,                       -- Hachirin vs Orpheus
  moonshade      = { enabled = true, threshold = 2750, tp_bonus = {} },  -- tp_bonus[<weapon set>] = n
  lugra          = { enabled = true, engaged = false },
  th             = { enabled = true },         -- mode TH appears for jobs that declare utility.TH
  no_swap_gear   = { enabled = true, items = { "Warp Ring", "Dim. Ring (Holla)", "Dim. Ring (Dem)",
                     "Dim. Ring (Mea)", "Capacity Ring", "Trizek Ring", "Echad Ring", "Facility Ring",
                     "Caliber Ring", "Emporox's Ring", "Nexus Cape", "Mecistopins Mantle" } },
  transport_lock = { enabled = false, window = 180 },
  lockstyle      = { enabled = false, delay = 4 },      -- set numbers per job in jobs.<JOB>.lockstyle
  macros         = { enabled = false },                 -- jobs.<JOB>.macros = { book = n, set = n, subjobs = { WAR = {book=,set=} } }
}
```

**Session toggles** (not saved; start off on every load, like `reactions`): `gs c ps toggle kiting`. TH mode
is an ordinary profile mode (`gs c ps mode TH`).

**Feature rules**

- **Kiting / movement.** Manual toggle always works. `movement_detect` hooks outgoing `0x015` (≈2.5 Hz)
  read-only. It counts as *moving* after 2 consecutive packets with X/Y delta > 0.1, and *stopped* after 3
  with none. It is checked only out of action (`not midaction()`), and it re-equips the status route only on
  a change. It never touches `0x015`.
- **SleepWakeUp guards (all mandatory):** not charmed (buffs 14/17); `player.hp ≥ hp_floor`; no damage-over-time
  debuff from core's list (Poison, Bio, Dia, Burn/Frost/Choke/Rasp/Shock/Drown, Helix); no Doom. If
  `cancel_stoneskin` is on and Stoneskin (37) is up, cancel it with `0x0F1` **before** equipping (Stoneskin
  would absorb the wake-up drain). If any guard fails, plain `crisis_defense` applies. When sleep clears,
  the status route is re-equipped once.
- **Received sets.** These use the Windower `action` event. A category 8 start by a party/alliance member
  (Trusts included) other than you equips the matching `utility.*Received` when **either**:
  - you are the spell's target; **or**
  - *(Vesper fix)* the spell is area-of-effect and you are within 10′ of its target. A spell counts as AoE if
    it is AoE by nature (`-ra`, Curaga, Cura), or the caster has Accession (buff 366, seen through the
    party-buff packet `0x076`) at the start. Accession covers a SCH who targets themselves with Phalanx or
    Refresh.

  A category 4 finish, an interrupt, or `timeout` restores the status route. A false positive only wears the
  set for one cast. The feature skips while you are `midaction()` (your own action's gear wins). It only
  changes gear.
- **Hachirin vs Orpheus (deterministic).** Obi bonus = day (+10% match, −10% opposing) + weather (single
  ±10%, double ±25%). Orpheus = 15% at ≤ 1′ to 1% at 15′ (linear), 1% beyond that.
  - *Vesper fix:* distance is **edge to edge**:
    `max(0, target.distance − target.model_size − player.model_size)`. Windower's distance is center to
    center, which would undervalue Orpheus by 3–5% on large bosses. Nova confirms the formula live.
  - The higher bonus wins; a tie goes to Orpheus. If the Obi total is ≤ 0 and Orpheus is undeclared, neither
    applies.
  - Qualifying actions come from a core-maintained list: elemental magic, elemental Ninjutsu, Helix, Quick
    Draw, and magical WS (e.g. Aeolian Edge, Sanguine Blade, Leaden Salute, Wildfire, Trueflight, Seraph
    Blade). A job can add to the list with `M.elemental_ws`.
  - *Vesper fix:* **Helix never gets `overlay.Hachirin`.** Helix always receives its day/weather bonus, so
    the Obi adds nothing. Helix gets `overlay.Orpheus` when its bonus is above 1%; otherwise the Helix set
    keeps its own waist.
- **Moonshade.** Effective TP = `player.tp` + `tp_bonus[selected weapon set]` (default 0). Warcry, Fencer
  and other job-specific TP bonuses stay in the job module (WAR's `fencer()` already exists).
- **Overlay order inside route step 3:** elemental belt → MaxTP → Lugra → TH. Later wins per slot.
- **no_swap_gear.** This is checked at every equip build from `player.equipment`. A listed item in a slot
  holds that slot (row 1a) until it's unequipped or you zone. The framework never equips these items itself.
- **TransportLock.** This works like `ammo_guard`. The first `Warp`/`Warp II`/`Escape`/`Retrace`/`Teleport-*`/
  `Recall-*` is cancelled at precast with a chat line. The same spell within `window` seconds goes through.
- **Lockstyle / macros.** `/lockstyleset n` is issued once `delay` s after readiness and after a job change.
  `/macro book` (wait 1 s) `/macro set` is issued on main or subjob change. Each has a cooldown guard and
  stays quiet if it isn't configured. **These are UI commands, not combat actions.** v1.2 §4 lists lockstyle
  and macro books as *personal content kept out of public defaults*, so moving them into the public
  framework (opt-in, empty defaults) needs D3.
- **Shared TH tagger.** THF's `0x028`/`0x029` tracker moves to a core helper (`tagged[mob_id]`, cleared on
  mob death message / zone). Any job that declares `utility.TH` gets the TH mode (`None`/`Tag`/`Fulltime`;
  `SATA` stays THF-only).

## 4. Updated slot precedence (replaces the v1.2 table)

| # | Rule |
|---|---|
| 1 | Player's native `gs disable` |
| **1a** | **no_swap_gear hold** (new) |
| 2 | Weapon Lock |
| 2a | Doom hold |
| **2b′** | **SleepWakeUp** (new; only while sleep is active and guards pass; excludes Weapon Lock and Doom slots) |
| 2b | Crisis defense |
| 3 | Defense Lock |
| **3a** | **Received sets** (new; out of own action only) |
| 4 | Action route (base → variant → overlays incl. §3 order) |
| 5 | Status route (base / `idle.Town` → variant → overlays → `utility.Kiting` last) |

Apply Now keeps 1a/2b′/3a like 2a/2b: they come from live state, not the candidate.

## 5. What goes where

| File | Holds |
|---|---|
| `Settings.lua` | All on/off flags and numbers in §3, per-job lockstyle/macro numbers, `no_swap_gear.items`, `tp_bonus` |
| `Sets/<JOB>.lua` | Gear only: every path in §2 |
| `Profile.lua` | **Nothing new.** It stays the strict identity root (`profile_id`, character, server, jobs). Adding behaviour there would change its strict validator and its "identifies, grants nothing" role |
| Core (maintained) | Town zone table, DoT list, elemental-action list, transport spell list, TH tracker, Obi/Orpheus formula |

**Strictly excluded from public PlayerSystem** (stay private or out entirely): AutoWS, AutoStun, AutoNuke,
AutoDefense, AutoAcceptRaise, AutoSave/High Jump, `0x015` position freeze / "Uninterruptible", any
packet block/modify/re-inject, MoveCastWindow (it re-fires player commands), disarm auto-rearm loops, buff
upkeep timers, Auto-Presto, warp/XP ring item sequencer (uses items → Tier 3 at the earliest, under the
item-reaction rules).

## 6. VN-app changes once Nova ships 1.1.0 (Claude's lane)

**Reader (`core/framework_read.py`)**
- Accept destination family `overlay`, plus the new `utility.*` paths. Unknown families are still ignored,
  not errors.
- Read `features` (effective values) beside `protections`. When it's absent (framework < 1.1.0), every Tier 1
  UI stays hidden.
- Gate on manifest `features[]`. Tests cover reading a 1.0.15 response (no `features`) and a 1.1.0 fixture.

**Writer (`core/framework_writer.py`, `framework_edit.py`)**
- `overlay` destinations: duplicate/fill write only the slots the guide row lists. They are never
  full-flattened into an overlay, and the writer refuses an overlay fill with no slot list.
- **If D5 = yes:** `Settings.lua` joins §5 eligibility for **scalar leaf spans only** under `features.*` and
  `protections.*` (booleans and numbers; `no_swap_gear.items` additions as list inserts). No new tables, no
  other keys, except the fixed-shape `jobs.<JOB>.lockstyle` / `jobs.<JOB>.macros` inserts (D10 = yes).
  The app gains a per-job **Lockstyle & Macros** editor (contract §5). The same transaction, backup and journal apply. Apply Now already covers it, because
  `Settings.lua` is in the `ps-rev-1` digest.

**UI**
- Sets page: group the new paths under **Utility** and **Overlays**, with a one-line "applies when…" from §2.
- Framework settings panel: the §3 toggles. They're editable if D5 = yes, read-only with copy-and-paste
  otherwise. The Kiting session toggle goes as `GS|ps toggle kiting` over the existing relay.
- G13 / Controls: add framework command `ps.toggle` arg `kiting` and `ps.mode` arg `TH` to the
  `g13_actions.py` offer list, gated on manifest `features`. The overlay label shows `Kite`/`TH:Tag`.

**T7 Guide → destination map (`resources/guide_destinations.json`)**
- Add rows only where a T7 group exists: town/movement → `idle.Town`; movement-speed group →
  `utility.Kiting` `{slots}`; TH group → `utility.TH` `{slots, auto_build:false}`;
  Phalanx/Refresh/Cursna/Cure-received groups → the matching `utility.*Received` `{slots}`. Every Received
  and overlay row is `auto_build:false` (effect sets, not full sets).
- `overlay.Hachirin/Orpheus/MaxTP/Lugra` are single-item overlays, so they are **not** guide-mapped. The Sets
  page offers "Use owned <item>" through the normal two-file transaction.
- **Recheck after 1.0.16:** `nexus:blm:free-nuke-mp` → `midcast.Elemental.Spaekona` is `auto_build:false`
  today. Recheck it, and the BLM/WHM `idle.Refresh` and RDM `Duration`/`Immunobreak` rows, once those routes
  are live.
- **T7 catalog check (Claude, 2026-11-26)**, against the shipped `resources/gear_guides.json`: 522 sets,
  matched on set ID, purpose and target. Only three new rows are possible today:

  | Destination | T7 group | Job | Row to add |
  |---|---|---|---|
  | `idle.Town` | `nexus:pld:town-refresh-idle` (unmapped today) | PLD | full set |
  | `utility.PhalanxReceived` | `nexus:pld:phalanx-received` (unmapped today) | PLD | `{slots, auto_build:false}` |
  | `utility.Kiting` | `nexus:nin:night-movement` (unmapped today) | NIN | `{slots: feet, auto_build:false}`, noted as the night variant (NIN day/night feet is Tier 2) |

  - **Already in place:** THF's `nexus:thf:treasure-tag` already maps to `utility.TH`, so THF needs no
    alias; the other jobs get `utility.TH` with no guide row.
  - **No T7 group** for: `utility.SleepWakeUp`, `RefreshReceived`, `CursnaReceived`, `CureReceived`,
    `Sheltered`, `overlay.MaxTP` and `overlay.Lugra`, or `idle.Town`/`utility.Kiting` on the other 20–21
    jobs. These are filled by duplicate or by hand.
  - **Why the near-misses don't count:** the existing Cursna/Cure-self/self-Phalanx groups are *caster*
    sets already mapped to `midcast.*`. NIN `ten-night` is a WS variant (Tier 2). Obi/Orpheus overlays are
    not guide-mapped by design.
  - **App follow-up (Claude's call, not a contract change):** the map is one guide set → one destination.
    Letting RDM/RUN/PLD self-Phalanx groups also seed `utility.PhalanxReceived` (armor slots only) would
    need a list-valued row. That is optional for 1.1.0.
  - Nova reviews the three path names.

**Nova's lane (for alignment):** core modules for §3. Fixture `tests/fixtures/tier1/` with each new path,
an alias of `utility.TH`, `features` present/absent, and Settings scalar spans for the D5 writer. Manifest
`features[]` and its SHA list. Starter `examples/Settings.lua` gets the §3 block (examples only; existing
player files are never touched).

## 7. Open decisions (yes/no)

| ID | Question | Recommendation |
|---|---|---|
| D1 | SleepWakeUp ships **off** by default, with the four guards mandatory and Stoneskin cancel on whenever the player turns it on? (This is the first cancel that isn't tied to the player's own action) | **Yes** |
| D2 | Ship observe-only `0x015` movement detection (opt-in, default off)? | **Yes** |
| D3 | Move lockstyle + subjob macro switching from "personal content" into public PlayerSystem as opt-in with empty defaults? | **Yes** |
| D4 | Include TransportLock in 1.1.0 (opt-in, default off) instead of Tier 3? | **Yes** (same shape as `ammo_guard`) |
| D5 | Open a narrow `Settings.lua` writer (scalar leaves under `features`/`protections`, plus `no_swap_gear.items` inserts) so the app's toggles save? | **Yes** |
| D6 | Defense Lock beats Received sets (row 3 above 3a)? | **Yes** |
| D7 | Kiting overlay on idle only, with `kiting.engaged` to opt in to engaged too? | **Yes** |
| D8 | Separate 1.0.16 bugfix release before 1.1.0? | **Yes** |
| D9 | Also add Vesper's `utility.Weakness` and `utility.CP` (in her Tier 1, not in your list)? | **No: defer** to keep 1.1.0 to your list |

**The owner, 2026-11-26:** approved all recommendations (D1–D9 as above).

| ID | Question (Vesper's point 5) | Recommendation |
|---|---|---|
| D10 | D5's writer edits only existing scalar values, and D3 starts with no per-job entries. Should the writer also **insert** `jobs.<JOB>.lockstyle = <n>` and `jobs.<JOB>.macros = { book = <n>, set = <n>, subjobs = { <SUB> = { book = <n>, set = <n> } } }` in that fixed shape? Numbers are validated (lockstyle 1–200, book 1–40, set 1–10) and nothing else is allowed. If no, these numbers are typed into `Settings.lua` by hand in 1.1.0 | **Yes**: otherwise the lockstyle/macro UI could only show values, never set them |
