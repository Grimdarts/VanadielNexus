# Gear Popup Redesign (`ItemCard`)

Status: **Approved by the owner 2026-11-23**  
Visual wireframe: [gear-popup-wireframe.html](gear-popup-wireframe.html)  
Follows: [DESIGN.md](../DESIGN.md) · Addresses: `docs/GUIDE-UPGRADES-FEEDBACK-2026-11-07.md` (item 12 & Owned replacements side-by-side) and `docs/TEST-RUN-2026-11-14.md` (I-8, I-11).

---

## Why we are redesigning it

Inspecting the live `ItemCard` (`vanadiel_nexus/ui/equipment_details.py`) across **Gear**, **Guide upgrades**, and **Sets** turned up six concrete problems:

1. **It jumps across the screen.** Today `ItemCard` is a `420×640` tool window pinned to the top-right corner of the main window. Opening an item on **Gear** or **Guides** throws the card far away from the row you are looking at; opening a slot on **Sets** covers the right-hand inspector and **Owned replacements** list.
2. **It shows raw internal jargon.** Every card opens with `Item 23055`, `Slots: head`, 15–20 lines of `SOURCE-DESCRIBED BASE EFFECTS` (`Master · mab: 23 points`, `Master · haste: 8 percentage points`), a duplicate `FULL ORIGINAL DESCRIPTION`, a 64-character `Resource fingerprint:` hex hash, Python list syntax (`Augments: ['HP+60', ...]`), raw epoch timestamps (`1795401726.6062953`), `Rank: unreported · Path: unreported`, and internal disclaimers.
3. **Controls sit above the item name.** `Kept open`, `Refresh item data`, and `Close` take up the top row before the item title even starts.
4. **Hovering gets in the way when browsing.** There is no way to turn hover popups off when scanning lists.
5. **Owned copies and IDs are inconsistent across pages.**
   - On **Gear → Weapons**, REMA weapons without a stored `item_id` (such as `Nirvana`, which has 11 item IDs from Lv 75 to iLvl 119) fail name lookup and show `Item identity unavailable`.
   - On **Gear** and **Guides**, `TableItemDetails` passes no inventory snapshot data, so owned items show `Snapshot age unavailable / No uniquely bound observed copy`.
   - On **Sets**, the copy picker shows up even when you own only one copy (`Declared / allocated copy` + `Observation 1`).
6. **Comparing pieces takes too much guesswork.** Picking a replacement in **Sets → Owned replacements** puts a cramped two-column text dump inside the narrow right panel instead of a clean side-by-side FFXI comparison.

The goal is a **clean, plain-English, FFXI in-game-style item popup** that opens right beside the mouse or selected item, can be toggled off for hover in Settings, and expands into a side-by-side **In the set now / Swapping in** comparison on Sets.

---

## Visual system (`DESIGN.md` alignment)

Every color, spacing token, and font size comes straight from `DESIGN.md`:

| Token | Hex | Role in `ItemCard` |
|---|---|---|
| `bg` | `#0B1020` | Text on filled `accent` / `gold` pills |
| `surface` | `#121A2E` | Card background |
| `surface-2` | `#18223A` | Augments inset box, `Ex` tag fill, copy selector, hover states |
| `border` | `#26324D` | `1px` card border, section dividers, compare column divider |
| `text` | `#E6EAF2` | Item name, base stats, augment values, neutral stat deltas |
| `text-muted` | `#9AA6BF` | Slot/level/job meta, column labels, keyboard hints |
| `text-faint` | `#7D89A6` | Disabled/secondary labels |
| `accent` | `#22D3EE` | Wiki link, keyboard focus ring, `Pin` active border, `Swapping in` label |
| `gold` | `#E0B04A` | `Rare` tag, augments inset accent bar, `Owned` indicator |
| `success` | `#34D399` | `Owned` in an equippable bag (`Wardrobe 1–8` / `Inventory`) |
| `warning` | `#F59E0B` | `Superior` rank requirement, augment mismatch, copy shortfall, bag blocker |
| `danger` | `#F87171` | Missing item / load error notices |

