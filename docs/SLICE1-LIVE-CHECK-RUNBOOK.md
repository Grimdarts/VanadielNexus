# Slice 1 live check: runbook (2026-11-11)

The joint check of the GearSwap framework's first slice: a throwaway RDM profile, two staged swaps in the app,
one applied edit. We go one step at a time. Claude gives one step, you report what you see, then the next step.
If a step fails we stop there, keep the evidence, and roll back if needed.

Check list S1.1–S1.11 and its pass evidence: `GEARSWAP-FRAMEWORK-PLAN.md` → "Slice 1 handoff for Claude's live
session" (Nova's lane). This runbook covers the setup around it.

## Before we start

- Close the desktop app. Run only the test build: `C:\Users\Jason\Games\VN-app\VanadielNexus.exe`.
- Test checklist section 1 is done: after `//lua reload vanadielnexus` and `//vn scan` in the test build, the Sets
  page does not say "server unknown". Claude reads the server number from `VN-app\data\inventory_servers.json`.
- A rehearsal of the whole app path ran on 2026-11-11 against copies of your `res` folder and inventory (install,
  read, two staged swaps, Review, Apply, re-read). The real Windower folder was never touched.

## Step A (you): set your RDM file aside

GearSwap loads `Someonesmall_RDM.lua` for RDM today, so the installer won't add an entry next to it. That file is
Nova's generic template and its RDM sets are empty, so nothing is lost while it's out.

1. Move `C:\Users\Jason\Games\Windower4\addons\GearSwap\data\Someonesmall_RDM.lua` to
   `C:\Users\Jason\Games\FFXI-Backups\slice1\Someonesmall_RDM.lua` (make the `slice1` folder).

Nexus never moves or renames your files, which is why this step is yours.

## Step B (Claude, with your OK): install

```bash
py tools/framework_install.py --character Someonesmall --server <N> --profile rdm_live
```

That is a dry run. Claude reads the output to you. It should say GearSwap loads "nothing" for Someonesmall RDM and
the entry can be created. Then, on your OK, the same command with `--apply`. It creates:

| File (under `GearSwap\data\`) | What it is |
|---|---|
| `Someonesmall_RDM.lua` | The Nexus entry (6 lines that start the framework). Same name as your own file |
| `PlayerProfiles\rdm_live\Profile.lua` | Who the profile belongs to (character, server, RDM) |
| `PlayerProfiles\rdm_live\Equipment.lua`, `Settings.lua`, `Hotkeys.lua`, `Sets\RDM.lua` | Starter files, empty sets |
| `PlayerSystem\…` (7 files) | The framework code |

The install record goes to `VN-app\data\framework_installs.json`. That record is what allows the test build to
write to this profile.

## Step C: give the sets some gear

The starter sets are empty. Before the cast checks (S1.2–S1.4) the Fast Cast and Cure sets need a piece or two.
In the test build: **Sets** → Someonesmall · RDM → pick `precast.FC` or `midcast.Cure` → click a slot → pick an
owned piece → **Swap in** → **Review changes…** → **Apply…** on one change → read the preview → **Yes**.
Then `//gs reload` in game.

Apply writes a piece without augments directly when you own only one copy of it. A piece **with** augments needs
a record in the profile's `Equipment.lua` first. For S1.8 ("an exact augmented copy") use this one. Paste it into
`PlayerProfiles\rdm_live\Equipment.lua`, inside `items = { … }`, replacing the commented example line:

```lua
        fcHood = {
            label = 'Merlinic Hood · Fast Cast',
            name = 'Merlinic Hood',
            augments = {'Mag. Acc.+21', '"Fast Cast"+5', '"Mag.Atk.Bns."+1'},
        },
```

Then press **Reload files** in the app. Applying Merlinic Hood to `precast.FC` head now writes
`head = {ref = 'fcHood'}`. You own one copy, in Wardrobe 3, so no bag is needed.

Other single-copy pieces with Fast Cast augments, if you want more in the FC set: Taeon Tabard (body), Leyline
Gloves (hands), Merlinic Crackows (feet). Each needs its own record the same way.

## Step D: the checks

S1.1–S1.11 from Nova's handoff, one at a time. In short:

| Check | You do | Pass looks like |
|---|---|---|
| S1.1 | Change to RDM (or `//gs reload`), then `//gs c ps status` | Ready; character, numeric server and RDM match |
| S1.2 | Cure outside Light day/weather | Fast Cast gear, then Cure gear during the cast, then idle/engaged after |
| S1.3 | Cure on Light day or in Light weather | Cure gear plus the Light overlay; blocked if the condition isn't available |
| S1.4 | Interrupt a Cure | Back to idle/engaged gear |
| S1.5 | `//gs reload` | Ready again; the Nexus entry still wins |
| S1.6 | Change job away and back to RDM | Clean leave, ready again |
| S1.7 | Open the profile in the app | Same sets and gear as in game |
| S1.8 | Stage an augmented owned piece | The right copy is picked; the tally shows it |
| S1.9 | Stage a second piece | Combined tally; conditional and unknown lines separate |
| S1.10 | Undo the second, then stage it again | First stays with the right tally |
| S1.11 | Apply one of the two | Preview; file reads back; the other swap stays staged |

## Undo after the check

In this order (the entry has the same name as your own file):

1. Delete the Nexus entry `GearSwap\data\Someonesmall_RDM.lua` (6 lines that mention `bootstrap.install`).
2. Move your own `Someonesmall_RDM.lua` back from `FFXI-Backups\slice1\`.
3. Optional: delete `GearSwap\data\PlayerProfiles\rdm_live\` and `GearSwap\data\PlayerSystem\`. Keep them if we
   want to look at the result again.
4. `//gs reload` in game.

Edits made with Apply keep a backup of each previous version in `PlayerProfiles\rdm_live\.backups\`.
