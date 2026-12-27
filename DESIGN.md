# Vana'diel Nexus Design System

Status: DRAFT for the owner's approval (2026-10-29). Applies to the Qt (PySide6) rebuild.
Visual preview: `docs/design-preview.html`.

## Feel

A calm companion window that sits next to the game for hours. Its default **Nexus** theme borrows the icon's
materials: **night-sky navy, crystal cyan, and gold**. Eight additional themes (six dark, two light) are available in
Settings → Appearance, matching the nine overlay themes.

**Color meaning stays the same in every theme.** Whatever theme is active:
- `ACCENT` means "you can click this", active selection, and keyboard focus.
- `GOLD` means "progress and treasure" (gear you own, upgrades, completion, and the app name).
- `SUCCESS` means running, installed, or OK.
- `WARNING` means needs attention (incomplete setup, conflict).
- `DANGER` means destructive actions and errors.
- Everything else stays quiet so those roles carry meaning.

Rules of thumb:
- One bright button per screen, at most. Everything else is quiet.
- Color always means something. No decorative color.
- Readable from a second monitor at arm's length: nothing smaller than 12px, body text 14px.

## Themes & Color Roles

All desktop themes live in `THEMES` in `vanadiel_nexus/ui/theme.py`.

| Theme ID | Display Name | Mode (`dark_caption`) | Mood |
|---|---|---|---|
| `nexus` *(default)* | Nexus | Dark (`True`) | Night-sky navy, crystal cyan, and gold |
| `vanadiel` | Vana'diel | Dark (`True`) | Classic FFXI royal indigo, warm ivory text, crystal-sky accent |
| `gunmetal` | Gunmetal | Dark (`True`) | Neutral carbon slate and brushed steel |
| `crimson` | Crimson | Dark (`True`) | Deep San d'Oria burgundy with glacier-blue accent |
| `emerald` | Emerald | Dark (`True`) | Deep Windurst pine-jade with cerulean accent |
| `amethyst` | Amethyst | Dark (`True`) | Royal astral violet with luminous orchid accent |
| `midnight` | Midnight | Dark (`True`) | Ultra-deep obsidian indigo with moonlit silver-blue accent |
| `parchment` | Parchment | Light (`False`) | Sunlit vellum and sepia ink with deep cerulean accent |
| `frost` | Frost | Light (`False`) | Crisp glacial sky and fjord ink with deep sapphire accent |

### Default (`nexus`) Core Tokens

| Role | `nexus` Hex | Use |
|---|---|---|
| `BG` | `#0B1020` | Window background, content backdrop, native caption tint, and text on filled buttons |
| `SURFACE` | `#121A2E` | Sidebar, cards, panels, table bases, and neutral pills |
| `SURFACE_2` | `#18223A` | Hovered rows, inputs, dropdowns, menus, and raised surfaces |
| `BORDER` | `#26324D` | Dividers and ordinary outlines |
| `TEXT` | `#E6EAF2` | Main text |
| `MUTED` | `#9AA6BF` | Labels, secondary info, and unselected sidebar icons |
| `FAINT` | `#7D89A6` | Hints, placeholders, and disabled text |
| `ACCENT` | `#22D3EE` | Primary button, links, focus ring, active nav, and selections |
| `ACCENT_STRONG` | `#0EA5C6` | Primary button hover/pressed and palette highlight |
| `GOLD` | `#E0B04A` | Owned gear, upgrade progress, completion, and the app name |
| `SUCCESS` | `#34D399` | Running / installed / OK |
| `WARNING` | `#F59E0B` | Needs attention (setup incomplete, conflict) |
| `DANGER` | `#F87171` | Destructive actions and errors |

Text on `ACCENT`, `ACCENT_STRONG`, and `DANGER` filled buttons uses `BG`, never hardcoded navy or white. In every
theme, `TEXT`, `MUTED`, `FAINT`, `ACCENT`, `GOLD`, `SUCCESS`, `WARNING`, and `DANGER` meet WCAG 2.1 AA (≥ 4.5:1) on
`BG`, `SURFACE`, and `SURFACE_2`, as does `BG` on `ACCENT`, `ACCENT_STRONG`, and `DANGER`.

### All Shared Color Roles in `theme.py`

