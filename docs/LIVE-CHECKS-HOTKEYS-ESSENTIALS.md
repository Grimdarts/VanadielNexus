# Live checks: Hotkeys page, the essentials (2026-11-30)

These are the things a player does on the Hotkeys page, in about 20 minutes. It replaces sections A–H of
`LIVE-CHECKS-HOTKEYS-PAGE.md` for this update. That sheet stays as a reference, and the automated tests cover
the rare cases it lists.

Test with `VN-app\VanadielNexus.exe` (close the desktop app first). Before you start, copy
`PlayerProfiles\someonesmall\Hotkeys.lua` to `FFXI-Backups\hotkeys-live-<date>\`. For checks 8–10, use a job file
you don't mind changing (not BLM, WAR or THF). Nexus keeps a `.bak` beside it anyway.

| # | Do | Expect | OK? |
|---|---|---|---|
| 1 | Open the app and click Hotkeys | The page comes up straight away. Every action name reads like plain English, with no Lua or `ps.` commands | |
| 2 | Pick Job = RDM, search "cure", click Add as hotkey on Cure IV and press a free key such as Ctrl+Shift+1 | Cure IV shows under My actions with that key. The footer says 1 change isn't applied yet | |
| 3 | Give any action F9 (or another key the game or Windower uses) | A "Key already used" question appears. Pick another changes nothing | |
| 4 | Press Revert | The staged key goes away. Cure IV stays listed under My actions | |
| 5 | Set the Cure IV key again plus a gear action key, then press Apply. In game, without `//gs reload`, press both keys. Then open the chat line and press one | Both work straight away. With the chat line open, nothing happens | |
| 6 | Set a key with Job = RDM, Apply, then change to another job in game | The key works on RDM only. All-jobs keys still work on the other job | |
| 7 | Click Job files and watch the list. While it's still filling, type a key name in search | The first rows appear in under a second and the rest fill in quickly. Search shows only matching rows | |
| 8 | On Job files, pick a key from your test job file, click Move to Nexus hotkeys, choose Move, then press Apply. `//gs reload` | The key now works through Nexus. In the file, that line is commented out and a `.bak` copy sits beside it | |
| 9 | Move another key, but press Keep it here instead of Apply | Everything goes back to how it was. Nothing in the file changes | |
| 10 | On a key from the test job file, choose More ▾ → Turn off and confirm, then `//gs reload` | The key no longer does anything, and the list updates on its own | |
| 11 | Stage a key and close the app. Choose Keep editing, then close again and choose Discard | Keep editing leaves the app open with the change. Discard closes it, and Hotkeys.lua is unchanged | |

## Afterwards

Put Hotkeys.lua and the test job file back from your copies if you want your old keys back.
