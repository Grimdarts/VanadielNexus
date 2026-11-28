# What's new in Vana'diel Nexus 2.3 (draft player guide)

> *Draft additions for the v2.3 player guide. Covers the new GearSwap framework setup, Fill from Guides, Auto-Build, and the G13 controls editor.*

---

## Settings → GearSwap framework

### What it is

The **GearSwap framework** lets Vana'diel Nexus create, fill, and edit your GearSwap sets for you — powering **Fill GearSwap Set from Guide**, **Auto-Build Job Sets from My Inventory**, and saving gear swaps directly from the **Sets** page.

It sits right alongside any GearSwap files you already wrote yourself and **never changes, renames, or deletes your own files**. If you already have a GearSwap file for a job, Nexus leaves that job alone.

### Before you start

1. Make sure your Windower folder is set under **Settings → Game**, and that GearSwap is installed in Windower.
2. Log in to FFXI on the character you want to set up and type `//vn scan` in game. Nexus needs a recent scan so it knows your character, server, and which bags hold your gear.

### Set up a character

1. Open **Settings → GearSwap framework** and click **Set up a character…**.
2. Pick your character from the **Character** menu. (If no characters appear yet, log in, run `//vn scan` in game, and open this window again.)
3. Tick the jobs you want Nexus to manage, or use **Select all** and **Clear**.
   - Jobs that already have your own GearSwap file appear under **Not offered**, showing where that file lives, and cannot be ticked.
4. Click **Install**.

Nexus copies the framework into GearSwap's data folder, creates a dedicated profile folder for your character with starter gear files, and adds one small launcher file per ticked job. Every new job starts with empty sets ready to fill.

In game, switch to one of those jobs or type `//gs reload` to load it, then head to the **Sets** page to populate your gear with **Fill from Guides** or **Auto-Build**.

### Adding jobs later

When you want Nexus to manage another job for a character you have already set up:

1. Open **Settings → GearSwap framework** and click **Set up a character…** again.
2. Pick that same character. The window automatically switches to **Add jobs to [Character]'s GearSwap** with an **Add jobs** button.
3. Tick the new jobs you want to add. Jobs Nexus already manages and jobs with your own GearSwap files stay listed under **Not offered**.
4. Click **Add jobs**.

Nexus saves a backup of your character's profile first, updates the job list, and creates empty starter sets and launcher files for the new jobs. All of your existing sets, exact-copy gear records, and settings stay untouched. Switch to the new job or type `//gs reload` in game, then fill its sets on the **Sets** page.

### Updating the framework (and its backup)

When a newer version of Vana'diel Nexus includes a framework update, **Settings → GearSwap framework** displays **Update available** and enables the **Update** button. (You will also see **Update** if an unrecognised framework folder is found in GearSwap's data folder.)

1. Click **Update** and confirm.
2. Before writing any new files, Nexus moves your entire current framework folder into a dated backup folder at `GearSwap\data\PlayerSystem.backups`. Nothing is deleted, and your characters' gear files and sets are never changed.
3. Nexus copies the updated framework files in and checks that every file matches before finishing. If anything goes wrong, it puts the previous framework folder back automatically.
4. If any files inside the old framework folder had been edited by hand, Nexus lists them afterwards so you know they remain safely in the backup folder and were not carried over.

> **If the framework files are in use:** While FFXI is running with GearSwap loaded, Windows may lock the old folder so it cannot be moved. Unload GearSwap in game with `//lua unload gearswap`, click **Update**, and then reload GearSwap (`//lua load gearswap` or `//gs reload`). After any successful update, type `//gs reload` in game to start using the new version.

---

## Fill GearSwap Set from Guide

Use **Fill GearSwap Set from Guide** to populate or update one GearSwap set at a time from Vana'diel Nexus's job guides, using only pieces your character actually owns (based on your latest `//vn scan`).

### Two ways to open it

- **From the Sets page:** Open a job that uses a Nexus GearSwap profile, then click **Fill from Guides** → **Fill GearSwap Set from Guide…**.
- **From the Guides page:** Pick a job and guide set on **Guide upgrades**, then click **Fill GearSwap set…**. Nexus switches to **Sets** and opens the fill preview right on that guide set.

### Reviewing slots before anything is saved

Nothing is written to disk while you look through this window:

1. Pick the set you want to fill in the **Set to fill** menu at the top. The summary underneath shows the guide version and any older fallback versions available.
2. Check each slot row in the table:
   - **You own** shows **Yes** (you have the exact piece), **Stand-in** (you own a piece from an older version of that guide set), or **No** (missing).
   - **Choice** lets you pick what Nexus should do for that slot: write the owned piece, use the owned stand-in from an older guide version, **Keep current** (leave whatever you already have in that slot), or **Leave unset**.
   - For missing or stand-in pieces where you choose **Leave unset**, you can tick **Add** in the **Wishlist** column to add the guide item to your Wishlist at the same time.
3. **Replacing a set you already have:** If GearSwap already has a set at that spot, Nexus protects it by requiring you to tick **Replace the set already at…** before you can continue. Any slot you leave on **Keep current** stays untouched.

### Review and apply

Click **Review and apply…** to open a plain-English confirmation window listing every slot that will change, anything that stops inheriting from a base set, and any exact-copy gear entries (for augmented pieces or duplicate items) that will be saved alongside the set. **Cancel** is the default button if you press Enter, so you cannot save by accident.

Click **Apply** to save everything in one step—Nexus automatically saves backups of every file it updates—then type `//gs reload` in game.

---

## Auto-Build Job Sets from My Inventory

Use **Auto-Build Job Sets from My Inventory** to build all mapped GearSwap sets for a job in one pass from your latest inventory scan.

1. On the **Sets** page (with a Nexus-managed job open), click **Fill from Guides** → **Auto-Build Job Sets from My Inventory…**.
2. Nothing is saved yet. You will see one row per mapped set showing the **Set** name, the **Guide set** it draws from, how many **Pieces you own**, and a **Note**:
   - **Empty sets where you own at least one piece** start **ticked**.
   - **Sets you already have** start **unticked**, so nothing you already built or customized gets overwritten unless you explicitly tick it.
   - **Optional or overlapping situational sets** also start **unticked** with a note explaining why.
   - **Sets where you own none of the pieces** cannot be ticked.
3. For every ticked set, Nexus selects the guide pieces you own (or the best piece you own from an older version of that guide set) and leaves missing slots unset—it never writes an unowned or wrong piece.
4. Click **Review and apply [N] sets…** to open a scrolling confirmation window. Each set has a clickable row (or use **Open all** and **Close all**) so you can inspect every piece and exact-copy gear record before saving.
5. Click **Apply** to save all selected sets and exact-copy gear entries together in one safe save with automatic backups. In game, type `//gs reload` to put the new sets to work.

---

## The rule that weapons are never written

By default, both **Fill GearSwap Set from Guide** and **Auto-Build Job Sets from My Inventory** **never touch your weapons**:

- **Main**, **Sub**, and **Range** slots are never written. In the Fill window, they show **Not changed (weapon slot)**.
- **Ammo** is also left untouched whenever the guide set includes a ranged weapon (such as a bow, gun, or crossbow), so Nexus never fills arrows, bolts, or bullets that may not match the ranged weapon you actually equip. Stat-stick ammo (such as a tathlum) or pet ammo still fills normally when the guide set has no ranged weapon.
- If a set already exists and holds weapons, those weapon slots stay exactly as you set them even if you replace the rest of the set.

**One documented exception — Bard instruments:** Bard song sets write the **Range** slot (instrument) because song effects and extra song counts depend on the instrument equipped. These rows are clearly noted in the fill preview before you apply.

For every other job and weapon choice, manage your weapons directly in your Weapon Sets or slot by slot on the **Sets** page.

---

## G13 controls

> **Availability note:** **Works once framework 1.0.14 is installed.** You can open **G13 controls** and browse or plan your layout at any time, and turning Controls on in game works once GearSwap framework **1.0.14** is installed under **Settings → GearSwap framework**.

### What it is

The **G13 controls** page gives Logitech G13 players a visual editor for keys `G1`–`G22` across all three M-banks (**M1 · Combat**, **M2 · Utility**, and **M3 · Modes**). Changes save to your character's `Controls.lua` inside your Nexus GearSwap profile and push straight to your running game session without `//gs reload`.

The physical thumb cluster (**Stick**, **G23**, and **G24**) stays managed in Logitech Gaming Software so your movement and thumb bindings never move under your fingers.

### Turning Controls on and off

Controls are **off by default** so nothing ever touches your key bindings unless you ask for them:

