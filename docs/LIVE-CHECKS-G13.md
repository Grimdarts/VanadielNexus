# Live checks: G13 controls editor (framework 1.0.14)

Tests the `next/app` test build once GearSwap framework **1.0.14** is installed. Nothing here is released, pushed or merged.
We go one check at a time: Claude says what each one checks, you report what you see, then we move on.

- Checks (a) to (f) use **Someonesmall** on a Nexus-managed job profile (for example `rdm_live` on RDM for Homepoint, or BLU if you want to test AzureSets in check (d)).
- Any in-game G13 overlay or HUD is left out here while it is being redesigned.

## Which program

- Close the desktop app first. Run only the test build: `C:\Users\Jason\Games\VN-app\VanadielNexus.exe`.
  The two builds use the same game ports, so never run both at once.

## Setup (about 5 minutes)

1. **Install or confirm framework 1.0.14.** Make sure `GearSwap\data\PlayerSystem\` in Windower is **1.0.14**
   (via **Settings → GearSwap framework** → **Update**, or a backed-up copy with your OK).
2. **Baseline your own Windower binds.** Test one or two of your own non-G13 key binds or aliases in game now so we
   can confirm they are untouched in check (f). Make sure no legacy G13 script (such as `Nova-Common.lua`) is defining
   `g13_` aliases on the tested job.
3. In game on your Nexus-managed job (for example **Someonesmall · RDM**): `//gs reload`, `//gs c ps status`, then `//vn scan`.
   - [ ] No errors, `//gs c ps status` starts with "Ready.", and **G13 controls** opens on your profile without "server unknown".
4. If **Create Controls.lua** appears in the **G13 controls** toolbar, click it.
   - [ ] The button disappears and keys `G1`–`G22` are editable with no warning banner.
5. Make sure Logitech Gaming Software (LGS) is running with your FFXI G13 profile (`G1`–`G22` mapped to
   `g13_m1g1`..`g13_m3g22`, plus your `M1`/`M2`/`M3` page switches).
6. **Set up the Windower keys.** Framework 1.0.14 never sets keys itself. On **G13 controls**, click
   **Set up G13 keys…**. Read the list of other files that set G13 keys (on your PC: `Nova-Common.lua`,
   `Someonesmall-SMN.lua`, `g13_smn_bridge`) and make sure none of them loads for the tested character. Click **Yes**.
   Then in game type `//exec nexus-g13.txt` (or restart Windower).
   - [ ] `Windower\scripts\nexus-g13.txt` exists, `init.txt` ends with `exec nexus-g13.txt`, and a dated `.bak` of
     `init.txt` sits next to it.
   - [ ] Clicking **Set up G13 keys…** again says the keys are already set up.

## (a) Enabling Controls

Checks that Controls start off by default, turn on cleanly with framework 1.0.14, and leave normal GearSwap gear swaps working.

1. Before enabling Controls, look at the top pill and status readout above the key grid on **G13 controls**.
   - [ ] The pill reads **Controls Off in Game** (amber) and the readout shows `Controls Off`.
2. In game: `//gs c ps controls on`.
   - [ ] Chat prints `Controls on (M1).` with no conflict or ownership warning.
   - [ ] The app pill turns green (**Live · Controls On**) and the readout shows `Controls On`.
3. Trigger a normal gear swap (cast Cure or switch between idle and engaged).
   - [ ] GearSwap still swaps sets cleanly with no errors.

## (b) A key press on each M page (M1, M2, M3)

Checks that physical `M1`, `M2`, and `M3` switches and key presses run the resolved actions for each page.

1. In **G13 controls**, make sure **Follow live M-bank** is ticked and at least one safe, visible action is saved on each page:
   for example a spell or ability on **M1 · Combat** (`<MAIN>` scope), another on **M2 · Utility** (`<MAIN>` scope),
   and a GearSwap mode or lock on **M3 · Modes** (**Shared (all jobs)** scope, such as **Defense Lock** or **Cycle Idle Mode**).
   Save first if needed.
2. Press physical **M1** on your G13, then press the assigned M1 G-key.
   - [ ] The app switches to **M1 · Combat** (`M1` in the readout) and the M1 action fires in game.
3. Press physical **M2** on your G13, then press the assigned M2 G-key.
   - [ ] The app follows to **M2 · Utility** (`M2` in the readout) and the M2 action fires in game.
4. Press physical **M3** on your G13, then press the assigned M3 G-key (press again to toggle back if needed).
   - [ ] The app follows to **M3 · Modes** (`M3` in the readout) and the GearSwap mode or lock changes in game chat.

## (c) Save & Apply with a live reload

Checks that saving edits in the app updates your running game right away without `//gs reload`, while keeping your active M-page and modes/locks.

