# Live checks: LC-46 G13 page names and Controls on/off (framework 1.2.3)

Built 2026-11-29 on next/app. Test with `VN-app\VanadielNexus.exe` (not beside the desktop exe).

**Before you start:** update Windower's framework to **1.2.4** from the app's framework setup screen (the old one
goes into `PlayerSystem.backups`, never deleted). Then `//gs reload` in game. Rename page… and Controls start on
need 1.2.3 or newer; the app now bundles 1.2.4.

## A. Page names (app)

| # | Do | Expect | OK? |
|---|---|---|---|
| A1 | Open G13 controls, pick Someonesmall, main RDM | Pills show `M1` `M2` `M3` with no names (that's what the game shows for an unnamed page). **Rename page…** is clickable next to the pills | |
| A2 | Select M2, click **Rename page…**, keep **Every job**, type `Travel`, Save | M2 pill reads `M2 · Travel`; footer says 1 change staged | |
| A3 | Rename page… again, pick **Only RDM (all subjobs)**, type `Routes`, Save | Pill reads `M2 · Routes`; the hint mentions the every-job name `Travel` | |
| A4 | Type `a;b` as a name | Plain message saying `;` isn't allowed; nothing staged | |
| A5 | **Save & Apply** | Footer goes back to saved; `Controls.lua` has `pages = { M2 = "Travel" }` in shared and `M2 = "Routes"` under RDM | |
| A6 | Switch Main to WAR | Pill reads `M2 · Travel` | |
| A7 | Back on RDM, Rename page…, Only RDM, **Remove name** then Save & Apply | Pill reads `M2 · Travel` again | |

## B. Page names (in game, RDM)

| # | Do | Expect | OK? |
|---|---|---|---|
| B1 | Switch to M2 on the G13 | Overlay header and the chat line say `M2 Travel` (or `Routes` before A7) | |
| B2 | Rename while logged in, Save & Apply | Overlay picks up the new name without changing page (Apply Now) | |

## C. Controls on/off button (top toolbar)

| # | Do | Expect | OK? |
|---|---|---|---|
| C1 | Not logged in | **Turn Controls on** is greyed, with a tooltip saying to log in | |
| C2 | Logged in, Controls off | Button says **Turn Controls on**; click it | G-keys work, overlay shows, button changes to **Turn Controls off** within a second or two | |
| C3 | Click **Turn Controls off** | G-keys stop, button flips back | |
| C4 | Change main job | Controls go back to the profile's saved setting (the button only switches it for the current job session) | |

## D. Controls start on (saved, added later on 2026-11-29)

The checkbox **Controls start on** sits beside the Turn Controls button. It saves to `Settings.lua`, so it lasts
across logins and job changes. Turn Controls on/off still only changes the session you're in.

| # | Do | Expect | OK? |
|---|---|---|---|
| D1 | Open G13 controls on Someonesmall | **Controls start on** checkbox shows, unticked unless you've saved it before | |
| D2 | Tick it | Status bar says it's saved; `Settings.lua` has `controls = {enabled = true}` under `shared` (backup in the profile's `.backups`) | |
| D3 | In game: `//gs reload`, then change main job, then log out and back in | Controls is on each time without pressing anything | |
| D4 | Untick it, `//gs reload` | Controls starts off | |
| D5 | With it ticked, press **Turn Controls off**, then change job | Controls comes back on (the saved setting wins at each new job session) | |
| D6 | Optional: in `Settings.lua` give one job its own `controls = {enabled = false}`, press Refresh with that main job picked | Page says "<JOB> has its own setting: starts off." with **Use the every-job setting**; click it and the note goes away, that job now starts on | |

## Issues found

| # | What | Fix |
|---|---|---|