1. In **G13 controls**, pick your **Profile** in the top bar. If your character does not have a `Controls.lua` yet, click **Create Controls.lua** to create a clean starter file.
2. Make sure your Logitech Gaming Software profile for FFXI maps `G1`–`G22` to `g13_m1g1` through `g13_m3g22` (and switches M-banks as usual).
3. In FFXI chat, type `//gs c ps controls on` to turn Controls on, `//gs c ps controls off` to turn them off, or `//gs c ps controls toggle` to flip between them. (If you want Controls to start automatically whenever you load a Nexus-managed job, set `controls = true` in that profile's `Settings.lua`.)

The status pill at the top shows whether Controls are active (**Live · Controls On** in green, **Controls Off in Game** in amber, or **Offline · editing profile** when the game is closed). When you turn Controls off, GearSwap clears only the G13 aliases and bank chords it created—all of your own Windower binds stay untouched.

### Assigning actions to keys

1. Pick a bank (**M1 · Combat**, **M2 · Utility**, or **M3 · Modes**), or tick **Follow live M-bank** so the screen tracks whichever M-page you press on your G13.
2. Use **Main** and **Sub** to choose the job combination you are editing (when you are in game, Nexus keeps these synced automatically until you pick another job manually).
3. Click any key (`G1`–`G22`) to open it on the right, then choose a **Save scope**:
   - **Shared (all jobs)** — applies to every job unless a main-job or subjob entry overrides it. Job-specific spells, abilities, and weapon skills are hidden in this scope so shared keys stay valid on every job.
   - **`<MAIN>` (all subjobs)** — applies to that main job regardless of subjob.
   - **`<MAIN>/<SUB>` (this job + subjob)** — applies only to that exact main/subjob pair.

   Nexus always uses the most specific match first: **`<MAIN>/<SUB>`**, then **`<MAIN>`**, then **Shared**. If you edit a lower scope when a higher-priority override already sits on that key, Nexus warns you (and offers a checkbox to also clear subjob overrides when saving to `<MAIN>`).
4. In **Assign Action**, browse the collapsed categories or type in the search box (`Search spells, abilities, weapon skills, items, or addons…`) to expand matching entries across **GearSwap Controls**, **Spells**, **Job Abilities**, **Weapon Skills**, **Items**, **Party**, **Addons**, and **Typed Text (Logitech G13)**.
   - Only spells, job abilities, and weapon skills usable by the chosen job/subjob appear in the tree. If an existing binding cannot be used on the current job combination, its keycap turns amber (**Unavailable**) with a plain reason on the right.
5. Optionally adjust **Keycap label** or **In-game target** (`Auto (default)`, `<me>`, `<t>`, `<bt>`, `<st>`, `<stpc>`, `<stnpc>`, `<stpt>`, `<stal>`) and click **Update key**.
6. To remove an action from a key:
   - **Clear scope** deletes the entry in the selected **Save scope**, letting any lower scope show through again.
   - **Disable here** leaves that key empty on the chosen main job or job/subjob even if a lower scope defines one.

### Windower addon actions (including AzureSets and Homepoints)

Under **Addons**, you can assign vetted Windower addon actions in plain language—no raw commands to type (for example **Check Gear Stats**, **Refresh Nexus Inventory**, **Load BLU Set** for AzureSets, or **Warp to Home Point** for Homepoints). Tick **Installed addons only** to show only addons found in your Windower folder.

- **AzureSets** and **Homepoints** read your saved Blue Mage spell sets and Home Point destinations fresh every time you inspect a key. You can switch the chosen destination or spell set anytime with the **Home Point** or **BLU spell set** dropdown, and if a saved entry is later removed from disk, Nexus flags the key as **Not found**.

### Logitech Gaming Software typed-text keys (FindAll)

Under **Typed Text (Logitech G13)** → **Chat Prefixes** → **FindAll — Type `"//findall "`**, you can put `//findall ` directly onto a G-key without storing anything in `Controls.lua`:

1. Pick the G-key, select **FindAll — Type `"//findall "`**, and choose your FFXI profile in **Logitech G13 profile**.
2. Click **Save & Apply**. Nexus saves a timestamped backup of your Logitech profile first and writes a keystroke macro that types `//findall ` and stops without pressing Enter, leaving the chat cursor ready for the item name.
3. If Logitech Gaming Software was already open when you saved, restart LGS from the system tray so it reloads the updated profile.

### Save & Apply

All edits across `M1`–`M3` stay staged in the app first—changed keys show a gold dot, and the bottom bar counts your unsaved edits (click **Revert staged** if you want to discard them).

When you are ready, click **Save & Apply**. Nexus backs up `Controls.lua`, verifies the save, and pushes the update live to your running GearSwap session without `//gs reload`, keeping your active GearSwap modes, weapon lock, defense lock, weapon set, and M-page intact. If the game is closed or you are currently on another job, Nexus still saves safely to disk and tells you when the changes will take effect (**Saved · game not running** or **Saved · loads when you next switch to `<JOB>`**).
