# Next update: whole-diff review (2026-11-29)

Claude reviewed everything on next/app since v2.3.0 (37 commits, about 7,500 lines), leaving out Nova's lane
(gearswap/, guide destinations, SMN proposal) and the skillchains tab. Most care went to the Hotkeys page's Apply
and backup path, the "not applied" questions, Settings.lua writes and the framework install/update path.

## Fixed (one small commit each, each with a test)

| Commit | What was wrong |
|---|---|
| `8e02e85` | Closing the app: Yes on the Sets question threw the staged swaps away even if you then chose Keep editing on the Hotkeys question |
| `189ebc7` | Accepting an update dropped unapplied hotkey changes without saying so |
| `fb6b08f` | Apply wrote over Hotkeys.lua even if it had been changed by hand after the page read it. Now it refuses, and Revert reads the file again |
| `e1f59ee` | Change key… by clicking the on-screen keyboard added a second key instead of replacing the old one |
| `daea94f` | Move to Nexus hotkeys did nothing (no message) when an all-jobs key already did the same thing |
| `0439b91` | Turning off a moved line didn't check the line was still that key, and could change line endings and odd characters in the file |
| `de8d9bc` | A job file that couldn't be written (read-only, open in an editor) broke Apply halfway |
| `d2eadae` | Enter and Num Enter couldn't be set as hotkeys from the real keyboard |
| `eccd07f` | "Set a key" could stop listening (while still saying "press a key") if the page redrew, e.g. when the first scan finished |
| `98e94b2` | Pointing Settings at another Windower folder dropped unapplied hotkey changes without a message |

Full suite before committing: 2790 passed, 0 failed. The Hotkeys tests (106–117) passed at each commit, and the
test exe rebuilt and passed its start check.

Checked, nothing found: the Settings.lua write for **Controls start on**, and the framework install/update with
the new trusted manifests.

## For your decision (not built)

Asked in the Hub as decision **CLAUDE-20261129-02** (`03 Decisions/Open/`). Answer there.

1. **Turning off a line with two binds turns off both.** If a job file line has two `send_command('bind …')`
   calls, Move/Turn off comments out the whole line. Fixing it means editing just that one bind. Rare in real
   files. Fix it, or leave it?
2. **Hotkeys backups pile up.** Every Apply adds a copy of Hotkeys.lua to the profile's `.backups` folder and
   nothing tidies them (same as Sets). Keep the last 20, say?
3. **Other guide screenshots are old.** Only `hotkeys.png` is new. The other pictures in `docs/guide/` (and the
   README's top picture) still show the old sidebar ("Gear", old order). They need a made-up demo character's
   data to retake. Do it this update, or later?
4. **Job files "More ▾" acts at once.** Change key… and Turn off there change the file straight away (with a
   backup), while everything else on the page waits for Apply. That's how it worked in 2.3.0. Make them wait for
   Apply too?
5. **Version number.** The README and release notes say "this update". Pick the number (2.4.0?) when you release.
