# Packaged GearSwap framework specification

Player behavior approved on 2026-11-08. The approved framework contract v1.1 on `next/app` at `e429f79` governs this spec (including the §4/§5 wording approved and committed 2026-11-17). The managed GearSwap data contract v1 applies where the framework contract carries it forward. This is the GearSwap lane's scope for the cycle after 2.2.0.

The [player controls and Nexus editing addendum](#player-controls-and-nexus-editing-addendum) records the owner's follow-up decisions. Its contract changes are incorporated into approved v1.1; implementation and live acceptance remain separate.
The [contract v1.1 proposal](GEARSWAP-FRAMEWORK-PLAN.md#contract-v11-proposal-for-claude) preserves the 2026-11-10 engineering review history; the final contract takes precedence.

**Current status, 2026-11-18.** B0 merged `next/gearswap` `1581eae` into `next/app` at `2588c0e` on 2026-11-11. The app worktree is now at `e429f79`; its approved contract v1.1 includes the §4/§5 I/O wording committed 2026-11-17. Framework 1.0.2 is `bb4362f` and is installed in Windower (installed files independently compared during this review). This lane remains at `1581eae`; it has not imported the app-side runtime fixes. Joint Slice 1 live acceptance, S1.1 onward with the owner and Claude, remains open and still gates Phase 2. [Framework 1.0.2 review](FRAMEWORK-1.0.2-REVIEW.md) records the verdict, coverage and follow-ups. These documentation updates are uncommitted; commit only on the owner's OK.

## Goal and baseline

Players can use a packaged profile in game, read and edit their gear in familiar Lua set paths, and compare owned replacements in Nexus before applying one. The same Lua reader resolves the same literal profile data in both places. The staged reader and SMN host already demonstrate literal parsing, resolution, provenance, identity gating and cleanup offline. The installed RDM setup uses shared job logic and inventory-derived candidates. The public runtime uses declared equipment for every swap.

The GearSwap lane owns the fresh `gearswap/` tree and framework docs. The app lane owns the contract, Python writer, packaging and integration. The staged SMN proof stays separate from the package. The player's live checkout and installed Lua are outside this work.

## Slice 1 — RDM Cure

1. Load one real RDM Cure set in a disposable, explicitly bound profile. Run the native action callbacks through a normal Cure and a Cure with a declared Light day/weather overlay. After a completed or interrupted cast, return to the configured idle or engaged gear for the current status. Use the configured Fast Cast set where supplied. The normal base and applicable overlay resolve from the profile's literal data.
2. Read that same profile in Nexus through the shared resolver. Show the chosen base set and the declared overlay as identifiable set paths. Stage two owned replacements with a running tally and undo. Include an exact augmented copy, a separate conditional effect and an unsupported line shown as unknown.
3. Apply one eligible slot edit in the disposable profile. Confirm the target and affected sets in the preview, preserve unrelated bytes, and verify the applied bytes and resolved slot by readback. The second staged swap stays a comparison until separately applied. The app owns the transaction.
4. Verify character, numeric server and main-job binding on the supported Windower runtime during the player's separately authorized in-game check. Use fictional gear for checked-in tests and empty sets or commented examples in the public starter. Keep real gear in the disposable profile.

## Runtime and player commands

- Native GearSwap callbacks select a declared action base and its mode variant, then apply the declared target, buff, day/weather and subjob overlays in order. The result can be explained by the paths that contributed to it. Explicit unequip and omitted slots retain their distinct meanings.
- Gameplay actions start with player input, including action-starting commands. Gear can react to actions and state, including buff changes, through the declared routes.
- Use the shared `gs c ps` prefix. Show a short confirmation on a mode change and list current modes with `gs c ps status`. On load or reload, start from maintained defaults merged with profile shared settings and job overrides. In-game changes last for the current job session.
- General gear modes start in Normal where offered. RDM enfeebling starts in Potency, SCH Regen in Duration, and BLU magical damage gear in Damage. RUN starts with no selected rune. Optional toggles start off. Individual profiles can supply supported defaults in `Settings.lua`.

## Phase 2

| Rank | Job or feature | Player behavior |
|---|---|---|
| Must | RUN | Choose a rune directly or select an element and apply it on demand. Preserve enmity routing and the Embolden overlay. Provide Tank/Damage and spell interruption modes. |
| Must | SCH | Arts-aware shortcuts request one Arts, Addendum or stratagem action per press. Explain in chat when the current Arts cannot use the shortcut. Keep Regen Duration/Potency and magic burst controls. |
| Must | RDM | Preserve specialized enhancing and enfeebling gear routes. Cover both tiers of enspells, as well as magic burst and resistant casting choices. |
| Must | BLU | Keep the detailed physical, magical and utility spell families, including magical Damage/Accuracy. Active Chain Affinity and Efflux select declared overlays. |
| Should | Optional controls | Shared F-keys with job overrides. No active public binds. G13 mappings live in a separate optional profile sidecar, outside maintained job Lua. M1 and M2 are job-specific. M3 is shared for mode changes, item use and other common actions. Keep working Logitech M-button switching for the opt-in setup. The HUD and physical bindings for Weapon Lock and Defense Lock are part of the optional controls work. Detailed G13 assignments and layout get a separate discussion. |
| Later | Integrations | Macro books, lockstyle and GearInfo. |

Full automation stays in private work outside the public repository. Optional RUN rune auto-renew belongs in that discussion. Its trigger, conditions and stop rules are deferred. Legacy action chains, timed announcements and addon calls each require a separate carry-forward decision.

## Profile files and edits

Use plain item names in set slots where name matching is enough. Use labeled catalog references for exact augmented or bag-specific copies and for intentionally shared pieces. Group related sets by familiar paths and keep their inheritance visible. `Settings.lua` holds player defaults. `Hotkeys.lua` holds validated command IDs with shared bindings and per-job overrides. G13 mapping is separate and disabled unless enabled by the profile.

Players may edit profile data by hand. This cycle, Nexus applies eligible edits to one `Sets/<JOB>.lua` or `Equipment.lua` file per transaction, with preview, backup, revalidation and readback. Settings and hotkeys are hand-edited this cycle. The optional `Controls.lua` editor requires the revised write contract. Unsupported or ambiguous edits use copy-and-paste under the contract.

## Acceptance and rollback

- Slice 1 passes when the player can run the Cure flow in game and complete the two-swap comparison and one verified edit in Nexus. The fixture proves one inherited family, a shared equipment record, an alias, comments and CRLF, exact augment and bag cases, and a malformed-file fallback. Fictional offline fixtures and the private in-game check have separate results.
- Phase 2 Must passes when RUN, SCH, RDM and BLU load, reload and switch cleanly, the agreed routes work, and every declared set is visible in Nexus. Optional controls pass separately when they work with the module enabled, install no controls by default, and clean up only what they own.
- A bad required file or identity mismatch stops setup with a clear diagnostic. Return to the prior entry through the agreed manual rollback procedure. Restore an app edit only under the contract's transaction ownership check.

## Contract follow-up

G13 remains Phase 2 Should and optional rune auto-renew remains a separate private discussion. The addendum records the player decisions now incorporated into approved contract v1.1.

## Player controls and Nexus editing addendum

The owner confirmed the G13, modes, editing and Apply Now behavior in the follow-up `/spec` discussion on 2026-11-10 and accepted D1–D12 after the joint engineering review. He also specified three physical LCD pages, independent page switching and job-specific second-page content. The four initial jobs are RUN, SCH, RDM and BLU.

### G13 bindings and in-game overlay

- Nova designs the default layouts around G4, G10, G11 and G12. Put the most frequent and time-sensitive actions at or near those tactile anchors, then work outward by reach and importance.
- M1 and M2 can both contain main-job and subjob actions. Keep most main-job bindings in place across subjob changes. Place subjob actions where they make sense for the pairing.
- M3 is the shared home for mode switches, Defense Lock, Weapon Set and Weapon Lock. The default M3 layout groups Weapon Set on G10, Weapon Lock on G11 and Defense Lock on G12. Keep shared controls in consistent physical positions across jobs that support them. A player can add a second binding in Nexus if a mode needs to be reachable from an action page.
- The in-game overlay maps G1–G22 to their physical positions, follows the current M page and keeps the active gear-mode readout above the key map on every page.
- In Nexus, select a main job, subjob and M page, then select a key on the same physical map. An edit for a selected pairing defaults to that pairing. Offer an explicit **All subjobs** scope for that main job. It preserves existing pairing overrides unless the player explicitly chooses to clear them. G13 stays Phase 2 Should. Gear editing and Apply Now can land first.

### Shared modes and locks

| Control | Player behavior |
|---|---|
| Idle | Normal, Defensive and Recovery where the job defines those sets. Recovery is selected manually. |
| Engaged | Normal, Accuracy and Defensive where defined. Action-specific gear applies during spells and weapon skills, then GearSwap returns to the selected Engaged gear if still engaged. |
| Casting | One Normal / Magic Accuracy switch across supported resistible routes, including nukes and enfeebles. Healing follows its own route. Job-specific controls such as SCH's Regen Duration / Potency stay separate. |
| Weapon Skill | Normal / Accuracy where defined. The mode selects a variant of the matching weapon skill's set, independently of Engaged Accuracy. |
| Defense Lock | A separate control that holds the slots specified by the defense set through spells and weapon skills, subject to Weapon Lock and the player's native GearSwap disables. |
| Weapon Set | Cycles through named weapon setups defined in the job Lua, equipping the next setup on each press. A deliberate change takes effect while Weapon Lock is on and leaves it on. |
| Weapon Lock | Toggles protection for main, sub and ranged slots against automatic swaps, including casting swaps while meleeing. Other gear can still swap. It covers ammo when the selected Weapon Set specifies ammo. After a deliberate Weapon Set change it protects the new setup. |

### Physical G13 LCD and applet

- Run the optional LCD applet inside Nexus and prompt before enabling it. Support existing Logitech Gaming Software 9.x installations. Redistribute no Logitech files and load the installed DLL by absolute path.
- Use three LCD pages. Page 1 shows at-a-glance status for the active job. Page 2 varies by job and can show live recasts, timers or a compact reference. Page 3 is shared world information with the Vana'diel clock, elemental day, countdown to the next day and moon phase, using the existing SMN applet as a behavior reference.
- The buttons below the LCD navigate its pages independently of M1, M2 and M3. Changing the M page leaves the current LCD page selected. Changing jobs refreshes the job-specific content.
- SMN's existing applet is a design reference. The first supported jobs are RUN, SCH, RDM and BLU.

| Job | Page 1 status | Page 2 priority |
|---|---|---|
| RUN | Active runes first. Selected rune and Tank/Damage mode are candidate fields. | Defensive recast readiness. Valiance, Battuta and One for All are candidate fields. |
| SCH | Available stratagem charges first, alongside current Arts or Addendum. | Time until the next stratagem charge first. Regen and other support information can use the remaining space. |
| RDM | Active enspell and Casting mode are candidate fields. | Self-buff upkeep. Start with Haste II, Refresh III and Temper II as candidates. Show confirmed active status this cycle. |
| BLU | Active Chain Affinity and Efflux and Damage/Accuracy mode are candidate fields. | Spell Traits. Cycle through all active traits granted by the currently set Blue Magic spells within this page. The proposed control is the fourth LCD soft button. |

- BLU Spell Traits reads the active spell loadout and refreshes when it changes. Show verified trait tiers, account for applicable Job Point gifts and distinguish subjob-only traits from the spell-derived list. Cycling trait groups leaves Page 2 and the G13 action bank selected.
- Verify the final field list, names, tiers, timer inputs and screen fit during engineering review and hardware testing. Show an unknown field as unavailable. A missing recast value never implies readiness.

### Gear set editing and Apply Now

- Nexus supports editing an existing eligible set and duplicating an existing set. **Duplicate** captures the source's resolved slot choices as an independent set. Later slot edits to the source do not flow into the duplicate. Catalog references remain shared and the preview identifies them. Preserve explicit unequip and omitted slots. A verbatim duplicate can retain unowned pieces, which the preview flags.
- Saving a duplicate requires a supported job and set destination, such as **RDM → Idle → Defensive**. Preview the destination and slot changes before saving. An occupied destination requires an explicit, separately previewed replacement.
- **Apply Now** on an active G13 layout updates the running bindings and overlay together. **Apply Now** on gear edits makes the new set data available to the running GearSwap session. Refresh the current status set when no action is in progress. An active edited Idle set refreshes while idle. A Weapon Skill edit applies to the next matching weapon skill.
- Show live activation only after confirmation from the matching GearSwap session. A valid edit saved to disk with activation pending or unsuccessful must be distinguishable from a live update. A rejected candidate leaves the previous active configuration in use. The approved v1.1 contract defines the safe activation point, confirmation and recovery.

### Acceptance checks

- On the physical G13, compare the overlay's positions to the pad and press mapped keys on each M page. Switch subjobs and verify the expected action changes alongside stable main-job positions. A pairing-only editor change leaves another pairing unchanged. An explicit all-subjobs change has the scope previewed by Nexus.
- Change Engaged Accuracy and check that Weapon Skill Accuracy retains its value. Select Recovery manually. Verify an ordinary Defensive Engaged set returns after an action and that Defense Lock holds through it. Cycle through the weapon setups defined in the job Lua and verify the list wraps. While meleeing with Weapon Lock on, cast a spell whose set specifies a different weapon and verify the weapon stays equipped while eligible gear swaps. Cycle to another weapon setup while locked and verify the next spell respects the new setup. Turn Weapon Lock off and verify the spell can swap weapons again.
- Enable G13 support and verify the applet prompt. On physical hardware, navigate all three LCD pages, change M pages while viewing job information, and switch supported jobs. The LCD page selection is independent of the action bank, job content follows the active job, and the world page stays available.
- Check SCH charge availability and recovery, RUN defensive recasts and RDM self-buff status against the game. Change BLU's equipped spells and verify the trait list refreshes. Cycle through the whole list and verify that the LCD stays on Page 2 and the active G13 action bank stays selected.
- Duplicate an Idle set, change a slot in the original and verify the duplicate retains its copied choice. Preview and apply a new set to a supported destination. Verify immediate active Idle refresh, next-use Weapon Skill behavior and the distinction between saved and live when activation fails.

### Contract changes incorporated into v1.1

The following table preserves the original review scope. These are no longer pending contract requests; use the approved contract for the exact protocol and write boundaries.

| Contract sections | Change for Claude and Nova to review |
|---|---|
| §§2, 4, 5, 7 | Define the optional G13 layout data, pairing and all-subjobs precedence, validation, and the Nexus editor's allowed writes. Define the shared runtime state the overlay and editor use. |
| §§4, 7, 8 | Specify mode and lock behavior, writable set destinations and the state that Nexus and the overlay can display. Resolve lock coverage and precedence with action routes in the engineering plan. |
| §5 | Permit creating a new set definition at a supported destination. Define how an independent duplicate preserves slot choices, including catalog references and changes that would require more than one file. Retain preview, backup, revalidation and readback. |
| §§4, 5, 7 | Specify live activation for G13 layouts and gear data. Bind requests and confirmations to the right session and saved revision. Define action-safe activation, rejected updates and recovery. |
| §§1–3, 6, 7 | Define optional LCD applet packaging, install prompt, supported Logitech prerequisites, data exchange and hardware acceptance. Use the installed Logitech runtime under the approved support boundary. |
