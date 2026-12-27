# Inventory moves and field items: plan (next update)

Status: decisions agreed with the owner on 2026-12-07 (phone discussion). Running-list items S6 and S7.
Author: Claude. Branch `next/app`, worktree `%USERPROFILE%\Games\VN-app`.
Next step before building: `/plan-eng-review` on this file, then `/plan-design-review` for the Inventory page pieces.

## Why

- Players move items between bags today with Organizer or Itemizer, or by hand in the game menus.
- The owner wants Nexus to do it, so players don't need those addons for moving items.
- Later, a phone companion app will let players plan moves while away from the game and run them with one button
  when they log back in. This update builds the part the phone app will reuse.
- In the field, players want medicines (Echo Drops and so on) kept in the Satchel/Sack/Case, not in inventory,
  and pulled out only when used.

This is the first Nexus feature that changes things in game instead of only reading them. Keep it careful:
small steps, checked one at a time, and say plainly what happened.

## Decisions (owner, 2026-12-07)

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

### Planned moves: two lists (owner, 2026-12-08)

Players make every move in the app. Nobody types a move command in game. When you pick **Move to…**, the app
sorts the move into one of two lists by the bags it needs:

| List | Which moves | When its button works |
|---|---|---|
| **Moves you can do anywhere** | Only Inventory, Satchel, Sack, Case and Wardrobes 1-8 | Whenever you're logged in and your bags have loaded. **Run these moves** is lit. |
| **Moves for your Mog House** | Anything to or from Safe, Safe 2, Storage or Locker | Only when the game says those bags are open (your Mog House, or a Nomad Moogle). Until then the button stays grey and reads *Go to your Mog House to run these*. |

- The addon reports whether the Mog House bags are open with each state update. It reads this from Windower's
  bag info (`enabled`), so a Nomad Moogle counts too. When that changes, the app lights or greys the button.
- Moves never start by themselves. Entering the Mog House only lights the button. The player presses it.
- A Mog House move that has its own field leg, such as Safe → Wardrobe 3, stays one move on the Mog House list.
- Each list is saved per character in `data/`, so the lists survive restarts. The phone app reuses them later.
- Each row shows the item, count, from bag, to bag and status (waiting / ready / moving / done / skipped + reason).
- Buttons: Run these moves, Stop, Remove, Clear finished. After a run, the app shows a short report
  ("13 moved, 2 skipped: Wardrobe 3 is full").

### No in-game command for players

Addon 1.8.0 (M1) has a `//vn move <bag> <bag> <item id> <count>` chat command. Nova built it for testing the
addon on its own. Players should not need it, and it should not appear in `//vn help`. M2 takes it out of the help
line and keeps it as a hidden developer command, or removes it. The M1 behaviour gets its live test through the app
in M3, not by typing the command.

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
| M1 | Addon: `move` command, one item, with pacing, stack merge in the target bag, arrival check and result message back to the app. Lua tests (lupa) for the step logic. Addon version bump. | **Built** 2026-12-08 (Nova, addon 1.8.0, `af82899`). Live test happens through the app in M3 (owner, 2026-12-08) |
| M2 | App core: the two lists (anywhere / Mog House) with saving, the checks table above, and a job runner over the bridge. Addon reports whether the Mog House bags are open, and the chat command leaves `//vn help`. Tests with a fake bridge. | Suite green, no UI yet |
| M3 | Inventory page: tick items, Move to…, the two lists with their buttons (Mog House button grey outside), Stop, report. Design review first. | Live check, all from the app: a field move (Satchel → Case with stack merge), a full bag, zoning mid-move, then 5 items Safe → Wardrobe in the Mog House with one deliberate failure |
| M4 | Field items in the addon: pull-then-use for `/item`, put leftovers back, setting. | Live check: Echo Drops from Satchel in the field, leftovers return |
| M5 | Itemizer notice, User Guide section, release notes, live-check sheet. | The owner's live test |

Drag and drop and the phone app come later and reuse M2's Planned moves list.

## Settled later (owner, 2026-12-07)

| # | Question | Decision |
|---|---|---|
| 8 | Merge stacks | **Yes.** After a move or a leftover put-back, merge partial stacks of the same item in the target bag into as few stacks as possible, so the player ends with one partial stack, not several. Done by the addon as part of the same job (same pacing and arrival checks). Applies to field-item leftovers too. |
| 9 | Pacing | Start at 0.5 s per step; tune during the owner's in-game live test (M1/M3 live checks). |
| 10 | Characters | One character at a time. Multibox moves are out of scope until a multibox tester can try them. |
| 11 | How players start moves | **From the app only.** No in-game typing. (owner, 2026-12-08) |
| 12 | Field vs Mog House | Moves between bags you can open anywhere run in the field. Moves that need Safe, Storage or Locker go on their own list, and its button only works in the Mog House. (owner, 2026-12-08) |
| 13 | When to live test | After all building is done, in one session from `docs/LIVE-TEST-RUNNING-LIST.md`. M1 isn't tested on its own. (owner, 2026-12-08) |