**Readability on a second monitor:**
- Minimum font size is **12 px**, enforced through `theme.text_px(..., scale)` even at `90%` text scale.
- Body stats use **14 px** `Segoe UI Variable Text` with tabular numerals (`font-variant-numeric: tabular-nums`) so numbers stay aligned when comparing.
- Item title uses **16 px** semibold `#E6EAF2` (`SectionTitle` weight) so it pops cleanly at arm's length.
- Single card width: **340 px–420 px** (`380 px` default); Compare card width: **560 px–740 px** (`680 px` default). Maximum height is capped at `min(540px, available_screen_height - 48px)`.
- Colors never act alone: `Owned`, `Stored`, `Not owned`, `Rare`, `Ex`, `Planned`, and warnings always pair color with plain words.

---

## 1. What the card shows and in what order

The card is divided into **fixed header** (Zone 1), **scrollable body** (Zones 2–4), and **fixed footer** (Zone 5). Nothing technical (`Item 23055`, `SOURCE-DESCRIBED BASE EFFECTS`, `Resource fingerprint`, raw timestamps, `Rank: unreported`, Python list syntax, or internal disclaimers) is shown.

```text
┌──────────────────────────────────────────────────────────┐
│ Zone 1: HEADER (fixed)                                   │
│   Aettir                                  [Pin]  [ × ]   │
│   [Rare] [Ex] [iLvl 119]  Main · Lv 99 · RUN             │
├──────────────────────────────────────────────────────────┤
│ Zone 2: BASE STATS (scrollable body)                     │
│   DMG:263 Delay:480                                      │
│   Great Sword skill +242                                 │
│   Parrying skill +242                                    │
│   Magic Accuracy skill +188                              │
│   Enmity+10 "Lunge"+10                                   │
│   Physical damage taken II -5%                           │
│                                                          │
│ Zone 3: AUGMENTS / RANK / PATH (only if present)         │
│   ▌ Augments · Rank 15                                   │
│   ▌ Accuracy+70                                          │
│   ▌ Mag. Evasion+50                                      │
│   ▌ Weapon skill damage +10%                             │
│                                                          │
│ Zone 4: YOUR COPIES & CONTEXT                            │
│   Owned · Wardrobe 1                                     │
│   (Copy dropdown shown only if you own 2+ copies)        │
│   (Plain-English Set / Guide / Gear note if relevant)    │
├──────────────────────────────────────────────────────────┤
│ Zone 5: FOOTER (fixed)                                   │
│   BG-Wiki ↗  ▾                            Alt+I to pin   │
└──────────────────────────────────────────────────────────┘
```

### Zone-by-zone details

1. **Zone 1 — Header (fixed)**
   - **Row 1:** Item name (`16 px` semibold `#E6EAF2`, wraps cleanly over 2+ lines when needed; never elided) on the left. Two quiet `28×28` icon/ghost controls on the right: **Pin** (toggles pinned/hover state, cyan border when pinned) and **Close (`×`)**. No `Refresh item data` button in normal view.
   - **Row 2 (Tags + Meta, `12 px`–`13 px`):**
     - FFXI item flags from `res/items.lua`:
       - `Rare` (`flags & 0x8000`) — gold text `#E0B04A` on subtle gold-tinted pill.
       - `Ex` (`flags & 0x4000`) — `#E6EAF2` text on `#18223A` pill with `#26324D` border.
       - `iLvl <N>` (when `item_level > 0`, e.g. `iLvl 119`) — `#E6EAF2` muted pill.
       - `Superior <N>` (when `superior_level > 0`, e.g. `Superior 3`) — amber `#F59E0B` pill so job-point requirements stand out like in game.
     - Meta line (`12 px` `#9AA6BF`): `<Slot> · Lv <level> · <Jobs>`
       - Slot uses player wording from `item_res.slot_label(item)` (`Main`, `Sub`, `Head`, `Earring`, `Ring`, `Back`, etc.).
       - Jobs list uses uppercase abbreviations (`THF, DNC, RUN`). When all 22 jobs are allowed (`jobs == 0x7FFFFE`), collapse to **`All Jobs`**.

