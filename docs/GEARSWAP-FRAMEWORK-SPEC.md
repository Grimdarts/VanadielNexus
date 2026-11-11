# Packaged GearSwap framework specification

Player behavior approved on 2026-11-08. The approved framework contract on `next/app` at `b03f845` governs this spec. The managed GearSwap data contract v1 applies where the framework contract carries it forward. This is the GearSwap lane's scope for the cycle after 2.2.0.

## Goal and baseline

Players can use a packaged profile in game, read and edit their gear in familiar Lua set paths, and compare owned replacements in Nexus before applying one. The same Lua reader resolves the same literal profile data in both places. The staged reader and SMN host already demonstrate literal parsing, resolution, provenance, identity gating and cleanup offline. The installed RDM setup uses shared job logic and inventory-derived candidates. The public runtime uses declared equipment for every swap.

The GearSwap lane owns the fresh `gearswap/` tree and framework docs. The app lane owns the contract, Python writer, packaging and integration. The staged SMN proof stays separate from the package. The player's live checkout and installed Lua are outside this work.

## Slice 1 — RDM Cure

1. Load one real RDM Cure set in a disposable, explicitly bound profile. Run the native action callbacks through a normal Cure and a Cure with a declared Light day/weather overlay. After a completed or interrupted cast, return to the configured idle or engaged gear for the current status. Use the configured Fast Cast set where supplied. The normal base and applicable overlay resolve from the profile's literal data.
2. Read that same profile in Nexus through the shared resolver. Show the chosen base set and the declared overlay as identifiable set paths. Stage two owned replacements with a running tally and undo. Include an exact augmented copy, a separate conditional effect and an unsupported line shown as unknown.
3. Apply one eligible slot edit in the disposable profile. Confirm the target and affected sets in the preview, preserve unrelated bytes, and verify the applied bytes and resolved slot by readback. The second staged swap stays a comparison until separately applied. The app owns the transaction.
4. Verify character, numeric server and main-job binding on the supported Windower runtime during the player's separately authorized in-game check. Use fictional gear for checked-in tests and empty sets or commented examples in the public starter. Keep real gear in the disposable profile.

## Runtime and player commands

- Native GearSwap callbacks select declared set paths from action, target, buffs, day/weather, subjob and modes, in that order. The result can be explained by the paths that contributed to it. Explicit unequip and omitted slots retain their distinct meanings.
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
| Should | Optional controls | Shared F-keys with job overrides. No active public binds. G13 mappings live in a separate optional profile sidecar, outside maintained job Lua. M1 and M2 are job-specific. M3 is shared for mode changes, item use and other common actions. Keep working Logitech M-button switching for the opt-in setup. The HUD, weapon locks and defense precedence are part of the optional controls work. Detailed G13 assignments and layout get a separate discussion. |
| Later | Integrations | Macro books, lockstyle and GearInfo. |

Full automation stays in private work outside the public repository. Optional RUN rune auto-renew belongs in that discussion. Its trigger, conditions and stop rules are deferred. Legacy action chains, timed announcements and addon calls each require a separate carry-forward decision.

## Profile files and edits

Use plain item names in set slots where name matching is enough. Use labeled catalog references for exact augmented or bag-specific copies and for intentionally shared pieces. Group related sets by familiar paths and keep their inheritance visible. `Settings.lua` holds player defaults. `Hotkeys.lua` holds validated command IDs with shared bindings and per-job overrides. G13 mapping is separate and disabled unless enabled by the profile.

Players may edit profile data by hand. This cycle, Nexus applies eligible edits to one `Sets/<JOB>.lua` or `Equipment.lua` file per transaction, with preview, backup, revalidation and readback. Settings, hotkeys and optional sidecar configuration are hand-edited this cycle. Unsupported or ambiguous edits use copy-and-paste under the contract.

## Acceptance and rollback

- Slice 1 passes when the player can run the Cure flow in game and complete the two-swap comparison and one verified edit in Nexus. The fixture proves one inherited family, a shared equipment record, an alias, comments and CRLF, exact augment and bag cases, and a malformed-file fallback. Fictional offline fixtures and the private in-game check have separate results.
- Phase 2 Must passes when RUN, SCH, RDM and BLU load, reload and switch cleanly, the agreed routes work, and every declared set is visible in Nexus. Optional controls pass separately when they work with the module enabled, install no controls by default, and clean up only what they own.
- A bad required file or identity mismatch stops setup with a clear diagnostic. Return to the prior entry through the agreed manual rollback procedure. Restore an app edit only under the contract's transaction ownership check.

## Contract changes requested

None. G13 remains Phase 2 Should. Optional rune auto-renew is deferred to a separate private discussion.
