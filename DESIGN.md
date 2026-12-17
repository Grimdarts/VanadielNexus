# Vana'diel Nexus Design System

Status: DRAFT for the owner's approval (2026-10-29). Applies to the Qt (PySide6) rebuild.
Visual preview: `docs/design-preview.html`.

## Feel

A calm, dark companion window that sits next to the game for hours. It borrows the icon's materials: **night-sky navy, crystal cyan, and gold**. Cyan means "you can click this". Gold means "progress and treasure" (gear you own, upgrades, completion). Everything else stays quiet so those two colors carry meaning.

Rules of thumb:
- One bright button per screen, at most. Everything else is quiet.
- Color always means something. No decorative color.
- Readable from a second monitor at arm's length: nothing smaller than 12px, body text 14px.

## Color

| Token | Hex | Use |
|---|---|---|
| `bg` | `#0B1020` | Window background |
| `surface` | `#121A2E` | Sidebar, cards, tables |
| `surface-2` | `#18223A` | Hovered rows, inputs, dropdowns |
| `border` | `#26324D` | Dividers, input outlines |
| `text` | `#E6EAF2` | Main text |
| `text-muted` | `#9AA6BF` | Labels, secondary info |
| `text-faint` | `#7D89A6` | Hints, disabled text |
| `accent` (crystal) | `#22D3EE` | Primary button, links, focus ring, selected item |
| `accent-strong` | `#0EA5C6` | Primary button hover/pressed |
| `gold` | `#E0B04A` | Owned gear, upgrade progress, completion, the app name |
| `success` | `#34D399` | Running / installed / OK |
| `warning` | `#F59E0B` | Needs attention (setup incomplete, conflict) |
| `danger` | `#F87171` | Destructive actions, errors |

Text on `accent` and `gold` fills is `bg` navy, never white. All text/background pairs above meet WCAG AA contrast.

## Typography

| Role | Font | Size / weight |
|---|---|---|
| App name, page titles | **Cinzel** (bundled in resources/fonts, SIL Open Font License; echoes the icon's serif letters) | 22px, 600 |
| Section headings | Segoe UI Variable | 16px, 600 |
| Body, tables, inputs | Segoe UI Variable | 14px, 400 |
| Labels, captions | Segoe UI Variable | 12px, 500 |
| Numbers (counts, stats, item quantities) | Segoe UI Variable, tabular figures | same as context |

A Settings option scales all text 90% to 130%. Qt also follows Windows display scaling, so 4K monitors stay crisp.

## Layout

- **Left sidebar** (220px, collapses to a 64px icon rail below 1000px window width): Gear, Wishlist, Inventory, Addons, Hotkeys, Settings. The selected item gets a cyan bar and cyan text.
- **Top bar** (52px): page title on the left; character and job picker, **Setup status** pill, and update notice on the right.
- **Content**: a toolbar row (search, filters, the page's one primary action), then the main table or cards. Toolbars wrap to a second line instead of overflowing; rarely used actions live in a "⋯ More" menu.
- Minimum window 900×600. The app remembers size, position and monitor.
- Detail panels open on the right side of the content (for example, an addon's settings), and close with Esc.

## Spacing and shape

- 4px grid: 4, 8, 12, 16, 24, 32.
- Page padding 24px; card padding 16px; gap between controls 8px.
- Corner radius: 6px for inputs and buttons, 10px for cards and panels.
- Table rows 36px tall, with a subtle zebra stripe (`surface` / `surface-2` at 50%).

## Components

**Buttons**
- **Primary**: cyan fill, navy text. One per screen (for example "Add gear").
- **Secondary**: `surface-2` fill, `text` color, `border` outline. Most buttons.
- **Ghost**: text only, `text-muted`, for toolbar icons and minor actions.
- **Danger**: red text on secondary style; only a confirmation dialog uses a red fill.
- **Keyboard focus**: secondary and ghost buttons get a cyan border. Filled buttons (primary, red confirm)
  invert: `bg` fill with their colour as text and border, because a cyan ring can't be seen on a cyan button.

**Inputs and dropdowns**: `surface-2` fill, `border` outline, `text` color, cyan focus ring. Dropdown lists use the same dark colors (the bug that made the old job picker unreadable cannot recur).

**Status pills**: small rounded labels. Success green "Running", gray "Off", warning amber "Setup 2/3", gold "Owned".

**Progress** (REMA stages, JSE upgrades): thin gold bar on a `surface-2` track with the number beside it, for example "19,660 / 30,000".

**Windows title bar**: dark, matching `bg`, using Windows 11's dark title bar setting.

**Action footer** (Sets): a bar fixed under the selected set's workspace, outside scrolling content and tabs.
Idle, it shows "No swaps staged" in `text-muted` with no buttons. With swaps staged it shows the count
("2 staged · not saved"), a summary that brings the Compare swaps tab to the front ("6 stats changed · 1
unknown"), a ghost "Undo" (Ctrl+Z) and the page's one primary button, "Review changes…". The review lists every
slot change, every other set it also changes, and what is left out with the reason. It ends in one bright button:
"Apply to <file>" for a Nexus profile, else "Copy full set" when the whole set can be rewritten, else "Copy
changes". Each change also has its own "Apply…" (Nexus profile) or ghost "Copy". Copying never marks a swap
applied; a swap clears by itself when a re-read finds it in the Lua.

**Staged / planned states** (slot cards): one visual channel per meaning. The item name stays the largest text.
Where the slot comes from is a 12px `text-muted` line at the card's bottom in player words: "Set here", "From
<set>", "Left empty" (Nexus profiles only), "Removes gear", "Not set". Owned stays gold. Staged: 2px `accent` border, the word
"Staged", the new item name, and the set's own piece struck through in `text-muted` below it. Planned (not owned):
dashed border and "Planned". A problem ("Copy no longer found") shows a `warning` icon with its words. Keyboard
focus is a 1px dotted `accent` ring, never the same look as selected or staged. No rows of pills.

**Stat changes** (Compare swaps): three sections, each left out when empty. "Counted changes" is a table Stat |
Now | After | Change; "0" only for a verified zero, "?" for an unknown value, and a total that includes an unknown
is marked partial. "Only under conditions (not counted)" lists each conditional effect with its condition and
item. "Couldn't read" quotes the unread text and its item. Changes use signs, not good/bad colour: "+5" / "−3" in
`text` with tabular figures, because a minus can be the goal (Enmity −6). The staged swaps sit above as chips
("Body: Old Robe → New Robe ✕"); ✕ removes one swap. Each counted row expands to per-swap amounts, plus a "Whole
set" line for bonuses no single slot owns (set bonuses), with the pieces that make it.

Scaled text never goes below 12px, and descriptions, augments and problem explanations are never hover-only.

## Motion

Minimal: 120ms color fades on hover and focus, 160ms slide for the detail panel. No bouncing, no glow animations inside the working app.

- **Loading screen exception (S12, approved 2026-12-08):** While the app starts, a borderless transparent window shows the icon's glowing blue crystal slowly floating and turning with gentle stardust, then fades out cleanly as soon as the main window opens.

## Icon

`assets/VanadielNexus.ico` (crystal, cyan V, gold N). Detailed art at 48px and up, simplified art at 16-32px. Rebuilt with `py tools/make_icon.py`.