2. **Zone 2 — Base stats (scrollable)**
   - Renders `item_text.readable(description)` verbatim line by line (`14 px`, `#E6EAF2`, line-height `1.45`, tabular figures), keeping FFXI's familiar card scan order (`DEF:95 ...` / `DMG:263 Delay:480` first, then attributes, combat stats, special effects, and `Set:` bonus lines).
   - Lead line (`DEF:...` or `DMG:...`) renders in `600` weight so your eye anchors immediately.
   - Element icons (Private Use Area glyphs in `res/item_descriptions.lua`) continue converting cleanly to words (`Fire`, `Ice`, `Wind`, `Earth`, `Lightning`, `Water`, `Light`, `Dark`) via `item_text.readable()`.
   - Text is selectable by mouse and keyboard (`Qt.TextSelectableByMouse | Qt.TextSelectableByKeyboard`).

3. **Zone 3 — Augments / Rank / Path (conditional)**
   - **Shown only** when the inspected copy (or the set/guide target requirement when unowned) has augments, rank, or path. Omitted completely on un-augmented pieces like `Nyame Mail` or `Stikini Ring +1`.
   - Visual treatment: `surface-2` (`#18223A`) inset box with a **3 px `#E0B04A` (gold) left border** and `6 px` corner radius.
   - Header (`12 px` semibold `#E0B04A`): `Augments` — or `Augments · Path A · Rank 20` / `Augments · Rank 15` when rank/path entries are present (parsed out of the augment string instead of listed as `Rank: unreported · Path: unreported`).
   - Body (`14 px` `#E6EAF2`): Each augment line from `set_manager.split_augments()` on its own line (`Accuracy+70`, `Mag. Evasion+50`, `Weapon skill damage +10%`).

