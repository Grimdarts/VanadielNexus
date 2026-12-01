# Live checks: the new Hotkeys page (redesign H1–H6, 2026-11-29)

Plan: `HOTKEYS-REDESIGN-PLAN.md`. Test with `VN-app\VanadielNexus.exe` (never alongside the desktop exe: same UDP
ports). The page edits Someonesmall's real `PlayerProfiles\someonesmall\Hotkeys.lua`. An Apply that changes Nexus
keys backs up Hotkeys.lua in the profile's `.backups` folder; an edit to a job file or init.txt leaves a timestamped
`.bak` beside that file. Take a copy by hand anyway before starting: copy Hotkeys.lua to
`FFXI-Backups\hotkeys-page-live-<date>\`.

**"Rescan" in this sheet:** the page has no Rescan button. After a hand edit, go to Settings → Game → Windower
folder → Change…, pick the same folder again, then go back to Hotkeys and wait for "Scanning…" to finish. Staged
changes survive this when they still fit. A successful Turn off rescans on its own.

Framework 1.2.3 or later must be installed (Settings shows the version). Log in on Someonesmall for sections E and
F. Hotkeys only work while the chat line is closed.

## A. The page at a glance (game not needed)

| # | Do | Expect | OK? |
|---|---|---|---|
| A1 | Open Hotkeys | Top: plain action list in sections (Gear & modes, Items & rings, Spells & abilities, Overlay & tools, My actions). Bottom: the keyboard. No raw `ps.` commands anywhere | |
| A2 | Read the wording on each row | Every name and description makes sense to a player who has never seen a Lua file | |
| A3 | Keyboard picker (top right) → each of the six sizes | Keyboard redraws; 96% matches your RK F99 closely; 65%/60% show the F-keys as an extra row. Close and reopen the app: your pick is remembered | |
| A4 | Drag the bar between the list and the keyboard | List and keyboard trade height; nothing gets cut off | |
| A5 | Click Ctrl, then Alt, Shift, Win above the keyboard | "Showing: Ctrl + key" etc.; your keys light up in the accent colour, game/Windower keys dim, clashes amber | |
| A6 | Hover a lit key | The status line names the action on it | |
| A7 | Tabs: Gear & modes … Overlay & tools | Only that section shows (plus My actions that fit it) | |

## B. Setting keys (still no game needed; keys are staged until Apply)

| # | Do | Expect | OK? |
|---|---|---|---|
| B1 | "Set a key" on any action, press Ctrl+Shift+something free | Key pill appears; footer says "1 change not applied yet" | |
| B2 | "Set a key", then press Esc | Nothing changes | |
| B3 | Click Win on the keyboard, then click a letter (for keys Windows keeps, like Win+D) | Same as pressing the combo | |
| B4 | Give an action a key that the game or Windower uses (e.g. F9) | "Key already used" with "Use it anyway" / "Pick another"; Pick another changes nothing | |
| B5 | Click a key pill → Change key… / Remove key | Both work; footer counts the changes | |
| B6 | Revert | Everything goes back to the file | |
| B7 | Pick a job (Job ▾ = RDM), give an action a key | Banner says changes apply to RDM only; a key that replaces an all-jobs key says so under the row | |

## C. Search and My actions (H5)

| # | Do | Expect | OK? |
|---|---|---|---|
| C1 | Job = RDM, search "cure" | "From the game" list under the rows: Cure–Cure IV first with job levels; Cure V etc. say "RDM doesn't get this (your sub job might)". No spell scrolls | |
| C2 | "Add as hotkey" on Cure IV | List scrolls to "Cast Cure IV" under My actions, waiting for a key. Press one | |
| C3 | Search "echo" → "Set a key" on Echo Drops | Goes to the existing Echo Drops row (no second row) | |
| C4 | My actions → Add action… → Weapon skill, type "sav", pick Savage Blade, The usual target | New row "Weapon skill: Savage Blade" waiting for a key | |
| C5 | Add action… with a misspelled name | Plain "The game has no … called …" message; nothing added | |

## D. Already set by (H4)

| # | Do | Expect | OK? |
|---|---|---|---|
| D1 | Game / Windower & addons / Job files tabs | Keys grouped by the file that sets them, in plain words; search filters them | |
| D2 | On an eligible row, click Move to Nexus hotkeys and choose Move in the confirmation. Try one Job files row and one eligible init.txt row under Windower & addons | Staged ("when you press Apply"); the Nexus row gets the key | |
| D3 | Keep it here (undo the move) | Back as it was | |

## E. Apply and the game (logged in on Someonesmall)

| # | Do | Expect | OK? |
|---|---|---|---|
| E1 | Stage a key for Cure IV (C2) and a gear action, press Apply | Footer back to "No changes"; status says it was applied | |
| E2 | In game, without `//gs reload`, press the new keys | Cure IV is cast on the player you pick; the gear action works | |
| E3 | Apply a Move from D2, then check that file | The selected bind is commented out (`--` or a `--[=[ … ]=]` block in a Lua file, `//` in init.txt), any other Lua call on the same line is still there, a timestamped backup sits next to the file, and the key works through Nexus after a successful live Apply | |
| E4 | Open the chat line and press one of the new keys | Nothing happens (chat guard) | |
| E5 | Change to a job without the job-only key from B7 | That key does nothing there; all-jobs keys still work | |