1. Switch to **M2** (or **M3**) and flip a GearSwap lock or mode (for example turn Weapon Lock on) so you can see if anything resets.
2. In **G13 controls**, change one key on that page (or assign an empty key) to another safe spell or ability, and optionally
   set a custom **Keycap label** with **Update key**.
   - [ ] The keycap shows a gold dot (`●`), the top pill says `1 Staged · Unsaved`, and the footer says `1 key change staged · not saved yet`.
3. Click **Save & Apply** (do **not** type `//gs reload`).
   - [ ] The pill returns to green **Live · Controls On**, the footer settles on **Live**, and a backup of `Controls.lua`
         appears under `PlayerProfiles\<profile_id>\.backups\`.
   - [ ] Your active M-page and the mode/lock you set in step 1 stay intact.
4. Press that physical G-key right away.
   - [ ] The updated action runs immediately without `//gs reload`.

## (d) One addon operation (AzureSets or Homepoint)

Checks a manifest-gated Windower addon key with a live-picked value. Pick **one** option below.

1. **Option 1 — Homepoints (works on RDM):** Click a free key, open **Addons → Homepoints**, and assign a destination
   (such as `Port Jeuno 1`), or switch it with the **Home Point** dropdown.
   - **Option 2 — AzureSets (on BLU):** Click a free key, open **Addons → AzureSets**, and assign one of your saved spell sets,
     or switch it with the **BLU spell set** dropdown.
   - [ ] Your live saved destinations (`Homepoints/map.lua`) or saved BLU sets (`azuresets/data/settings.xml`) appear in the picker,
         and none show **Not found**.
2. Click **Save & Apply**.
   - [ ] The status returns to **Live · Controls On** and the keycap displays `HP: <destination>` or `BLU: <set>`.
3. With that addon loaded in game (`homepoints` or `azuresets`), press the physical G-key.
   - [ ] **Homepoints:** warps you when standing near a Home Point crystal (or prints Homepoints' normal distance message if away from one), with no GearSwap errors.
   - [ ] **AzureSets:** loads the chosen Blue Mage spell set in game, with no GearSwap errors.

## (e) The LGS profile update

Checks writing a `FindAll` typed-text macro straight into your Logitech Gaming Software XML profile without touching `Controls.lua`.

1. Click a free G-key (note any existing LGS macro on it first so you can restore it afterward), then pick
   **Typed Text (Logitech G13) → Chat Prefixes → FindAll — Type `"//findall "`**.
   - [ ] The keycap displays **FindAll…** (`Logitech G13`), **Logitech G13 profile** shows your FFXI LGS profile,
         and the footer says `1 Logitech key change staged · saves to <profile name>`.
2. Confirm your FFXI LGS profile is selected and click **Save & Apply**.
   - [ ] The footer reports `Saved to Logitech G13 profile (<profile name>)` with no warning banner.
   - [ ] A timestamped XML backup appears under `<Nexus data dir>\lgs_backups\`, and `Controls.lua` does not change.
3. If Logitech Gaming Software was already open, restart LGS from the system tray so it reloads the profile XML. Focus the FFXI chat line
   (or Notepad) and press that physical G-key.
   - [ ] It types `//findall ` and **stops without pressing Enter**, leaving the cursor after the space.
4. **Cleanup check (optional):** Select that key in **G13 controls**, click **Clear scope**, then click **Save & Apply**.
   - [ ] The `FindAll…` macro is removed (with a new backup in `lgs_backups\`), and your other non-Nexus LGS keys stay intact.

## (f) Turning Controls off and confirming your own binds are still there

Checks that disabling Controls cleanly releases only PlayerSystem's own G13 aliases and chords while leaving all of your own binds alone.

1. In game: `//gs c ps controls off`.
   - [ ] Chat prints `Controls off.` with no errors.
   - [ ] The app pill turns amber (**Controls Off in Game**) and the readout shows `Controls Off`.
2. Press one of the G-keys you tested in (b) or (c).
   - [ ] PlayerSystem no longer runs that G-key action.
3. Test the personal Windower binds and aliases you checked in Setup step 2, plus a normal GearSwap gear swap.
   - [ ] Every personal bind works just as it did before enabling Controls, and normal GearSwap gear swaps continue cleanly.
4. *(Optional)* Switch to a job using your own GearSwap Lua file.
   - [ ] Your own GearSwap file and binds work completely untouched.

## After the session

1. Close the test build.
2. Restore any G-key in Logitech Gaming Software if you overwrote one for check (e) (from LGS or `<Nexus data dir>\lgs_backups\`).
3. Leave Controls off (`//gs c ps controls off`) or on as you prefer.
4. Start the regular desktop app as usual.

## Issue log

| # | Check | What happened | Size | Status |
|---|---|---|---|---|