4. **Zone 4 — Your Copies & Context**
   - **Ownership & bag:** One plain-English status row:
     - Equippable bag (`Wardrobe 1–8`, `Inventory`): green dot + **`Owned · Wardrobe 4`** (normalizes Windower's bag 8 `"Wardrobe"` to **`Wardrobe 1`**).
     - Non-equippable storage (`Storage Slip 09`, `Safe`, `Storage`, `Locker`, `Satchel`, `Sack`, `Case`): gold/amber dot + **`Stored · Storage Slip 09`**.
     - Not in snapshot: muted dot + **`Not owned`** (or **`On Aynon · Safe`** if only on another character).
   - **Copy switcher (conditional):** Shown **only when `len(observations) > 1`** (e.g. The owner's 3 `Campestres's Cape`s or 4 `Herculean Boots`).
     - Label: `Your copies (3)` (`12 px` `#9AA6BF`).
     - `QComboBox` listing each copy plainly as `<Bag> — <first distinguishing augment(s)>` (e.g. `Wardrobe 4 — Pet: M.Acc.+20, Fast Cast+10%`). Changing the dropdown updates Zone 3 and the bag line for inspection without modifying any GearSwap set.
   - **Context notes (conditional — shown only when useful):**
     - **Sets:** Mismatch warning (`Set asks for different augments` / `Set asks for Path B · Rank 15`), shortfall (`You have 1 — this set needs 2`), inheritance (`From Idle.Standard`), `Needs Superior 3 — check in game`, or staged note (`Staged for Feet`). When the owned piece cleanly matches the set in that slot, add no extra filler.
     - **Guides:** Requirement vs. owned mismatch (`You have 1 — this set needs 2`, `Check augments or rank in game`) or guide target summary when unowned (`Guide asks for Path B · Rank 25`).
     - **Gear:** Tracker stage / next step (`Stage: iLvl 119 III · 100%` or `Tracker: +2 · Next: Need P. BLU Cards (Omen) for +3`).

5. **Zone 5 — Footer (fixed)**
   - **Left:** Quiet cyan text link **`<Default wiki> ↗`** (uses Settings → `Default wiki site`, e.g. `BG-Wiki ↗`) plus a compact **`▾`** menu button exposing all three sites (`BG-Wiki`, `FFXIAH`, `FFXIclopedia`, plus any saved `wikiUrl`) using `ui/item_links.py`.
   - **Right:** `12 px` `#9AA6BF` shortcut hint:
     - Hover preview: `Alt+I to keep open`
     - Pinned window: `Esc to close`

---

## 2. How it opens and closes

### Positioning (near the mouse / item, never across the screen)

Replace today's fixed top-right-of-`MainWindow` placement with anchor-adjacent placement relative to the invoking item:

1. **Determine the anchor rectangle in global screen coordinates:**
   - **Table hover (Gear, Guides, Sets Owned replacements):** The hovered row's visual rect intersected with the table viewport, plus the cursor's X position (or right edge of the row cell/column) so the card opens right next to where your eyes and mouse already are (`anchor_x + 14px`, vertically aligned near `row_y - 12px`).
   - **Grid cell hover / `Alt+I` / button:** The invoking slot card (`SlotCard`) or selected table row rect (`anchor.right() + 12px`, `anchor.top()`).
2. **Avoid covering the right-hand inspector or clipping off-screen:**
   - Compute the target screen via `QGuiApplication.screenAt(anchor_center)` (or `anchor_widget.screen()`) and read `available = screen.availableGeometry()` — **this ensures multi-monitor setups stay on whichever monitor the app is on**.
   - **Horizontal placement:** Try `left = anchor.right() + 12`. If `left + card.width() > available.right() - 8`, **or** if the anchor is inside Sets' right-hand inspector (`Owned replacements` / `Plan with any gear` list), flip to the **left** of the anchor (`left = anchor.left() - card.width() - 12`). Clamp `left` within `[available.left() + 8, available.right() - card.width() - 8]`.
   - **Vertical placement:** Start at `top = anchor.top() - 8` (or `cursor.y() - 24` when hovering wide tables). Clamp `top` within `[available.top() + 8, available.bottom() - card.height() - 8]` so the card never gets cut off by the taskbar or bottom edge.

### Hover mode vs. Settings toggle

- **New setting (`Settings → Appearance`):**
  - Label: **`Show item popups on hover`** (`QCheckBox`, stored in `settings.json` as `"hover_item_popups"`, default `True`).
  - Caption: *"When off, item details still open from the Item details button, right-click menu, or Alt+I."*
- **When hover popups are ON:**
  - Resting the mouse over a valid item row or grid cell starts a **350 ms** wake timer (matching `TOOLTIP_DELAY_MS`-class calm pacing; moving across rows resets the timer; if a hover card is already visible for an adjacent item, switch after **120 ms** so browsing down a list feels responsive).
  - Hovering onto an empty slot, `Not specified`, `Intentional empty`, `Unknown equipment`, or a section group header cancels any pending timer and dismisses an unpinned hover card.
  - Opens with `Qt.WA_ShowWithoutActivating` so focus stays on the table, grid, or search input.
  - **Pointer-grace corridor (250 ms):** Moving the pointer off the row toward and onto the open card stops the leave timer so you can read, scroll, select/copy stats, switch copies, or click `BG-Wiki ↗` / `Pin`. Once the cursor is outside both the invoker and the card for 250 ms, the card closes cleanly.
  - Hovering another item never replaces an already **pinned** card (you must unpin, close, or press `Alt+I` / click `Item details`).
- **When hover popups are OFF:**
  - Hover timers never start and mouse movement over rows/cells never pops a card.
  - All explicit triggers (**Item details** button, right-click → `Item details (Alt+I)`, and `Alt+I`) continue working identically.

### Pinned mode, dragging, and keyboard accessibility (`nothing hover-only`)

- **Opening pinned:** Clicking **Item details**, choosing `Item details (Alt+I)` from the context menu, pressing `Alt+I` while a row or slot is focused, or clicking **Pin** inside an open hover card switches the popup into **Pinned** mode.
- **Focus & keyboard navigation:**
  - Pinned cards activate cleanly and place initial focus on the **Pin** or **Copy switcher** (when visible) or card body so `Tab` / `Shift+Tab` reaches: `Pin` → `Close (×)` → `Your copies` (if shown) → selectable stats → `BG-Wiki ↗` → `▾`.
  - All controls show a clear `1px`/`2px` `#22D3EE` focus outline (`DESIGN.md`).
- **Draggable:** Dragging the header (Zone 1, outside the `Pin` / `Close` buttons) lets the player move a pinned card anywhere — including onto a second monitor next to the game window.
- **Closing:**
  - `Esc`, clicking `×`, switching pages (`on_hidden` / page change), or closing the main window dismisses the card.
  - Pressing `Esc` or clicking `×` returns focus to `self.invoker` (the table or grid slot that opened it).
  - If the underlying data refreshes (`windower_changed`, `inventory_changed`, `modelReset`, or set switch), an unpinned hover card closes immediately; a pinned card re-renders in place if its item still exists, or closes cleanly if the set/tab no longer contains it.

---

## 3. How it behaves on each page

| Page | Where it triggers | Data shown | Special behavior |
|---|---|---|---|
| **Gear** | **JSE armor** & **Weapons** tables (hover if enabled, `Alt+I`, right-click, `Item details` button). **Disabled on Goals tab** (non-equipment goals). | Base stats from `res/item_descriptions.lua`, `Rare`/`Ex`/`iLvl`/`Superior`, owned bag + augments from `inventory_snapshot` for the active character (or all characters if filtered to All), plus tracker **Stage / Next step** in Zone 4. | **Multi-ID fix:** Rows without an `item_id` (all REMA weapons like `Nirvana`, `Tizona`, `Epeolatry` and full-name JSE like `Assimilator's Keffiyeh +2`) resolve by: (1) matching `item.en` or `item.enl` in `res/items.lua`; (2) if multiple IDs match, preferring an ID **owned in the character's snapshot**, else matching `tier`/`stage` (`119` → highest `item_level`/`level`). |
| **Sets** | **4×4 slot grid** (`SlotCard` hover if enabled, `Alt+I`, right-click, `Item details`) **AND** **Owned replacements / Plan with any gear** lists (hover if enabled, `Alt+I`, right-click). | **Unstaged grid slot:** Single card with set piece, real description, augments, `Owned · Wardrobe N`, `Your copies (N)` if `N > 1`, and any mismatch / `Inherited from …` / `Needs Superior N` note.<br>**Staged or Planned grid slot:** Opens **Compare view** (`In the set now` \| `Swapping in`).<br>**Replacement / Plan list row:** Opens **Compare view** flipped to the **left** of the inspector panel. | Empty (`Not set` / `Not specified` / `Unequip`) grid slots and group headers in the replacements tree do not show hover popups. On staged/planned slots, selecting `Item details` lets you inspect both the old and new pieces side by side. |
| **Guide upgrades** | **Guide gear table** rows where `state == 'selected'` and `item_id` is set (hover if enabled, `Alt+I`, right-click, `Item details` button). | Exact `item_id` description, `Rare`/`Ex`/`iLvl`/`Superior`, owned copies for the selected `character_combo` (`Owned · Wardrobe 1` with bag 8 mapped to `Wardrobe 1`), `Your copies (N)` when multiple copies exist, and plain-English requirement/shortfall notes (`You have 1 — this set needs 2`, `Guide asks for Path B · Rank 25`). | `Omitted`, `Empty`, and `Unknown` placeholder rows do not trigger hover popups. Right-click / double-click wiki behavior stays unchanged; single card only (choosing **Compare in Sets** opens Sets' side-by-side compare view). |
| **Settings** | **Appearance** section, directly under `Default wiki site`. | **`Show item popups on hover`** checkbox (default ON) with `12 px` muted explanation text. | Toggling immediately updates `ctx.settings.set('hover_item_popups', ...)` across all pages without requiring a restart. |

---

## 4. The compare view (`In the set now` | `Swapping in`)

Designed specifically for **Sets** so the owner can read what is in the slot now and what he is considering swapping in **side by side**, solving both `Owned replacements don't show any stats` and cluttered slot inspection.

```text
┌─────────────────────────────────────┬─────────────────────────────────────┐
│ IN THE SET NOW                      │ SWAPPING IN               [Pin][ × ] │
│ Turms Leggings +1                   │ Herculean Boots                     │
│ [iLvl 119] [Superior 3]             │ [Ex] [iLvl 119]                     │
│ Feet · Lv 99 · THF, DNC, RUN        │ Feet · Lv 99 · MNK, THF, ... (+6)   │
├─────────────────────────────────────┼─────────────────────────────────────┤
│ DEF:95 HP+76 STR+14 DEX+39          │ DEF:79 HP+9 STR+16 DEX+24 VIT+10    │
│ VIT+12 AGI+53 MND+12 CHR+38         │ AGI+43 MND+11 CHR+26                │
│ Accuracy+48 Evasion+119             │ Accuracy+10 Attack+10               │
│ Magic Evasion+147                   │ ...                                 │
│ "Magic Def. Bonus"+7                │                                     │
│ Haste+3% "Inquartata"+5             │ ▌ Augments                          │
│ "Regen"+5                           │ ▌ Attack+1                          │
│                                     │ ▌ Weapon skill damage +4%           │
│                                     │ ▌ STR+10                            │
│                                     │ ▌ Accuracy+6                        │
│                                     │                                     │
│ Owned · Wardrobe 8                  │ Owned · Wardrobe 8                  │
│ Set here                            │ Copy: [Wardrobe 8 — WSD +4%, Acc+6] │
│ BG-Wiki ↗                           │ BG-Wiki ↗                           │
├─────────────────────────────────────┴─────────────────────────────────────┤
│ Key stat changes   DEF -16  ·  HP -67  ·  Accuracy -32  ·  Attack +11     │
├───────────────────────────────────────────────────────────────────────────┤
│ Shared copy count / blocker note (only if any)            Esc to close    │
└───────────────────────────────────────────────────────────────────────────┘
```

### Compare view rules

1. **Two-column layout:** Equal-width columns (`50% / 50%`, `340 px` each inside a `680 px` card, `1 px solid #26324D` vertical divider). Each column independently renders Zones 1–4 + its own quiet wiki link so you can compare two pieces' full descriptions, augments, and bags at a glance.
2. **Column header badges (`12 px` uppercase tracking):**
   - Left column: **`IN THE SET NOW`** in `#9AA6BF` (`text-muted`).
   - Right column:
     - Owned replacement / owned staged swap: **`SWAPPING IN`** in `#22D3EE` (`accent`) or `#E0B04A` (`gold` when already staged).
     - Unowned piece in *Plan with any gear*: **`SWAPPING IN · PLANNED`** in `#22D3EE`, with a subtle **`1 px dashed #22D3EE`** inner border around the right column (matching `DESIGN.md`'s dashed Planned visual language).
3. **Key stat changes strip (summary row):**
   - Sits across the bottom above the footer whenever `equipment_effects` can evaluate numeric differences between the two items (including observed augments).
   - Uses `DESIGN.md`'s **neutral signed tabular figures** in `#E6EAF2` (`DEF -16`, `HP -67`, `Accuracy -32`, `Attack +11`, `Weapon skill damage +4%`) — **never red/green good/bad color**, because losing a stat (such as `Enmity -6` or `DEF -16` for a WS piece) can be the intended trade-off.
   - Hidden cleanly when either piece cannot be parsed or when comparing an empty slot.
4. **Special compare states:**
   - **Empty current slot (`Not set` / `Unequip`):** Left column displays calm **`Nothing in this slot`** (or `Slot is unequipped in this set`) in `#9AA6BF` with no fake zero stats; right column renders the full `Swapping in` piece normally.
   - **Same item, different augments (e.g. `Ogma's Cape` → `Ogma's Cape`):** Both columns show the piece side by side with their respective Zone 3 gold augment boxes highlighted so differing augments are easy to spot (`I-11`).
   - **Blocker or allocation warning:** If the right-column copy cannot be swapped in right now (e.g. `Used in Ring 1` or `Move from Storage Slip 09 to a wardrobe first` or `On Aynon`), show a single amber `#F59E0B` notice above the footer.
   - **Scroll synchronization:** Both columns sit inside side-by-side independent scroll areas (so a short cape next to a tall body piece keeps headers and wiki links visible without giant blank gaps).
   - **Narrow screen fallback:** If `available.width() < 600` (e.g. small secondary monitor at `130%` text scale), stack `SWAPPING IN` on top and `IN THE SET NOW` underneath inside a single scrollable card.
5. **Sets inline `compare_box` cleanup note:** Today `SetsPage` squeezes a plain-text `In the set now` / `Swapping in · Preview` preview into the narrow `280–340 px` right panel (`sets.py` lines 546–564). Once the Compare popup is wired to `replacement_list` hover + `Alt+I`, the builder should confirm with the owner whether to keep a compact summary in the side panel or rely on the full Compare popup + `Compare swaps` tab so the right panel stays uncluttered.

---

## 5. Long names, long augments, and no-data states

| Edge case | How the card handles it |
|---|---|
| **Long item names** (e.g. `Pastoralist's Mantle`, `Assimilator's Keffiyeh +2`) | Title wraps cleanly onto 2 lines inside Zone 1; card width prefers `380 px` (up to `420 px` single / `740 px` compare). Never clipped with `...`. |
| **Long job lists** (e.g. `Nyame Mail`, `Stikini Ring +1`, `Herculean Boots`) | All 22 jobs (`jobs == 0x7FFFFE`) collapse to **`All Jobs`**. Mid-length lists (`MNK, THF, RNG, NIN, BLU, COR, PUP, DNC, RUN`) wrap cleanly in `12 px` `#9AA6BF` without pushing stats down. |
| **Long or many augments** (e.g. The owner's `Campestres's Cape` with 5 long pet lines) | `set_manager.split_augments()` puts each augment on its own wrapped line inside the gold inset box (`#18223A`). No horizontal overflow, no raw Python list brackets. |
| **Long item descriptions** (e.g. `Nyame Mail`, 16 stat lines) | Zone 1 (Header) and Zone 5 (Footer) remain fixed. Zones 2–4 scroll smoothly inside `QScrollArea` up to `min(540px, available.height() - 48px)` using the `DESIGN.md` `10 px` dark scrollbar. |
| **Multi-copy dropdown with long augments** | Closed `QComboBox` elides gracefully (`ElideRight`) to stay within card width; opening the popup shows full bag + augments, and picking a copy renders all lines in Zone 3. |
| **Loading item descriptions** | Header shows item name + slot/jobs immediately; Zone 2 shows calm `Loading item stats…` in `#9AA6BF` and re-renders automatically when `EquipmentService.changed` fires. |
| **Windower `res/` missing or unreadable** | Header still shows item name; Zone 2 shows a plain-English amber/red message: `"Item descriptions aren't available — check your Windower folder in Settings."` alongside a compact **`Retry`** button (only shown in error states) and the `BG-Wiki ↗` link. |
| **Unknown item / Lua typo** (e.g. `Shedier Seraweels`) | Shows the typed name (`Shedier Seraweels`) with **`Unknown item`** badge, plain note `"Not found in game item data — check the spelling in your GearSwap file."`, and a working `BG-Wiki ↗` search link. |
| **No inventory snapshot** | Base stats and tags still render normally; Zone 4 says `"No inventory scan yet — run //vn scan in game to check your bags."` instead of `"Snapshot age unavailable"`. |
| **Empty / `Not specified` / `Intentional empty` slot** | Hovering empty slots does nothing. Explicitly pressing `Alt+I` on an empty slot in Sets does not pop an empty error card (quiet status bar hint remains). |

---

## 6. Changes for whoever builds it

No app code was edited in this design pass. Here is the targeted implementation list:

1. **`vanadiel_nexus/core/item_res.py`**
   - Add `EX_FLAG = 0x4000` and `@property def ex(self) -> bool`.
   - Add `item_level: int = 0` to `Item` and populate `row.get('item_level', 0)` in `all_items()`.
2. **`vanadiel_nexus/ui/equipment_details.py`**
   - Add a `hover_popups_enabled(ctx) -> bool` helper reading `bool(ctx.settings.get('hover_item_popups', True))`.
   - Add anchor-aware positioning (`_place_card(card, anchor_rect, available, avoid_right=False)`) using the anchor's screen (`screenAt`) so cards open right next to the mouse/item, flip left near right edges or right-side inspectors, clamp inside `availableGeometry()`, and support dragging when pinned.
   - Redesign `ItemCard` around the 5-zone layout: fixed Header (`Pin`, `×`, `Rare`/`Ex`/`iLvl`/`Superior`, `Slot · Lv · Jobs` with `All Jobs`), scrollable readable description + conditional gold-accented Augments inset + plain-English Ownership & `Your copies (N)` (`N > 1` only) + conditional context lines, and fixed Footer (`<Default wiki> ↗` + `▾` site picker from `item_links.py`, `Alt+I to keep open` / `Esc to close`). Remove all internal jargon, fingerprints, raw timestamps, and `SOURCE-DESCRIBED BASE EFFECTS` duplication.
   - Add side-by-side **Compare mode** (`In the set now` \| `Swapping in`, optional neutral-signed `Key stat changes` strip via `equipment_effects`, empty-slot handling, `Planned` dashed border).
   - Update `TableItemDetails` to respect `hover_item_popups`, pass global row/cursor anchor rects, accept an optional `payload_builder(row)` callback so **Gear** and **Guides** pass real inventory copies/context, and resolve multi-ID names (`Nirvana`, `Assimilator's Keffiyeh +2`) by preferring owned inventory IDs then highest `item_level`/`level`.
3. **`vanadiel_nexus/ui/pages/settings.py`**
   - Add **`Show item popups on hover`** checkbox (`hover_item_popups`, default `True`) in `Appearance`.
4. **`vanadiel_nexus/ui/pages/gear.py`**
   - Provide a `payload_builder` to `TableItemDetails` supplying matching inventory copies (for `ctx.all_inventory()` / active character) and the row's tracker stage / next step. Keep `Goals` excluded.
5. **`vanadiel_nexus/ui/pages/guides.py`**
   - Provide a `payload_builder` supplying the selected character's matching copies (mapping bag 8 → `Wardrobe 1`), shortfall/mismatch message in plain words, and skip non-item rows (`Omitted` / `Empty` / `Unknown`).
6. **`vanadiel_nexus/ui/equipment_analyzer.py` & `vanadiel_nexus/ui/pages/sets.py`**
   - Update `card_payload` to emit plain-English ownership/context (using `set_manager.split_augments()`, no raw timestamps or Python list repr).
   - When inspecting a staged/planned grid slot, pass both baseline (`In the set now`) and staged (`Swapping in`) payloads to Compare mode.
   - Wire `replacement_list` hover (if `hover_item_popups`), `Alt+I`, and context menu `Item details (Alt+I)` to open the **Compare view** flipped left of the inspector panel.
7. **Tests (`tests/ui/`)**
   - Verify: hover toggle disables hover popups while `Alt+I`/button still opens pinned; multi-ID REMA weapon (`Nirvana`) resolves; `copies` dropdown hides when `N <= 1` and shows for `N > 1`; Compare view renders `In the set now` and `Swapping in` without red/green delta coloring; positioning flips left near right screen edge and stays on the invoking screen; scaled text stays `>= 12 px`; `Esc` closes and restores focus.
