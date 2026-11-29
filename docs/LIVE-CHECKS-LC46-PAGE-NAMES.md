# Live checks: LC-46 G13 page names and Controls on/off (framework 1.2.3)

Built 2026-11-29 on next/app. Test with `VN-app\VanadielNexus.exe` (not beside the desktop exe).

**Before you start:** the app only lets you rename pages when Windower has framework **1.2.3**. Update it from the
app's framework setup screen first (the old one goes into `PlayerSystem.backups`, never deleted). Then
`//gs reload` in game.

Decision `NOVA-20261129-01` (the 1.2.3 contract wording for page names and the saved on/off switch) is still open in
the Hub. Please answer it before this ships.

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

The "start with Controls on after a crash/relog" part waits for a small framework reader addition (Nova, relay
backlog). Until then the button covers the current session only.

## Issues found

| # | What | Fix |
|---|---|---|
