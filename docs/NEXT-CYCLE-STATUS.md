# Next cycle (after 2.2.0): status

## Current status — 2026-11-23

Nova owns `next/gearswap`. Claude owns `next/app`. [Framework 1.0.14](#framework-1014-player-owned-g13-keys) is the latest GearSwap handoff for Claude. Framework 1.0.10 at `77d23d6` remains the baseline for the guide-map review and includes all 22 public job modules. The [Contract v1.2 handoff](#contract-v12-reader-handoff) has each merge point and the open Controls and live checks.

## Framework 1.0.14 player-owned G13 keys

The owner chose Option 1 in `NOVA-20261123-02`. On the stock Nexus GearSwap entry, enable Controls in the profile or with `//gs c ps controls on`. The player manages the physical mappings. PlayerSystem handles `gs c ps key` and `gs c ps page` and sends zero Windower bind or alias changes at startup, on toggles, on refresh, and on unload.

Review your existing key setup and use these targets on the mappings you choose to point at PlayerSystem.

| Page | Existing Windower chord | Page command | Alias names | Alias command |
| --- | --- | --- | --- | --- |
| M1 | `!^~f1` | `gs c ps page M1` | `g13_m1g1` through `g13_m1g22` | `gs c ps key M1 <key>` |
| M2 | `!^~f2` | `gs c ps page M2` | `g13_m2g1` through `g13_m2g22` | `gs c ps key M2 <key>` |
| M3 | `!^~f3` | `gs c ps page M3` | `g13_m3g1` through `g13_m3g22` | `gs c ps key M3 <key>` |

Replace `<key>` with the alias's G-key number from 1 through 22. For example, `g13_m2g15` runs `gs c ps key M2 15`. Controls starts off unless enabled in the profile. The current Nexus job entry supports both ways to enable it.

Claude's app integration includes the trusted 1.0.14 manifest, 1.0.13 as a recognized update source, and the player-owned mapping language in §11. Physical G13 and in-game acceptance remain pending.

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

### Applied Wave 1 and 2 corrections

Rechecked the map committed at `24b5e4e` in the `next/app` snapshot at `71610c5` against the 1.0.10 job routes and the T7 candidate catalog. App tests covered all 392 rows across 22 jobs, including destination declarations, same-job guide ownership, uniqueness, slot validation, and sparse and unticked proposals. All six guide-map tests passed.

| Job / guide | Review |
| --- | --- |
| SMN `flaming-crush` | Confirm `pet_midcast.Hybrid`. The pet-action router sends Flaming Crush there. |
| COR `light-shot` | Confirm `precast.JA.Quick Draw.Accuracy` as the single seed shared by Light and Dark Shot. The router uses it for both in default Damage mode when available. |
| WHM `divine-caress` | Confirm `buff.Divine Caress` with hands and back only. Preserve the underlying StatusRemoval and Cursna sets. |
| RDM `saboteur-mnd` | Confirm hands only in `midcast.Enfeebling.Saboteur`. The shared overlay leaves the selected INT or MND base cape intact. |
| SCH `ebullience-burst` and `free-nuke` | Confirm head-only Ebullience, and feet-only Klimaform unticked. Klimaform applies last and can still replace the burst feet when the player opts in. |
| COR `roll-initial` | Confirm unticked and omit ring1 to keep Luzaf's Ring in its own overlay. Also omit main, sub and range from ordinary seeding. The current literal Compensator range entry can switch the weapon during a roll. |
| BLM `free-nuke-mp` | Confirm unticked. Spaekona reapplies after Magic Burst in 1.0.10, so selecting the full set can replace burst pieces. Keep `burst-mp` unmapped while it shares that destination. |
| BLU `physical-chain-efflux` | Confirm unticked. Chain Affinity alone triggers the path, while the source assumes both buffs. |
| Conditional and shared rows | Confirm the prior “if added” rows stay unmapped. Keep one seed per destination for Light/Dark Shot, Phantom Roll/Double-Up, and the shared Saboteur overlay. |

### Wave 3 and 4 map review

The new job tables contain 174 mapped rows. Paths below omit the `sets.` prefix. The weapon-slot policy below applies to the confirmed routes as well.

| Job | Rows | Disposition and runtime reasoning |
| --- | ---: | --- |
| PLD | 20 | Confirm combat refresh as `idle`, the engaged modes, generic Fast Cast, enmity JA fallback, dedicated JA/WS paths and the recipient-specific `midcast.Cure.Self` / `Other` paths. Named JA sets win over the enmity fallback. SIRD mode layers `midcast.SIRD` after specific spells, including Cure, so a full SIRD seed can replace the recipient gear. Keep Majesty Cure and town refresh unmapped. |
| WAR | 10 | Keep Greataxe as the source for shared idle, engaged, FC and Provoke. Preserve named Upheaval and Savage Blade. The Fencer WS layer is conditioned on the equipped main/sub and follows the named WS. `engaged.Retaliation` hands/feet only preserve the underlying weapon-style gear. Leave the Fencer twins unmapped for shared destinations. |
| SAM | 14 | Keep Masamune as the source for shared status paths and leave the Dojikiri alternatives out. The named Fudo, Accuracy and other WS paths fit. Keep Sekkanoki hands and Sengikori feet as shared overlays. Third Eye's guide assumes Seigan defense while the status paths apply under Third Eye alone. Leave the full guide unmapped. |
| DRK | 15 | Confirm Scythe baselines, the named WS and dark-magic paths, and the head-only `midcast.Dark Seal` overlay. Recommend a sparse feet-only `last-resort-scythe` seed for `precast.JA.Last Resort`. The catalog explicitly describes activation and the command routes by JA name. Confirm the gear effect's timing before relying on precast alone. Leave the Greatsword twin and the sustained `engaged.Last Resort` overlay unmapped. Both Drain III twins have the same Heathen legs as the base Drain Recovery set, and the guide treats Nether Void activation separately. Leave Nether Void unmapped until it has a distinct effect source. |
| DRG | 13 | Confirm the named jump, Call Wyvern and Spirit Link precasts. `restoring-breath` fits `pet_midcast.HealingBreath` for the wyvern action. Its gear is separate from the master's JA activation. The status and two WS rows fit. |
| MNK | 16 | Confirm the Subtle Blow engaged mode, the neutral WS and the named precasts. Impetus body and Footwork feet fit the engaged and WS overlays. The Tornado Kick neck difference stays with named kick gear. The Footwork WS overlay is gated to kicks. |
| THF | 13 | Confirm `utility.TH` for the hit-confirmed Tag and Fulltime modes, and the ammo/hands and ammo/body/hands Sneak and Trick Attack WS overlays. The shared WS overlays can apply to Evisceration and Aeolian Edge as well as Rudra's Storm. The full hit-time rows should stay unticked because they overwrite engaged-mode slots for the next eligible hit. |
| DNC | 13 | Confirm neutral Rudra's Storm and Pyrrhic Kleos, the Waltz/Step/Samba/Jig and Flourish activation paths, and the shared Climactic Flourish WS overlay. The ammo, body, back and legs are the four distinct critical-oriented choices versus neutral Rudra. They apply across WS whenever the buff is active. |
| NIN | 18 | Confirm Utsusemi precast/midcast, elemental modes, enfeebling/enhancing families and Futae hands only. The elemental Futae overlay also respects its Off mode. Keep engaged Innin and Yonin unmapped because the public stance paths are for Ninjutsu midcast. |
| RNG | 18 | Confirm melee/status, Flurry-tier preshot, ranged base/Accuracy, Double Shot and Barrage, and named WS destinations. Keep the weapon-specific AM3 guide groups unmapped. The shared Aftermath layer triggers at any detected tier and lacks a weapon gate. Keep the equipped ranged weapon and match ammo to its family when previewing seeds. |
| BST | 12 | Confirm Ready timer precast, independent Physical/MultiHit/Magic pet-action routes, and manual `idle.PetDT`. Keep the physical pet-accuracy guide unmapped because the runtime MagicAccuracy variant serves a different effect. Wield picks a pairing-specific engaged overlay. |
| PUP | 12 | Confirm master, Pet, Hybrid, PetTank and defensive routes, Maneuver precast and pet WS/magic. Keep Overdrive Sharpshot unticked. Overdrive is a manual engaged mode with no Sharpshot gate, and pet head/frame, attachment and maneuver gear can layer over it. Leave automaton refresh and engaged accuracy unmapped because their dedicated destinations are absent. |

### Weapon slots in guide seeding

GearSwap 1.0.10 layers every non-omitted seeded slot for both action and status routes. The selected Weapon Set overlays status restores and applies on deliberate selection. It does not protect action phases. Wield selects a BST engaged set, and WAR Weapon and PLD Shield select job-specific overlays. None of those selectors is a lock. Weapon Lock starts off, filters main, sub and range when on, and filters ammo only if the selected Weapon Set defines ammo. Deliberate Weapon Set changes can override the lock. Native GearSwap disables and the ranged protected-ammo guard are separate.

For Claude's app-side follow-up, exclude `main`, `sub` and `range` by default in both Fill from Guide and Auto-Build for idle and engaged status (including modes and overlays), WS, other precast and midcast actions, pet sets, buff and utility sets. Intersect that rule with explicit row slot masks and keep excluded values in existing sets. The player can maintain weapon pieces deliberately in Weapon Sets or an explicit weapon-dependent route. Keep Bard instruments and other genuine mechanics as named, documented exceptions with a visible preview, such as a deliberate casting-tool or roll-gun swap. Leaving the roll row unticked does not protect Fill from Guide if the slot is allowed.

RNG Trueflight demonstrates the risk: the guide uses Gastraphetes and Quelling Bolt, whereas the standard Fomalhaut ranged guides use Chrono Bullets and Jishnu uses a bow and arrows. Selecting Trueflight gear must leave the ranged weapon alone and avoid proposing incompatible ammo for the player's weapon. Armor-like ammo and ranged ammo remain distinct from a blanket weapon exclusion. PLD combat refresh also carries Naegling/Priwen and can overwrite a deliberate sword/shield setup without Weapon Lock. No guide-map edits are part of this framework branch review.

## Framework 1.0.12 picked addon operations (contract §11)

Merge the 1.0.12 framework commit from `next/gearswap` into `next/app`. Set `framework_install.TRUSTED_MANIFESTS` to trust 1.0.12 using the SHA-256 of `gearswap/PlayerSystem/manifest.lua`: `d0d89fd9a404082ace48be08be401374366f79eefa30e9ba1be8d0de34f396fd`. The manifest declares 27 operations.

For Claude's §11 and editor update under `CLAUDE-20261122-02`:

| Operation | Exact command | Value pattern (ASCII, 1–40 characters) |
| --- | --- | --- |
| `azuresets.load` | `lua c azuresets set <value>` | `^[A-Za-z0-9#'_-]{1,40}$` |
| `homepoint.warp` | `lua c hp warp <value>` | `^[A-Za-z0-9 #'_\[\]-]{1,40}$` |

The reader and runtime require exactly two strings for these IDs and one string for every other operation. The existing `[;"%c]` guard and local `Controls.lua` gate apply. The Homepoints loaded check uses the addon name `homepoints`, while the command uses its `hp` alias.

AzureSets uses one token for the set name and treats any following token as a set-mode override. Preserve the saved name's case. Homepoints rejoins the remaining words and does a case-insensitive match against the decoded keys from `Homepoints/map.lua`. Use `Port Jeuno 1` for the §11 example. Brackets must be allowed for keys such as `Xarcabard [S] 1`, and `#` occurs inside keys such as `Riverne - Site #B01 1`. Update the later §11 validation and dispatch bullets to reflect the two arities and the unchanged value appended to each picked operation's command.

An offline Lua 5.1 probe ran the installed command callbacks with stubbed game actions. AzureSets kept its configured mode and Homepoints matched all 122 decoded map keys (longest 25 characters). The 1.0.12 framework tests exercise exact dispatch through the G13 mock host, unloaded-addon checks, and rejection of malformed values at read time and at keypress. Live G13 acceptance is pending.

## Framework 1.0.11 addon registry handoff (contract §11)

Merge framework commit `592aa87` from `next/gearswap` into `next/app`. The SHA-256 for `gearswap/PlayerSystem/manifest.lua` is `b7c3bac3c06c9a8bd503f93297f2b168a956f18c9f5b85ac2c5a57fed6658274`. Use it for the 1.0.11 entry in `framework_install.TRUSTED_MANIFESTS`. Use the manifest's optional `addon_operations` list to gate editor choices and saves for the installed version. The Lua manifest reader returns the field. The app installer currently projects only version and file hashes.

All 25 contract literals matched the installed Windower handlers, including all 11 operations from the owner's resolved `CLAUDE-20261122-01`. **Dropped rows: none.** The registry lives in the trusted `core/managed_data.lua` module so the existing standalone app Lua worker and GearSwap use one source of truth. Bootstrap passes the lookup to Controls. The runtime rechecks each press and rejects remote entries. Hotkeys and incoming `ps act` reject addon actions.

Installed-handler details for Claude. HUDToggle switches visibility and unloads or reloads some display addons as part of its own implementation. RollTracker `luckyinfo` toggles the feature. AutoJoin blacklist mode accepts anyone outside the configured blacklist. GearSwap `validate` uses the addon's native sets table, while PlayerSystem reads its managed definitions separately. The native report alone does not establish managed gear coverage.

Offline verification covered 179 framework tests with a dedicated pytest basetemp. Every operation dispatched exactly one literal in the mock host. Tests also covered unloaded state, unavailable labels, local-only enforcement, refresh, subjob and page precedence, and cleanup. A disposable app-worker smoke test verified the new manifest and all 32 file hashes, read a disposable profile declaring 1.0.10 with an addon action under the 1.0.11 reader, and confirmed the old reader rejects that action.

The full checkout suite had 1,748 passes and two failures in tests that expect the installed RDM entry to be a legacy profile. The Nexus legacy sandbox refuses that entry's `dofile` and does not see the expected Mote/Nova includes. Both failures also occur on the unmodified `82c0f3e` baseline.

Live G13 acceptance still depends on an alias/bind ownership provider. The generated entry currently supplies none, so Controls stays off when it cannot establish ownership. The mock host provides one. The loaded-state label is verified with a host that supplies addon status. Windower 4's documented LuaCore has no loaded-addon list, so when no host status is available, Windower handles the literal command and reports any failure. No live addon presses were tested. [Windower LuaCore note](https://docs.windower.net/addons/pluginmanager/)

`CLAUDE-20261122-02` was deferred in 1.0.11 and is implemented in 1.0.12.

## Nova review of the G13 Controls proposal (contract §11)

**Recommendation for the owner and Claude.** A curated, explicitly pressed local addon action fits optional Controls. Approve it with a single symbolic operation and framework-owned literal commands. A prefix allowlist plus `[;"%c]` filtering is insufficient. Organizer's command handler includes an evaluator under the same prefix as Tidy. Tidy also moves inventory and may send `/heal` according to its settings. Keep Organizer Tidy and GearSwap reload outside the initial allowlist. Reload restarts the runtime that owns the bindings. [Windower Organizer command handler](https://github.com/Windower/Lua/blob/dev/addons/organizer/organizer.lua)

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

Ready for Vesper's design update and the owner's decision. Claude can amend the contract after approval.

### Private BST, BLU, NIN and COR fit check

Compared the staged profiles under `VanadielNexus/staging/gearswap/job-lua` with `gearswap/PlayerSystem/jobs` in 1.0.10. These are standalone profiles: `Nova-JobProfile.lua` or the character entry defines the GearSwap and keyboard callbacks, while `core/bootstrap.lua` owns those same callbacks in PlayerSystem. Treat migration as a new managed profile with literal gear and supported Controls. Running both entry points would give the last loader ownership of callbacks and can create G13 alias conflicts.

| Job | Public 1.0.10 fit | Private behavior and reason |
| --- | --- | --- |
| BST | Engaged modes including Hybrid and Pet Survival, per-pairing Wield, Ready precast and pet action families, vanilla job-ability gear, and status restore. | Owned weapon/jug choices, the ten-favorite pet cycle and named Fatso, dynamic Ready keys, and delayed summon commands depend on the character's inventory, active pet and private action timing. |
| BLU | Physical and magical families, accuracy and skill sets, healing/buffs, and Chain Affinity, Burst Affinity, Efflux and Diffusion overlays. | Learned-and-set-spell Dual Wield selection, exact Tizona/Colada copy, and personalized actions and keys depend on the owner's observed spell set and gear. The independent Magic Burst mode is undecided. |
| NIN | Manual tank, supported haste modes, elemental/enfeebling/enhancing and Utsusemi tiers, with Futae/Innin/Yonin routes. Public cancellation is the native requested-cast path. | The contextual shadow choice and elemental selector/cast wheel are private actions. The staged legacy timed Cancel-addon handler should retire from the active profile when the public entry takes over. Preserve the legacy file as staging evidence. |
| COR | Separate melee/ranged, Flurry, Triple Shot, roll and Quick Draw routes and protected-ammo checks for ranged actions. | The eight-roll selector and separate Apply and Double-Up, element wheel and explicit shots, personal ammo/card preflight, and the exact owned weapon/ammo setup depend on the owner's choices and supply. The public guard does not provide those private shot workflows. |

Source fit reviewed offline. The existing staged validator passed Lua 5.1 syntax for all five Lua files and mocked initialization, actions and unload for BST/WAR, BLU/WAR, NIN/WAR and COR/NIN. It uses installed dependency files as read-only inputs and does not exercise PlayerSystem integration. The optional Lua migration is deferred. An offline port needs a single callback owner and a separate private location for the action logic, with a mock-host rehearsal for each pairing before any install.

## Historical snapshot — 2026-11-18

The owner directs the work across agents. The lane assignments below are current working contacts, not a required reconciliation or approval hierarchy.

- `VN-app`, `next/app`: Claude's integrated app/runtime copy, HEAD `e429f79`. B0 completed at `2588c0e` on 2026-11-11, merging `next/gearswap` `1581eae` with the owner's approval.
- `VN-gearswap`, `next/gearswap`: HEAD `1581eae`. The three local 2026-11-10 documentation edits have been preserved and updated. App-side framework 1.0.1/1.0.2 code has not been imported into this checkout.
- Contract v1.1 is approved. Its final §4/§5 I/O wording was committed 2026-11-17 as `e429f79`; use `%USERPROFILE%/Games/VN-app/docs/GEARSWAP-FRAMEWORK-CONTRACT.md` as the current reference.
- Framework 1.0.2 (`bb4362f`) is already installed in Windower, matching the app payload. [Nova's review](FRAMEWORK-1.0.2-REVIEW.md): accept with notes; no blocker found in the eligibility changes for S1.1 onward. Focused offline tests: 171 passed, 0 failed, 0 skipped; additional scratch probes: 12 passed, 0 failed, 0 skipped.
- Joint Slice 1 live acceptance remains open. The owner and Claude resume at S1.1, one check at a time. The original 2026-11-11 attempt stopped at S1.1 because Windower lacked `ffi`; offline review does not establish live acceptance.
- Phase 2 remains gated on Slice 1. Approved §4 retry/two-pass reads and §10 live refresh are follow-up implementation, not features supplied by 1.0.2. Controls/G13/LCD retain their separate acceptance scope.
- Keep the staged SMN prototype and its old eligibility tests unchanged as historical, inactive evidence. They are not the packaged framework's current policy.

## Next actions

- The owner can pass `FRAMEWORK-1.0.2-REVIEW.md` to Claude before the live check.
- The owner and Claude run and record the Slice 1 observations. No reinstall, reload, live test, build or release was performed in this review.
- Commit these documentation updates only on the owner's OK. Nothing is committed in this review.

## Historical baseline and 2026-11-10 notes — superseded status

The original lane notes follow intact to retain context. Their unchecked planning boxes, B0 approval request, v1.1 draft status and idle app-lane description describe the earlier snapshot; the current section above supersedes them.


Shared status for the two lanes. Each lane updates its own section. Claude reconciles at integration.
The owner is final authority. Nothing is merged to `main`, pushed or released without his explicit word.

## Lanes

| Lane | Agent | Worktree | Branch | Owns |
|---|---|---|---|---|
| App | Claude (integrator) | `%USERPROFILE%\Games\VN-app` | `next/app` | `vanadiel_nexus/`, `tests/`, app docs |
| GearSwap framework | Nova | `%USERPROFILE%\Games\VN-gearswap` | `next/gearswap` | `gearswap/`, framework docs |

- Main checkout `%USERPROFILE%\Games\VanadielNexus` is the owner's live build. Neither lane works there.
- Shared files: `docs/GEARSWAP-FRAMEWORK-CONTRACT.md` (owner approves; changes need his OK) and this file.
- Run pytest with `--basetemp` pointing at your own scratch folder so the lanes don't collide.

## Baseline (2026-11-08)

- Both branches start at `73f135e` (v2.2.0 + feedback doc + this status file). Local `main` = `73f135e`, 2 docs
  commits ahead of `origin/main` (not pushed).
- Cleaned up: `VN-release` worktree and `release/2.2.0` branch removed; their content shipped in v2.2.0.
- Waiting on Nova: decisions about untracked `docs/t7-joint/` and `docs/vanadiel_world_map.html` in the
  main checkout, plus `vanadiel_nexus/resources/Mote_Nexus_Hook.lua` (in the repo, not in the build).

## Steps

1. [x] Nova's answers on fresh vs. build, Mote vs. own core (relayed to Claude)
2. [x] `/office-hours` for the whole cycle: approved 2026-11-08 →
   `docs/designs/next-cycle-framework-and-compare.md` (scope RUN/SCH/RDM/BLU; slice 1 = one RDM set end to end)
3. [x] `docs/GEARSWAP-FRAMEWORK-CONTRACT.md` approved by the owner 2026-11-08 (draft 2, after Nova's review)
4. [ ] Plans: `docs/NEXT-APP-PLAN.md` (Claude), `docs/GEARSWAP-FRAMEWORK-PLAN.md` (Nova)
5. [ ] Build on each lane, then `/review`
6. [ ] Integration (Claude): merge preview, full tests, the owner tests, then merge on his word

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
- **Buff cancellation (§4, the owner decision 2026-11-22):** Keeps Windower's native outgoing `0x0F1` packet injection (`windower.packets.inject_outgoing(0x0F1, ...)`) directly from `core/routing.lua` with zero external `Cancel` addon dependency, warns once per load when packet injection is unavailable, and is completely disabled when `protections.buff_cancel = false`.
- **Wave 1 (`RDM`, `RUN`, `SCH`, `BLU`, `SMN`) specifics:** Modes, locks, crisis/Doom overlays, ranged ammo protection, and opt-in item reactions run across all 5 Wave 1 job modules, with empty starter files in `gearswap/examples/Sets/<JOB>.lua` and SHA-256 digests updated across all 14 maintained files in `gearswap/PlayerSystem/manifest.lua`. `core/bootstrap.lua` dynamically loads `jobs/<JOB>.lua`, merges `job.options.mode_order`/`mode_defaults` in `core/routing.lua`, and handles two-phase SMN Blood Pacts (`precast.BP` -> `pet_midcast.*` -> `pet_aftercast` status restore). `RUN` exposes `run.rune.{use,select,apply}` and `SCH` exposes `ps.scholar` (reporting missing Arts cleanly without silent Arts switching). Controls binding and remote dispatch are separate from the reader projection.

## App lane (Claude)

**2026-11-22 (latest first):**
- Release list: Hub decision `CLAUDE-20261122-04`. The owner chose item 2a: build an in-app install and update
  screen. Players have no install path today (CLI only).
- Framework update (contract §6): `framework_install.update()` moves the old `PlayerSystem/` to
  `PlayerSystem.backups/<version>-<stamp>/`, copies the bundled framework, reads it back, rolls back on failure
  and refreshes install records. `framework_status()` drives the coming screen; `tools/framework_install.py
  --update` is the CLI form. Player files are never touched. The install screen is next (handoff
  `Games/NEXT-WINDOW-2026-11-22-vn-install-screen.md`).
- Merge next/gearswap `2a34ed8`: framework 1.0.12, picked operations `azuresets.load` and `homepoint.warp` (27
  operations). `TRUSTED_MANIFESTS` = 1.0.12 only (sha256 d0d89fd9…96fd). Contract §11 updated with Nova's
  checked value patterns (brackets allowed for Homepoints; AzureSets one word) and the two-arity validation.
- Vesper's `6b5a161` (G13 editor, manifest-gated §11 registry) was merged as a trial and then backed out: 5 failed,
  2168 passed. Her tests assume the bundled framework is 1.0.6, which declares no `addon_operations`; next/app
  bundles 1.0.11. The code itself is right: the editor's 25 operations match the 1.0.11 manifest exactly.
  Screenshots at 900×600 show Action details covering "Disable here", and key labels are cut off. Vesper prompts:
  `Games/PROMPT-VESPER-2026-11-22-g13-merge-review.md` and `...-g13-tests-on-1.0.11.md`.
- Weapon slots in guide seeding (Nova's review in c008602). Fill from Guide and Auto-Build never write main,
  sub or range, or the ammo of a guide set that carries a ranged weapon. A slot like this shows as "Not changed (weapon
  slot)", is left unset on a free destination and kept on an occupied one. Named exceptions use the row's
  `weapon_slots` field plus a note: BRD song midcast rows may write the instrument (`range`).
  - Also from her review: COR Phantom Roll note updated (the roll gun isn't changed); new DRK row
    `last-resort-scythe` → `precast.JA.Last Resort`, feet only.
  - Code: `guide_destinations.held_slots`, `guide_seeding.WEAPON_KEPT`, `ui/guide_fill.py` labels.
- `edc528b` Merge next/gearswap c008602: framework 1.0.11 (addon registry, all 25 literals verified, none
  dropped). `TRUSTED_MANIFESTS` = 1.0.11 only. Full suite after both changes: 2153 passed, 1 skipped, 0 failed.
- Decision `CLAUDE-20261122-02` resolved: AzureSets and Homepoint picker keys (contract §11 "Picked operations",
  framework 1.0.12, Nova), FindAll typed-text key in the Logitech profile (Vesper), Craft left out for now,
  addon keys for alts removed. New decision `CLAUDE-20261122-03` (Hub `Open/`): keep or trim the multibox pieces.
- Open for the app: the G13 editor must gate addon choices on the manifest's `addon_operations`. The app
  installer currently records only version and file hashes, so that field needs reading (with Vesper's editor).
- Contract §11 "Approved by the owner" table, from his answers to `CLAUDE-20261122-01` (now in Hub `03 Decisions/Resolved/`).
  - Added: scoreboard and parse report to party, announcetarget.announce, treasury lotall/passall,
    autojoin anyone/listonly (blacklist/whitelist mode; the addon has no on/off), temps.buy,
    react facemob/turnaround/stoprun. Claude read each addon's command handler in the owner's Windower.
  - Not added: Battlemod/TargetLines/DressUp switches (owner: too many), Organizer, GearSwap reload.
  - Waiting on `CLAUDE-20261122-02` (Hub `Open/`): AzureSets set picker, Homepoint destination picker, Craft,
    FindAll "type `//findall ` and stop" G13 key, addon keys sent to alts.
  - Nova gets the new rows for 1.0.11: `Games/PROMPT-NOVA-2026-11-22-addon-registry-owner-yeses.md`.
  - Vesper has uncommitted G13 editor work in VN-g13 (`resources/addon_commands.json`, `core/g13_actions.py`,
    `core/controls_edit.py`). Not merged; it waits for a commit she names. Her JSON predates §11 and lists
    pending ops such as `aecho.reload`; the framework registry (§11) is the source of truth.
- `796ab48` Contract §11 G13 addon operations, which the owner approved: `{command = "addon", args = {"<op ID>"}}`.
  - Controls.lua only, local only. Each ID is a literal `lua c <addon> …` from a framework-owned registry.
  - Registry for this version, all display-only:
    - checkparam.self, gearswap.validate
    - hudtoggle, enemyhud and xivpetbar hide/show
    - scoreboard.reset, parse pause/reset
    - spellbook.current, rolltracker.luckyinfo, vanadielnexus.scan
  - Doubtful commands wait on the owner's decision file `CLAUDE-20261122-01` (Drive Hub `03 Decisions/Open/`).
  - Nova implements it as framework 1.0.11 (prompt `Games/PROMPT-NOVA-2026-11-22-wave34-map-and-addon-registry.md`).
- `24b5e4e` Guide map: Nova's Wave 1–2 review (70a914f) plus the 12 Wave 3/4 jobs, following her preflight 82c0f3e.
  - 22 jobs, 392 rows, all declared by 1.0.10.
  - A row can be `{path, slots, auto_build, note}`. `slots` seeds an effect overlay, taken from the slots that
    differ from the neutral guide. `auto_build: false` starts the row unticked.
  - Nova reviews the Wave 3/4 rows and the weapon-slot question next.
- `2694abe` Merge next/gearswap f3a0a73: framework 1.0.10, all 22 jobs. `TRUSTED_MANIFESTS` trusts 1.0.10 only.
  The merge was done by the vn-live-checks session.
- `03e5f56` Fill from Guides UI. `9d6dc31` Q5 settled. `7f062ec` destination fills and the guide map.
- Full suite at `796ab48`'s tree: 2097 passed, 1 skipped, 0 failed.
- Open:
  - the owner's live checks (`docs/LIVE-CHECKS-2026-11-22-FILL-AND-MULTIBOX.md`; vn-live-checks walks him through).
  - Vesper's G13 editor commits (after the owner reviews her design).
  - Nova's map review and 1.0.11.
- Untracked, not in this slice: `core/skillchains.py` and its test, the owner's future party skillchain tab,
  shipping with Maps later.
- `docs/TONIGHT-TEST-PLAN-2026-11-19.md`, committed as history: the 11-19 plan for re-testing I-30..I-40, the RDM
  Slice 1 live check and the two I-32 decisions. All of it is done. Slice 1 results are in `21c41bf`, and the owner
  answered I-32 on 11-22 (options 2 + 4, count every stat line).

- A26 fixed (1575 tests pass). Contract approved (draft 2 applies Nova's review). App plan reviewed: `docs/NEXT-APP-PLAN.md`
  (eng review + Codex outside voice; D1–D3 approved 2026-11-08). Next: `/plan-design-review` for the swap panel,
  tally and Owned replacements; meanwhile Phase A work (small fixes, server-tagged inventory, swap session,
  stat reader, writer foundation).
- 2026-11-08: the 7 small 2.2.0 fixes landed on `next/app` (A10, upgrade badge, tab labels, A8 focus, Needs
  attention layout, Setup badge, DT/JA/SIRD casing). Full suite 1589 passed, 0 skipped. Waiting for the owner's test.
- 2026-11-08: Phase A steps A3–A5 landed (full suite 1638 passed, 0 skipped):
  - A3 `50daefc`: addon 1.6.0 sends a numeric `server`; `core/inventory_servers.py` keeps complete scans per
    (character, server) in `inventory_servers.json`; old name-only snapshots show "server unknown";
    `require_tagged()` is the edit gate. Addon copied to Windower (backup in `FFXI-Backups`). Waiting for
    The owner's `//lua reload vanadielnexus` (also the contract's in-game check of the server field).
  - A4 `6542569`: `core/swap_session.py` (pinned copies as exact requirements + bag binding through
    `allocate_requirements`, undo, revalidate, rebase).
  - A5 `0bff9b4`: `core/stat_lines.py` general reader (`docs/STAT-FAMILIES.md`), scope rules, span claims,
    verified zero in `comparable_rows`. Augment text still not read.
  - A6: `core/framework_writer.py` safe-write layer (task T1). Writer lock → share-read-only `CreateFileW`
    handles on destination + dependencies → byte recheck + caller recheck → exclusive-create backup →
    journal → in-place write via held handle → readback/verify → clear. Failure restores through the still-held
    handle; if that fails the journal stays. `recover_pending()`/`resolve_recovery()` cover every branch.
    Redirection checked on the path and on the opened handle (a redirected root itself is allowed). Full suite
    1668 passed, 0 skipped. Not yet: the install-time network-drive share-mode probe (plan §8), Lua spans.
  - Design review done (2026-11-08): 23 decisions (D3–D25) in `NEXT-APP-PLAN.md` "B5–B7 design spec", design
    score 2 → 8/10, 0 unresolved, tasks DT1–DT10.
  - Eng check of DT1–DT10 half done (`1aa14fe`): D27 sessions are a plain dict, D28 build the copy path now (Apply
    waits for Nova), D29 overlapping copy targets are flagged and split, D30 regression contract. 15 open findings
    O1–O15 in `NEXT-APP-PLAN.md` (biggest: `fix_plan` replaces job-wide, so a per-slot, per-set copy builder is
    needed). Codex outside coverage was unavailable (marker check); the native fallback completed.
  - Nova: slice 1 core, `rdm_slice1` fixture and `docs/GEARSWAP-SLICE1-INTERFACE.md` exist on next/gearswap but are
    **uncommitted**. Nova is waiting on Claude's review of the interface note, not on the owner.
  - Next: review Nova's interface note, then resolve O1–O15 (D31+), then finish the eng-check outputs.
  - 2026-11-08 (later): Nova's slice 1 interface reviewed. Accepted for contract §§2, 5 and 7; per-slot `value_span`
    and `slots_table` cover O1/O2. One Must before Apply: export layered sets (e.g. `lightCure` over `cure`) as plain
    data; three confirmations (alternate slot spellings, insertion offset, per-use `bag` on a plain name). Nova's 42
    slice 1 tests pass on Claude's side. Block sent to the owner to relay.
  - Eng check of the design tasks finished: O1–O15 decided as D31–D48 (owner, all recommended options), plus
    The owner's D40 (two copy buttons: "Copy full set" and per-change "Copy"). Tasks are now DT1–DT12, build order
    DT11 → DT12 → DT6 → DT5 → DT2 → DT1 → DT4 → DT3 → DT7 → DT8 → DT9 → DT10; none waits on Nova except the
    Apply branch (D28). Test plan: `~/.gstack/projects/Grimdarts-VanadielNexus/the owner-next-app-eng-review-test-plan-20261108-153550.md`.
  - DT11 part 1 `331bb0a`: `set_manager.swap_copy_plan` (per-slot, per-set copy targets: replace a set-here
    line, add an override line for inherited/not-set slots, base toggle with heirs, empty slots). Full suite 1674
    passed, 0 skipped.
  - DT11 finished (full suite 1690 passed, 0 skipped):
    - part 2 `0fb0f5c` (D41/D48): `swap_copy_plan(..., owned=)` adds `bag=` when that alone leaves the staged copy
      as the only equippable owned match, else the change warns "GearSwap may equip another copy (N owned match)";
      planned pieces check nothing; `owned=None` (server unknown) adds no bag and notes why.
    - part 3 `7758a4a` (D29): `SwapCopyPlan.conflicts` on canonical (set, slot) keys; clashing changes leave the
      joint text ("Can't copy together: both change <place> (copy each on its own)"); `single(target)` gives one
      change's text (also the per-change "Copy" of D40).
    - part 4 `a4e0b30` (D40): `SwapCopyPlan.full_set` (`FullSet`): the set's only statement with every change
      patched in, comments/layout kept; plain table or set_combine of tables and `sets.` references; off with a
      reason for code-built sets, unverified places, clashes, or no change in the set; base-set changes listed as
      not included.
  - DT12 `a2a7571` (D35/D36/D43): `equipment_effects.evaluate(planned=..., slot_scoped_legality=...)`; planned slots
    count base stats outside the owned allocation (`Evaluation.planned`); slot-scoped legality skips only named
    slots (`Evaluation.not_counted`), duplicate Rare still blocks; verified Unity Refresh labelled "uses your Unity
    rank N (set by you)". Defaults unchanged for guide previews. Full suite 1696 passed, 0 skipped. The analyzer
    passing planned slots and "includes N planned" are UI work in DT2.
  - Nova's slice 1 committed as `1581eae` on next/gearswap; the Must (`jobs.<JOB>.layers`) and the three
    confirmations are answered in `docs/GEARSWAP-SLICE1-INTERFACE.md`. Claude reran Nova's suite: 46 passed.
    For framework files a per-use bag must go through a catalog `ref` (no inline `{name=…, bag=…}`); the Apply
    branch must follow that. Merge into next/app waits for the owner (recommended: after the disposable-profile
    check, or when Apply starts).
  - DT6 `3157a5f` (D38/D39): `SwapSession.rebaseline(new_baseline, snapshot_time, inventory)` drops swaps whose
    re-read slot has the item and exactly what the copy wrote (`record_copy` notes an added bag); rank/path never
    compared; planned swaps clear on the item; dropped swaps leave Undo. Full suite 1700 passed, 0 skipped.
  - DT5 `ba0d54d` (D11/D27/D33/D34/D45): `SetsPage.sessions` dict keyed (Windower, character, job, sub, set path);
    cyan dot; "Not in your Lua now" group with Discard, copy off while missing; discard prompt on character
    change and app close (game follow won't switch character while swaps are staged); update question names the
    swaps and skips the close prompt. Full suite 1708 passed, 0 skipped. Staging and calling `rebaseline` on
    re-read are wired in DT1 (sessions get their real baseline there).
  - DT2 `62fa6f1` (D5–D7, D10, D14, D21, D22, D35, D37, D42, D44, R20): the tab is "Compare swaps". Empty: how-to
    line + the set's totals (Now only). Staged: Stat | Now | After | Change in three sections, chips with ✕,
    per-swap lines and a "Whole set" line, chip highlighting, "Compare against" picker, "I can dual wield"
    (auto for NIN/DNC), dimmed rows while descriptions load. "?" = unknown, "*" = partial (caption explains).
    `evaluate` now accepts a pinned-copy requirement (`normalize_slots(pinned=True)`; catalogs still refuse it):
    before this, any staged owned swap failed evaluation with "unsupported requirement field".
    `EquipmentAnalyzer.set_selection(read, path, session)`, `summary()` for the D18 footer line, `loading` for D10.
  - DT1 first part `777590e` (D8, D12, D17, D22, D48, D38 wiring): slot panel previews a selected replacement
    ("In the set now | Swapping in · Preview"), "Swap in" / "Replace staged swap" pins the exact copy, "Remove swap",
    greyed "Used in Ring 1", stored copies say to move them, owned staging off while the server is unknown.
    `_refresh_sessions()` runs `rebaseline` on every recompute (needs item data; otherwise `revalidate`).
    Full suite 1723 passed, 0 skipped. Not done in DT1: Planning mode (D9), inherited-slot target toggle (D24).
  - Test build for the owner: `VN-app\VanadielNexus.exe` built from `777590e`, with a copy of his live data in
    `VN-app\data` (git-ignored). Checklist: `docs/NEXT-CYCLE-TEST-CHECKLIST.md`. `tools/check_frozen.py`: ok
    (its guide-catalog line reports "item resource unavailable" because the isolated check has no Windower `res`).
  - Next: The owner's test of the checklist; then DT4 (slot cards show staged), DT3 (footer + review + copy), the rest
    of DT1, DT7–DT10.
  - DT4 (2026-11-11): slot cards carry a D13 origin line ("Set here", "From <set>", "Removes gear", "Not set";
    tooltip explains Not set vs Removes gear); the bag stays the caption. Staged cards: 2 px accent border, faint
    accent wash (so they never read as the selected card), new name, "Staged ~~old item~~"; planned: dashed
    border and "Planned"; a lost copy shows "⚠ Copy no longer found". Cards redraw on stage, remove, Undo, chip ✕
    and discard (`_base_cells` + `_draw_cells`).
  - DT3 (2026-11-11): fixed footer under the centre column (idle "No swaps staged"; "N staged · not saved", the
    D18 summary that opens Compare swaps, Undo, and the page's only primary button "Review changes…"). "Copy
    slot line" is secondary now (D15). `ui/swap_review.py` lists each change (where, heirs, base-set note,
    warning, blocked/clash reason, per-change "Copy"), a "Not included" group for lost copies, plan notes
    (server unknown), a paste guide, "Copy full set" (primary when available) or "Copy changes". Status line
    names what was copied; swaps stay staged until a re-read finds them (D23). "Apply to <file>" is a
    constructor hook (`apply_file`) for the framework branch. D24 toggle not built yet: every change is an
    override in the selected set.
  - DT1 finished (2026-11-11): "Plan with gear you don't own" switches the slot panel to Planning mode (search all
    gear that fits the slot and job, 60 shown, rows "Not owned"; Swap in stages a planned swap, also while the
    server is unknown; another slot reopens on owned gear). D24: an inherited slot shows "Change it in <base>
    instead (also changes N sets)"; the choice is kept per (session key, slot) in `SetsPage.swap_targets` and
    sent to `swap_copy_plan` as `SwapChange.target`.
  - B1 (2026-11-11): `core/framework_read.py`. The worker (gs_worker op `managed_read`) loads only the bundled
    `gearswap/PlayerSystem/core/managed_data.lua` + `jobs/<JOB>.lua` and passes the profile's original bytes
    (bounded 2 MB each) to `read_profile`; player files are never run. JSON-shaped response v1 (declared arrays,
    absent vs empty augments kept), sha256 of every file read, `check_version` (v1 only, else copy-and-paste).
    The spec bundles `gearswap/PlayerSystem/**.lua` and the hidden import.
  - B4 (2026-11-11): `core/framework_adapter.py` → `JobRead(framework=FrameworkInfo)`: one SetRead per definition
    (aliases attached, `definition_id`), set_here/inherited/unequip → Piece, omitted → `SetRead.omitted`
    (cards say "Left empty"), not_specified absent; provenance and edit targets per (definition, slot), layers,
    catalog, hashes. `AdapterError` for version, failed reads, missing job.
  - Checklist section 4 (`a92f2e1`): slot cards, footer, Review, Planning mode, base-set choice, self-serve.
  - B2 (`c780c38`): `core/framework_install.py`. Bundled payload checked against `TRUSTED_MANIFESTS` (sha256 of
    `manifest.lua` per framework version, kept in app code) and every file against the manifest; entry planned with
    GearSwap's own search: created only when no file wins today for that character and job (anything that wins
    would shadow it or be replaced by it); `PlayerSystem/` copied (an identical one is kept, a different one
    refused: update is Phase C); profile files created exclusively from `source_dir` (default `gearswap/examples`)
    with a Nexus `Profile.lua`; profile read back through the trusted reader with the expected identity; entry
    created exclusively and checked to win; install record `framework_installs.json` in app data (relative path,
    sha256, kind entry/profile/payload). A failure removes only the files this run created (bytes unchanged).
    `tools/framework_install.py` is the dry-run-first way to run it (no Setup UI until Phase C).
  - B3 (`339e9da`): `read_job(..., install_dir=)`; the Sets page passes its data folder. A winning file that is a
    recorded entry (bytes as written, same character, job in the record) reads through `framework_read` +
    adapter; never the sandbox. A recorded entry whose profile fails the reader is an error with the reader's
    diagnostic (nothing editable). Anything else reads through the sandbox as before. Adapter `files` now use
    `st_mtime_ns` like the sandbox, so framework reads cache. Not built: read-only routing of an unrecorded entry
    with a literal binding (plan B3's second case).
  - B8 (`a40564f`, `fb783ab`): `core/framework_edit.py` `plan_slot_edit` (one slot per apply): eligibility in
    contract order (framework read, server known, owned pinned copy in an equippable bag, install record for
    `Sets/<JOB>.lua`, profile/character/server match, fits slot and job); value = `{ref = '<record>'}` when a
    record has the copy's exact augments (+ per-use `bag` only when that singles it out), else a bare name only
    when unaugmented and the only owned copy; anything else is a Refusal (copy and paste). Replace at
    `value_span` (key spelling kept) or insert into `slots_table` in the table's layout (refuses long comments or
    unclear trivia). Patched profile re-resolved in a temp folder: changes must be exactly the slot in the target
    set and its heirs, in this job only. `commit` → `framework_writer.commit_bytes` (backup in
    `PlayerProfiles/<id>/.backups`, journal in app data `framework-journal`), readback re-resolves the real profile
    to the previewed result. UI: Review shows "Apply…" per change only for framework reads → preview prompt (what
    changes, aliases, backup) → commit → `record_copy` → forced re-read (the swap clears via D38). Unfinished
    journal entries are settled (Restore backup / Keep current file) before an Apply. The spec bundles
    `gearswap/examples`. Tests: 17 install, 5 routing, 14 edit, 2 Review/Apply UI.
  - Known gaps (not blocking the live check): copy-and-paste text for framework profiles is not written (Review
    hides Copy there and offers Apply only); adding a catalog record + ref (two files) stays deferred per contract,
    so an augmented piece needs a hand-written `Equipment.lua` record first.
  - Rehearsal (2026-11-11, `0d19572`): the whole app path on scratch copies of the owner's `res` and inventory (real
    Sets page: install → framework read → two staged swaps → Review → Apply → re-read). Found and fixed: ranked
    copies (rank only in the augment text, e.g. "Rank 15") could never be staged, on any read; Review showed
    paste locations for Nexus profiles; staged empty slots struck through "Not specified". Half-finished edits
    are now settled at app start too (`ui/framework_recovery.py`). Full suite 1837 passed, 0 skipped.
    Runbook for the session: `docs/SLICE1-LIVE-CHECK-RUNBOOK.md`.
  - Next: the second Slice 1 live check on framework 1.0.1 (below). DT7–DT10 are done (late 2026-11-11).
  - Live check prep: a dry run on the owner's Windower (read-only) shows `Someonesmall_RDM.lua` wins today, so the
    installer will not create an entry until the owner moves that file aside himself (and back afterwards). That file
    is Nova's generic template and its RDM sets are all empty, so there is no real gear to carry over: the profile
    starts from the bundled starter files (empty sets) and the owner stages owned gear in the app; Apply adds each
    piece to the empty slot table (tested on the starter profile, `test_apply_into_the_starter_profiles_empty_cure_set`).
    For S1.2–S1.4 the Cure and FC sets need a piece or two applied first. The numeric server comes from his
    `//vn scan` in the test build (checklist section 1); the test data has no server-tagged scan yet.
  - Live check, 2026-11-11 evening (test build from `0d19572`, framework 1.0.0). Stopped at S1.1.
    - Setup passed: the test build scan tagged server 31 (no "server unknown" on Sets); the owner moved his
      `Someonesmall_RDM.lua` to `FFXI-Backups\slice1\`; the installer dry run said GearSwap loads nothing and the
      entry can be created; `--apply` installed 13 files (entry, 5 profile, 7 framework), read back correctly.
    - S1.1 **fail**: `//gs c ps status` printed nothing (it stays silent unless the session is ready). Windower
      console: "GearSwap: Loaded your Someonesmall_RDM.lua file!", then "File failed to load:
      .../PlayerSystem/core/bootstrap.lua:32: module 'ffi' not found". Windower 4's Lua has no LuaJIT ffi; the
      framework's profile reader and clock (`windows_profile_files.lua`) were built on it. The offline harness
      ran in lupa's LuaJIT, which has ffi, so all 46 tests passed. S1.2–S1.11 not run.
    - Undo done the same evening: all 13 files matched the install record's hashes and were deleted (entry first),
      empty `PlayerProfiles`/`PlayerSystem` folders removed, install record removed from `VN-app\data`. Copies of
      everything plus the record: `FFXI-Backups\slice1\live-check-20261111-evidence\`. His own file was moved back
      (byte-checked) by Claude on the owner's OK.
  - Fix (framework 1.0.1, the owner assigned it to Claude that night; for Nova's review): `windows_profile_files.lua`
    now reads with `io.open` (same five allowed names, profile ID pattern, 2 MB bound; a directory in a file's
    place is refused) and the clock is `os.time()` (whole seconds; readiness checks about once a second, same
    10 s limit). `bootstrap.lua` no longer requires ffi. Trade-off, accepted by the owner 2026-11-11 (Nova still
    reviews the change): plain Lua cannot detect a junction or symbolic link, so a redirected profile folder is
    read like any other (still parsed as data, never run). Tests: the runtime harness removes ffi before loading (the old code reproduces the live
    error exactly), a static check that no payload file mentions ffi or calls require, and 3 plain-reader
    tests. The rest of the framework uses only Lua 5.1 library calls GearSwap provides. Manifest and
    `TRUSTED_MANIFESTS` moved to 1.0.1. The staged copy in `staging/gearswap/.../integrations/windows_profile_files.lua`
    still uses ffi; it is not installed by anything.
  - DT7–DT10, built overnight 2026-11-11 on the owner's go-ahead (local commits, nothing pushed):
    - DT7 `cc22866`: keyboard paths on Sets (Enter on a slot focuses its candidates, Enter = Swap in, Ctrl+Z undo,
      Esc back to the grid with swaps kept) and `theme.text_px`, a 12px floor for scaled text.
    - DT8 `69c7ce7`: "Compare in Sets" on Guide upgrades (D25/D47): pins Sets to the guide's character and job,
      asks for the set, previews the piece (owned first, else Planning), "No GearSwap file for <character> <job>",
      the D11 question for another character's staged swaps, "← Back to Guide upgrades".
    - DT9 `7bd3a09`: DESIGN.md entries for the action footer, staged/planned states and stat changes.
    - DT10 `acab8d6`: screenshots at 900×600 and 1280×800, 100% and 130%. Fixed: the slid-over panel covered the
      footer; tree/panel widths now follow the text scale; "Review changes…" was cut at 130%; card font fallback.
      Open (design choice for the owner): 900×600 at 130% still shortens tree names and the footer runs a few px over.
    - Test checklist section 5 covers them. The test build was rebuilt by the post-commit hook after each commit
      (last from `acab8d6`, relaunched). Full suite at `acab8d6`: 1854 passed, 0 failed, 0 skipped.

## Write-path review, 2026-11-15 (Claude, on the owner's go-ahead)

A read-through of everything that writes into a player's GearSwap folder (`framework_writer`, `framework_edit`,
`framework_install`, `framework_read`, `framework_adapter`, the recovery UI, and the `PlayerSystem` payload).
All fixes below were committed on `next/app` on 2026-11-16 ("Write-path review fixes; framework 1.0.2"; the
post-commit hook rebuilt the test build). Nothing is pushed, and nothing in the owner's Windower folder was touched.
Full suite, re-run 2026-11-16 before the commit: 1869 passed, 2 failed;
the 2 are `tests/test_gearswap_real_files.py` (RDM), which reads the owner's real Windower folder where
`Someonesmall_RDM.lua` is currently the Nexus entry from the live-check setup, not his own file.

**Framework 1.0.2 (`gearswap/PlayerSystem`, for Nova's review, same arrangement as 1.0.1).** Two problems in
`core/eligibility.lua` that only show in game, because the app's reader runs without `validate_item`:

1. *Shared item names stopped the whole profile.* The validator returned "ambiguous item resource" for any name
   held by more than one item ID, and one refused item fails `prepare`, so no set equips. Windower's real
   `res/items.lua` has 148 such names among equippable items: every relic, mythic and empyrean stage
   (Murgleis 11 IDs, Excalibur 10, Almace 9, Tizona 11, Tupsimati 11, Epeolatry 2, Aegis 7). **Fix:** a name is
   accepted when any item with that name fits the slot and the job; it is refused only when none does (the
   message is the first candidate's reason). Ownership is still not inferred here.
2. *One piece above the current level stopped the whole profile.* The validator compared item level with
   `main_job_level` at load, so a `//gs reload` or job change while level-synced or capped failed everything.
   **Fix:** the level test is removed. GearSwap's own `check_wearable` (`equip_processing.lua`) already skips a
   piece above the current level at equip time and equips the rest. `validator(items, bags, band, job_id)` no
   longer takes a level; `bootstrap.lua` no longer reads `main_job_level`. The refusal text is now
   "<item> is not eligible for this job".

   *Correction (Nova's review, 2026-11-18):* GearSwap's check uses the job's stored level
   (`player.jobs[...]`), not the synced `main_job_level`, so a piece above a synced level is not necessarily
   skipped; GearSwap asks for it and the game refuses it, as with any stock GearSwap file. Dropping the load-time
   check is still right. The comment at the top of `eligibility.lua` over-promises the same way; reword it in the
   next framework version (any byte change moves the manifest hash and needs a reinstall, so not before Slice 1).

   Manifest and `TRUSTED_MANIFESTS` moved to 1.0.2. Tests in `gearswap/tests/test_framework_runtime.py`: a shared
   name loads, a shared name no ID can wear still fails, level 30 with level-99 gear is ready. The staged copy
   `staging/gearswap/core/eligibility.lua` (not installed by anything) still has the old rules and its own test
   `test_ambiguous_resource_names_fail_deterministically`; left for Nova.

**App fixes.**

3. `framework_read.to_json` chose arrays by key name alone, so a set ID or Equipment record ID named `chain`,
   `path`, `layers`, `aliases`, `bases`, `augments`, `diagnostics` or `definition_ids` came back as `[]` and the
   Sets page would fail on it; a record's `fields.augments` span had the same fault. Keys under `definitions`,
   `edit_targets`, `records` and `fields` are names now, never array markers.
4. `framework_install.install` refuses when `framework_installs.json` exists but can't be read or is from another
   record version (`records_problem`). Before, such a file read as "no installs" and the next install saved over
   it, dropping the write provenance (and so Apply) of every earlier profile. Reading is unchanged: an unreadable
   file still means nothing is editable. The player moves the file aside to install again.
5. `framework_writer._clear_journal` no longer raises when the journal entry can't be removed (a scanner holding
   it). The write had already succeeded; the unhandled error skipped `record_copy` and the re-read. The leftover
   entry clears at the next `recover_pending` (the destination holds the new bytes).
6. `resolve_recovery` (Restore backup) turns a GearSwap folder that can't be opened into `WriterRefused` and a
   write error into `WriteFailed`, so the recovery prompt reports them instead of raising at app start.
7. `plan_slot_edit`: a change that resolves to what the set already has says "The set already resolves to this
   piece, so there is nothing to apply" instead of "would change more than this slot".

**Found, not changed (open).**

- Apply refuses on a definition that has no `slots` table at all (bases only): "The set has no slots table to add
  the slot to". Needs an insertion target for a new `slots = { … }` field from the reader (Nova) before the app
  can write one.
- `.backups` grows by one file per Apply; nothing prunes it.
- ~~Review stays open when the game changes job under it.~~ Fixed 2026-11-16: Sets closes Review when the page
  moves to another character or job and says the staged swaps are kept.
- `lifecycle.lua`: any error inside a callback, or one moment without a live identity, moves the session to
  `failed` until `//gs reload`. Stock GearSwap would print the error and carry on with the next action. A design
  question for Nova, not a bug in the code as written.
- If a verify fails and the restore also fails with the destination holding the new bytes, the message promises a
  restore prompt at next start, but `recover_pending` clears that entry silently (new hash). Needs a "failed"
  mark in the journal entry; rare enough to leave for now.

**Contract §4 (reading while Nexus writes): evidence for the uncommitted v1.1 edit.** The writer truncates and
rewrites in place, so another reader can only ever see a prefix of the new bytes. A profile file must be
`return { … }` followed by nothing but comments, so a prefix either fails to parse or contains the whole root
table. Checked on a starter `Sets/RDM.lua` cut at every one of its 526 byte positions: 509 failed to read, 17 read
identical to the full file, none read as different gear. So a torn read can fail and be retried, but it cannot
equip the wrong thing; the read-twice rule in the draft is a second layer on top of that. Two points to carry:
(a) this holds for one-file edits only; when a two-file edit arrives (new `Equipment.lua` record plus a `ref`),
write `Equipment.lua` first so every state in between is a valid profile; (b) the property depends on the
writer's truncate-then-write order and on "nothing but comments after the root table", so keep both.

**Follow-ups, 2026-11-16 (Claude, on the owner's go-ahead).** Review closes on a job change (above).
`tests/test_gearswap_real_files.py` leaves out a job while its file in the owner's Windower is a Nexus framework
entry and reports that as one skipped test, so the suite is green during a live-check setup (RDM now).
`docs/USER-GUIDE.md` "Known issues" lists only what is still open, with a "Fixed since 2.2.0" list. Still to
write before release: a Swap and compare section in the guide's Sets chapter, after the owner's checklist run.

## GearSwap lane (Nova)

- Planning docs committed on `next/gearswap` at `e2125c6`. The owner approved the [spec](GEARSWAP-FRAMEWORK-SPEC.md) on 2026-11-08. The [engineering plan](GEARSWAP-FRAMEWORK-PLAN.md) records the separate bootstrap and lifecycle decision. The contract baseline is `next/app` `b03f845`.
- The public RDM Slice 1 runtime is in `gearswap/`. It applies `precast.FC`, `midcast.Cure`, and the sparse `midcast.Cure.LightDayWeather` overlay, then restores the current idle or engaged set after completion or interruption. `gs c ps status` shows the last selected paths. `gs c ps help` lists the commands available in Slice 1.
- §7 public additions in `managed_data.lua` are `read_profile` (response v1), `profile` and `manifest` (strict validators), and `path_index` (typed paths and aliases to definition IDs). Response v1 exports `jobs.<JOB>.layers[]` with ordered definition IDs for each declared layered action. The [interface note for Claude](GEARSWAP-SLICE1-INTERFACE.md) records the shape, merge rules, `bootstrap.install`, §5 AST targets, and the fictional `rdm_slice1` layout.
- Isolated Windows LuaJIT verification passed 46 Slice 1 tests and 169 staged GearSwap regressions with 0 failures and 0 skips. The runtime harness exercised a generated entry and the native Windows file reader against a temporary profile. The reader tests verify the layered Cure loadout, alias and missing-path resolution, and canonical Ring 1 replacement.
- Claude accepted §§2, 5 and 7 subject to the layered action export for Apply, now implemented. The owner's disposable-profile Windower check and the two staged app swaps plus one verified edit are the joint acceptance gate before Phase 2. G13 remains a Phase 2 Should. Private automation and optional RUN rune renewal remain deferred.
- 2026-11-10: Claude and Nova completed the read-only review, and the owner accepted D1–D12. The [spec addendum](GEARSWAP-FRAMEWORK-SPEC.md#player-controls-and-nexus-editing-addendum) records those decisions. Claude's v1.1 draft is in `VN-app`. The [Lua proposal and draft readback](GEARSWAP-FRAMEWORK-PLAN.md#contract-v11-proposal-for-claude) record the remaining points to resolve before the owner's approval.
- Pre-live verification on Windows passed 215 Lua/staged tests at `1581eae` and 30 app writer tests at `71dcd3e`, with zero failures or skips. The separate fictional-profile rehearsal verified the AST edit, held-handle writer and native Lua readback together. The [one-at-a-time Slice 1 handoff](GEARSWAP-FRAMEWORK-PLAN.md#slice-1-handoff-for-claudes-live-session) records offline evidence and the ordered checks for the owner and Claude.
- Claude's offline app integration is the next dependency for joint Slice 1. The B0 merge into `next/app` requires the owner's approval under the app plan. Phase 2 implementation waits for Slice 1 and approved v1.1.

- 2026-11-11: B0 done. The owner approved merging `next/gearswap` `1581eae` into `next/app`.
- 2026-11-12: Nova reviewed framework 1.0.1 (`16e6569`): accepted, 128 focused Windows tests passed; Slice 1 retry
  approved. Carry into Phase 2 (before live refresh, after Slice 1 acceptance): in Nova's Windows scratch test the app
  could open a file for writing while Lua's `io.open` reader held it open, and a sharing violation (32) surfaced in
  Lua as generic Permission denied (13). Contract §4 assumes the old reader's sharing protections and distinct
  Windows errors 32/33: reconcile §4 with what Windower can provide. Whole-second `os.time()` is fine for Slice 1;
  verify a monotonic clock for Phase 2's bounded retry.
- 2026-11-12 morning: retry setup done. Server 31 check already passed 2026-11-11 (not repeated). Claude moved
  `Someonesmall_RDM.lua` to `FFXI-Backups\slice1\` (sha256 26c98782… matches), then installed framework 1.0.1 with
  The owner's OK (13 files, hashes match the record). Next: The owner runs S1.1 (`//gs reload`, `//gs c ps status`) tonight.

## Waiting on the owner

- Test build checklist (`docs/NEXT-CYCLE-TEST-CHECKLIST.md`): server tag in game, the 2.2.0 small fixes, swap and
  compare, and section 4 (slot cards, footer, Review, planning, base-set choice).
- 2026-11-15 review fixes (section "Write-path review" above): committed 2026-11-16; the test build now bundles
  framework 1.0.2. The contract §4/§5 edit in `docs/GEARSWAP-FRAMEWORK-CONTRACT.md` was approved by the owner
  and committed 2026-11-17. Correction 2026-11-18: framework 1.0.2 **is** installed in the owner's Windower
  (`GearSwap/data/PlayerSystem`, written 2026-11-16 17:51; every file hash-matches `gearswap/PlayerSystem` on
  next/app). Nova reviewed 1.0.2 on 2026-11-18: **accept with notes**, no blocker for S1.1
  (`VN-gearswap/docs/FRAMEWORK-1.0.2-REVIEW.md`). Claude added the shared-name fallback tests Nova asked for
  (7 cases in `gearswap/tests/test_framework_runtime.py`, 36 passed). Carried to Phase 2: §4 two-pass reads and
  retries (contract approved, not implemented), lifecycle error handling, a `slots = {}` insertion target for
  bases-only sets (needs a §5/§7 contract extension).
- Joint Slice 1 live check, second try: the same setup as 2026-11-11 (move `Someonesmall_RDM.lua` aside, dry run, install 1.0.1) and S1.1 onward. The test build
  bundles the framework and `TRUSTED_MANIFESTS`, so it must be rebuilt from the fix commit first (the post-commit
  hook does this; `tools/check_frozen.py` confirms it starts).

## Slice 1 live check, 2026-11-21 (Claude with the owner)

- **10 of 11 pass; S1.3 (Light day/weather) waits for a Lightsday.** Full log: main checkout
  `docs/TEST-RUN-2026-11-14.md`, "Part C, session 4".
- S1.6 failed on 1.0.2 (every return to RDM: `main job mismatch`, because GearSwap loads the file before
  `get_player()` reports the new job). Fixed in **framework 1.0.3**, `1a6fb5a` on `next/app` (local, not pushed):
  a job mismatch during startup waits (10 s) instead of failing; `//gs c ps status` explains a stopped session.
  S1.6 passes on 1.0.3.
- 1.0.3 installed in Windower (profile `rdm_live`); the 1.0.2 install and record are in
  `FFXI-Backups\slice1\install-1.0.2-20261121\`. Test build rebuilt from `1a6fb5a` (16:09).
- Phase 2 is unblocked by Slice 1 except S1.3. The gstack pre-commit check now passes: its test map is the
  user policy `%USERPROFILE%\.gstack\projects\Grimdarts-VanadielNexus\pregate.json` (runner `py -3`;
  `python3` is the Store stub and exits 49).
- 2026-11-22: **framework 1.0.4** (`de38959`, local): the "waiting for identity" chat line is gone (owner approved);
  a wait that runs out still prints its failure. Installed in Windower with the live `rdm_live` files as source
  (unchanged); the 1.0.3 install and record are in `FFXI-Backups\slice1\install-1.0.3-20261122\`. In-game check
  pending: a job change back to RDM should print nothing and reach Ready.
- 2026-11-22 the owner's I-32 answers: options 2 + 4, and count every stat line (details in the main checkout's test log).

## 2026-11-29 evening: relay with Nova, LC-46

- Nova <-> Claude relay started: rules and backlog in `%USERPROFILE%\Games\Archive\Handoffs and Prompts\RELAY-NOVA-CLAUDE.md`.
- `638ec1b` framework 1.2.3 (TRUSTED = 1.2.3); `35ff2e6` LC-46 Rename page + Turn Controls on/off (live checks `docs/LIVE-CHECKS-LC46-PAGE-NAMES.md`).
- Nova batch 1 merged: `7ea81b7` `ce03b8e` (tests no longer read the live Windower). LC-33 cards `30f825e` `b99dc40` reverted in `26fa5e7` (owner wants pills + Expand/Collapse kept).
- `67e6427` contract 11 page names approved (NOVA-20261129-01). NOVA-20261129-02 resolved: RUN Epeolatry AM3 then BLU Tizona AM3, later batch.
- On hold: Skillchains tab + overlay (design meeting with the owner first), Hotkeys page incl. LC-47 (owner's own redesign).
- Suite 2612 passed. Nova is on batch 2.

### Batch 2 merge (later 2026-11-29)

- Nova batch 2 app slices merged in order: `511ce0f` survey + SAM Dojikiri overlays, `13de09d` guide-less Town/Kiting/Received empty sets in Auto-Build, `b8a92e7` LC-36 New set multi-select, `d3d49a9` LC-40 wheel forwards to the page, `c59002f` empty-set preview wording, `0b63eb2` DRK Greatsword overlays, `a7e3833` RUN aftermath survey note.
- `b3e0a29` framework 1.2.4 (TRUSTED = 1.2.4, 1.2.3 to PRIOR): reader spans for `controls` in Settings.lua.
- `8be2fc5` LC-46 part 2: **Controls start on** checkbox on the G13 page (Settings.lua `controls.enabled`), with a per-job override note and "Use the every-job setting".
- Live checks: `docs/LIVE-CHECKS-LC46-PAGE-NAMES.md` (section D new) and `docs/LIVE-CHECKS-2026-11-29-BATCH2-SETS.md`.
- Full suite at `8be2fc5`: **2638 passed**, 0 failed.
- Next Nova batch: `PROMPT-NOVA-2026-11-29-batch-3.md` (RUN Epeolatry AM3 route), starts after Nova's usage window resets (~5pm).

### Batch 3 merge (evening 2026-11-29)

- `10529ab` Auto-Build empty rows read `empty_when_unmapped` from the mapping that was passed (default unchanged).
- `e8079bf` framework 1.2.5 from next/gearswap `1e6bbfe` (TRUSTED = 1.2.5, 1.2.4 to PRIOR): RUN Epeolatry AM3 weapon layers over generic AM3, new AM3 mode, six declared sparse destinations.
- Held: framework 1.2.6 (BLU Tizona AM3, next/gearswap `e3ff491`) until the RUN live checks pass.
- Live checks: `docs/LIVE-CHECKS-2026-11-29-BATCH3-RUN-AM3.md`. Nova batch 4: `PROMPT-NOVA-2026-11-29-batch-4.md`.

### Batch 4 merge (night 2026-11-29)

- `bb12a27` framework 1.2.7 from next/gearswap `b8f5ef7` (TRUSTED = 1.2.7, 1.2.6 to PRIOR): the bare RUN `engaged.Aftermath.Epeolatry` destination is retired; old sets there still open (contract note).
- `4e8b204` SMN routes proposal (`docs/designs/smn-routes-proposal.md`). Open: NOVA-20261129-03, NOVA-20261129-04.
- No guide-map rows: 0 exact guide matches among the 89 port pairs (T7 content backlog in the batch 4 return file).
- Live checks: section E of `docs/LIVE-CHECKS-2026-11-29-BATCH3-RUN-AM3.md`.
- Full suite at `4e8b204`: **2778 passed**, 0 failed. Nova batch 5: `PROMPT-NOVA-2026-11-29-batch-5.md`.

### Whole-diff review and player docs (Claude, night 2026-11-29)

- Reviewed v2.3.0..next/app (Nova's lane and skillchains left out) with `/code-review high`: 10 bugs, all in the
  Hotkeys page and the close/update questions, fixed one commit each with a test: `8e02e85` `189ebc7` `fb6b08f`
  `e1f59ee` `daea94f` `0439b91` `de8d9bc` `d2eadae` `eccd07f` `98e94b2`. Settings.lua Controls write and framework
  install/trusted manifests: nothing found.
- Full suite before the commits: 2790 passed, 0 failed; Hotkeys tests at each commit; test exe rebuilt,
  `check_frozen` ok.
- Open items for the owner: `docs/NEXT-UPDATE-REVIEW-2026-11-29.md` (two-bind lines, `.backups` growth, old guide
  screenshots, job-file actions act at once, version number).
- Player docs: README (page table in sidebar order, new Hotkeys/G13 rows, "What's new in this update", Coming
  next, plainer guide-data note), USER-GUIDE (JSE & PREMA name, sections in sidebar order, Hotkeys rewrite, G13
  page names and Controls switches, Update now, Fixed since 2.3.0, Planned next), new `docs/guide/hotkeys.png`
  (made-up character, throwaway folders), draft `docs/RELEASE-NOTES-DRAFT-next.md`.
- Live checks: Hotkeys sheet section H; running list rows 6-7.

### Review answers built (Claude, late night 2026-11-29)

- Hub CLAUDE-20261129-02 answered "all recommendations" (A1 B1 C2 D1 E1); Outcome added, moved to `03 Decisions/Resolved/`.
- `e5cea7c` A1: Move/Turn off on a job-file line with two binds turns off only that `send_command(...)` (one-line
  `--[=[ ]=]` block comment); single-bind lines unchanged; refuses if the bind can't be isolated. Scanner, line
  check and Change key ignore binds inside comments.
- `1504f1f` B1: `framework_writer.prune_backups` after each successful save keeps the newest 20 backups of each file in
  the profile's `.backups` and moves older ones to `.backups/archive/` (never deletes, skips journal-named backups,
  never overwrites). Covers Hotkeys, Sets, Settings, Controls and install saves.
- `6cff161` docs say 2.4.0 (README, release-notes draft, guide notes). `__version__` untouched (release.ps1 sets it).
- Live checks H7-H9 in `LIVE-CHECKS-HOTKEYS-PAGE.md` (running list row 6).
- Batch 5 (framework 1.2.8-1.2.10) was on `claude/merge-batch-5` (worktree `VN-merge-tmp`); Claude committed its
  docs there (`4f421a6`) and cherry-picked all four commits onto next/app after these (section below).

### Batch 5 merge (night 2026-11-29)

- `fb72236` framework 1.2.8 from next/gearswap `62c6ffb`: SMN `idle.Perpetuation.<Avatar>` for Ifrit, Shiva, Garuda, Titan, Ramuh, Leviathan, Fenrir (declarations only; runtime already routed them).
- `f11686a` framework 1.2.9 from `4f195c1`: `pet_midcast.Magical.Ifrit.Accuracy` (Meteor Strike, Conflag Strike in Pact Accuracy; Flaming Crush stays Hybrid).
- `cea22de` framework 1.2.10 from `4479976`: opt-in `EngagedPerpetuation` mode (default Off) with `engaged.Perpetuation` overlays (NOVA-20261129-04 option 1). TRUSTED = 1.2.10; 1.2.7, 1.2.8 and 1.2.9 are in PRIOR. First two-digit patch: app `_version_key` and Lua `version()` compare numbers, not text.
- Each manifest sha matched Nova's return file; focused tests at each step (1454 / 411 / 417 passed).
- NOVA-20261129-03 (hold Carbuncle heal TP until there's evidence) and -04 moved to Hub Resolved with an Outcome section.
- No guide-map rows (0 exact matches). Live checks: `docs/LIVE-CHECKS-2026-11-29-BATCH5-SMN.md`, running list row 8. README and the release-notes draft now name 1.2.10.
- On next/app these are cherry-picks: 1.2.8 `7dd7fc8`, 1.2.9 `74b24da`, 1.2.10 `be1a183` (the SHAs above are
  on `claude/merge-batch-5`).
- Nova batch 6: `PROMPT-NOVA-2026-11-29-batch-6.md`.

### Batch 6 merge (Claude, late night 2026-11-29)

- `3a1faea` framework 1.2.11 from next/gearswap `dc40ce0`: sparse `idle.Spirit.<Air|Fire|Light Spirit>` after
  `idle.Spirit` (Idle Normal / Perpetuation); engaged branch unchanged. Manifest and SMN.lua sha match Nova's table.
  TRUSTED = 1.2.11; 1.2.10 to PRIOR. Framework + version-pinned tests: 1473 passed.
- `1ec1821` Carbuncle heal TP research note (`docs/designs/smn-healing-ruby-tp.md`); NOVA-20261129-03 hold stays.
- NOVA-20261129-05 (Flaming Crush / Burning Strike borrowing Physical TPBonus) open for the owner; no 1.2.12.
- 0 guide-map rows. Live checks: `docs/LIVE-CHECKS-2026-11-29-BATCH6-SMN.md`, running list row 9. README and the
  release-notes draft name 1.2.11.
- Nova batch 7 (overnight, nothing for the owner): `PROMPT-NOVA-2026-11-29-batch-7.md` (cross-check e5cea7c/1504f1f,
  demo character + screenshot script prep for C2).
- Full suite at `92ed019` (A1, B1, docs): 2800 passed, 0 failed.

### 2026-11-30: batch 7 merge, My actions, sidebar icons (Claude)

- `5aac4df` hotkeys: whole-file Lua lexer; binds are string literals in code; Turn off/Move refuses calls inside expressions; scan skips `.backups`. `4e8527f` prune_backups fails closed on unreadable/odd journals; backup names skip archived names. `a44131b` Nova's fictional Adventurer demo + `tools/screenshot_guide_demo.py`. `0dbdcb9` Turn-off refusal message, live checks H10-H11. `8d4696c` My actions kept per profile (`hotkeys_my_actions`), Remove button, live check H12. Full suite 2836 passed.
- NOVA-20261129-05 answered option 1 (hybrid pacts use only Hybrid gear), moved to Resolved; Nova builds framework 1.2.12 in batch 8 (`PROMPT-NOVA-2026-11-30-batch-8.md`).
- Sidebar icons redesigned with the owner, all 12 approved, not built yet. Mockups and drawing scripts: `%USERPROFILE%/Games/Archive/Screenshots/Sidebar-Icons-2026-11-30/` (final `sidebar-mock-5.png`, two-link chain). Handoff: `%USERPROFILE%/Games/Archive/Handoffs and Prompts/NEXT-WINDOW-2026-11-30-vn-sidebar-icons.md`.
- Sidebar icons built: `vanadiel_nexus/ui/nav_icons.py` holds the 12 SVG drawings (G13 drawn as strokes, no font; chain clip circle precomputed) and renders them with `QSvgRenderer`. `NAV` now uses icon keys; `NavButton` recolours them (muted / text on hover / accent when selected) and gives the chain's gap the row background (`theme.NAV_SELECTED_BG` = solid version of the old 8% accent). Tests `tests/ui/test_nav_icons.py`. Screenshots `built-sidebar-100pct.png`, `built-sidebar-150pct.png` beside the mockups. Live check: running list row 10. Nova's demo screenshots need retaking (mention in the batch 9 prompt).

### 2026-11-30: batch 8 merge (Claude)

- `04ec1bc` framework 1.2.12 from next/gearswap `2e4fae9`: Burning Strike and Flaming Crush skip the TP Bonus layer at every pet TP (NOVA-20261129-05 option 1). Manifest sha matches Nova's return. TRUSTED = 1.2.12; 1.2.11 to PRIOR. Framework + version-pinned tests: 430 passed.
- `d4da527`..`c64cd43` Nova's app commits: batch 8 review tests, offscreen fallback fonts for screenshots, fictional addons, JSE demo text, `VN_GUIDE_SET=1` guide-size capture mode (temp folder only).
- `5b55d30` fixes for all five review findings (trailing long comment on Turn off, journal shapes in pruning, `\` + CRLF and `\z` in the lexer, LuaJIT escape decoding, `do` after a call). Nova's nine strict xfails pass as plain tests; three controls added. Full suite 2876 passed, 0 failed.
- Live checks: `docs/LIVE-CHECKS-2026-11-30-BATCH8-SMN-HYBRID.md` (running list row 11) and H13. README and the release-notes draft name 1.2.12.
- Known gap: the full suite still runs without an in-repo guard, so UI tests can auto-discover the installed Windower. Nova batch 9 item 0 moves Nova's guard into the repo (`PROMPT-NOVA-2026-11-30-batch-9.md`). C2 guide picture swap waits on batch 9 item 2.
