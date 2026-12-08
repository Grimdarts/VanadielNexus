# Engineering review of inventory moves

Reviewed the S6/S7 plan against the v2.4.0 addon and app bridge, the current Inventory page, and the Windower implementation used by Itemizer. Findings are in order of player impact.

## Findings

### 1. A submitted move can succeed after the app loses its reply

**Plan edit.** Keep one game operation in flight. Before dispatch, capture the matching copies and counts in both bags. Use Windower's item events to wake a later cache read and verify that the source lost exactly the requested amount and the destination gained it. Confirm the changed destination slot or stack from the before and after reads. For a two-leg move, resolve the next leg from that observed Inventory arrival. A nonempty destination slot, an event alone, or a successful Lua call is insufficient. Use the add/remove item events as hints and a bounded poll of the affected bags as a fallback. [Windower events](https://github.com/Windower/Lua/wiki/Events)

Use 0.5 seconds as the initial minimum between submissions and wait longer whenever the server has yet to confirm. Use elapsed time from the socket clock and keep work nonblocking in the addon frame loop. Fixed spacing alone still lets the client act on stale slots. On a silent timeout, reconcile both bags and stop dispatch if the outcome remains uncertain. If leg one completed and leg two did not, report the intermediate location when known, for example “3 Echo Drops are in Inventory.” Continue past definite preflight skips. Require a fresh scan and explicit review after an unconfirmed move.

Distinguish a missing game confirmation from a lost UDP reply. The app asks for status with the same job ID and the addon returns its recorded progress or terminal result. A duplicate start must return that record without moving the item again. On cancel, finish observing the submitted operation and send no further mutations. On zone transition, invalidate pending callbacks at the existing inventory-readiness boundary and halt dispatch. After bags are ready, reconcile any in-flight step and report its last confirmed location and remaining work. Apply the same stop on logout or session replacement and refresh before retrying. [Addon inventory readiness and frame loop](../vanadiel_nexus/resources/VanadielNexus.lua)

### 2. Direct moves exist, and ID plus bag can select the wrong copy

**Plan edit.** Windower's documented get/put calls use main Inventory and default to one unit. Current Itemizer uses `windower.ffxi.move_item(from_bag, to_bag, slot, count)` for direct transfers, and the retail game also supports direct bag-to-bag moves. Prove the direct API first. A free main Inventory slot is relevant to a get/put route and S7. Choose a fallback before dispatch if direct transfer is unsupported on the installed build. Never switch routes after an uncertain result. [Windower get/put API](https://github.com/Windower/Lua/wiki/FFXI-Functions) · [Itemizer source](https://github.com/Windower/Lua/blob/dev/addons/itemizer/itemizer.lua) · [Retail storage update](https://forum.square-enix.com/ffxi/threads/59174-February-10-2022-%28JST%29-Version-Update)

The Inventory page consolidates by name and augment text across characters and bags. Have the player pick a source bag and quantity from a named character and world. Preserve the chosen copy's augment identity. For distinguishable gear, carry a live copy discriminator derived from extdata or skip when the saved choice cannot identify a unique copy. Resolve the live slot immediately before sending and skip equipped or bazaar copies using the actual slot's equipment and status data. Keep saved and imported inventories usable for drafting. Require live data to execute, and exclude imported pseudo-bags, Porter slips as virtual sources, and Recycle from execution. [Inventory page](../vanadiel_nexus/ui/pages/inventory.py) · [Inventory consolidation](../vanadiel_nexus/core/inventory.py)