## F. Never losing changes (H6)

| # | Do | Expect | OK? |
|---|---|---|---|
| F1 | Stage a key, close the app | "1 hotkey change hasn't been applied. Discard it?"; Enter or "Keep editing" keeps the app open on the Hotkeys page | |
| F2 | Same, then Discard | App closes; the file is unchanged | |
| F3 | Stage a key, switch to another page and back | The change is still there | |
| F4 | Stage a key, then change the Windower folder in Settings to the same folder | The change is still there | |
| F5 | (Only with two profiles) stage a key, pick the other profile | Same question; Keep editing stays on the first profile | |

## G. Without the framework (optional)

The tests cover this. To see it by eye: on a copy of the app with a Windower folder that has no Nexus framework,
open Hotkeys.

| # | Look at | Expect | OK? |
|---|---|---|---|
| G1 | Top of the page | One plain line: it needs the Nexus gear framework, install it from Settings, plus an **Open Settings** button that goes there | |
| G2 | Rows | Keys still show; no "Set a key" buttons, "No key" instead; no Add action…, no Apply/Revert | |
| G3 | Search | Filters rows and the Already set by tabs; no "From the game" list | |

## H. Review fixes (2026-11-29, `NEXT-UPDATE-REVIEW-2026-11-29.md`)

| # | Do | Expect | OK? |
|---|---|---|---|
| H1 | With an editable profile, "Set a key" on an action that can be assigned, press Enter (then try Num Enter) | Enter / Num Enter becomes the key, the button doesn't just re-arm | |
| H2 | Click a key pill → Change key…, click Win on the page's keyboard, then a letter | The old key is replaced, not kept beside the new one | |
| H3 | Stage a key, then change a valid binding in Hotkeys.lua by hand (a different key from the staged one) and press Apply | "changed outside the app… nothing was saved"; your change stays staged. Revert shows the binding you wrote by hand | |
| H4 | Stage a swap on Sets and a hotkey, close the app: Yes on Sets, Keep editing on Hotkeys | App stays open, and the Sets swap is still staged | |
| H5 | Stage a hotkey, Settings → Check for updates (only if one is out) | The update window says the hotkey change will be discarded | |
| H6 | Open Hotkeys and click "Set a key" while "Scanning…" still shows (skip if the scan is too quick to catch; tests cover it) | The key you press still gets set | |
| H7 | In a test copy of a job file, put two binds on one line: `send_command('bind f9 gs c cycle OffenseMode'); send_command('bind f10 gs c cycle HybridMode')`. Rescan, Job files tab → f10 → More ▾ → Turn off, then confirm Turn off | Only the f10 part is wrapped in `--[=[disabled by Vana'diel Nexus: …]=]`; f9 is still listed and still works after `//gs reload` | |
| H8 | Same line restored: Move f9 to Nexus hotkeys, choose Move in the confirmation, then Apply | f9 is now a Nexus key; f10 is still listed under Job files and still works | |
| H9 | Apply hotkey changes until the profile's `.backups` folder has more than 20 `Hotkeys.*.lua` copies (or copy old ones in to get there), then Apply once more | The newest 20 stay in `.backups`, older ones are in `.backups\archive`, none are gone. Sets saves behave the same for `Sets/<JOB>.lua` backups | |
| H10 | In the same test copy, write `if send_command('bind f11 gs c a') then send_command('bind f12 gs c b') end` on one line. Rescan, Job files → f11 → More ▾ → Turn off, then confirm Turn off | The app says it can't turn that one off on its own and the file is unchanged; f12 → Turn off works and `//gs reload` loads without errors | |
| H11 | Put `send_command('unbind ^f3 '); send_command('bind ^f3 gs c cycle IdleMode')` on one line. Rescan, ^f3 → More ▾ → Change key… → Ctrl+F5 | Only the bind changes to `^f5`; the `unbind ^f3` before it stays as it was. Reload the file in game to try the new key | |
| H12 | Search a spell (e.g. Cure IV), Add as hotkey, press Esc instead of a key. Close the app and open it again | Cure IV is still under My actions with Set a key and a Remove button. Remove takes it off; nothing in Hotkeys.lua changes. Taking the last key off a spell (then Apply) also leaves it listed | |
| H13 | In the test copy, write `send_command('bind f11 gs c a') --[=[` on one line, any words on the next, and `]=]` on the third. Rescan, f11 → More ▾ → Turn off, then confirm Turn off | After Turn off, the automatic refresh removes f11 from the list, the comment block is untouched, and `//gs reload` loads without errors | |
| H14 | In the test copy, write `send_command([[bind f11 input /ma "Cure" <me>` on one line and `]])` on the next. Rescan, then on the f11 row click Move to Nexus hotkeys, choose Move in the confirmation, then Apply | The move is staged. After Apply, F11 casts Cure from Nexus, and the job file has the two lines wrapped in one `--[=[disabled by Vana'diel Nexus: …]=]` comment (a backup is kept) | |
| H15 | In the test copy, add `send_command[[bind f12 input /ma "Protect" <me>` and `]]` on the next line (no round brackets). Rescan | F12 shows up in "Already set by" for that file, so a Nexus key on F12 shows the clash | |
| H16 | Move any key from the test copy to Nexus but don't Apply. In Notepad, put `if ` in front of that line and `then end` after it, save, then press Apply | "Hotkeys not saved" names the key and says the move was undone; Hotkeys.lua and the job file are as you left them. Press Apply again to save the rest | |
| H17 | On a test copy of `scripts\init.txt` that binds a spell (e.g. `bind ^f11 input /ma "Cure" <t>`), Move that key to Nexus but don't Apply. In Notepad, add a `// note` line at the top of init.txt, save, then press Apply | "Hotkeys not saved" names Ctrl+F11 and says the move was undone; init.txt keeps its bind and Hotkeys.lua has no new ^F11 | |
| H18 | On the init.txt test copy, Move `bind ^f11 input /ma "Cure" <t>` to Nexus but don't Apply. In Notepad change that same line to `bind ^f11 input /ma "Haste" <me>`, save, then press Apply | "Hotkeys not saved" names Ctrl+F11; init.txt still has the Haste line (not commented out) and Hotkeys.lua has no new Ctrl+F11 | |
| H19 | Move three binds that all use the same key to Nexus, one after another (a test GearSwap file with three `send_command('bind ^f11 ...')` lines). In Notepad change the middle bind to a different action (keep ^f11), save, then Apply. Then press Keep here on the last move, then on the first | After Apply: "Hotkeys not saved" names one key; the first and last stay staged and Ctrl+F11 shows the last one's action. After Keep here on the last: Ctrl+F11 shows the first one's action (never the middle one). After Keep here on the first: Ctrl+F11 is back to what it was before | |
| H20 | Move a bind to Nexus, then use Change key on that new Nexus hotkey to give it another key. Press Keep here on the moved line | The moved action leaves the new key, and whatever Nexus had on the original key before the move is back | |
| H21 | Make a test init.txt read-only (right-click → Properties → Read-only) after staging a Move from it, then Apply | The status line says the Nexus key saved and names the source bind it couldn't turn off. The file and its bind are unchanged | |
| H22 | On the init.txt test copy, Move `bind ^f11 input /ma "Cure" <t>` to Nexus but don't Apply. In Notepad change that same line to `bind ^f11 input /ma "Haste" <me>`, save, rescan using the same-folder steps above, then look at the row | Right after the rescan the move is undone on its own: the status line names Ctrl+F11, the row no longer says "Moves to Nexus hotkeys", Apply has nothing to save, and init.txt keeps the Haste line |  |
| H23 | In a test GearSwap file with two `send_command('bind ^f11 ...')` lines (different actions), Move the first, then Move the second (same key), then Apply | Ctrl+F11 runs the second action from Nexus. Only the second line is turned off; the first stays on and the status line says it was left on in its file |  |
| H24 | In a test GearSwap file, Move a `send_command('bind ^f11 ...')` line to Nexus but don't Apply. In Notepad add a `-- note` line above it, save and rescan using the same-folder steps above. Then delete that whole bind line, save and rescan again | After the first rescan the row still says it moves to Nexus (now one line lower) and Ctrl+F11 still shows the moved action. After the second rescan the move is undone: the status line names Ctrl+F11 and the key Nexus had before is back |  |
| H25 | With your real Windower folder, open the app fresh, open Hotkeys and wait for Scanning… to finish. Time from clicking Job files until the first rows appear. Then press Tab to a visible Move button, scroll to the bottom, and type in search while the list is still filling | Write down the time (target about one second; the test machine now measures 0.6–0.7 s on a large made-up folder). The first rows have their Move buttons; the rest of the list fills in within about two seconds; search shows only matching rows |  |
| H26 | In a test GearSwap file, put two `send_command('bind ^f11 input /ma "Cure" <t>')` lines (same key and action), the first ending `-- one`, the second `-- two`. Move only the second. In Notepad add a `-- note` line above both, save, Rescan, then Apply. Repeat with no comments on either line | With comments: only the `-- two` line is turned off, `-- one` still works. Without comments: right after the rescan the move is undone (status line names Ctrl+F11) and Apply leaves both lines on |  |
| H27 | Put `send_command('bind ^f11 input /ma "Cure" <t>'); send_command('bind ^f11 input /ma "Cure" <t>')` on one line. Move both, add a `-- note` line above, Rescan. Keep here on the first, then on the second | After the first Keep here the second row still says "Moves to Nexus hotkeys" and Cure still owns Ctrl+F11 on the page. After the second, the page shows the Ctrl+F11 binding it had before staging (nothing needs to cast; nothing was applied) |  |
| H28 | Open the app fresh and click Hotkeys | The page comes up straight away (no half-second pause) with the Set a key buttons in place |  |
| H29 | Start with Ctrl+F11 free in Nexus. On a test GearSwap file with one `send_command('bind ^f11 input /ma "Cure" <t>')` line, Move it but don't Apply. In Notepad paste an identical copy of that line directly above it, save, then press Apply (no rescan). Repeat on a test init.txt | "Hotkeys not saved" names Ctrl+F11 and says Nexus can't be sure which line to turn off; both lines are still on in the file and Hotkeys.lua has no new Ctrl+F11 |  |
| H30 | Start with Ctrl+F12 free and write down what Ctrl+F11 does now. In a test init.txt, put three `bind ^f11 ...` lines (Cure, Cure, Cure). Pick All jobs. Move all three; after the second, change its Nexus key to Ctrl+F12 (click the staged action's Ctrl+F11 key → Change key…) before moving the third. Keep it here in the order 3, 1, 2; then redo and try 2, 1, 3. Repeat with Cure, Dia, Cure and Keep it here on the first Cure first | After each Keep it here the page shows the newest still-staged move on each key. After the last one, Ctrl+F11 is back to what it was before and Ctrl+F12 is empty again. With Cure, Dia, Cure: keeping the first Cure leaves Ctrl+F11 on the last Cure |  |
| H31 | Note any `.bak` files already beside a test init.txt and keep a copy of the file. Put two binds with different actions on different keys in it, Move both and Apply | Both lines are turned off. Two new `.bak` files sit beside init.txt, and the first matches your pre-Apply copy exactly. With no older backups that second, the second edit in the same second is named `…-2.bak` |  |
| H32 | Start with Ctrl+F12 and Ctrl+F10 free and write down what Ctrl+F11 does. Pick All jobs. In a test init.txt put four `bind ^f11 ...` lines: Cure, Dia, Haste, Protect. Move all four in order; right after moving Dia change its Nexus key to Ctrl+F12, and right after moving Protect change its key to Ctrl+F10. Keep it here in the order Protect, Dia, Cure, Haste; redo and try Dia, Haste, Protect, Cure. Then once more: after one Keep it here, assign a different Nexus action to Ctrl+F11, then Keep it here on all the remaining Moves | After each relocation, Ctrl+F11 shows the move under it (Cure after Dia leaves, Haste after Protect leaves). After the last Keep it here in both orders, Ctrl+F11 is back to what it was and Ctrl+F12/Ctrl+F10 are empty. The action you assigned to Ctrl+F11 is still there |  |
| H33 | On a test GearSwap file and a test init.txt, Move one bind and Apply as usual; check it worked. Then (best effort, it needs quick hands or a slow disk) Move another bind, and in Notepad save a change to that file at the moment you press Apply | Normal case: the line is turned off and a `.bak` beside it matches the file before Apply. If your save landed during Apply: the status line names the key it couldn't turn off and your Notepad change is still in the file |  |

## Known limits

- Windows keeps some Win shortcuts (Win+D, Win+L…): set those by clicking Win and the key on the page's keyboard.
