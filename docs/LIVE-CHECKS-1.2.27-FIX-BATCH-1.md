# Live Checks — Framework 1.2.27 (Fix Batch 1: I16, I17, I19, S15)

Short in-town verification pass on **RDM** and **RUN** after updating the GearSwap framework to **1.2.27** from Vana'diel Nexus and running `//gs reload`.

> **Note:** Framework **1.2.28** supersedes 1.2.27 (adds I18 macro map editing on top of all 1.2.27 fixes) — install **1.2.28** instead.

## Before you start

1. Update the framework to **1.2.27** in Vana'diel Nexus, then run `//gs reload` in game.
2. Put **Echo Drops** in your **Mog Satchel** only (none in Inventory) with Nexus Field Items enabled.
3. Start in town on **RDM**.

## Checks (in town)

| # | Job | Check | Steps | Expected |
|---|---|---|---|---|
| 1 | RDM | **I16 — Item hotkey pulls from Satchel** | With Echo Drops only in Mog Satchel (0 in Inventory), press `Ctrl+E`. | No `Echo Drops is out of stock.` line; `/item "Echo Drops" <me>` is sent and Nexus Field Items pulls and uses an Echo Drops from Satchel. |
| 2 | RDM | **I17 — Empty Kiting set counts as missing** | With `utility.Kiting` empty (`slots = {}`), press `Win+K` (or run `//gs c ps toggle kiting`). | Prints `RDM has no Kiting set, so movement-speed gear cannot be turned on. Add a Kiting set (Utility > Kiting) in Vana'diel Nexus.` and does **not** print `Kiting on.`. |
| 3 | RDM | **I17 — Filled Kiting set toggles normally** | Put a movement-speed piece in `Utility > Kiting` in Nexus, save/Apply Now, then press `Win+K` twice. | First press prints `Kiting on.` (normal colour 207) and equips the piece; second press prints `Kiting off.` and restores Idle gear. |
| 4 | RDM | **I19 — Status lines in normal chat colour** | Cycle a mode (e.g. `//gs c ps cycle idle`) and toggle controls (`//gs c ps controls on` / `off`). Also trigger an error (e.g. `//gs c ps bogus`). | Mode change and Controls on/off print in normal chat colour (`207`), not red. The error line still prints in red (`123`). |
| 5 | RUN | **S15 — Rune cycle shows resists, ailments, and element colour** | Change to **RUN**, `//gs reload`, and press **Next rune** (`//gs c ps rune cycle`) 8 times. | Each step prints `Selected rune: <Rune> (resists <Element>: <Ailments>).` in that rune's elemental colour (`Ignis` 167, `Gelus` 207, `Flabra` 158, `Tellus` 204, `Sulpor` 211, `Unda` 219, `Lux` 1, `Tenebrae` 160). |