Use live per-bag access and positive capacity, with distinct reasons for a locked, full or temporarily inaccessible bag. Safe access includes supported Nomad Mog services. Storage has its own access rules. Locker availability also depends on its lease and location setting. Seeing a bag in a scan only establishes visibility. Keep location-blocked rows waiting, and test locked wardrobes and location changes in later live checks. [Windower bag API](https://github.com/Windower/Lua/wiki/FFXI-Functions) · [Mog House and Locker access](https://ffxiclopedia.fandom.com/wiki/Mog_House) · [Square Enix on Storage access](https://forum.square-enix.com/ffxi/archive/index.php/t-36878.html)

### 3. A transfer and a stack merge are separate operations

**Plan edit.** Use the resource stack limit and live destination capacity. For M1, require a free destination slot before a transfer, even when the bag has a partial stack. Only relax this once a full-bag merge is proven live. Current Itemizer calls `stack_items(bag)` separately. Check its bag-wide effects before adopting it for a selected-item operation. Confirm the transfer first, then confirm that the moved item's total count is unchanged and its partial stacks are consolidated. If stacking times out after a confirmed transfer, report “Moved to Mog Case. Stacks could not be confirmed” and retain the successful move. [Itemizer stacking implementation](https://github.com/Windower/Lua/blob/dev/addons/itemizer/itemizer.lua)

### 4. Pin the move protocol to the verified character session

**Plan edit.** Port 5017 receives addon JSON. Port 5018 is the app's legacy command fallback. The released 1.7.0 addon advertises its own dynamically allocated command port. Add a move capability to verified session state and bump the addon version. Send bounded `MOVE_START`, `MOVE_STATUS`, and `MOVE_CANCEL` messages to the pinned session port. Include the session ID, challenge, job ID, and character/world identity. Return `MOVE_PROGRESS` and `MOVE_RESULT` as additive JSON messages with their own per-job revision, so reordered progress cannot replace a terminal result or interfere with inventory snapshot ordering. Keep a bounded cache of recent results for recovery. When complete, request or publish a fresh inventory snapshot through the existing path.

Preserve the current SCAN, heartbeat, snapshot and layout messages and envelopes. App 2.4.0 will ignore the additive move messages from a newer addon. The newer app must suppress Run now and keep planning available when the old addon's verified state lacks the capability. Send no move through the generic command path or the legacy fallback. Switching the visible character must not redirect or cancel an operation owned by another session. [UDP bridge](../vanadiel_nexus/bridge/udp.py) · [Addon message handling](../vanadiel_nexus/resources/VanadielNexus.lua)

A mixed-version install has one Setup caveat. App 2.4.0 compares the installed Lua file with its bundled copy and labels every mismatch an older version. Clicking Install can overwrite the newer addon with 1.7.0 and remove move support on reload. Include that case in the compatibility check. In the newer app, recognize an installed newer version and preserve it. [Setup addon check and install](../vanadiel_nexus/core/setup_check.py)

### 5. One addon must own each field-item command

**Plan edit.** For S7, use Windower's outgoing-text event. Pass through text already blocked by another handler, usable items already in Inventory, ambiguous names and unrelated commands. Intercept only a recognized, eligible consumable with a single valid source in Satchel, Sack or Case and room in Inventory. Leave rings and gear alone. Ninjutsu tools consumed by casting use a separate command path and do not belong in the `/item` hook. For an accepted pull, suppress the original once, confirm the arrival, preserve its target, and replay once through Windower input with a one-shot bypass. Start live testing with `<me>` and verify target semantics before replaying commands that depend on the current selection.

When Itemizer is loaded with AutoItems on or unknown, let it handle `/item` and show the agreed notice. Read or otherwise positively verify the effective setting before offering to issue the toggle, since toggling an already-off setting enables it. Verify the result before Nexus takes over, including after addon load or reload. Bring this guard into M4. M5 can finish the notice UI and documentation.

Use a per-command record of source bag, arrival slot, count pulled, and the pre-pull Inventory count. Replay only after arrival and wait for the matching consumption or a definite game failure before returning anything. Return only verified leftovers attributable to the pull to the original bag, then apply the confirmed stack merge there. If the action, leftover count, or destination is uncertain, leave the item in Inventory and tell the player where it was last confirmed. [Windower outgoing text event](https://github.com/Windower/Lua/wiki/Events) · [Itemizer AutoItems and replay](https://github.com/Windower/Lua/blob/dev/addons/itemizer/itemizer.lua)

## Recommended M1 scope

Keep M1 → M2 → M3 → M4 → M5. Define the single-move session and result contract in M1. Build persistence and batching in M2 and expose them in M3. Require the Itemizer ownership guard for M4 live testing.

1. On one character, use an addon command to move a specified quantity of a cheap stackable from Satchel to Case. Give Case one free slot and an existing partial stack. Prove the direct transfer and subsequent merge using before and after counts and a result the desktop bridge can receive.
2. Repeat with a full destination and verify a readable skip while the source count stays the same. Query an already completed job again and verify the cached result returns with zero additional items moved.
3. Cover delayed cache updates, a silent move, cancellation, zoning, and the Inventory intermediate state of any fallback with the offline Lua harness. In the live run, interrupt a paced test with a zone change and confirm the report and refreshed bags agree about the item's location.


## M1 wire contract

The verified state from addon 1.8.0 advertises `move_protocol: 1` and `move_last_job_id`. The second field is the latest accepted numeric start ID for this addon load. Send only to the port of the verified character session.

```text
MOVE_START|session_id|challenge|job_id|character|server|item_id|source_bag|destination_bag|count|extdata
MOVE_STATUS|session_id|challenge|job_id|character|server
MOVE_CANCEL|session_id|challenge|job_id|character|server
```

Use increasing job IDs from 1 through 2147483647. Keep the same ID when asking about a submitted move. The addon keeps its latest 32 results. It ignores an already used ID after its result leaves the cache. Start IDs are scoped to the addon load. If the challenge changes, the old job can finish observing the submitted step, but it will send no new steps and the new challenge cannot resume it. A start accepted while another move is running returns a skip. M2 should use one outstanding job at a time and refresh before letting the player explicitly retry an uncertain result.

Use `-` for an unspecified copy discriminator on stackable items. Nonstackable items require the exact 24-byte Windower extdata as 48 hex digits. A request with more than one matching stack or copy is skipped. Counts apply to one source stack. The in-game M1 command is limited to stackable items from Satchel, Sack and Case, with one matching source stack.

`MOVE_PROGRESS` and `MOVE_RESULT` carry `session_id`, `challenge`, `listen_port`, `job_id`, `revision`, `character`, `server`, `item_id`, `count`, `last_confirmed_bag`, `status` and `message`. The bridge receives these on `move_message` for the originating verified session. The job revision is independent of inventory snapshot ordering. A `MOVE_RESULT` is terminal. Status queries replay the current message and preserve its revision. Terminal statuses include `moved`, `skipped`, `stopped`, `unconfirmed`, `merge_unconfirmed` and `uncertain_session`. `merge_unconfirmed` preserves a confirmed transfer to the destination. `last_confirmed_bag` is the source until arrival is proven, and is a last observation if the next step could not be confirmed.

Windower’s stack operation applies to the whole destination bag. M1 only submits it when other item types have no competing partial stacks and their stack limits are known. If those checks block a merge, the addon reports where the items arrived and leaves the stacks alone. [Windower Itemizer source](https://github.com/Windower/Lua/blob/dev/addons/itemizer/itemizer.lua)