| Role(s) | Purpose |
|---|---|
| `BG`, `SURFACE`, `SURFACE_2`, `BORDER` | Core surfaces and outlines |
| `TEXT`, `MUTED`, `FAINT` | Primary, secondary, and hint/disabled text |
| `ACCENT`, `ACCENT_STRONG`, `GOLD`, `SUCCESS`, `WARNING`, `DANGER` | Semantic and interactive roles |
| `NAV_SELECTED_BG`, `ICON_FALLBACK_HALO` | Active sidebar row background and standalone icon halo |
| `CONTROL_HOVER_BG`, `CONTROL_HOVER_BORDER` | Hovered buttons/controls and selected menu or combo rows |
| `GHOST_BG`, `GHOST_TEXT`, `GHOST_DISABLED_BORDER` | Ghost button fill, text, and disabled outline |
| `TABLE_STRIPE`, `CHECKBOX_BORDER` | Zebra table alternate rows and unchecked indicator border |
| `SELECTED_WASH`, `CHECKED_PILL_BORDER`, `ROW_SELECTION_WASH` | Active tab/pill tint, checked pill outline, and selected list/table row wash |
| `WARNING_BORDER`, `WARNING_WASH`, `WARNING_PILL_BORDER` | Warning callout and pill borders/fills |
| `SUCCESS_BORDER`, `SUCCESS_WASH`, `SUCCESS_PILL_BORDER` | Success callout and pill borders/fills |
| `GOLD_BORDER`, `GOLD_WASH`, `GOLD_PILL_BORDER` | Gold callout and pill borders/fills |
| `ACCENT_BORDER`, `ACCENT_WASH`, `ACCENT_PILL_BORDER` | Accent callout, pill, and selected tab borders/fills |
| `INSET_BG`, `SUBTLE_BORDER` | Recessed drawers/sub-cards and quiet row dividers |
| `CHIP_OUTLINE`, `DISABLED_TAB_TEXT`, `INFO_PANEL_BORDER` | Addon chip outline, disabled tab text, and sync callout outline |
| `MAGIC_TEXT` | Magic stat highlights and parser magic/burst KPI values |
| `ACCESSORY_HOVER_BG` | Hovered JSE accessory slot card background |
| `G13_HEADER_BG`, `G13_HEADER_BORDER`, `G13_HEADER_TEXT` | G13 LCD header and command preview banner |
| `G13_KEY_HOVER_BG`, `G13_KEY_HOVER_BORDER`, `G13_KEY_ALT_BG` | G13 keycap hover and removed-key background |
| `SUBJOB_TEXT`, `CHIP_HIGHLIGHT` | G13 subjob origin label and subtle action-chip wash base |
| `LAYOUT_HIDDEN_OUTLINE`, `LAYOUT_OTHER_OUTLINE`, `LAYOUT_SCREEN_BORDER`, `LAYOUT_CANVAS_BG` | Layout monitor frame, canvas, and overlay box outlines |

### Using Shared Roles in UI Code

- **New UI code must use the shared role names**, never raw hex or `rgba(...)` literals. This is enforced by
  `tests/ui/test_theme_color_guard.py`.
- Use `theme.set_style(widget, "... @ACCENT@ ...")` (and `@ACCENT:0.12@` for derived washes) for local Qt CSS,
  `theme.set_color_text(label, ...)` for rich-text labels, `theme.set_item_color(...)` for table/tree items, and read
  `theme.<ROLE>` inside `paintEvent` / models so live theme switches update every open widget without restarting.
- Custom native dialogs opt into themed Windows captions with `theme.title_bar(dialog)`.
- **Fixed game colors**: domain colors (skillchain elements/outcomes, parser damage series, G13 action categories,
  world map node/path conventions, and independent in-game overlay previews) stay fixed on purpose. When a fixed game
  color would lose legibility on a light theme, keep the game color unchanged and add a dark backing or outline.

### How to Add a Theme

1. Add a new entry to `THEMES` in `vanadiel_nexus/ui/theme.py` with `"name"` (display label), `"dark_caption"`
   (`True` for dark themes, `False` for light themes), and `"colors"` containing **every** key present in `nexus`.
2. Derive the translucent `*_WASH` and `*_BORDER` values from that theme's own `BORDER`, `ACCENT`, `GOLD`, `SUCCESS`,
   and `WARNING` RGB values (light themes typically need slightly stronger alpha so tints remain visible while keeping
   text contrast ≥ 4.5:1).
3. Run `tests/ui/test_app_theme.py` and `tests/ui/test_theme_color_guard.py` to verify key completeness and WCAG AA
   contrast across all required foreground/background pairs and filled buttons.
4. No picker code changes are needed: `ThemePicker` in Settings → Appearance builds its preview cards directly from
   `theme.THEMES`.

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

- **Left sidebar** (220px, collapses to a 64px icon rail below 1000px window width): Gear, Wishlist, Inventory, Addons, Hotkeys, Settings. The selected item gets an `accent` bar and `accent` text.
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
- **Primary**: `accent` fill, `bg` text. One per screen (for example "Add gear").
- **Secondary**: `surface-2` fill, `text` color, `border` outline. Most buttons.
- **Ghost**: quiet surface (`ghost-bg` fill, `ghost-text` color, `border` outline) for toolbar icons and minor actions.
- **Danger**: `danger` text on secondary style; only a confirmation dialog uses a `danger` fill with `bg` text.
- **Keyboard focus**: secondary and ghost buttons get an `accent` border. Filled buttons (primary, danger confirm)
  invert: `bg` fill with their color as text and border, because an `accent` ring can't be seen on an `accent` button.

**Inputs and dropdowns**: `surface-2` fill, `border` outline, `text` color, `accent` focus ring. Dropdown lists use the active theme's surface and text colors (the bug that made the old job picker unreadable cannot recur).

**Status pills**: small rounded labels. Success green "Running", neutral "Off", warning amber "Setup 2/3", gold "Owned".

**Progress** (REMA stages, JSE upgrades): thin `gold` bar on a `surface-2` track with the number beside it, for example "19,660 / 30,000".

**Windows title bar**: matches `bg`, using Windows 11's dark or light caption mode per theme (`dark_caption`).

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
