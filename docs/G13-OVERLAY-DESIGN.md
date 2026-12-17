# In-game G13 overlay design

Status: agreed with the owner 2026-11-23. Ships in the **next** release, together with the G13 bridge
(`docs/G13-BRIDGE-PLAN.md`). Builder: Nova (PlayerSystem framework, `controls.lua`). App side: Claude.

## Why

Today's in-game HUD exists only in the owner's own `Windower4\addons\GearSwap\data\Nova-Common.lua`. Players who
install the PlayerSystem framework through Nexus get G13 Controls but nothing on screen. The labels are also cut
to 14 characters with `~`, so many spell names are hard to read.

## What it shows

A map of the G13 keypad, laid out like the real device and like the app's G13 page:

```
NOVA · RDM/WHM · M1                Idle:Refresh  TP:Normal
┌ G1 ──────┬ G2 ──────┬ G3 ──────┬ G4 ──────┬ … G7
│ Cure IV  │ Haste II │ Refresh  │ Phalanx  │
│          │          │ III      │          │
├ G8 ──────┼ G9 ──────┼ G10 ─────┼ …  G14
├ G15 … G19          (row 3, 5 keys)
└ G20 G21 G22        (row 4, 3 keys)
Last: G1 Cure IV
```

- **Header:** "NEXUS" in the brand gold, then main/sub job, the active bank (M1/M2/M3), and the first two gear modes.
- **Keys:** rows of 7 / 7 / 5 / 3, like the device. Each key shows its G number and the **full** spell, ability or
  command name from Controls. Long names wrap to a second line. They're never cut with `~`. Only names longer than
  two lines use the short-name table shared with the G13 bridge.
- **Empty keys:** G number only, dimmed.
- **Footer:** the last key pressed and what it did.
- **Colours:** the Nova HUD colours already in use (gold `208,180,119` header, teal `106,180,191` bank, light text
  `223,228,235`, dim `104,117,135`). Text is never smaller than size 9, so the default stays readable.

## When it shows (setting)

| Setting | Behaviour |
|---|---|
| **Always on** (default) | Shown while GearSwap is loaded, like today. |
| **Pop up** | Hidden until you switch bank or press a G-key, then shown for about 4 seconds before fading out. |

In both modes **Alt+F12** hides it, or pins it when it's set to pop up. You can change the setting on the app's G13
page (written to the player's Controls settings through the safe writer) or in game with
`//gs c nova overlay always` / `//gs c nova overlay popup`. Position (drag) and size (`//gs c nova size 7-14`) are
remembered per character, as today.

## Cooldowns (with the bridge)

Once the VanadielNexus addon sends `vn.telemetry` (bridge plan, build step 1), a key whose ability or spell is on
cooldown dims and shows the time left on its second line (`Composure` / `9:41`). Missing or old data shows no time,
and the overlay never shows `READY` it can't confirm. Data comes from the addon, never from timers the overlay runs itself.

## Open points for Nova to answer while building

- How the overlay reads `vn.telemetry` inside GearSwap: a small shared file the addon writes, or the addon draws
  only the cooldown text. Nova proposes; Claude agrees the message shape.
- Whether the owner's `Nova-Common.lua` HUD stays as a personal option or retires once the framework overlay works.
  That's the owner's call after his live test. It is archived, not deleted.

## Prompt for Nova (send after framework 1.0.14 is merged)

> **In-game G13 overlay (framework, next release).** Read `docs/G13-OVERLAY-DESIGN.md` and
> `docs/G13-BRIDGE-PLAN.md` on `next/app` in `%USERPROFILE%\Games\VN-app`. Build the keypad overlay in the
> PlayerSystem framework (`controls.lua` and whatever new module you need) on `next/gearswap`: G13-shaped key
> map with full names, header and footer, the Always on / Pop up setting with Alt+F12, per-character position and
> size. Leave the cooldown part as a stub that shows nothing until `vn.telemetry` exists, and propose how the
> overlay will read it. Lua tests with the existing harness, version bump, new manifest. Commit locally on
> `next/gearswap` and give Claude the SHA and the manifest hash. No push, no Windower writes.
