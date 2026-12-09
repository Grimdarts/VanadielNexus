# Live Checks — Crystal Loading Screen (S12)

Date: 2026-12-08
Design picked: Option A (v4 — Gallery Jewel Edition: borderless floating crystal with orbiting stardust, no box or text).

Before starting: close any running copy of Vana'diel Nexus so the app starts fresh.

| # | What to do | What should happen | Pass? |
|---|---|---|---|
| 1 | Double-click `VanadielNexus.exe` on a **dark** desktop or over the game (re-check after I6 out-of-process crystal fix) | During startup, the glowing blue crystal appears centered on the screen where Nexus opens and **keeps floating and slowly turning smoothly** the whole time the app loads, with fine orbiting stardust, twinkling sparkles, soft glow, and no dark box or border around it | **Re-check** (2026-12-09 fail fixed by I6: crystal now runs in its own process; verify smooth motion plus visible glow and sparkles) |
| 2 | Watch as the main window opens | The crystal fades away smoothly as the main Vana'diel Nexus window appears | **Pass** (2026-12-09): smooth fade |
| 3 | Click back into the game (or another window) after Nexus is open | The crystal is completely gone and never stays stuck on top of the game | **Pass** (2026-12-09) |
| 4 | Close Nexus, open it over a **light** window (like a white browser tab or File Explorer) | The deep sapphire crystal and edges are still easy to see, with no harsh box or jagged edge around the glow; check whether the faint glow and orbiting sparkles are now visible while moving | **Re-check faint effects** (2026-12-09 crystal passed on white, effects were hard to see while frozen) |
| 5 | In **Settings → Appearance**, set **Text size** to **130%**, close Nexus, and start it again | The loading crystal still appears centered and clean, and the main app opens normally at 130% | **Pass** (2026-12-09): opens normally at 130% |
