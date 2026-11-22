# Next cycle (after 2.2.0): status

## Current status — 2026-11-22

Nova owns `next/gearswap`. Claude owns `next/app`. Framework 1.0.10 at `77d23d6` is the latest GearSwap source snapshot for Claude to merge locally. It includes the non-RDM profile reader fix, the Wave 1/2 audit and all 22 public job modules. The [Contract v1.2 handoff](#contract-v12-reader-handoff) has each merge point and the open Controls and live checks.

## Nova review of guide destinations (contract §5)

### Waves 1 and 2

Reviewed app map at `7f062ec` against the current T7 catalog and GearSwap 1.0.10 (`77d23d6`). The LuaJIT reader exported all 22 destination lists from a fictional empty profile. All 215 Wave 1/2 entries resolve to declared destinations and the correct guide job. The semantic pass also checked 31 unmapped catalog groups for these jobs. All ten `refresh-idle` and `dt-idle` rows fit `idle` and `idle.Defensive` respectively. GEO `luopan-durability` fits `idle.PetDT`. Paths below omit the `sets.` prefix.

| Job | Guide ID | Current path | Proposed path | Reason |
| --- | --- | --- | --- | --- |
| SMN | `nexus:smn:flaming-crush` | — | `pet_midcast.Hybrid` | Add. The pet-midcast router explicitly sends Flaming Crush to Hybrid. |
| COR | `nexus:cor:light-shot` | — | `precast.JA.Quick Draw.Accuracy` | Add. Light and Dark Shot explicitly select the shared Accuracy set in default Damage mode when it is present. The guide gear and requirements are identical for both. Use Light Shot as the sole seed for this shared destination. |
| COR | `nexus:cor:dark-shot` | — | Shared Accuracy via Light Shot | Same destination and slot requirements as Light Shot. Keep one seed per destination. |
| COR | `nexus:cor:roll-initial` | `precast.JA.Phantom Roll` | Same path, with Luzaf's Ring confined to `precast.JA.Phantom Roll.Luzaf` | Both initial roll and Double-Up use the base. The guide seed contains Luzaf's Ring in ring1, so an unchanged full seed equips it even with Luzaf Off. Until a compatible slot subset or guide source is available, keep this seed out of Auto-Build or leave the row unmapped for full-set seeding. Preview Compensator as a ranged-weapon change. |
| COR | `nexus:cor:roll-double-up` | — | Shared Phantom Roll via Roll Initial | Identical slot requirements. Double-Up already uses the base and Luzaf routes and skips Crooked Cards. A second map row would compete for the same target. |
| WHM | `nexus:whm:divine-caress` | — | `buff.Divine Caress`, seed hands and back only | Direct buff route for removal spells and Cursna. Ebers Mitts +3 and Mending Cape are the effect pieces. A full overlay would also replace the active Cursna/StatusRemoval set, including its weapon. Defer the full-set row until a compatible sparse seed is available. |
| SCH | `nexus:sch:free-nuke` | `midcast.Elemental.Klimaform` | Same path, seed Klimaform-specific pieces only | Correct trigger for the guide's active Klimaform context. In 1.0.10 this layer applies last when Klimaform is active and overwrites burst hands, legs and ring choices and the Ebullience bonnet if seeded in full. Use the relevant feet as the Klimaform overlay, keep weather gear in the applicable set, and keep the full free-nuke row out of combined Auto-Build until routing or the seed supports that split. |
| SCH | `nexus:sch:magic-burst`, `nexus:sch:ebullience-burst` | `midcast.Elemental.MagicBurst`, `midcast.Elemental.Ebullience` | Same paths, with sparse Ebullience gear for shared usage | Burst route fits. Ebullience is an overlay also applied to free casts, helix and Kaustra and the guide assumes a burst. Use the effect bonnet where the route is shared. Verify Burst + Klimaform with and without Ebullience after the layering fix. |
| BLM | `nexus:blm:free-nuke-mp` | `midcast.Elemental.Spaekona` | Same path for free casts, with a separate burst-MP route or a coat-only burst overlay | Correct free-cast mode. 1.0.10 also reapplies the same path after MagicBurst, so the seeded free-cast head, hands, back and feet replace the burst choices. Keep the full row out of combined Auto-Build until the behavior is addressed. |
| BLM | `nexus:blm:burst-mp` | — | Dedicated burst + Spaekona destination | Leave unmapped in 1.0.10. This guide is a full burst set with the conversion coat. The current Spaekona path is already used by the free cast. |
| RDM | `nexus:rdm:saboteur-mnd` | `midcast.Enfeebling.Saboteur` | Same path, seed the effect hands only | The overlay runs for both MND and INT enfeebles. A full MND seed overwrites the INT cape and the underlying modes. Use Lethargy hands for the shared effect. |
| RDM | `nexus:rdm:saboteur-int` | — | Shared sparse Saboteur overlay, or a future INT-specific path | Preserve INT cape in the base INT set. A full INT row would collide with the MND row or override unrelated modes. |
| BLU | `nexus:blu:physical-chain-efflux` | `midcast.BlueMagic.ChainAffinity` | Dedicated combined route, or sparse per-buff seeds | Guide assumes both buffs. Chain Affinity alone currently triggers the whole set. Efflux has its own overlay and also triggers independently. |
| GEO | `nexus:geo:geocolure` | — | `midcast.Geomancy`, alternative to `nexus:geo:geomancy-skill` | Direct fit for Geo creation, with protective legs and feet. This base is also an Indi fallback. Keep the generic seed as the single default unless the app adds a deliberate choice between guide groups for one destination. |
| GEO | `nexus:geo:enfeebling-int` | — | Dedicated INT enfeebling only if declared | `midcast.Enfeebling.MagicAccuracy` is a casting-mode variant for both stat families. The INT-focused ring choice is specific to the INT checkpoint. |
| COR | `nexus:cor:quick-draw-elemental-window` | — | Dedicated Quick Draw effect mode if added | The guide uses Chasseur feet for the next eligible hit. Weather is a separate route and the guide assumes no day/weather bonus. |
| WHM | `nexus:whm:boost-skill`, `nexus:whm:status-yagrush75` | — | Dedicated Boost skill and weapon-conditional StatusRemoval routes if added | The current Enhancing route favors duration and StatusRemoval is generic. These groups require specific spell or weapon conditions. |

Remaining reviewed omissions have either an existing seed that already represents the shared route, a historical/reference source, or a missing runtime distinction. Examples include BLM Comet and Occult Acumen, BRD Terpander versus Daurdabla on the one Dummy path, GEO defensive Fast Cast and JSE idle alternatives, and RDM Savage Blade, SMN idle/engaged tradeoffs and WHM engaged/WS alternatives tied to wield or subjob. Preserve the one-guide-per-destination rule for Auto-Build. Guide slots that apply on a buff, weapon, day or subjob deserve a readback of the composed set, since declaration tests alone cannot catch overwrite order.

Offline verification with distinct pytest basetemps: GearSwap reader/runtime 126 passed, app guide destinations 4 passed, zero failures or skips. The fixture diff against f3a0a73 is empty.

### Waves 3 and 4

The reviewed VN-app map has 10 job keys. Its remaining 12 job tables are pending Claude's app-side update. The GearSwap 1.0.10 reader already exports their destinations, so the incoming map can be reviewed against this same source snapshot.

The catalog already has 274 groups across these 12 jobs. These are preflight checks for Claude's incoming rows, based on the catalog and 1.0.10 routes.

| Job | Guide ID | Current path | Proposed path | Reason |
| --- | --- | --- | --- | --- |
| WAR | `nexus:war:retaliation-sustained-greataxe`, `nexus:war:retaliation-sustained-fencer` | App rows pending | `engaged.Retaliation` with shared effect pieces | Runs while Retaliation is active. The same overlay serves both weapon styles. Avoid a full seed with either weapon pair. |
| MNK | `nexus:mnk:victory-smite-impetus`, `nexus:mnk:tornado-kick-footwork` | App rows pending | Named WS baseline plus sparse `precast.WS.Impetus` / `precast.WS.Footwork` | Impetus is shared across WS and Footwork across kicks. A full specialized set overwrites other WS and Accuracy choices. |
| THF | `nexus:thf:treasure-tag`, `nexus:thf:sneak-hit`, `nexus:thf:trick-hit` | App rows pending | `utility.TH`, `engaged.Sneak Attack`, `engaged.Trick Attack` | Tag and hit-time contexts differ from precast activation and WS overlays. Check that a full hit-time seed does not clobber a selected engaged mode. |
| PLD | `nexus:pld:cure-self`, `nexus:pld:cure-other`, `nexus:pld:majesty-cure` | App rows pending | `midcast.Cure.Self`, `midcast.Cure.Other`; Majesty shares existing Cure routes | Runtime branches by recipient. An active Majesty-specific map entry needs its own route; `precast.JA.Majesty` is activation. |
| DRK | `nexus:drk:drain-iii-dsnv-scythe`, `nexus:drk:drain-iii-dsnv-greatsword` | App rows pending | `midcast.Drain` plus sparse `midcast.Dark Seal` / `midcast.Nether Void` | Shared overlays apply beyond the full Drain III checkpoint. Weapon alternatives should not become two defaults for the same route. |
| RNG | `nexus:rng:critical-armageddon`, `nexus:rng:critical-gandiva`, `nexus:rng:critical-gastraphetes` | App rows pending | Keep weapon-specific maps pending weapon-specific routes | `midcast.RA.Aftermath` is shared across all detected aftermath tiers and weapons. `midcast.RA.Crit` is a manual mode. Neither represents one exact weapon's AM3. |
| SAM | `nexus:sam:fudo-sekkanoki`, `nexus:sam:fudo-sengikori`, `nexus:sam:third-eye` | App rows pending | `precast.WS.Tachi: Fudo` plus sparse `precast.WS.Sekkanoki` / `precast.WS.Sengikori`; Third Eye status routes for sustained gear | WS buff overlays span several WS. Check Third Eye guide use at status time versus activation before mapping. |
| NIN | `nexus:nin:engaged-innin`, `nexus:nin:engaged-yonin` | App rows pending | Dedicated engaged stance routes if added | Existing `midcast.Ninjutsu.Innin` / `midcast.Ninjutsu.Yonin` are spell-phase paths. Neither equips the guide's sustained engaged gear. |
| DRG | `nexus:drg:restoring-breath` | App rows pending | `pet_midcast.HealingBreath` | Guide rationale specifies breath potency and wyvern HP at pet action. `precast.JA.Restoring Breath` is master activation. |
| BST | `nexus:bst:ready-precast`, `nexus:bst:pet-durability`, `nexus:bst:pet-accuracy` | App rows pending | `precast.Ready`, `idle.PetDT`; physical Ready accuracy pending a route | Manual pet-DT idle and Ready timer routes fit. The catalog's Ready accuracy guide is physical pet accuracy. `pet_midcast.Ready.MagicAccuracy` is a separate family. |
| PUP | `nexus:pup:overdrive-sharpshot`, `nexus:pup:pet-ws`, `nexus:pup:pet-magic` | App rows pending | Manual `engaged.Overdrive` only for the Sharpshot build; `pet_midcast.WS`, `pet_midcast.Magic` | Overdrive mode is selectable and frame overlays can apply after it. Pet WS and nukes have native pet phases. |
| DNC | `nexus:dnc:climactic-rudra` | App rows pending | `precast.WS.Rudra's Storm` plus sparse `precast.WS.Climactic Flourish` | The named WS is the base. The Flourish overlay applies across WS, so a full Rudra seed would overwrite gear on other WS. |

## Nova review of the G13 Controls proposal (contract §11)

**Recommendation for Jason and Claude.** A curated, explicitly pressed local addon action fits optional Controls. Approve it with a single symbolic operation and framework-owned literal commands. A prefix allowlist plus `[;"%c]` filtering is insufficient. Organizer's command handler includes an evaluator under the same prefix as Tidy. Tidy also moves inventory and may send `/heal` according to its settings. Keep Organizer Tidy and GearSwap reload outside the initial allowlist. Reload restarts the runtime that owns the bindings. [Windower Organizer command handler](https://github.com/Windower/Lua/blob/dev/addons/organizer/organizer.lua)

| Command shape | Exact allowed argument | Framework-owned dispatch | Scope |
| --- | --- | --- | --- |
| `{command = "addon", args = {"checkparam.self"}, label = "Check Gear Stats"}` | One string, exactly `checkparam.self` | `lua c checkparam` | Local key press only |

The CheckParam handler reads equipped items and reports the current character's stats. `lua c` addresses the named addon directly. Keep `target_character` absent for this first version, including named targets, `@others` and `@all`. Multibox addon actions can be reviewed if requested with explicit per-operation eligibility and separate recipient validation. [CheckParam source](https://github.com/Windower/Lua/blob/dev/addons/checkparam/checkparam.lua) · [Windower addon commands](https://docs.windower.net/commands/addon/)

- **Runtime.** In `controls.lua`, resolve the operation through a framework-owned registry and dispatch only its literal command on an enabled local key press. Validate again at dispatch. When the host can report the addon unloaded, mark it unavailable and explain on press. An installed folder is evidence for editor discovery only. Reject addon operations in `receive_act` and before the Send path. Preserve normal Controls opt-in, alias ownership and label/press agreement. The editor catalog should use the same operation IDs and require a manifest version or capability that both validates and dispatches them before saving.
- **Data validation.** In `managed_data.lua`, allow the command only for `Controls.lua` in this version. Require a dense array of exactly one nonempty string, retain `[;"%c]` rejection, require the exact operation ID, reject any `target_character`, and include file/page/key in the diagnostic. Keep `Hotkeys.lua` rejecting `addon`. It shares typed-argument validation with Controls, but the 1.0.10 public runtime has no keyboard-addon dispatch path. Keep the registry with the trusted reader and pass its lookup to the Controls controller from bootstrap so the app worker and runtime use the same entries. The shared two-argument game-target rule applies only to game actions.
- **Tests.** Verify native reader acceptance, rejection of unknown operations, wrong arity, sparse or keyed arguments, wrong types, unsafe bytes, raw prefixes, free-form subcommands and every remote target. Verify `Hotkeys.lua` rejects the command, and that one enabled local G-key press produces the single literal dispatch. Cover disabled Controls, known-unloaded addon, remote entry bypass, incoming `ps act addon`, compatibility with older frameworks, ownership cleanup, and existing local/Send actions. Run precedence and label/dispatch assertions per page after refresh and subjob changes.

### Controls editor write scope

| Editor scope | Literal source path | Effect in 1.0.10 |
| --- | --- | --- |
| Shared | `shared.<M>[key]` | Applies wherever the pairing and main-job entries are absent. Preview both kinds of override. |
| Main (all subjobs) | `jobs.<MAIN>.all.<M>[key]` | Wins over Shared. Existing subjob entries still win, including tombstones and unavailable actions. Preview the affected pairings. Contract D6 allows an explicit “also clear N overrides” operation. |
| Main + Sub | `jobs.<MAIN>.subjobs.<SUB>.<M>[key]` | Wins for that exact pair. A missing page/key inherits for that key only. |

`controls.lua` resolves one entry per page/key in Sub → Main → Shared order. An unavailable entry stays selected and a `{remove = true}` entry stops lookup and leaves the runtime slot empty. “Clear entry” removes only the selected entry and reveals the next applicable entry. “Block inherited” writes exactly `{remove = true}` at Main or Main+Sub, with no arguments, label, or target. The reader also accepts a Shared tombstone, but Shared has no lower scope to block. The editor should derive “Disabled here” from source provenance because live labels omit tombstones. Reader projection uses `pages.<M>.keys[key]` for AST spans. Serialize the literal paths above.

Ready for Vesper's design update and Jason's decision. Claude can amend the contract after approval.

### Private BST, BLU, NIN and COR fit check

Compared the staged profiles under `VanadielNexus/staging/gearswap/job-lua` with `gearswap/PlayerSystem/jobs` in 1.0.10. These are standalone profiles: `Nova-JobProfile.lua` or the character entry defines the GearSwap and keyboard callbacks, while `core/bootstrap.lua` owns those same callbacks in PlayerSystem. Treat migration as a new managed profile with literal gear and supported Controls. Running both entry points would give the last loader ownership of callbacks and can create G13 alias conflicts.

| Job | Public 1.0.10 fit | Private behavior and reason |
| --- | --- | --- |
| BST | Engaged modes including Hybrid and Pet Survival, per-pairing Wield, Ready precast and pet action families, vanilla job-ability gear, and status restore. | Owned weapon/jug choices, the ten-favorite pet cycle and named Fatso, dynamic Ready keys, and delayed summon commands depend on the character's inventory, active pet and private action timing. |
| BLU | Physical and magical families, accuracy and skill sets, healing/buffs, and Chain Affinity, Burst Affinity, Efflux and Diffusion overlays. | Learned-and-set-spell Dual Wield selection, exact Tizona/Colada copy, and personalized actions and keys depend on Jason's observed spell set and gear. The independent Magic Burst mode is undecided. |
| NIN | Manual tank, supported haste modes, elemental/enfeebling/enhancing and Utsusemi tiers, with Futae/Innin/Yonin routes. Public cancellation is the native requested-cast path. | The contextual shadow choice and elemental selector/cast wheel are private actions. The staged legacy timed Cancel-addon handler should retire from the active profile when the public entry takes over. Preserve the legacy file as staging evidence. |
| COR | Separate melee/ranged, Flurry, Triple Shot, roll and Quick Draw routes and protected-ammo checks for ranged actions. | The eight-roll selector and separate Apply and Double-Up, element wheel and explicit shots, personal ammo/card preflight, and the exact owned weapon/ammo setup depend on Jason's choices and supply. The public guard does not provide those private shot workflows. |

Source fit reviewed offline. The existing staged validator passed Lua 5.1 syntax for all five Lua files and mocked initialization, actions and unload for BST/WAR, BLU/WAR, NIN/WAR and COR/NIN. It uses installed dependency files as read-only inputs and does not exercise PlayerSystem integration. The optional Lua migration is deferred. An offline port needs a single callback owner and a separate private location for the action logic, with a mock-host rehearsal for each pairing before any install.

## Historical snapshot — 2026-11-18

Jason directs the work across agents. The lane assignments below are current working contacts, not a required reconciliation or approval hierarchy.

- `VN-app`, `next/app`: Claude's integrated app/runtime copy, HEAD `e429f79`. B0 completed at `2588c0e` on 2026-11-11, merging `next/gearswap` `1581eae` with Jason's approval.
- `VN-gearswap`, `next/gearswap`: HEAD `1581eae`. The three local 2026-11-10 documentation edits have been preserved and updated. App-side framework 1.0.1/1.0.2 code has not been imported into this checkout.
- Contract v1.1 is approved. Its final §4/§5 I/O wording was committed 2026-11-17 as `e429f79`; use `C:/Users/Jason/Games/VN-app/docs/GEARSWAP-FRAMEWORK-CONTRACT.md` as the current reference.
- Framework 1.0.2 (`bb4362f`) is already installed in Windower, matching the app payload. [Nova's review](FRAMEWORK-1.0.2-REVIEW.md): accept with notes; no blocker found in the eligibility changes for S1.1 onward. Focused offline tests: 171 passed, 0 failed, 0 skipped; additional scratch probes: 12 passed, 0 failed, 0 skipped.
- Joint Slice 1 live acceptance remains open. Jason and Claude resume at S1.1, one check at a time. The original 2026-11-11 attempt stopped at S1.1 because Windower lacked `ffi`; offline review does not establish live acceptance.
- Phase 2 remains gated on Slice 1. Approved §4 retry/two-pass reads and §10 live refresh are follow-up implementation, not features supplied by 1.0.2. Controls/G13/LCD retain their separate acceptance scope.
- Keep the staged SMN prototype and its old eligibility tests unchanged as historical, inactive evidence. They are not the packaged framework's current policy.

## Next actions

- Jason can pass `FRAMEWORK-1.0.2-REVIEW.md` to Claude before the live check.
- Jason and Claude run and record the Slice 1 observations. No reinstall, reload, live test, build or release was performed in this review.
- Commit these documentation updates only on Jason's OK. Nothing is committed in this review.

## Historical baseline and 2026-11-10 notes — superseded status

The original lane notes follow intact to retain context. Their unchecked planning boxes, B0 approval request, v1.1 draft status and idle app-lane description describe the earlier snapshot; the current section above supersedes them.


Shared status for the two lanes. Each lane updates its own section. Claude reconciles at integration.
Jason is final authority. Nothing is merged to `main`, pushed or released without his explicit word.

## Lanes

| Lane | Agent | Worktree | Branch | Owns |
|---|---|---|---|---|
| App | Claude (integrator) | `C:\Users\Jason\Games\VN-app` | `next/app` | `vanadiel_nexus/`, `tests/`, app docs |
| GearSwap framework | Nova | `C:\Users\Jason\Games\VN-gearswap` | `next/gearswap` | `gearswap/`, framework docs |

- Main checkout `C:\Users\Jason\Games\VanadielNexus` is Jason's live build. Neither lane works there.
- Shared files: `docs/GEARSWAP-FRAMEWORK-CONTRACT.md` (Jason approves; changes need his OK) and this file.
- Run pytest with `--basetemp` pointing at your own scratch folder so the lanes don't collide.

## Baseline (2026-11-08)

- Both branches start at `63aeeda` (v2.2.0 + the next-cycle feedback doc). Local `main` = `63aeeda`, 1 docs
  commit ahead of `origin/main` (not pushed).
- Cleaned up: `VN-release` worktree and `release/2.2.0` branch removed; their content shipped in v2.2.0.
- Waiting on Nova: decisions about untracked `docs/t7-joint/` and `docs/vanadiel_world_map.html` in the
  main checkout, plus `vanadiel_nexus/resources/Mote_Nexus_Hook.lua` (in the repo, not in the build).

## Steps

1. [ ] Nova's answers on fresh vs. build, Mote vs. own core (relayed to Claude)
2. [ ] `/office-hours` for the whole cycle (Jason + Claude, using Nova's input)
3. [ ] `docs/GEARSWAP-FRAMEWORK-CONTRACT.md` drafted and approved by Jason
4. [ ] Plans: `docs/NEXT-APP-PLAN.md` (Claude), `docs/GEARSWAP-FRAMEWORK-PLAN.md` (Nova)
5. [ ] Build on each lane, then `/review`
6. [ ] Integration (Claude): merge preview, full tests, Jason tests, then merge on his word

## Contract v1.2 reader handoff

### Nova lane takeover (2026-11-22)

- **Step 1, Framework 1.0.7: `aade70c`.** Claude can merge this local commit before live testing. The plain Windows reader now allows the exact 22 supported job filenames and `Controls.lua`. A real `windows.new` regression reads WHM bytes from disk. The staged FFI reader is an SMN-only prototype called by `staging/gearswap/PlayerSystem/integrations/prepare_host.lua` and is excluded from packaging.
- The isolated offline GearSwap run passed 345 tests, with zero failures or skips. Including the machine-specific `tests/test_gearswap_real_files.py` yielded 350 passes and 3 failures: two old RDM/Mote expectations and a 50 ms Sets-page timing assertion. The legacy suite reads installed profiles. The default post-commit hook also rebuilt the checkout-local executable. Subsequent source commits bypass that hook.

### Step 2, independent Wave 1/2 and Controls review

Framework 1.0.8 source snapshot: `3296995`. Isolated offline suite: 347 passed, zero failures or skips.

- Checked §4 precedence from the route through modes, overlays, Defense Lock, crisis, Doom, Weapon Lock and native disables. Fixed a precast ammo-guard miss when the ranged midcast mode selected protected ammo. Native 0x0F1 cancellation now warns once when the API is absent or injection fails, with the Ni-to-San case left manual.
- Corrected Windower buff IDs for BLU Chain Affinity, Efflux, Burst Affinity and Diffusion, BRD Nightingale, Troubadour and Marcato, and BLM Manawell and Elemental Seal. COR now has a declared Crooked Cards overlay on the next Phantom Roll. Fold and Snake Eye have their own precast paths. [Windower buff resources](https://github.com/Windower/Resources/blob/master/resources_data/buffs.lua)
- Reviewed §7 route family values: status, action, ws, weapon_set and utility; SMN Blood Pact paths use the final pet family. Checked §11 literal validation and typed dispatch for character names, @others and @all. Fixed an ability-list membership false positive, adjacent quoted-argument acceptance and the local half of @all running when Send is known to be unloaded.
- **Controls live gap.** The previous fallback assumed binding ownership without inspection and unbound third-party replacements on cleanup. Acquisition now requires a current-value reader and verifies the value after each write. The generated stock Windower entry has no verified ownership reader, so it stays off. There is also no verified stock Send loaded-state query; the injected host tests both cases, and upstream Send supports @others. The supported installed build and the missing-addon diagnostic still need a live check or a host capability. [Upstream Windower Send](https://github.com/Windower/Lua/blob/dev/addons/send/send.lua)
- No autonomous action starts were found in Wave 1/2 jobs. RUN rune and SCH stratagem actions are explicit player commands. The opt-in item-reaction scheduler is the sole automatic action source; refresh self-commands synchronize application only.
- **Private profile fit.** BLU spell families and the Affinity/Efflux/Diffusion routes have public counterparts. Private Blue Magic trait-driven weapon selection, F-key/G13 layout and a separate undecided Magic Burst mode stay outside this public pass. COR has melee/ranged and QD/roll set routes, including named WS and safe-ammo protection. Its private eight-roll selector, explicit Apply/Double-Up/element buttons and personal starter weapons and ammo remain private. Wave 4 will use BST's Ready families and return gear and NIN's manual tank/burst/ninjutsu routes; jug selection, delayed summon chains and private contextual action controls stay in the staged profiles.

### Step 3, Wave 3 frontline jobs

- Framework 1.0.9 source snapshot: `94ea5fd`. Claude can merge this local commit from `next/gearswap`.
- PLD, WAR, SAM, DRK, DRG and MNK have maintained destination registries and empty literal starter files. The 359-test isolated offline run passed with zero failures or skips. The DRG revision is pinned against its real module and starter bytes.
- The support checks cover PLD Cure target/SIRD and shield routing, WAR Fencer with supported one-handed skills, SAM stance and hybrid WS weather gear, DRK Dark Magic and Caladbolg aftermath, DRG wyvern timing, and MNK buff overlays. PLD shield and WAR weapon-style overlays use declared profile sets. DRG Healing Breath is gear routing on a player's cast and the wyvern's native pet callback. The trigger gear thresholds (50% mage and 33% hybrid) still need live confirmation.
- Pet midcast gear now survives the master's concurrent aftercast and returns on the native pet aftercast. No added module dispatches an action.

### Step 4, Wave 4 specialists

- Framework 1.0.10 source snapshot: `77d23d6`. Claude can merge this commit to bring in both waves and the earlier fixes. It brings the maintained roster to 22 jobs. THF, DNC, NIN, RNG, BST and PUP have declared destinations and empty starters. The full isolated offline GearSwap suite passed 372 tests, with zero failures or skips. BST has a pinned revision against the stock module and starter. A NIN startup regression uses the actual binary Windows reader through bootstrap. All seven CRLF fixtures are byte-exact against `582e76f`.
- THF Tag mode uses player action results to keep Treasure Hunter gear through misses and drop it after a confirmed hit or effect on that target. It tracks targets separately and clears on defeat or zone change. Normal engaged sets should specify slots used by the Treasure Hunter overlay so the return can replace those pieces. The observer schedules a GearSwap status equip, with no game action command. THF callback ordering still needs a live check.
- DNC and NIN route requested actions through the shared native cancel helper. Ni-to-San remains manual. RNG uses the shared rare-ammo guard for ranged attacks and ranged WS. COR and RNG's Flurry identification uses Windower's tier-specific buff IDs. [Windower resource data](https://github.com/Windower/Resources/blob/master/resources_data/spells.lua)
- BST carries over Hybrid, Damage, Accuracy, Defensive and Pet Survival with separate /DNC and /NIN Wield memories. Separate Bestial Loyalty and Call Beast gear paths, Reward, Ready delay, and Physical, MultiHit, Magic, MagicAccuracy, PhysicalDebuff and Support pet paths are public. Favorite jugs, named Fatso selection and delayed summon actions remain private.
- NIN carries over manual tank/casting choices, declared elemental and tier-specific Utsusemi routes and the Futae/Innin/Yonin overlays. Haste tiers are selectable modes. Contextual Utsusemi selection, the separate elemental selection/cast controls and staged personal gear stay private. PUP reads the active automaton's native head, frame and attachments, with declared overlays for supported attachments and maneuvers, and uses native pet WS, magic and Cure phases. [Windower GearSwap pet state](https://github.com/Windower/Lua/blob/dev/addons/GearSwap/refresh.lua)
- No Wave 3 or Wave 4 module starts a game action. Publishing, packaging, in-game test and reload are outside this handoff. Claude owns app integration.

#### Vesper's historical handoff

- **Wave 1 + Framework `1.0.6` snapshot commit (`next/gearswap`):** `d67a56e` (`83baff7` docs hash note; offline suite: `257 passed`, 0 failures, 0 skips).
- **Wave 2 (`GEO`, `BRD`, `COR`, `WHM`, `BLM`) commit (`next/gearswap`):** `9ca27fe` — 10 jobs live across Wave 1 + Wave 2 (`RDM`, `RUN`, `SCH`, `BLU`, `SMN`, `GEO`, `BRD`, `COR`, `WHM`, `BLM`), empty starter sets in `gearswap/examples/Sets/<JOB>.lua`, `test_v2_pinned_per_job_revisions` verified against real `jobs/WHM.lua`, offline suite: `262 passed`, 0 failures, 0 skips. All Wave 2 special behaviors (BRD Dummy vs Potency songs, COR Phantom Roll/Quick Draw/Flurry routing) are pure gear routing with zero autonomous action dispatch.
- **§11 Controls & G13 module commit (`next/gearswap`):** `4028504` (`gearswap/PlayerSystem/modules/controls.lua`; offline suite: `267 passed`, 0 failures, 0 skips):
  - Opt-in via `Settings.lua` `controls = true` / `{enabled = true}` or `gs c ps controls <on|off|toggle>` / `ps toggle controls` (starts OFF by default; current page `M1`/`M2`/`M3` held in session across `Apply Now` and `sub_job_change`).
  - Owns 3 M-page chords (`!^~f1`..`!^~f3` → `gs c ps page M1..M3`) and 66 G-key aliases (`g13_m1g1`..`g13_m3g22` → `gs c ps key M<m> <n>`) with reverse-order rollback on conflict and ownership verification on unload (preserving third-party replacements).
  - Resolves single table (`subjobs.<SUB>` → `all` → `shared`; `{remove = true}` and unavailable actions stop lookup), checks live eligibility against `gearswap.res` + `windower.ffxi` (`get_spells`/`get_abilities`/`get_items`) + active job modes/weapons/commands, and publishes `controls = {page, labels}` to `.live/state.json` atomically on ready, page switch, `sub_job_change`, and `Apply Now`.
  - **Contract notes for §11:**
    - `Settings.lua` schema adds `controls` (`boolean` or `{enabled = boolean}`, default `false`). `Controls.lua` / `Hotkeys.lua` `action_arity` includes `follow`, `ps.scholar`, `run.rune.{use,select,apply}`, and both validators enforce `[;"%c]` rejection on string args alongside `target_character` validation.
    - Remote `target_character` actions (`"Name"`, `@others`, `@all`) for `ma`/`ja`/`ws`/`item`/`pet`/`follow` dispatch `send <target> gs c ps act <command> "<arg1>" ...` (and `send <target> gs c ps ...` for framework commands) so each receiving character's own `PlayerSystem` runtime runs full syntax validation and live eligibility checks before running `input /...` or notifying chat. `@all` executes locally on the sender (checking sender eligibility) and sends `@others` (never reaching the sender twice).
    - Because stock Windower 4 does not expose a native Lua loaded-addon query API, `controls.lua` checks `services.send_loaded` or `windower.addon_loaded('send')` / `windower.get_addons().send` when supplied and otherwise issues `send ...` directly (refusing with a chat notice whenever `Send` is reported unloaded).
    - Updated `gearswap/PlayerSystem/manifest.lua` covers all 20 maintained files (`9` core + `10` jobs + `1` module).
- The Lua worker returns `response_version = 2` for successes and diagnostics. Existing `catalog`, `jobs.<JOB>.layers[]`, `definition_ids[]`, and v1 slot/provenance fields retain their shapes. The app adapter should accept 1 and 2 during integration, read optional `Controls.lua` into the raw source buffers, and add `destinations`, `canonical_path`, `protected_ammo` and `args` to its declared array keys. G-key maps remain JSON objects keyed by key number.
- **`§7` v1.2 field confirmation (all present and tested in `managed_data.lua` / `reader_v2.json`):**
  - `jobs.<JOB>.revision`: per-job `ps-rev-1:<sha256>` over sorted `Controls.lua`, `Equipment.lua`, `Hotkeys.lua`, `Profile.lua`, `Sets/<JOB>.lua`, `Settings.lua`.
  - `jobs.<JOB>.sets_table` and `equipment.items_table` (also mirrored at `catalog.items_table`): AST insertion targets for new definitions and new `Equipment.lua` records.
  - `jobs.<JOB>.destinations[]`: each entry carries `path`, `family`, optional `variant`, and — whenever occupied, including via an alias — carries canonical `definition_id` and `canonical_path`. Named weapon sets use `family = 'weapon_set'`; `utility.Doom` and `utility.TH` use `family = 'utility'`.
  - **Contract note for §7 (`pet` family is final):** `SMN` `pet_midcast.*` destinations declare `family = 'pet'` (`Pet` / Blood Pact routes; `precast.BP` and `precast.FC.Summoning` keep `'action'`). This `family = 'pet'` value is final for `SMN` and later pet jobs so Contract §7 can list `'pet'` alongside `'status'`, `'action'`, `'ws'`, `'weapon_set'`, and `'utility'`.
  - Read-only `protections`: exported per job at `jobs.<JOB>.protections` and at root `protections` (`crisis_defense`, `doom_hold`, `buff_cancel`, `ammo_guard`, and `protected_ammo`).
  - Bases-only `slots` creation span: when a definition has `bases` and no `slots` table, `edit_targets.<ID>.slots_table` is `nil`, `edit_targets.<ID>.slots_table_create` supplies the insertion target inside that definition's table, and `edit_targets.<ID>.bases_span` covers the deletable `bases` entry (with separator if present). Apply multiple splices in reverse offset order.
- Optional `controls` exposes `root_table`, `jobs_table`, `shared` and `jobs.<MAIN>.{all,subjobs}`. Each scope has its insertion target `table`, and `pages.<M>.{table,keys}`; a key has `action`, `value_span` and `entry_span`. Main job entries also supply `table` and `subjobs_table`. Absent table targets indicate the editor should create that entry in the nearest existing parent.
- `gearswap/tests/fixtures/reader_v2.json` contains Base64 source buffers (preserving BOM/CRLF), four pinned digest results across RDM and WHM with Controls present and absent, and the free, canonical-alias, and bases-only duplication cases. WHM was fixture data with injected RDM options before Wave 2.
- The `1.0.6` Lua candidate uses the same digest at startup and on Apply Now. Live state uses short job names in `main` and `sub`, numeric server ID, Unix-second `heartbeat_at` and `updated_at`, and a two-second heartbeat. A closed record gets `heartbeat_at = 0` only when its nonce is still owned. A retry reads the same named file set, with activation reserved for a GearSwap callback.
- **Buff cancellation (§4, Jason decision 2026-11-22):** Keeps Windower's native outgoing `0x0F1` packet injection (`windower.packets.inject_outgoing(0x0F1, ...)`) directly from `core/routing.lua` with zero external `Cancel` addon dependency, warns once per load when packet injection is unavailable, and is completely disabled when `protections.buff_cancel = false`.
- **Wave 1 (`RDM`, `RUN`, `SCH`, `BLU`, `SMN`) specifics:** Modes, locks, crisis/Doom overlays, ranged ammo protection, and opt-in item reactions run across all 5 Wave 1 job modules, with empty starter files in `gearswap/examples/Sets/<JOB>.lua` and SHA-256 digests updated across all 14 maintained files in `gearswap/PlayerSystem/manifest.lua`. `core/bootstrap.lua` dynamically loads `jobs/<JOB>.lua`, merges `job.options.mode_order`/`mode_defaults` in `core/routing.lua`, and handles two-phase SMN Blood Pacts (`precast.BP` -> `pet_midcast.*` -> `pet_aftercast` status restore). `RUN` exposes `run.rune.{use,select,apply}` and `SCH` exposes `ps.scholar` (reporting missing Arts cleanly without silent Arts switching). Controls binding and remote dispatch are separate from the reader projection.

## App lane (Claude)

- Idle: waiting for Nova's input and office-hours.

## GearSwap lane (Nova)

- Planning docs committed on `next/gearswap` at `e2125c6`. Jason approved the [spec](GEARSWAP-FRAMEWORK-SPEC.md) on 2026-11-08. The [engineering plan](GEARSWAP-FRAMEWORK-PLAN.md) records the separate bootstrap and lifecycle decision. The contract baseline is `next/app` `b03f845`.
- The public RDM Slice 1 runtime is in `gearswap/`. It applies `precast.FC`, `midcast.Cure`, and the sparse `midcast.Cure.LightDayWeather` overlay, then restores the current idle or engaged set after completion or interruption. `gs c ps status` shows the last selected paths. `gs c ps help` lists the commands available in Slice 1.
- §7 public additions in `managed_data.lua` are `read_profile` (response v1), `profile` and `manifest` (strict validators), and `path_index` (typed paths and aliases to definition IDs). Response v1 exports `jobs.<JOB>.layers[]` with ordered definition IDs for each declared layered action. The [interface note for Claude](GEARSWAP-SLICE1-INTERFACE.md) records the shape, merge rules, `bootstrap.install`, §5 AST targets, and the fictional `rdm_slice1` layout.
- Isolated Windows LuaJIT verification passed 46 Slice 1 tests and 169 staged GearSwap regressions with 0 failures and 0 skips. The runtime harness exercised a generated entry and the native Windows file reader against a temporary profile. The reader tests verify the layered Cure loadout, alias and missing-path resolution, and canonical Ring 1 replacement.
- Claude accepted §§2, 5 and 7 subject to the layered action export for Apply, now implemented. Jason's disposable-profile Windower check and the two staged app swaps plus one verified edit are the joint acceptance gate before Phase 2. G13 remains a Phase 2 Should. Private automation and optional RUN rune renewal remain deferred.
- 2026-11-10: Claude and Nova completed the read-only review, and Jason accepted D1–D12. The [spec addendum](GEARSWAP-FRAMEWORK-SPEC.md#player-controls-and-nexus-editing-addendum) records those decisions. Claude's v1.1 draft is in `VN-app`. The [Lua proposal and draft readback](GEARSWAP-FRAMEWORK-PLAN.md#contract-v11-proposal-for-claude) record the remaining points to resolve before Jason's approval.
- Pre-live verification on Windows passed 215 Lua/staged tests at `1581eae` and 30 app writer tests at `71dcd3e`, with zero failures or skips. The separate fictional-profile rehearsal verified the AST edit, held-handle writer and native Lua readback together. The [one-at-a-time Slice 1 handoff](GEARSWAP-FRAMEWORK-PLAN.md#slice-1-handoff-for-claudes-live-session) records offline evidence and the ordered checks for Jason and Claude.
- Claude's offline app integration is the next dependency for joint Slice 1. The B0 merge into `next/app` requires Jason's approval under the app plan. Phase 2 implementation waits for Slice 1 and approved v1.1.

## Waiting on Jason

- Approve the B0 integration into `next/app` when Claude is ready to wire the real fixture and framework into the app.
- Run joint Slice 1 acceptance with Claude one check at a time once the disposable-profile app path is ready. Approve the v1.1 contract after Claude resolves the draft review points.
