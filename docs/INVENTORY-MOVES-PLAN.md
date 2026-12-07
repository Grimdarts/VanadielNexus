# Inventory moves and field items: plan (next update)

Status: decisions agreed with Jason on 2026-12-07 (phone discussion). Running-list items S6 and S7.
Author: Claude. Branch `next/app`, worktree `C:\Users\Jason\Games\VN-app`.
Next step before building: `/plan-eng-review` on this file, then `/plan-design-review` for the Inventory page pieces.

## Why

- Players move items between bags today with Organizer or Itemizer, or by hand in the game menus.
- Jason wants Nexus to do it, so players don't need those addons for moving items.
- Later, a phone companion app will let players plan moves while away from the game and run them with one button
  when they log back in. This update builds the part the phone app will reuse.
- In the field, players want medicines (Echo Drops and so on) kept in the Satchel/Sack/Case, not in inventory,
  and pulled out only when used.

This is the first Nexus feature that changes things in game instead of only reading them. Keep it careful:
small steps, checked one at a time, and say plainly what happened.

## Decisions (Jason, 2026-12-07)

| # | Question | Decision |
|---|---|---|
| 1 | How moves are picked | Tick items on the Inventory page, then **Move to… [bag]**. Drag and drop later. |
| 2 | Run now or plan first | One **Planned moves** list. In game and able to run → "Run now" is offered. Otherwise the moves wait in the list. Same list the phone app uses later. |
| 3 | A planned move can't happen | Skip it, finish the rest, then show a short report ("2 of 15 skipped: Safe is full"). |
| 4 | Field items: which bags | Satchel, Sack and Case. Not Safe/Storage/Locker (Mog House only anyway). |
| 5 | Leftovers after use | Put the rest back in the bag it came from. On by default, setting to turn it off. |
| 6 | Warp Ring / Dim. Rings | **Out of scope.** The GearSwap framework already does this (Win+W warp, Win+Q Dim. Ring; `tier2.start_enchant`). Nexus never equips or uses rings. The framework finds rings only in inventory and wardrobes, so the Move feature is how a player gets a ring there. |
| 7 | Itemizer | If Itemizer is loaded while Nexus field items are on, warn once and offer to turn off Itemizer's AutoItems, so both don't grab the item. |

## How it works

### Moving (S6)

Windower's Lua API has two calls: `windower.ffxi.get_item(bag, index, count)` (bag → inventory) and
`windower.ffxi.put_item(bag, index, count)` (inventory → bag). Every move between two non-inventory bags is two
steps through main inventory: Safe → Inventory → Wardrobe 3.

```
Inventory page ──tick + Move to…──► Planned moves (saved in data/, per character)
                                         │ Run now (game connected, conditions met)
                                         ▼
 app bridge (udp.py) ──"move job" (list of item id, from bag, to bag, count)──► VanadielNexus addon
                                                                                 │ one step at a time, ~0.5 s apart
                                                                                 │ re-read bags after each step
 app ◄──progress + result per move (done / skipped + reason)──────────────────────┘
```

- The addon does the moves; the app never sends raw packets.
- Pacing about 0.5 s per step, like Itemizer. After each step the addon re-reads the bags and confirms the item
  arrived before the next step. If it didn't arrive after a short wait, that move is marked failed and the job
  goes on to the next one.
- A job can be stopped from the app at any time; finished moves stay done.
- Moves are matched by item id plus bag, not slot number, because slots change as items move.

### Checks before each move (plain words in the report)

| Check | Message example |
|---|---|
| Safe/Storage/Locker need the Mog House (or Nomad Moogle) | "Safe only opens in your Mog House." |
| A free inventory slot to pass through | "Inventory is full: free one slot so items can pass through." |
| Room in the target bag | "Wardrobe 3 is full." |
| Item still there (bags may have changed since planning) | "Echo Drops are no longer in your Satchel." |
| Equipped item | "Can't move Nexus Cape: you're wearing it." |
| Item in your bazaar | "Can't move it while it's in your bazaar." |
| Wardrobe takes equipment only | "Wardrobes only hold gear." |
| Bag not unlocked | "You don't have Wardrobe 5 yet." |

Moves that would fail on location (e.g. Safe while in the field) stay in Planned moves instead of being skipped,
and the page says "Waiting for the Mog House".

### Planned moves list

- Saved per character in `data/` so it survives restarts (and later syncs with the phone app).
- Each row: item, count, from bag, to bag, status (waiting / ready / done / skipped + reason).
- Buttons: Run now, Remove, Clear finished.
- When the game connects, the page says how many moves are ready ("6 planned moves ready. Run now?"). It never
  starts moves on its own.

### Field items (S7)

- When the player uses `/item "Echo Drops" <me>` (typed, macro, or hotkey) and the item isn't in inventory, the
  addon pulls one stack from Satchel, Sack or Case, waits for it to arrive, then sends the original command.
- Leftovers: after the item is used, the rest of the pulled stack goes back to the bag it came from (setting,
  on by default). Only what Nexus pulled goes back; items the player already carried stay.
- Setting "Use items from Satchel, Sack and Case" on the Settings page (on by default once released, plain wording).
- Only usable items (medicines, food, tools). Gear and rings are left to GearSwap and the framework.
- Itemizer clash: if Itemizer is loaded and its AutoItems is on, show a one-time notice with a button to turn
  AutoItems off (`//itemizer autoitems`), or the player can turn the Nexus setting off instead.

## Slices (small, each tested before the next)

| Slice | What | Done when |
|---|---|---|
| M1 | Addon: `move` command, one item, with pacing, stack merge in the target bag, arrival check and result message back to the app. Lua tests (lupa) for the step logic. Addon version bump. | One move works live, failure reasons come back |
| M2 | App core: Planned moves model + saving, checks table above, job runner over the bridge. Tests with a fake bridge. | Suite green, no UI yet |
| M3 | Inventory page: tick items, Move to…, Planned moves panel, Run now, report. Design review first. | Live check: move 5 items Safe → Wardrobe, one deliberate failure |
| M4 | Field items in the addon: pull-then-use for `/item`, put leftovers back, setting. | Live check: Echo Drops from Satchel in the field, leftovers return |
| M5 | Itemizer notice, User Guide section, release notes, live-check sheet. | Jason's live test |

Drag and drop and the phone app come later and reuse M2's Planned moves list.

## Settled later (Jason, 2026-12-07)

| # | Question | Decision |
|---|---|---|
| 8 | Merge stacks | **Yes.** After a move or a leftover put-back, merge partial stacks of the same item in the target bag into as few stacks as possible, so the player ends with one partial stack, not several. Done by the addon as part of the same job (same pacing and arrival checks). Applies to field-item leftovers too. |
| 9 | Pacing | Start at 0.5 s per step; tune during Jason's in-game live test (M1/M3 live checks). |
| 10 | Characters | One character at a time. Multibox moves are out of scope until Blunt can test them. |
