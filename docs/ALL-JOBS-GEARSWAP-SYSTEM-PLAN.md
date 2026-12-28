# All-Jobs GearSwap System Plan (Solo & 1–6 Character Multibox)

Date: 2026-11-22
Author: Vesper (synthesizing the owner's decisions across `VanadielNexus`, `VN-app`, and `VN-gearswap`)
Status: Approved architectural direction for Contract v1.2, connecting the T7 22-job Gear Guides, `PlayerSystem` framework, and 1–6 box support.

---

## 1. Executive Summary & Vision

The goal of this architecture is to turn **Vana'diel Nexus** and its packaged **`PlayerSystem`** GearSwap framework into the easiest, most complete 22-job GearSwap system for both solo players and same-PC multibox players running up to **6 characters simultaneously**.

It unifies four pillars that already exist across the project:
1. **522 composition-verified T7 Guide Sets across all 22 jobs** (`docs/catalog/gear-guide-t7-candidate.json`, `docs/GEAR-GUIDE-T7-SECOND-PASS-CLOSEOUT.md`).
2. **Server-tagged inventory snapshots** (`VanadielNexus.lua` + `core/inventory_servers.py`) with exact augment, rank, and bag decoding.
3. **The native Mote-free `PlayerSystem` Lua framework & AST writer** (`gearswap/PlayerSystem/`, `core/framework_read.py`, `core/framework_writer.py`, `core/framework_edit.py`).
4. **Live Windower UDP bridge & `//send` ecosystem** (`VanadielNexus.lua` + `bridge/udp.py`).

### Non-Negotiable Provenance & Safety Boundary
- Nexus **only** writes to framework data files it installed and tracks (`framework_installs.json` install record + matching `Profile.lua` + redirection/handle verification).
- Nexus **never** auto-edits, overwrites, renames, or migrates a player's existing custom or Mote GearSwap files. Arbitrary player Lua remains read-only through the sandbox with copy-and-paste snippets.

---

## 2. Decision 1 — Two-File Atomic Transactions (`Equipment.lua` → `Sets/<JOB>.lua`)

Under Contract v1.1 §5, each `Apply` modified one file, forcing players to hand-edit `Equipment.lua` whenever they swapped in an augmented piece or a bag-disambiguated duplicate. To make set editing and Guide seeding effortless, Contract v1.2 extends §5 to allow **two-file atomic transactions** strictly for Nexus-created framework profiles (`Equipment.lua` + `Sets/<JOB>.lua`).

### Write Protocol (Extending `framework_writer.py` & `framework_edit.py`)
1. **Plan & Impact:**
   - Re-resolve the entire profile before and after in memory/temp copy via the bundled `managed_data.lua` reader (`gs_worker` `managed_read`).
   - Automatically reuse an existing `Equipment.lua` record if one already matches `(name, augments, bag)` or create a new unique record ID and reference `{ref = '<id>'}` (plus per-use `bag` if needed to disambiguate multiple copies) in `Sets/<JOB>.lua`.
   - Preview lists every affected set across all jobs in the profile (since shared `Equipment.lua` records can be referenced by multiple jobs).
2. **Lock & Hold:**
   - Acquire the app-wide `framework-writer.lock`.
   - Open share-read-only `CreateFileW` handles on **both** `Equipment.lua` and `Sets/<JOB>.lua`, plus read handles on all other profile dependencies (`Profile.lua`, `Settings.lua`, `Hotkeys.lua`, optional `Controls.lua`).
   - Verify install provenance (`framework_installs.json`), character/server binding, and preimage hashes for every held file.
3. **Backup & Multi-File Journal:**
   - Copy verified preimages for both `Equipment.lua` and `Sets/<JOB>.lua` to `PlayerProfiles/<profile>/.backups/`.
   - Record a two-file transaction entry in `framework-journal` (paths, preimage hashes, new hashes, backup paths).
4. **Ordered In-Place Commit:**
   - **Write `Equipment.lua` first**: truncate, write, flush, and read back bytes through its held handle. Because adding new records to `Equipment.lua` does not break any existing set, any intermediate disk state before `Sets/<JOB>.lua` updates remains a valid profile.
   - **Write `Sets/<JOB>.lua` second**: truncate, write, flush, and read back bytes through its held handle.
   - If writing `Sets/<JOB>.lua` fails after `Equipment.lua` succeeded, restore **both** preimages through their still-held handles (and fall back to startup crash recovery if restoration cannot be verified).
5. **Readback & `Apply Now`:**
   - Re-resolve the live profile on disk through `managed_data.lua` to verify it matches the previewed candidate.
   - Release handles, clear the journal, and compute the updated `ps-rev-1` digest over all named inputs (including both modified files) for `gs c ps apply`.

---

## 3. Decision 2 — Connecting the T7 Guide Catalog to GearSwap Sets

Rather than shipping a runtime gear picker inside GearSwap (which stays banned so Lua data files remain 100% literal and offline-readable), the **522 T7 Guide sets** connect to `Sets/<JOB>.lua` + `Equipment.lua` inside the Vana'diel Nexus app via **two explicit player-triggered workflows**:

### Workflow A — "Use This Guide Set as My GearSwap Set" (Single Set Fill)
- Available from the **Guide Upgrades** / **Guides** page and from any set on the **Sets** page.
- Player clicks **"Fill GearSwap Set from Guide…"**, chooses a target destination from `jobs.<JOB>.destinations[]` (e.g., `RUN → engaged.Defensive`, `BRD → midcast.Song.Duration`), and previews a slot-by-slot fill plan:
  - **Owned exact/equivalent pieces:** Matched against the character's server-tagged inventory snapshot and pinned for writing into `Sets/<JOB>.lua` (automatically adding/reusing `Equipment.lua` records for augmented or multi-copy items).
  - **Missing piece handling (player choice in preview):**
    1. Keep whatever is currently in that slot in `Sets/<JOB>.lua`,
    2. Fill with the best owned alternative from a lower T7 Guide tier for that job/role, or
    3. Leave the slot unset/omitted and optionally add the missing guide piece to the player's **Wishlist**.

### Workflow B — "Auto-Build Entire Job from My Inventory & Guides" (Full Job Seeding)
- Offered when installing the framework for a job or opening an empty/starter `Sets/<JOB>.lua`.
- Player clicks **"Auto-Build Job Sets from My Inventory"**.
- Nexus walks all declared destinations for `<JOB>` (`idle`, `idle.Defensive`, `idle.Recovery`, `engaged`, `engaged.Accuracy`, `engaged.Defensive`, `precast.FC`, major Weapon Skills, and job midcast families), pairs each destination with its mapped T7 Guide group (preferring highest owned tier: High/BiS → Med → Low → Entry/Starter), and populates the entire `Sets/<JOB>.lua` + `Equipment.lua` in one previewed, backup-protected two-file transaction.

---

## 4. Decision 3 — Public Automation & QoL Boundary (Contract v1.2 §4 Extension)

Public convenience must feel effortless without crossing the line into an autonomous bot that plays the character.

| Feature | Classification | Behavior in Public `PlayerSystem` |
|---|---|---|
| **Incapacitation Auto-Defense** (`buff_change`) | **Built-in Default** *(disableable in `Settings.lua`)* | On gaining `terror`, `petrification`, `sleep`, or `stun`, immediately equip `idle.Defensive` (or `engaged.Defensive` when engaged). Restore normal status gear once all four debuffs clear. |
| **Doom Gear Overlay & Slot Hold** (`buff_change`) | **Built-in Default** *(disableable in `Settings.lua`)* | On gaining `doom`, apply declared `utility.Doom` (or Holy Water / Cursna-received ring/waist set) and protect those slots until Doom wears off. |
| **Safe Buff-Cancel Helpers** (`precast` / `midcast`) | **Built-in Default** | Automatically cancel `Sneak` on *Spectral Jig* (and *Monomi: Ichi* if configured). Cancel lower *Copy Image* shadows at the safe midcast check on *Utsusemi: Ichi* when *Ni* or *San* shadows are active. |
| **Rare / Single-Count Ammo Guard** (`precast`) | **Built-in Default** | Block or unequip Rare / single-quantity protected ammo (e.g., *Hauksbok Arrow*, *Hauksbok Bullet*, *Animikii Bullet*) before a ranged attack (`RA`) or ranged Weapon Skill fires. |
| **Self-Debuff Item Reactions** (`Holy Water`, `Remedy`, `Echo Drops`, `Eye Drops`, `Antidote`) | **Opt-In Toggle (OFF by default)** | Enabled manually via `gs c ps toggle reactions` (or Nexus toggle). Starts **OFF** on every login, `gs reload`, and main-job change. Fires strictly between actions (`not midaction()`), yields immediately to any manual player command, and stops after 1 retry (with the Paralysis exception from `VN-gearswap-private/GEARSWAP-SHARED-PLAY-WORKFLOW-DRAFT.md`). |
| **Emergency HP Recovery** | **Opt-in, off by default, approved 2026-12-28** | One saved switch and HP threshold per eligible job. Uses Sanguine Blade or, on DRK, Catastrophe when the current weapon grants it. Requires 1,000 TP and a living monster in melee range. Yields to player actions and uses normal precast. |
| **Full Auto-Play / Auto-Buff Loops** | **Excluded (Private Only)** | Autonomous buff upkeep timers, auto-rune loops, and combat bots stay strictly out of public `PlayerSystem` (remaining in `VN-gearswap-private`). |

---

## 5. Decision 4 — 1-to-6 Character Multibox Architecture (Same-PC Support)

Multibox players (e.g., a 4-box setup, up to **6 characters simultaneously on one PC**) expose two bottlenecks in the current single-session UDP design that must be resolved together:

### 5.1 Fixing UDP Port `5018` Collisions (`VanadielNexus.lua` + `bridge/udp.py`)
- **Current Limitation:**
  - `VanadielNexus.lua` binds `udp_in:setsockname('127.0.0.1', 5018)`. On a single PC running 2–6 Windower instances, only instance #1 binds port `5018`; instances #2–#6 fail silently and cannot receive app commands (`SCAN`, `GS|ps apply`, `ADDON`, `LAYOUT_*`).
  - `GameBridge` in `bridge/udp.py` holds a single `self._session_id` and retires earlier sessions whenever another character sends state.
- **v1.7.0 Multibox Fix:**
  - **Dynamic Ephemeral Reply Port:** Each `VanadielNexus.lua` instance binds `udp_in:setsockname('127.0.0.1', 0)` (OS-assigned unique local port) and includes `"listen_port": <port>` alongside `"server": <id>` and `"player_name": <name>` in every `STATE_UPDATE` / heartbeat packet sent to `127.0.0.1:5017`.
  - **6-Session Registry in `GameBridge`:** Replace the single `self._session_id` with `self._sessions[session_id]` and a live lookup table `self._by_character[(char_lower, server_id)]` supporting up to **6 concurrent verified sessions** (evicting stale/disconnected sessions after timeout).
  - **Targeted Dispatch:** `GameBridge.send_to(character, server, message)` sends directly to that character's registered `listen_port`. If a character's port isn't reachable directly, Nexus can also fall back to relaying via `CMD|send <Character> <cmd>` through any active session when Windower `send` is loaded.

### 5.2 App UI — Live Party Roster Strip
- When 1 character is online, the UI behaves identically to today.
- When 2–6 characters are online simultaneously, a compact **Party Roster Strip** at the top of the window shows each connected box (`Char1 · RDM/NIN ● | Char2 · GEO/WHM ● | Char3 · BRD/NIN ● | Char4 · COR/DNC ●`), with one-click switching between their inventories, Sets, Guide upgrades, and `Apply Now` targets.

### 5.3 Cross-Character `//send` Actions in `Hotkeys.lua` & `Controls.lua`
- Extend `Hotkeys.lua` and `Controls.lua` action descriptors with an optional `target_character` field:
  - `target_character = nil` (default) → executes locally (`ma`, `ja`, `ws`, `ps.mode`, etc.).
  - `target_character = "AltName"` (or `"@all"` / `"@others"`) → validates the character string pattern (`^[A-Za-z]{3,15}$` or `@all` / `@others`) and dispatches via Windower's `send` command (`send AltName input /ma "Geo-Frailty" <bt>`, `send AltName gs c ps cycle Idle`, `send @others input /follow MainName`).
- This lets a 2–6 box player keep all main and alt bindings, G13 pages, and `Controls.lua` layouts inside one unified Nexus profile editor.

---

## 6. Decision 5 — All 22 Jobs Rollout Waves & Route Map

Every job uses the shared `PlayerSystem` route evaluation order (`Base → Mode Variant → Overlays → Locks & Player Disables`) and maps its declared `destinations[]` directly to the T7 Guide catalog categories.

### Wave 1 — Core Hybrid, Caster & Tank Baseline (Current Must + Staged Pet Proof)
| Job | Core Status & Modes | Action Routes & Overlays | T7 Guide Mapping |
|---|---|---|---|
| **RDM** | `idle` (`Normal`/`Defensive`/`Recovery`), `engaged` (`Normal`/`Accuracy`/`Defensive`), `casting` (`Normal`/`MagicAccuracy`), `ws`, `enfeebling` (`Potency`/`Skill`/`Duration`/`Accuracy`) | `precast.FC`, `midcast.Cure` (+ `LightDayWeather`), `midcast.Enhancing` (Self/Other + `Composure`), `midcast.Enfeebling` (`Saboteur`), Enspell I/II overlays, `midcast.Elemental` (+ `MagicBurst`) | 38 T7 sets (Idle, Enspell/TP, WS, FC/SIRD, Cure, Enhancing, Enfeebling, Nuke/Burst) |
| **RUN** | `idle`, `engaged` (`Tank`/`Damage`/`Accuracy`), `casting` (`Normal`/`SIRD`), `ws`, `rune` (8 elements, unset default) | `precast.FC` (`Inspiration`), `precast.JA` (Enmity/Vivacious Pulse/One for All/Pflug/Lunge-Swipe), `midcast.Phalanx`/`Regen`/`Cure`, `Embolden` buff overlay, rune commands (`gs c ps rune use/select/apply`) | 48 T7 sets (Idle, Parry/MEVA/Hybrid Tank, DD, Dimidiation/Reso, SIRD, Phalanx, Enmity, Pflug) |
| **SCH** | `idle`, `engaged`, `casting` (`Normal`/`MagicAccuracy`), `regen` (`Duration`/`Potency`), `burst` toggle | Arts/Addendum-aware stratagem shortcuts (`gs c ps scholar <shortcut>`), `precast.FC`, `midcast.Cure`/Weather, `midcast.Regen`/`Enhancing`, `midcast.Helix`/`Elemental` (+ `MagicBurst`, `Immanence`/`Ebullience`/`Perpetuance`/`Klimaform` overlays), `Sublimation` idle overlay | 28 T7 sets (Refresh/Sublimation Idle, FC, Cure/Weather, Regen, Enhancing, Helix/Nuke/Burst) |
| **BLU** | `idle`, `engaged` (`Normal`/`Accuracy`/`Defensive`), `casting` (`Damage`/`Accuracy`), `ws`, `th` toggle | `precast.FC` (`BlueMagic`), Physical spells (`STR`/`DEX`/`VIT`/`AGI`/`Acc`), Magical spells (`INT`/`Dark`/`Light`/`Earth`), Skill/Buff/Healing/Stun/Enmity families, `Chain Affinity`, `Efflux`, `Burst Affinity`, `Diffusion` overlays | 67 T7 sets (Idle/DT, Tizona/TP tiers, CDC/Expiacion/Savage, FC, Cures, Physical/Magical/Skill) |
| **SMN** *(port from staging)* | `idle` (`Normal`/`Defensive`/`Favor`), `engaged`, `ws`, `pact` (`Normal`/`Accuracy`) | `precast.BP` (Delay I/II cap), `pet_midcast` Physical/Magical/Hybrid/Ward/Debuff Blood Pacts (+ `Astral Conduit`/`Apogee`), `Elemental Siphon`, `Mana Cede`, `Avatar's Favor` & avatar-active perpetuation overlays | 44 T7 sets (Idle/MEVA, Melee, WS, BP Delay, Siphon, Phys/Mag/Hybrid BP, Ward Duration, Healing Ruby II) |

### Wave 2 — Multibox & Party Support Pillars
| Job | Core Status & Modes | Action Routes & Overlays |
|---|---|---|
| **GEO** | `idle` (`Normal`/`Defensive`/`PetDT`), `engaged`, `casting`, `ws` | `precast.FC`, `midcast.Geomancy` vs `midcast.Indicolure` (+ `Entrust` overlay, `Bolster`/`Blaze of Glory`/`Ecliptic Attrition`), `pet.isvalid` Luopan DT/Regen idle swap, `midcast.Cure`/`Enhancing`/`Enfeebling`/`Elemental` |
| **BRD** | `idle` (`Normal`/`Defensive`), `engaged` (`Normal`/`Accuracy`/`Defensive`), `ws`, `song` (`Potency`/`Dummy`) | `precast.FC.Song`, `midcast.Song` (Honor March/Mazurka/Minuet/Madrigal/Ballad/Lullaby/Elegy/Threnody specific + `Nightingale`/`Troubadour`/`Marcato` overlays), automatic dummy-instrument vs potency-instrument swap, `Savage Blade`/`Mordant Rime` |
| **COR** | `idle`, `engaged` (`Normal`/`Accuracy`/`Defensive`), `ranged` (`Normal`/`Accuracy`), `ws`, `qd` (`Damage`/`Accuracy`/`StoreTP`), `luzaf` toggle | `precast.RA` (`Flurry0`/`Flurry1`/`Flurry2` snapshot), `midcast.RA` (+ `Triple Shot`/`Aftermath` overlays), `precast.JA["Phantom Roll"]` (+ `Crooked Cards`/`Fold`/`Snake Eye`), `Quick Draw` (+ day/weather Obi), `Leaden Salute`/`Wildfire`/`Last Stand`/`Savage Blade`, Rare ammo guard |
| **WHM** | `idle` (`Normal`/`Defensive`/`Refresh`), `engaged`, `casting`, `ws` | `precast.FC.Cure`/`Healing`, `midcast.Cure`/`Curaga` (+ `Afflatus Solace`/`Misery`/`Caress` + Light day/weather), `midcast.Cursna` (Healing Skill + Cursna+ + `Divine Caress`), `midcast.StatusRemoval` (`Esuna`/`Erase`), `midcast.BarElement`/`Auspice`/`EnhancingDuration` |
| **BLM** | `idle` (`Normal`/`Defensive`/`Refresh`/`ManaWall`), `engaged`, `casting` (`Normal`/`MagicAccuracy`/`Spaekona`), `ws`, `burst` toggle | `precast.FC` (`Elemental`/`Impact`), `midcast.Elemental` Free Nuke vs `MagicBurst` (+ `Spaekona's Coat` MP-return variant + Day/Weather Obi), `midcast.Dark` (`Drain`/`Aspir`/`Death`), `midcast.Enfeebling` (`Impact`/`Burn`), `Mana Wall` & `Manawell`/`Elemental Seal` overlays *(22 T7 sets)* |

### Wave 3 — Frontline Tanks & Heavy Melee DD
| Job | Core Status & Modes | Action Routes & Overlays |
|---|---|---|
| **PLD** | `idle`, `engaged` (`Tank`/`Damage`/`Accuracy`), `casting` (`Normal`/`SIRD`), `ws`, `shield` (`Ochain`/`Aegis`/`Srivatsa`/`Duban`) | `precast.FC` (HP-preserving), `midcast.SIRD`, `midcast.Phalanx`/`Flash`/`Cure` (self vs other)/`Reprisal`/`Crusade`, `precast.JA` (Enmity/Sentinel/Rampart/Shield Bash/Chivalry/Fealty/Holy Circle), `Savage Blade`/`Atonement`/`Requiescat` |
| **WAR** | `idle`, `engaged` (`Normal`/`Accuracy`/`Defensive`), `ws`, `weapon` (Greataxe/Sword/Polearm/Club) | `Fencer` single-wield detection, `precast.JA` (`Warcry`/`Berserk`/`Aggressor`/`Blood Rage`/`Tomahawk`/`Provoke`/`Mighty Strikes`), `Upheaval`/`Ukko's Fury`/`Savage Blade`/`Impulse Drive`/`Judgment`, `Restraint`/`Retaliation` overlays |
| **SAM** | `idle`, `engaged` (`Normal`/`Accuracy`/`Defensive`), `ws` | `Hasso`/`Seigan`/`Third Eye` idle/engaged overlays, `Sekkanoki`/`Sengikori`/`Meditate`/`Meikyo Shisui`, `Tachi: Fudo`/`Shoha`/`Kasha`/`Gekko`/`Jinpu` (hybrid elemental) |
| **DRK** | `idle`, `engaged` (`Normal`/`Accuracy`/`Defensive`), `casting`, `ws` | `Last Resort`/`Souleater`/`Scarlet Delirium`/`Dark Seal`/`Nether Void`, `midcast.Drain`/`Aspir`/`Dread Spikes`/`Endark`/`Absorb`, `Torcleaver`/`Resolution`/`Cross Reaper`/`Catastrophe`/`Caladbolg` AM3 |
| **DRG** | `idle` (`Normal`/`Defensive`/`Wyvern`), `engaged`, `ws` | `Jump`/`High Jump`/`Spirit Jump`/`Soul Jump`/`Super Jump`, `Angon`, `Ancient Circle`, `Spirit Link`, Wyvern Healing Breath trigger (`precast` HP/Breath threshold) + `pet_midcast` Breath gear, `Stardiver`/`Camlann's Torment`/`Impulse Drive`/`Savage Blade` |
| **MNK** | `idle`, `engaged` (`Normal`/`Accuracy`/`Defensive`/`SubtleBlow`), `ws` | `Impetus` (Bhikku body overlay), `Footwork` (kick gear overlay), `Chakra`/`Boost`/`Dodge`/`Focus`/`Mantra`/`Chi Blast`, `Victory Smite`/`Howling Fist`/`Tornado Kick`/`Shijin Spiral` |

### Wave 4 — Light Melee, Ranged & Pet Specialists
| Job | Core Status & Modes | Action Routes & Overlays |
|---|---|---|
| **THF** | `idle`, `engaged` (`Normal`/`Accuracy`/`Defensive`), `ws`, `th` (`None`/`Tag`/`Fulltime`) | `Treasure Hunter` tag mode (first hit/action swap then drop), `Sneak Attack`/`Trick Attack` overlays, `Feint`/`Accomplice`/`Collaborator`/`Despoil`/`Flee`, `Rudra's Storm`/`Evisceration`/`Mandalic Stab`/`Savage Blade`/`Aeolian Edge` |
| **DNC** | `idle`, `engaged` (`Normal`/`Accuracy`/`Defensive`/`LowHaste`), `ws` | `Waltz` (Self vs Others received/potency), `Steps`, `Sambas`, `Jigs` (Spectral Jig auto-cancel Sneak), `Climactic`/`Striking`/`Building`/`Ternary Flourish` overlays, `Rudra's Storm`/`Pyrrhic Kleos`/`Evisceration` |
| **NIN** | `idle`, `engaged` (`Haste0`/`Haste15`/`Haste30`/`Haste35`/`HasteCap`/`Defensive`), `casting` (`Normal`/`MagicBurst`), `ws`, `futae` | `Utsusemi` FC + enmity/shadow-cancel helper, `Ninjutsu` Elemental Wheel (+ `Futae`/`Innin`/`Yonin`), `Blade: Shun`/`Hi`/`Ten`/`Metsu`/`Chi`/`To`/`Ei`/`Yu` |
| **RNG** | `idle`, `engaged`, `ranged` (`Normal`/`Accuracy`/`Crit`), `ws` | `precast.RA` (`Flurry0`/`Flurry1`/`Flurry2`), `midcast.RA` (`Double Shot`/`Barrage`/`Aftermath`), `Velocity Shot`/`Sharpshot`/`Scavenge`/`Shadowbind`, `Trueflight`/`Wildfire`/`Last Stand`/`Coronach`/`Jishnu's Radiance`/`Savage Blade`, Rare ammo guard |
| **BST** | `idle` (`Normal`/`Defensive`/`PetDT`), `engaged`, `ws`, `pet_mode` | `Call Beast`/`Bestial Loyalty`, `Reward` (MND/Reward+), `Sic`/`Ready` precast (Ready recast reduction), `pet_midcast` Physical/Multi-hit/Magic/MagicAccuracy Ready moves, `Feral Howl`/`Killer Instinct`, `Decimation`/`Primal Rend`/`Cloudsplitter`/`Mistral Axe` |
| **PUP** | `idle` (`Master`/`Pet`/`Hybrid`/`PetTank`), `engaged` (`Master`/`Pet`/`Hybrid`/`Overdrive`), `ws` | Automaton head/frame & attachment-aware idle/engaged sets, `Deploy`/`Activate`/`Repair`/`Maintenance`, `Maneuver` overlays, `pet_midcast` Automaton WS/Magic/Cure, `Victory Smite`/`Howling Fist`/`Stringing Pummel`/`Shijin Spiral` |

---

## 7. Lane Division & Execution Plan

### Nova (`VN-gearswap`, branch `next/gearswap`)
1. **Sync Core Baseline:** Pull/reconcile framework 1.0.4 startup/eligibility fixes (`bootstrap.lua`, `lifecycle.lua`, `eligibility.lua`) from `next/app` so both lanes share the identical core baseline.
2. **Complete Contract v1.1 / v1.2 Reader & Runtime Features:**
   - `managed_data.lua`: Export `response_version = 2` (`jobs.<JOB>.revision`, `jobs.<JOB>.sets_table`, `jobs.<JOB>.destinations[]`, plus `slots_table` creation span for bases-only definitions, and optional `Controls.lua` edit targets).
   - §4 Runtime: Two-pass startup/reload file consistency reads + `os.clock()` bounded `EACCES` (13) retry; §4 Route & Lock precedence (Weapon Lock + ammo rule, Defense Lock); built-in crisis `buff_change` auto-defense + Doom overlay, Sneak/Utsusemi cancel helpers, Rare ammo guard, and opt-in `gs c ps toggle reactions` (OFF by default).
   - §10 `Apply Now`: Handle `gs c ps apply <nonce> <request_no> <expected_sub> <revision>` and maintain `.live/state.json` heartbeat.
   - §11 `Controls.lua`: Support optional `target_character` (`//send`) actions alongside local `ma`/`ja`/`ws`/`ps.mode` actions.
3. **Roll Out All 22 Jobs (`PlayerSystem/jobs/<JOB>.lua` + `examples/Sets/<JOB>.lua`):**
   - Finish **Wave 1** (`RUN`, `SCH`, `RDM`, `BLU`, and public `SMN`).
   - Proceed through **Wave 2** (`GEO`, `BRD`, `COR`, `WHM`, `BLM`), then **Wave 3**, then **Wave 4**.

### Claude (`VN-app`, branch `next/app`)
1. **Contract v1.2 Update (`docs/GEARSWAP-FRAMEWORK-CONTRACT.md`):**
   - Document the 4 approved extensions: Two-file atomic writes (`Equipment.lua` → `Sets/<JOB>.lua`) + bulk Guide seeding, built-in crisis/cancel/ammo QoL + opt-in item reactions toggle, 1–6 multibox ephemeral UDP ports + multi-session `GameBridge` + `target_character` `//send`, and the 22-job wave rollout.
2. **1-to-6 Multibox Bridge (`VanadielNexus.lua` v1.7.0 + `bridge/udp.py` + `ui/context.py`):**
   - Ephemeral `listen_port` binding per Windower instance + multi-session `GameBridge` table (up to 6 live characters) + Party Roster UI strip (no `CMD|send` relay fallback; see §8 Q8).
3. **Two-File Writer & Bulk Guide Seeding (`framework_writer.py`, `framework_edit.py`, UI):**
   - Upgrade `framework_writer.py` / `framework_edit.py` for ordered two-file transactions (`Equipment.lua` first, `Sets/<JOB>.lua` second) on Nexus-owned profiles only.
   - Build **"Fill GearSwap Set from Guide…"** (single set) and **"Auto-Build Job Sets from My Inventory"** (full job) backed by the T7 Guide catalog (`gear_guides.py` / `gear-guide-t7-candidate.json`) and server-tagged inventory snapshots.
   - Implement Contract v1.2 `Apply Now` (`ps apply` sender + `.live/state.json` monitor), `Controls.lua` G13 editor, and optional Logitech LGS 9.x LCD applet.

---

## 8. Final Contract v1.2 Resolutions (owner Approved 2026-11-22)

Following Nova's v1.2 coordination review and Claude's Contract v1.2 draft open questions (`Q1–Q8`), the owner approved the following exact boundaries:

- **BLM Wave Assignment:** Place **BLM in Wave 2** (`GEO`, `BRD`, `COR`, `WHM`, `BLM`) so all 22 jobs are covered across the four waves (`5 + 5 + 6 + 6`).
- **Q1 — `Equipment.lua` additions-only in two-file edits:** **Approved.** `Equipment.lua` only gains new records (or reuses existing matches) in a two-file transaction, written and verified first through held write handles, with reverse-order restore and paired crash recovery/undo. An intermediate state where `Equipment.lua` holds the new candidate and `Sets/<JOB>.lua` still holds the preimage is explicitly valid if observed by a two-pass Lua startup/reload read. Changing an existing shared record remains its own one-file edit.
- **Q2 — Auto-Build & occupied sets:** **Approved.** Auto-Build fills free destinations by default and leaves occupied destinations unticked unless the player explicitly checks them.
- **Q3 — "Leave unset" for missing guide pieces:** **Approved.** Writes no key (`not_specified`), never `{empty = true}`.
- **Q4 — Rare ammo guard on Ranged WS:** **Approved.** `protected_ammo` (`Hauksbok Arrow`, `Hauksbok Bullet`, `Animikii Bullet`) is blocked on **both** `RA` and ranged Weapon Skills (never fired automatically).
- **Q5 & Q6 — Crisis defense behavior:** **Approved.** Keep the live check in the runbook verifying which incapacitation states permit gear swaps; if no defensive set is declared, do nothing and print a one-time notice in chat per load.
- **Q7 — Typed `follow` command ID for `target_character`:** **Approved.** Add a typed `follow` command ID (`follow <character>`) to the `Controls.lua` / `Hotkeys.lua` allowlist for `target_character` so multiboxers can bind follow safely without raw free-form command strings.
- **Q8 — Addon 1.7.0 heartbeat/goodbye & no `CMD|send` relay fallback:** **Approved.** Addon 1.7.0 binds an ephemeral `listen_port`, sends a ~10 s heartbeat and unload/logout goodbye, and `GameBridge.send_to` sends directly to each character's `listen_port` with no cross-character `CMD|send` relay fallback.
- **Q9 — Nova's 3 runtime items:** **Approved:**
  1. In §7 (`response_version = 2`), export a creation/insertion span on definitions that have `bases` only and no `slots` table yet so the writer can insert `slots = { ... }`.
  2. In §4 (`reactions` toggle), keep the toggle in session state (starts OFF on login/reload/main-job change, preserved across `Apply Now` refreshes) and yield to any observable player-initiated action (`precast` or action command).
  3. In §11 (`target_character`), `@others` excludes the sender, `@all` executes locally on the sender and dispatches to others via `send`, and live eligibility is checked by each receiving character's runtime.
