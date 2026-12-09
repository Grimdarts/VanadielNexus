# Live Checks — Fix Batch 2 (Vesper: I21 gear eligibility warnings, I6 moving loading crystal)

Date: 2026-12-09

Before starting: close any running copy of Vana'diel Nexus so the app starts fresh from the rebuilt test exe.

| # | What to do | What should happen | Pass? |
|---|---|---|---|
| 1 | **I21 — Sets page warns about gear the job can't wear, and still saves:** Open **Sets** on **RDM** (Someonesmall). Put an ineligible piece in a RDM body slot (for example, temporarily add `Adhemar Jacket +1` in `Sets/RDM.lua` or edit a test set and press **⟳ Reload files**). Then make a small edit and click **Review changes… → Apply…**, confirm saving, and afterwards put the real RDM piece back and save again | An amber warning strip appears at the top of the Sets page naming the piece, job, set, and slot in plain words (e.g. `⚠ Adhemar Jacket +1 can't be worn by RDM (Sets › …, body).`). Clicking **Details** explains that GearSwap in game will refuse it while you can still edit and save. The **Apply…** confirmation dialog also shows the warning and **still lets you save** (never locks you out). Putting the real RDM piece back clears the warning | |
| 2 | **I6 — Loading crystal keeps moving (row 2 re-check):** Close Nexus completely, then double-click `VanadielNexus.exe` over a dark desktop/game and again over a light window. Full checklist in `docs/LIVE-CHECKS-2026-12-08-LOADING-SCREEN.md` (checks 1 and 4) | The crystal floats and turns smoothly the whole time the app loads (no longer frozen), the soft glow and orbiting sparkles are visible while moving, it fades out smoothly when the main window opens, and it never stays on top of the game | |
