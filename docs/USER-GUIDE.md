# Vana'diel Nexus player guide

Vana'diel Nexus is a desktop companion for **Final Fantasy XI** players who use **Windower 4**. Keep it on a
second monitor or alt-tab to it. It tracks the gear you own and the gear you're chasing, reads your GearSwap
sets, counts upgrade materials across every bag and character, and manages your Windower addons, their
settings, their on-screen positions and your key binds.

It is an ordinary window, not an in-game overlay. A small Windower addon (also called VanadielNexus) tells
the app what your character is carrying; everything else happens on your PC.

**Contents**

1. [What you need](#what-you-need)
2. [Install and first run](#install-and-first-run)
3. [Finding your way around](#finding-your-way-around)
4. [Your tracker starts empty](#your-tracker-starts-empty)
5. [Pages](#pages): [JSE & PREMA](#jse--prema) · [Inventory](#inventory) · [Wishlist](#wishlist) · [Sets](#sets) ·
   [Guide Upgrades](#guide-upgrades) · [Skillchain Calculator](#skillchain-calculator) · [World Map](#world-map) ·
   [Addons](#addons) · [Layout](#layout) · [Hotkeys](#hotkeys) · [G13 Controls](#g13-controls) ·
   [Settings](#settings)
6. [The GearSwap framework](#the-gearswap-framework): [Fill from Guide](#fill-a-set-from-a-guide) ·
   [Auto-Build](#auto-build-every-set-for-a-job) · [Weapons are never written](#weapons-are-never-written)
7. [In-game commands](#in-game-commands)
8. [Your data and backups](#your-data-and-backups)
9. [Updates](#updates)
10. [Troubleshooting](#troubleshooting)
11. [Known issues and what's next](#known-issues-and-whats-next)
12. [Uninstalling](#uninstalling)

---

## What you need

- Windows 10 or 11
- FFXI with [Windower 4](https://www.windower.net/)
- GearSwap, if you want the Sets page (it ships with Windower). The app reads the job files you wrote yourself
  and never changes them. It can also set up GearSwap for you: see [The GearSwap framework](#the-gearswap-framework).

You don't need Python or anything else. The app is a single `.exe`.

## Install and first run

1. Download `VanadielNexus.exe` from the
   [latest release](https://github.com/Grimdarts/VanadielNexus/releases/latest).
2. Make a folder for it and put the exe inside. A folder beside your `Windower4` folder works well, because
   the app looks there first. Avoid `Program Files`: the app keeps its data next to the exe, and Windows
   doesn't let programs write there (it would fall back to `%APPDATA%\VanadielNexus`).
3. Run it. Windows may show a blue **SmartScreen** warning because the exe isn't code-signed. Choose
   **More info**, then **Run anyway**. You only see this once per version.

### The Setup checklist

The first time you open the app, a **Setup** window lists three steps. Each step has one button.

![Setup checklist](guide/setup.png)

| Step | What the button does |
|------|----------------------|
| **Windower folder found** | Finds your `Windower4` folder. The app looks beside its own folder, inside it, then in `C:\Windower4`, `Program Files`, `Program Files (x86)` and `Games\Windower4` in your user folder. If it can't find it, click **Choose folder…** and pick the folder that contains `windower.exe`. |
| **Nexus addon installed and up to date** | **Install** copies the VanadielNexus addon into `Windower4\addons\VanadielNexus`. |
| **Addon starts with the game** | **Turn on** adds `lua load VanadielNexus` to `Windower4\scripts\init.txt` so the addon loads every time you play. A backup of `init.txt` is saved first. |

Then load the addon in game. Restart FFXI, or type:

```
//lua load vanadielnexus
```

Within a few seconds the pill at the top right of the app changes from **Game not connected** to your
character name and job, for example **Adventurer · BLU/WAR**, and your bags appear on the Inventory page.

If you close the checklist before finishing, a **Setup 1 of 3** pill stays in the top bar. Click it to
reopen the checklist.

## Finding your way around

- **Sidebar** (left): one entry per page, in this order: JSE & PREMA, Inventory, Wishlist, Sets, Guide Upgrades,
  Skillchain Calculator, World Map, Addons, Layout, Hotkeys, G13 Controls, Settings. When the window is narrower
  than about 1100 pixels, the sidebar shrinks to icons. Hover an icon to see its name.
- **Dividers** between panels can be dragged; the app remembers where you leave them.
- **Dropdowns and number boxes** only change with the mouse wheel after you click them, so scrolling a page never
  changes a setting by accident.
- **Top bar** (right): the game connection, unfinished setup, and an update notice when a new version is out.
- **Status line** (bottom): short confirmations, such as "Added Null Shawl to your wishlist."
- **Tables**: click a column header to sort. Drag the dividers between headers to resize columns; the app
  remembers the widths. Type in the search box above a table to filter it.
- **Right-click** an item on JSE & PREMA, Wishlist, Inventory, Sets or Guide Upgrades to open it on BG-Wiki, FFXIAH
  or FFXIclopedia.
- **Text too small?** Settings → Appearance → **Text size** goes up to 130%.
- **Item details**: rest the mouse on an item on JSE & PREMA, Guide Upgrades or Sets and its details open right beside it, in
  plain words, with your copies and their augments. Move onto the popup to read it; it closes when you move away.
  Press **Alt+I** (or click **Pin**) to keep it open, and **Esc** to close it. On Sets, a staged swap or a
  replacement opens side by side: **In the set now** and **Swapping in**, with the key stat changes underneath.
  To stop popups opening on hover, untick Settings → Appearance → **Show item popups on hover**; Alt+I, the
  **Item details** button and the right-click menu still open them.
- The app remembers the page you were on and the window's size and position.
- Only one copy runs at a time. Opening the exe again brings the running copy to the front.

## Your tracker starts empty

A new install has no gear, goals or wishlist items: the JSE & PREMA and Wishlist pages fill up as you add your own.
Inventory, Sets, Addons and Hotkeys fill themselves from your game and Windower files as soon as setup is
done. (The screenshots in this guide come from a made-up character.)

---

## Pages

### JSE & PREMA

Your long-term gear progress, in two tabs. Your own goals are on **Wishlist & Goals** → **Goals**.

![JSE & PREMA page](guide/gear.png)

| Tab | What it tracks |
|-----|----------------|
| **JSE armor** | Artifact, Relic and Empyrean pieces for every job, read from your last inventory scan: the best tier you own of each piece (older pieces from before reforging show as **Old**), which bag it is in, and the next upgrade. Pick a job in the job menu to see a progress card for each set ("2 / 5 at +3") with the next piece to work on. Fully upgraded pieces show in gold. |
| **Weapons** | Relic, Mythic, Empyrean, Aeonic, Ergon and Prime weapons: stage, progress %, and the next step. The three furthest from done show as cards. |
| **Goals** (on Wishlist & Goals) | Anything you can count: Alexandrite toward a mythic, NMs cleared, points earned. Each goal has a current and target number. Pinned goals show as cards at the top. |

**Upgrade steps for armour.** Click a JSE piece and the **Upgrade guide** panel shows its next step: what to do, where and who to see, what you need first, any extra costs, other routes, and the materials counted from your bags. Click a material to see which character and bag hold it, or open it on a wiki. **Guide page ↗** opens the BG-Wiki page the step comes from. A yellow line marks steps that are not fully confirmed yet, so check the guide page before you go. **Edit** on an armour piece is for your own notes, which show under **Your notes**.

**Adding things.** On **Weapons** and **Goals**, click the **Add** button. Double-click a row, or click
**Edit**, to change it.

**Materials checklists.** Any weapon or goal can list the materials it still needs. Type one per
line in any of these forms:

```
Plutons x1500
1500 Beitetsu
Riftborn Boulder: 300
```

The **Upgrade guide** panel on the right then shows each material with how many you already hold. The
count covers **every bag on every character** the app has seen, so materials on a mule count too. Click
**Edit materials** in the panel to change the list.

**Goals that count themselves.** Tick **Count the unit from my bags** and set **Unit** to an item name (for
example `Alexandrite`). The goal's current number then updates from your inventory every time it refreshes.
For goals you count by hand, select the goal and use the **+1** and **−1** buttons.

The job menu follows the job you're playing. Choose **All jobs** to see everything.

### Inventory

Every item across all 17 bags (inventory, wardrobes 1–8, both mog safes, storage, locker, satchel, sack,
case and the recycle bin) and your storage slips, for every character you've logged in with.

![Inventory page](guide/inventory.png)

- **Refresh from game** asks the addon for a fresh scan. The addon also sends one when it loads, when you
  change job, and after you zone.
- Stacks are added together: 412 Alexandrite in the Mog Case plus 99 in the Mog Sack shows as **511**, and
  **Where** lists each spot.
- Items **split across bags** show in amber. Tick **Split across bags** to see only those, which is handy for
  consolidating stacks.
- **Tracked** marks items that appear in your JSE & PREMA tracker or wishlist.
- Filter by category or character with the menus. The search box also matches augments and bag names.
- Double-click an item to open it on your default wiki. Right-click for **Add to wishlist** and the other
  sites.
- The line under the table shows how fresh the data is, for example "updated from the game 12 min ago".

**Storage slips.** Items stored on slips are listed as if they were in a bag named after the slip, such as
"Storage Slip 07", so you can find them.

**Import CSV.** Each row can be `Character,Bag,Item,Count[,Augments]` or `Item,Count[,Character,Bag]`.
Importing the same file again replaces its rows. A character who has logged in with the addon always uses
the live data instead of an imported file.

#### Moving items and using items from your bags

On **Inventory**, click **Choose items to move**, tick the items, pick a bag and click **Move to…**.
Open **Planned moves** and click **Run these moves** in the list you want. **Moves you can do anywhere**
works once your bags have loaded. **Moves for your Mog House** waits until you can open those bags at
your Mog House or a Nomad Moogle.

Keep medicines, food and tools in your Satchel, Sack or Case and use your usual item macro or command,
such as `/item "Echo Drops" <me>`. If you have none in Inventory, Nexus pulls a stack, uses the item
and puts the rest back. In **Settings → Field items**, you can turn off **Use items from Satchel, Sack and Case**
or untick **Put leftovers back** to keep the rest in Inventory. If you see the Itemizer notice, you can
turn off Itemizer’s AutoItems from the same section. If Itemizer is running at the time, type
`//lua reload itemizer` in game so it picks up the change.

### Wishlist

Gear you want, where it comes from and what it costs.

![Wishlist page](guide/wishlist.png)

- **Add item**: start typing and the name autocompletes from every piece of equipment in the game (the
  list comes from your Windower folder, so it's always current). Picking a suggestion fills in the slot.
  Where it drops, the zone and the cost are yours to add.
- **Import from wiki link**: paste a BG-Wiki, FFXIAH or FFXIclopedia item link (or just a name) to start a
  new entry with the link saved and the name spelled the way the game spells it.
- The **Have** column says **In your bags** when you already own the item on any character. The count under
  the table tells you how many of those there are.
- **Got it!** removes the item because you've got it. **Remove** deletes it without the celebration.
- **Track as goal** copies the item and its materials to Wishlist & Goals → Goals as a pinned goal, so its progress
  sits with everything else.
- Filter by job and by source (Omen, Sortie, Odyssey…) with the menus at the top. Tick **Pin to top** when
  editing an item to keep it first.

### Sets

Every set in your GearSwap job file, drawn as the in-game 4×4 equipment grid, with what you actually own
for each slot.

![Sets page](guide/sets.png)

**Two kinds of job file.** For a job file you wrote yourself, this page only reads it: it runs the file in a
sandbox the same way GearSwap does, never changes your Lua, and gives you lines to paste in yourself. The list
on the left is headed **From your Lua (read-only)**. For a job set up with the app's
[GearSwap framework](#the-gearswap-framework), the list is headed **From your Nexus GearSwap profile**, and the
app can save changes for you after showing you exactly what will change.

**Choosing what to look at.** Use **Character**, **Main job** and **Sub job** at the top. When the game is
connected, the page follows your current character and job. If you pick a job by hand, it stops following;
click **Follow game** to resume. The app finds the same file GearSwap would load, checking names like
`Name_BLU.lua`, `Name_Blue Mage.lua`, `BLU.lua` and `default.lua` in GearSwap's usual folders. If it finds no
file, it lists every folder it searched.

**The set list** on the left groups sets by what they're for: Idle, Melee / TP, Weapon skill, Precast,
Midcast and so on. **Expand all** and **Collapse all** open or fold every group. The ⚠ number beside a set counts
the slots that need attention. Type in the search box to find a set, or an item across all sets.

**Reading a slot.** Each slot says what it is in words, and the colour only backs that up:

| Slot says | Meaning |
|-----------|---------|
| A bag name, such as **Wardrobe 2** (gold item name) | You own it, in a bag GearSwap can equip from (your inventory or a wardrobe). |
| ⚠ **Mog Safe 1** (or another storage bag) | You own it, but it's stored where GearSwap can't equip it. Move it to a wardrobe. |
| **On another character** | A different character of yours has it. |
| ✕ **Not owned** | Nobody you've logged in with has it. |
| **Unknown item** | The name doesn't match any item in the game's data. Usually a typo in the Lua. |
| **Not specified** | The set doesn't mention this slot, so GearSwap leaves whatever is equipped. |
| **↑** badge | You own a higher tier of this item than the set asks for. |

**Fixing a slot.** Click a slot (or move with the arrow keys and press Enter) to open its panel. It lists
the items you own that fit the slot for this job and says where each one is. The filter box above the list
matches names, stats and bags (try "movement" or "wardrobe 3"). Pick a
replacement, then click **Copy slot line**. The panel tells you exactly where to paste it, including when
the slot comes from a shared table or a `set_combine` and the fix belongs elsewhere. Paste it into your Lua
with **Open job file**, save, and type `//gs reload` in game.

**Swap and compare.** In a slot's panel, pick a replacement and click **Swap in**. The swap is only staged:
nothing is saved yet. Stage as many as you like, across slots and sets. The bar under the grid counts them;
**Undo** (Ctrl+Z) takes back the last one and **Discard staged swaps** clears a set.

- The **Compare swaps** tab shows the set's stat totals now and with your swaps, and every stat you gain and
  lose. It counts the gear only: no caps, buffs or food. **How stats were counted** explains each number.
- **Plan with gear you don't own** lists every item that fits the slot, so you can see what a piece you're
  chasing would change. Planned pieces can be compared but not saved.
- **Review changes…** lists every staged swap. For a file you wrote yourself, **Copy** gives you each line to
  paste (or **Copy full set**). For a Nexus profile, **Apply…** saves one slot after showing you the change, and
  keeps a backup. Then type `//gs reload` in game.

Staged swaps stay with their job while you look at other pages.

**Fill from Guides ▾** (Nexus profiles only) fills sets from the gear guides: see
[Fill a set from a guide](#fill-a-set-from-a-guide) and [Auto-Build](#auto-build-every-set-for-a-job).

**Keys:** **F5** re-reads the files (also the **⟳ Reload files** button, which also picks up jobs you just added).
**Esc** closes the slot panel.

Ownership comes from your last inventory snapshot. If something you just bought shows as not owned, click
**Refresh from game** on the Inventory page, or type `//vn scan`.

### Guide Upgrades

Recommended gear sets for **all 22 jobs** (522 sets), compared with what one of your characters
owns. Use it to see what you already have for a set and what you still need.

1. **Pick a set.** Choose the job, what the set is for (Idle, TP, a weapon skill, Precast, Healing…), then the
   set. If a set comes in more than one version, small **Version** buttons appear under the picker.
2. **Pick your character.** The list compares the set against that character's last inventory scan. Each
   row says where you stand:

   | Row says | Meaning |
   |----------|---------|
   | **Ready in snapshot** | You own the right piece, in a bag GearSwap can equip from. |
   | **Owned · check bag** | You own it, but it's stored somewhere GearSwap can't equip from (Mog Safe, Satchel…). |
   | **Upgrade / verify** | You own the base item, but not with the augments, rank or path the set asks for, or you'd need a second copy (two of the same ring, for example). |
   | **Missing** | This character doesn't have it. |
   | **Unverified** | No inventory scan for this character yet. Type `//vn scan` in game. |

3. **Sources ↗** opens the pages the set was built from.
4. **Track this revision** saves the set as one of your targets. **Edit selected target…** lets you set
   your own augment requirement or the bag you keep a piece in, for one slot. Your changes are kept only
   when you click Save.
5. **When a guide set is corrected later,** your saved target shows an amber notice. Nothing changes until
   you click **Review update…** and save the new version. Your own edits are kept.

6. **Fill GearSwap set…** takes this guide set to the Sets page and opens
   [Fill from Guide](#fill-a-set-from-a-guide) on it, for a job set up with the GearSwap framework.

The guides are a dated snapshot, not a promise of current best-in-slot gear. Owning a base item doesn't
mean its augments are done. This page never changes your GearSwap files itself.

### Skillchain Calculator

**Preview.** Plans skillchains for a party of one to six players.

1. **Add member** for each player: a name, job and level, then their main-hand and ranged weapons (type to
   find one). On **Weapon skills**, tick the ones they have. For SCH, BLU, SMN, BST and PUP, the **Spells and
   pets** tab adds chain spells or pet moves: Scholar uses Immanence charges, Blue Mage one Chain Affinity spell
   (more with Azure Lore), Summoner one avatar's pact (more with Astral Conduit), Beastmaster one pet's Ready
   charges, Puppetmaster the moves your frame and head allow.
2. Set **Maximum actions**, including the opener.
3. **Explore all results** lists every skillchain the party can reach, grouped by result. Or pick a target
   skillchain to see the shortest ways to reach it. Each route lists who acts, with what, the skillchain each
   step makes and the magic burst elements.

Prime and Aeonic weapon skills are recognised from your exact weapon. For Radiance or Umbra, choose the Aeonic
aftermath level that will already be up before the opener. Tick **Plan for Sortie** to include Sortie-only
weapon skills.

The calculator can't see which weapon skills, spells or pet moves a player has unlocked, so each player confirms
their own. It assumes the party can make the timing and has the TP, and it doesn't plan aftermath gained during
the chain. Nothing is saved or sent to the game.

### World Map

Every zone in one picture, grouped by region and era, with the connections between them.

- **Find a route:** pick where you are in **From:**, then click where you're going (or type it in the search
  box). The route is drawn in gold and its steps are listed beside the map. With the game connected, the map
  marks the zone you're in.
- **Zone maps:** select a zone and click **Zone map**, or double-click the zone's box. Each picture is a tab,
  with the useful ones first: **NMs** (where notorious monsters pop), the zone **Map** with gates, ??? spots and
  exits, then **Elementals**, gathering spots and **Fishing**. Zones with several floors have a tab per floor.
  Scroll to zoom and drag to move around.
- The pictures come from FFXIclopedia. Each one is downloaded the first time you open it and kept on your PC,
  so it opens instantly after that and works offline. If one won't load, the window says why and links to it
  on FFXIclopedia.
- Zoom far in on a zone whose map you've opened and a small preview shows on its box.
- **Legend** explains the lines and marks; **Hide** folds it away.
- Sortie and Odyssey have a gold **Map & Objectives** tag that opens their floor maps and objectives.
- **Arrange Layout** lets you drag zone boxes around; **Open in Browser ↗** opens the map as a page in your web
  browser.

The optional Remapster packs add HD tabs to about 150 zones. Maps that mark NMs or enemy areas
still open first. See [Settings](#settings) to add the packs. Some zones, including many battlefields
and instanced areas, still have no zone map.

### Addons

Everything in your Windower `addons` and `plugins` folders, in one table.

![Addons page](guide/addons.png)

**Installed tab**

- **Starts with game** and **Startup source** show where each addon gets loaded from (usually
  `scripts/init.txt`). This is your startup configuration; the app can't see which addons are running right
  now.
- **Start with game** / **Don't start with game** edits `scripts/init.txt` (with a backup). Plugins are set in
  the Windower launcher profile instead.
- **Load**, **Unload** and **Reload** send the command to the game. They need the game running with the
  VanadielNexus addon loaded.
- **Edit settings** (or double-click an addon) opens its settings file as a list of switches, numbers, text
  and colours, instead of raw XML. A backup is saved before every change. **Save and reload in game** applies
  the change right away. Addons that keep one settings file per character let you pick which file to edit.
  Most addons create their settings file the first time they run, so load an addon once before editing it.

**Keeping addons up to date.** Click **Scan for updates**. The app compares each addon's files with its
source on GitHub: for official addons, the same Windower source the launcher installs. Addons with changes
show **Update** in the Updates column. **Update** or **Update all** then:

1. zips each addon folder into your `data\backups` folder,
2. replaces only the files that changed,
3. leaves the addon's saved settings (its `data` folder) alone.

Reload updated addons in game afterwards, or restart the game. For an addon that isn't official, right-click
it, choose **Set update source…**, and paste its GitHub link (`https://github.com/owner/repo`, or
`owner/repo/folder` when the addon lives in a subfolder).

**My Addons tab**

For writing your own addons. Your working copies live in `Documents\VanadielNexus\MyAddons` (change it
with **Change folder…**).

- **New addon…** creates a ready-to-run addon from a template.
- **Install / update** copies your files into Windower. **Install and reload in game** also reloads it.
- Installing never touches the installed addon's `data` folder, so its saved settings survive.

### Layout

Arrange the windows that addons draw on the game screen (Parse, Skillchains, EnemyHUD, Debuffed, distance,
xivbar, and about 20 others) and give each job its own arrangement.

- **Job** chooses which layout you're editing. A job without its own layout uses **Default** until you save
  one.
- Drag the boxes on the picture of your screen, or select one and use the arrow keys (hold Shift to move
  10 px). Boxes snap to screen edges, the centre lines and each other. X and Y show the exact position.
- **Tick or untick a window** in the list to show or hide it on this job. For example, show your pet bar on
  SMN and BST only.
- **Switch with my job**: when ticked, your windows move to that job's layout whenever you change job in
  game.
- **Copy from…** starts this job's layout from another job's.
- **Capture current** (under the window list) takes the positions your windows have right now. **Use it
  after dragging windows in game**, then click Save. Otherwise the app doesn't know about those moves yet
  and puts its own saved positions back the next time you save or change job.
- **Background…** puts one of your own FFXI screenshots behind the boxes to line things up against.
- **Save** keeps the layout for this job. If it's the job you're playing right now, the app also writes the
  positions into each addon's settings and reloads those addons in game, so their windows jump to the new
  spots. Other jobs' layouts apply the next time you change to that job (with **Switch with my job** on).
- **Use Default for this job** deletes this job's own layout so it goes back to Default.

**Arrange in game** (or `//vn layout` in the chat line) does the same thing inside FFXI. Every window gets a
frame you can move:

| Key | Does |
|-----|------|
| Tab | Select the next frame |
| Arrow keys | Move it 1 px (hold Shift for 10 px) |
| Enter, or the **Save layout** button | Save and send the positions to the app |
| Esc, or **Cancel** | Close without saving |
| Hold the **right** mouse button, then drag with the left | Move a frame with the mouse (left-drag on its own walks your character) |

The app has to be open for in-game arranging. Log in once with the addon loaded before using layouts, so
the app knows whose layout it's saving.

### Hotkeys

Put actions on keys in plain words: switch your idle or TP gear, lock your weapons, use Echo Drops or a warp ring,
cast a spell. Setting keys needs the [GearSwap framework](#the-gearswap-framework). Without it the page still
shows the keys Nexus finds in the game and your Windower files, and a button takes you to Settings to install it.

![Hotkeys page](guide/hotkeys.png)

**Setting a key**

1. Find the action. The tabs (**Gear & modes**, **Items & rings**, **Spells & abilities**, **Overlay & tools**)
   and the search box narrow the list.
2. Click **Set a key** and press the keys you want, such as Ctrl+Shift+F1. Some Win shortcuts belong to Windows
   (Win+D, Win+L): for those, click **Win** above the keyboard at the bottom of the page, then click the key.
3. If the key is already used by the game, Windower or another file, the page says by what. Choose **Use it
   anyway** or **Pick another**.
4. Press **Apply**. The page saves your hotkeys (keeping a backup). If Nexus reaches that character on a job that
   uses the framework, they work straight away. Otherwise they load when you next change to that job or log in.

Click a key to **Change key…** or **Remove key**. **Revert** clears staged key changes and Moves and reads your
hotkeys file again. Actions you added stay under My actions. Nexus hotkeys only work while the chat line is closed, so they never get in the way of
typing.

**If a key seems to work only every other press,** set FFXI's **Keyboard type** to one of the **Compact**
types (Compact 2 works). In the other keyboard types a key press opens the chat line first, and Nexus keys
wait while it is open.

- **Job:** **All jobs** keys work on every job. Pick a job to give it its own keys; a job key can replace an
  all-jobs key for that job only.
- **Spells, abilities and items:** type a name in the search box. Matches from the game show under the list
  (your job's first). **Add as hotkey** puts one under **My actions** and waits for a key. **Add action…** does the
  same by name. Actions you add stay on this profile even if you skip setting a key; **Remove** takes off one that
  has no key.
- **The keyboard** at the bottom shows your keys in colour, keys the game or Windower use dimmed, and clashes in
  amber. **Ctrl**, **Alt**, **Shift** and **Win** above it switch what it shows. Pick your keyboard's size (full
  size down to 60%) at the top right, and drag the bar above it to make it bigger or smaller.
- **Unapplied changes:** closing the app or picking another profile asks first, and **Keep editing** is the
  default; the update window warns you too. Apply your changes before switching Windower folders. If you change
  `Hotkeys.lua` outside Nexus, a refresh can drop staged changes and tells you when it does.

**GearSwap shortcuts in Add action…**

- **Unpack** opens one ammo pouch, quiver or toolbag you choose. It works on any job with framework 1.2.23 or
  later and **Enable Unpack hotkeys** turned on in GearSwap settings.
- **Elemental Siphon** summons the spirit that matches the weather or day, uses Elemental Siphon and releases
  the spirit. It needs SMN as your main job, framework 1.2.24 or later and **Enable the Elemental Siphon shortcut**
  turned on in GearSwap settings.
- **Refresh Maneuver (shortest one left)** uses again the active Maneuver with the least time left. It does
  nothing when no Maneuver is up or three are already active. It needs PUP as your main job, framework 1.2.26
  or later and **Enable the Maneuver refresh shortcut** turned on in GearSwap settings.
- **Next rune (select, don't cast)** steps to the next rune element. Press your Use selected rune key to use it.
  It works on RUN main with GearSwap framework 1.2.25 or later. On framework 1.2.33 or later, it also appears
  while you are logged in on the selected job with RUN as your subjob.

**Keys set somewhere else**

The **Game**, **Windower & addons** and **Job files** tabs list keys Nexus finds that you didn't set here, grouped
by file, in plain words, with real clashes marked. Two job files that never load together can share a key without
a warning. Job files GearSwap never loads are hidden until you tick **Show files GearSwap never loads**.

- **Move to Nexus hotkeys** (beside an eligible key in Job files or Windower & addons) turns that key into a Nexus
  hotkey after you confirm. **Keep it here** cancels the move. When you press Apply, Nexus saves the key and turns off the old bind
  in its file (`--` in GearSwap files, `//` in `init.txt`), leaving any other calls on the same line alone.
- If the file changes before you apply, a refresh keeps a move only when Nexus can still tell which line it was;
  otherwise the move is cancelled and the status line names the key. If Apply says a line changed, check your
  other changes and press Apply again.
- After Apply, read the status line for any binds Nexus left on. Your Nexus key can be saved even when the file
  changed at that moment or couldn't be saved. If a file changed or couldn't be saved, use **More ▾ → Open file**
  to check what is still there. If another action took that Nexus key before Apply, the old bind is left on in its
  file.
- **More ▾** on a key from a file: **Open file** just opens it. **Change key…** and **Turn off** change the file
  straight away when Nexus can do it safely, with a backup. Reload it in game afterwards: `//gs reload` for
  GearSwap files, or restart the game for `init.txt`.

### G13 Controls

**Optional, for Logitech G13 owners.** A picture of the G13 keypad where you choose what each key does, per
job. It works with characters set up with the [GearSwap framework](#the-gearswap-framework). Without one, you
can still open the page and plan a layout, but nothing is saved.

**One-time setup:**

1. Your Logitech Gaming Software profile for FFXI sends `g13_m1g1` to `g13_m3g22` for the G-keys (the page
   reminds you). The stick, G23 and G24 stay in Logitech Gaming Software.
2. Click **Set up G13 keys…**. The app writes `scripts\nexus-g13.txt` in your Windower folder (the 66 G-key
   commands and the M1–M3 page keys) and adds one `exec nexus-g13.txt` line to `init.txt`, backing up first.
   The file is yours afterwards. If other files on your PC set the same keys, the app lists them: keep only one,
   because whichever loads last wins.
3. In game, type `//exec nexus-g13.txt` (or restart Windower), then `//gs c ps controls on`.
   `//gs c ps controls off` turns Controls off again.

If your character has no `Controls.lua` yet, click **Create Controls.lua** to start with a clean one.

**Putting actions on keys:**

1. Pick a bank (**M1 · Combat**, **M2 · Utility**, **M3 · Modes**), or tick **Follow live M-bank** to follow the
   M-key you press on the G13.
2. Pick **Main** and **Sub** job. In game, these follow your job until you pick one by hand.
3. Click a key (G1–G22), choose a **Save scope**, then an action:
   - **Shared (all jobs)**: every job, unless a job-specific entry says otherwise.
   - **RDM (all subjobs)**: that main job with any subjob.
   - **RDM/WHM**: only that job and subjob.

   The most specific one wins. Only actions your job and subjob can use are listed. A key whose action your
   current job can't use turns amber with the reason.
4. Search or browse **Spells**, **Job Abilities**, **Weapon Skills**, **Items**, **Party**, **GearSwap
   Controls**, **Addons** and **Typed Text**. Under **Addons**, actions such as **Load BLU Set** (AzureSets) or
   **Warp to Home Point** (Homepoints) are picked from your saved spell sets and destinations; tick
   **Installed addons only** to hide addons you don't have.
5. Optionally change the **Keycap label** or the **In-game target**, then **Update key**. **Clear scope** removes
   the key from that scope, and **Disable here** leaves the key empty for that job even if Shared has one.

You can also assign these shortcuts under **GearSwap Controls**.

- **Unpack** opens one ammo pouch, quiver or toolbag. It works on any job with framework 1.2.23 or later and
  **Enable Unpack hotkeys** turned on in GearSwap settings.
- **Elemental Siphon** summons the matching spirit, uses Elemental Siphon and releases the spirit. It needs SMN
  as your main job, framework 1.2.24 or later and **Enable the Elemental Siphon shortcut** turned on in
  GearSwap settings.
- **Refresh Maneuver (shortest one left)** uses again the active Maneuver with the least time left. It needs PUP
  as your main job, framework 1.2.26 or later and **Enable the Maneuver refresh shortcut** turned on in
  GearSwap settings.
- **Next rune (select, don't cast)** steps to the next rune element. Press your Use selected rune key to use it.
  It works on RUN main with GearSwap framework 1.2.25 or later. To set it up for /RUN on framework 1.2.33
  or later, pick RUN as **Sub**, then choose the scope for this job and subjob.

**Page names and Controls:**

- **Rename page…** gives M1, M2 or M3 your own name, for every job or one job. The name shows in game when you
  switch page.
- **Turn Controls on/off** in the toolbar switches the G-keys for the job you're on now (you need to be logged in).
- **Controls start on** remembers whether the G-keys are on when you log in or change job. If one job has its own
  setting, the page says so, and **Use the every-job setting** clears it.

Changed keys show a gold dot until you save. **Save & Apply** backs up `Controls.lua` and updates your running
game straight away, without a `//gs reload`, keeping your modes and locks. **Revert staged** throws the changes
away. If the game is closed or you're on another job, the save waits on disk and the page tells you when it
takes effect.

The **FindAll** typed-text key is saved in your Logitech profile instead (backed up first). If Logitech Gaming
Software was open, restart it from the system tray afterwards.

### Settings

- **Game**: your Windower folder (**Change…** to pick another) and a link back to the Setup checklist.
- **GearSwap framework**: whether it's installed and up to date, **Update**, and **Set up a character…**. See
  [The GearSwap framework](#the-gearswap-framework).
- **Appearance**: text size, the wiki site that double-click and the Open wiki buttons use, and whether item
  popups open on hover (**Show item popups on hover**).
- **World Map**: download **Map Pack 1 (Wiki)** and **Map Pack 2 (Wiki)** from the
  [Remapster downloads page](https://remapster.com/downloads/). In **Settings → World Map → HD map pack**,
  click **Browse…** and select both ZIP files as downloaded. The app reads them where they are,
  with no unzipping or copying. Clear the box to go back to the original maps.
- **Your data**: where your data folder is, with an **Open** button. If the app ever had to load a backup
  at startup, a note here says so and where the unreadable file was kept.
- **About**: your version and **Check for updates**.

---

## The GearSwap framework

The GearSwap framework lets the app build and edit GearSwap sets for you: **Fill from Guide**, **Auto-Build**,
and saving swaps from the Sets page. It sits beside any GearSwap files you wrote yourself and **never changes,
renames or deletes them**. A job that already has your own file is left alone.

### Set up a character

1. Check your Windower folder under **Settings → Game**.
2. Log in on the character and type `//vn scan`, so the app knows the character, server and bags.
3. **Settings → GearSwap framework → Set up a character…**. Pick the character and tick the jobs you want the app
   to manage (**Select all** and **Clear** help). Jobs that already have your own GearSwap file are listed under
   **Not offered**, with where that file is.
4. Click **Install**. Each job starts with its main sets (idle, engaged, weapon skills and abilities) ready to
   fill, with no gear in them yet.
5. In game, change to one of those jobs or type `//gs reload`, then fill its sets on the Sets page.

**Adding jobs later:** open **Set up a character…** again and pick the same character. The window becomes
**Add jobs**. Tick the new jobs and click **Add jobs**. Your existing sets and settings are kept, and the
character's profile is backed up first.

**Moving a job you wrote yourself onto the framework:** the app never reads, converts or moves your own files, so
the job stays **Not offered** while its file is there. To switch:

1. Copy your job file and every file it `include`s (for example `Name_COR.lua` plus a shared gear or library
   file) to a backup folder outside GearSwap.
2. Move the job file itself out of `GearSwap\data` (leave shared include files if your other jobs still use them).
3. **Set up a character… → Add jobs**, tick the job, **Add jobs**, then `//gs reload` on that job.
4. Fill its sets with **Auto-Build** and **Fill from Guide**, and set lockstyle, macros and default modes in
   **GearSwap settings…**. To go back, move the framework's entry file for that job (`Name_JOB.lua`) out of
   `data` and put your own file back.

### Updating the framework

When an app update includes a newer framework, Settings shows **Update available**. Click **Update**. The old
framework folder is moved to `GearSwap\data\PlayerSystem.backups` first, your characters' sets are never
touched, and if anything fails the old folder is put back. If Windows says the files are in use, type
`//lua unload gearswap` in game, click **Update**, then `//lua load gearswap`. After any update, type
`//gs reload`.

An update can skip versions: going from 1.0.14 straight to 1.2.1 is fine. Your existing `Settings.lua` keeps working
as it is; the new features use their default values until you change them in **GearSwap settings…**.

### Fill a set from a guide

Fills one set from the gear guides, using only pieces this character owns (from your latest `//vn scan`).

- **From Sets:** open a framework job and choose **Fill from Guides ▾ → Fill GearSwap Set from Guide…**.
- **From Guide Upgrades:** pick a guide set and click **Fill GearSwap set…**.

Nothing is saved while you look:

1. Pick the set in **Set to fill**.
2. Each slot says whether **You own** the piece: **Yes**, **Stand-in** (you own the piece from an older version
   of this guide set) or **No**. In **Choice**, pick what to do: write the piece, use the stand-in,
   **Keep current** or **Leave unset**. For a piece you're missing, tick **Add** to put it on your Wishlist.
3. If the set already exists, tick **Replace the set already at…** to continue. Slots on **Keep current** stay as
   they are.
4. **Review and apply…** lists every change in plain words. **Cancel** is the default button, so Enter never
   saves by accident. **Apply** saves it all at once, with backups. Then `//gs reload` in game.

### Auto-Build every set for a job

**Fill from Guides ▾ → Auto-Build Job Sets from My Inventory…** builds every set for the job in one pass.

- Each row shows the set, the guide set it uses, how many pieces you own, and a note.
- Empty sets where you own at least one piece start **ticked**. Sets you already have start **unticked**, so
  nothing you built is overwritten unless you tick it. Optional sets start unticked too, with a note. Sets where
  you own nothing can't be ticked.
- **Select all** and **Clear all** tick or clear every set that can be ticked.
- Missing pieces are left unset. The app never writes a piece you don't own.
- If you own two copies of a piece that GearSwap can't tell apart (say, two of the same cape, one augmented), that
  slot is skipped and listed in the preview under **Skipped … ambiguous slots**. Pick it yourself on the Sets page
  afterwards; everything else is still built.
- **Review and apply N sets…** shows every set (**Open all** / **Close all**). **Apply** saves them together, with
  backups. Then `//gs reload` in game.

### Weapons from the guides

Fill from Guide and Auto-Build write the guide's weapons too, like any other slot, but only copies you own:

- **Main**, **Sub** and **Range** are written for idle, melee, casting and pet sets.
- **Weapon skill and job ability sets keep your weapons.** Changing weapons right before one wipes your TP, so the
  weapon skill would fail. The Fill window shows those slots as **Not changed (keeps TP)**. The same goes for
  **Ammo** when that guide set uses a bow, gun or crossbow.
- By default your sets change weapons like any other gear. To keep one pair on, pick a **Weapon Set** (see
  below).
- **In a fight your weapons stay put** (framework 1.2.19). While you are engaged, a spell or ability set never
  changes your main hand, off-hand or ranged weapon, because that would wipe your TP. Out of a fight the spell's
  weapon goes on as usual. Ranged attack sets are the exception, so Corsair and Ranger can still change guns.

### Weapon Sets

A Weapon Set is a named main hand, off-hand (and ranged) combination you can switch to with one key (framework
1.2.18 and later):

- **Next Weapon Set** (Win+F8 by default) steps through **Default**, then your single-weapon sets (a shield, grip
  or nothing in the off-hand) in alphabetical order, then back to Default.
- **Next DW Weapon Set** (Win+Shift+F8 by default, framework 1.2.19) does the same for your dual wield sets (a
  weapon in the off-hand), so the two kinds never mix in one list.
- **Landing on a set locks it on.** Your other sets (melee, casting, idle) no longer change your weapons, and chat
  says so: `Weapon Set: Naegling (Naegling + Genmei Shield), locked on.`
- **Landing on Default unlocks it.** Your sets choose your weapons again:
  `Weapon Set: Default (your sets choose your weapons).`
- **Weapon Lock** (Win+W) is the same lock. With a Weapon Set picked, it unlocks and goes back to Default. With no
  set picked, it freezes the weapons you are holding (for example a club you put on by hand) until you press it
  again.
- **Sets follow your subjob.** A set whose off-hand is a weapon (sword, dagger, club, katana and so on) is a dual
  wield set: it is offered only when you can dual wield (/NIN, /DNC, or a job with the trait such as Ninja or
  Thief; Blue Mage once blue magic gives Dual Wield). A shield, a grip or an empty off-hand fits every subjob. If you
  change subjob while a dual wield set is picked, it goes back to Default and chat tells you why.
- Required one-item spells (Dispelga's Daybreak) and Corsair's Phantom Roll weapon still swap in for that one
  action with a set picked, then the set comes back. Weapon Lock's freeze stops them.

#### Make, rename or delete a Weapon Set

On the **Sets** page, open the job and use **Weapon Sets ▾** (Nexus profiles only):

1. **New Weapon Set…** Type a name (letters and numbers, no spaces; `Default` is taken by the unlock step).
2. Pick the **Main hand**, **Off-hand** and, if you want, **Ranged** weapon. The lists show only weapons you own
   that this job can use, from your last inventory scan (`//vn scan`). A weapon in your Mog Safe or another bag
   GearSwap can't reach is listed greyed out; move it to a wardrobe first. A two-handed weapon offers grips in the
   off-hand; a one-handed weapon offers shields and other one-handed weapons.
3. The **Dual wield** line tells you which key will offer the set: a weapon in the off-hand makes it a dual wield
   set (Win+Shift+F8), anything else a single-weapon set (Win+F8).
4. Leave **Subjobs** on **Every subjob it fits**, or choose **Only on:** and tick the subjobs it is for (for example a
   healing club only on /WHM and /SCH).
5. Press **Next**, check what will be written, then **Create**. A backup of `Sets/<JOB>.lua` is kept in the profile's
   `.backups` folder. If the game is on that job, Nexus loads it straight away; otherwise it loads the next time
   GearSwap loads the job (`//gs reload`).

**Rename** and **Delete** are in the same menu, and on the right-click menu of a Weapon Set in the list. Deleting a
set never touches the weapons themselves. If one of your keys picks that set by name, the confirm window says so;
change that key on the Hotkeys page afterwards.

#### By hand (advanced)

You can also add one in `Sets/<JOB>.lua` in your profile folder, inside `definitions`, then `//gs reload`:

```lua
weaponsHealing = { path = {'weapons', 'Healing'}, subjobs = {'WHM', 'SCH'}, slots = {main = 'Daybreak', sub = 'Ammurapi Shield'} },
```

The first word is any name not used elsewhere in the file, the second part of `path` is the name chat shows,
`slots` lists the weapons, and `subjobs` is optional.

### Dual wield and Town sets

A **DW** set (Engaged > DW) and a **Town** set (Idle > Town) hold only what changes. On /NIN or /DNC your Engaged set
goes on first and the DW set on top of it (and Engaged Accuracy, then DW Accuracy). In town your Idle set goes on
first and the Town set on top. So a DW set can be just a necklace and earring, and a Town set just your town body.

### Utility and Overlays (framework 1.1.0 and later)

Framework 1.1.0 added sets that are worn on top of your normal gear for a moment, then taken off again. On the Sets
page they're listed under two groups. Hover a set to see when it applies.

**Utility**
- **Kiting:** movement-speed gear, on a key (`//gs c ps toggle kiting`) or, if you turn it on, whenever you move.
- **Town idle:** worn while idle in a city, Mog House or Adoulin.
- **Sleep wake-up:** worn while asleep, only if you aren't charmed or Doomed, your HP is above a floor you choose, and
  no damage-over-time is on you. Stoneskin is cancelled first so the gear can wake you. Off until you turn it on.
- **Received sets** (Phalanx, Refresh, Cursna, Cure, Protect/Shell): worn while a party member or Trust casts that
  spell on you, or an area version near you.
- **Treasure Hunter:** your TH piece while TH mode is **Tag** (until the target is tagged) or **Fulltime**.

**Overlays** (one piece each)
- **Hachirin-no-Obi / Orpheus's Sash:** GearSwap picks whichever gives the bigger bonus for each elemental
  spell or magic weapon skill (day and weather, or distance). Helix never uses the Obi.
- **Max-TP earring:** replaces Moonshade Earring when your TP is already at the cap.
- **Lugra Earring:** worn for weapon skills at night (17:00–7:00 game time).

**Use an owned item:** **Fill from Guides ▾ → Use an Owned Item for a One-Piece Set…** puts one piece you own into
an overlay. If the overlay already has a set, your pick replaces it.

Utility sets with a matching guide set (for example Paladin **Phalanx Received** or Thief **Treasure Tag**) can be
filled from the guides. They only write the slots that matter for that effect, and Auto-Build leaves them unticked.

**New set…** (framework 1.2.0 and later) starts any set the job supports that you don't have yet, such as Town
idle, Kiting or a Received set, with no gear in it. Tick as many as you like (**Select all** / **Clear all** help)
to create them in one go. Then fill them by swapping pieces in on the Sets page.

You don't have to make every Utility or Overlay set. If one is missing, GearSwap skips it without a chat message
(framework 1.2.1 and later).

### Job rules in framework 1.2.0 and later

Framework 1.2.0 adds job rules on top of your sets. Each one has a switch or number in **GearSwap settings…** on the
job's own tab.

- **Aftermath:** Mythic, Empyrean, Ergon, Aeonic, Relic and Prime weapons can use their own sets while aftermath is
  on.
- **Weapon and stance variants:** Dark Knight (Scythe / Greatsword) and Samurai (Masamune / Dojikiri) weapon styles,
  Ranger Gastraphetes shots by Flurry level, Black Mage Comet magic bursts, Ninja Blade: Jin and Blade: Ku each have
  their own set.
- **Dispelga and other one-item spells:** Daybreak (or the Impact cloak, or a Bard instrument) is equipped for the
  cast. With **Weapon Lock** on, the cast is stopped with a chat warning instead.
- **Red Mage:** Chainspell and latent gear, TP limits for enspell and buff weapons.
- **Rune Fencer:** Embolden held through the next enhancing spell, ward cancel, spells that skip the
  spell-interruption set.
- **Ninja:** day and night movement feet, tool warnings (Shihei and Shikanofuda for Utsusemi), Migawari and Nagi.
- **Scholar:** Klimaform only in matching weather, Seidr and latent Refresh thresholds.
- **Summoner and Beastmaster:** pet gear stays on through a Blood Pact or Ready move until the pet acts.
- **Corsair:** **Adaptive** rolls (the default) only swap your weapon while idle and under a TP limit, and put it
  back afterwards; **PreserveTP** never swaps; **AllowSwap** always does.
- **Blue Mage:** Unbridled Learning reminders and latent Refresh.

### GearSwap settings, lockstyle and macros (framework 1.1.0 and later)

**Sets → GearSwap settings…** turns the framework's features on or off for the whole profile, and sets each job's
lockstyle and macros:

- **Gear features:** a switch for each feature above, plus **Ask twice before Warp, Escape, Teleport and Recall**
  (the first cast is cancelled; cast it again within 3 minutes to go) and **Keep warp, XP and CP rings where you put
  them** (a ring or cape you equip by hand stays on until you take it off or zone).
- **Lockstyle & Macros:** pick a job, then its **Lockstyle set** (your `/lockstyleset` number), **Macro book** and
  **Set**. **Add subjob** sets a different book and set while that subjob is on. Turn on **Set your lockstyle when the
  job loads** and **Switch macro book and set on job and subjob change** for them to take effect. Changing subjob
  resets your look in game, so the framework sets your lockstyle again a few seconds later (framework 1.2.1).
- **Job tabs** (framework 1.2.0 and later): each job's own options, and **Default modes**, the mode each axis starts in when
  the job loads (for example Corsair roll mode).
- **Review and save…** shows every change; **Save** writes your profile's `Settings.lua` with a backup. If the game
  is running on that job, the change goes live right away; otherwise it loads on your next `//gs reload`.
- A profile made before 1.1.0 has no feature settings in its file yet. The first save adds the standard block, and
  the preview says so.
- If `Settings.lua` still has settings for a job the profile no longer has, the window says so; the framework skips
  them and the app never writes to them.

Optional job settings that cast, cancel or send a command start off. Examples include **Enable the Elemental
Siphon shortcut**, **Switch between Berserk and Defender in one press** and **Cast a lower Drain or Aspir when
the tier is on cooldown**. Gear-only rules take effect once you put gear in the matching set.

On the G13 page, **Kite** (toggle Kiting) and **TH Mode** (cycle Treasure Hunter) are offered under GearSwap Controls
once framework 1.1.0 is installed.

---

## In-game commands

Type these in the FFXI chat line.

| Command | Does |
|---------|------|
| `//vn scan` | Scan all bags and storage slips and send them to the app now. |
| `//vn layout` | Open the in-game layout frames (see [Layout](#layout)). `//vn layout save` or `//vn layout cancel` closes them. |
| `//vn` | Show the command list. |
| `//lua load vanadielnexus` | Load the addon (first time, or if it isn't in your startup). |
| `//lua reload vanadielnexus` | Reload it, for example after the app installed a newer copy. |
| `//gs reload` | Load GearSwap changes the app saved (after Fill, Auto-Build or Apply). |
| `//exec nexus-g13.txt` | Load the G13 keys the app wrote, without restarting Windower. |
| `//gs c ps controls on` / `off` | Turn G13 Controls on or off. |

`//nexus` and `//vanadielnexus` work in place of `//vn`. The addon binds **no** keys, so your F-keys stay
free for GearSwap.

## Your data and backups

Everything stays on your PC, in the `data` folder next to the exe (Settings → Your data → **Open**).

| File | Holds |
|------|-------|
| `ffxi_database.json` | Your Gear tracker, goals and wishlist |
| `inventory_snapshot.json` | The last scan of each character's bags |
| `settings.json` | Windower folder, window position, column widths, choices you've made on each page |
| `layouts.json` | Your addon layouts per character and job |
| `backups\` | Zips of addon folders taken before each addon update |

**When the app replaces one of these JSON files** it keeps the previous copy beside it as `.bak`, and it can load
a readable backup when the main file is damaged. Settings tells you when the Gear tracker database was recovered.

**Windower files the app changes** (`init.txt`, addon settings, GearSwap files when you change a bind) get a
timestamped backup beside them first, named like `init.txt.20261104-213000.bak`. The first copy for that time has
no suffix; more copies in the same second use the next free suffix, such as `…-2.bak` or `…-3.bak`, so the copy
from before the first edit is never overwritten. If another program changes the file while Nexus is making that
copy, Nexus leaves the file as it is and says so in the status line.

**GearSwap framework files** (such as `Hotkeys.lua`) are backed up inside the character's profile (its `.backups`
folder) whenever Nexus replaces one. The newest 20 copies of each file stay there; older ones move to `.backups\archive`
(nothing is deleted). The whole framework is kept in `GearSwap\data\PlayerSystem.backups` before every
update.

**Moving to a new PC:** copy the whole folder (exe and `data`) across.

**Several characters:** log in once on each with the addon loaded. Each character's bags are kept
separately, and the Inventory, Sets and Guide Upgrades pages let you pick between them. Material counts
on JSE & PREMA and Wishlist add up all of them.

**Network use:** the app only goes online to check GitHub for app updates (at startup) and addon updates
(when you click Scan for updates). The game link is local to your PC (UDP ports 5017 and 5018 on
`127.0.0.1`).

## Updates

**The app.** A few seconds after it starts, the app checks GitHub for a newer release. When there is one, a
**v… available** pill appears in the top bar. Click it to read what changed and choose **Update now** (or **Later**). The app
downloads the new exe, closes, swaps it in and reopens. Your `data` folder is never touched. You can also
use Settings → **Check for updates**.

**The Windower addon.** Some releases include a newer VanadielNexus addon. When yours is older, the top bar
shows **Setup 2 of 3**. Open it, click **Install**, then type `//lua reload vanadielnexus` in game.

**The GearSwap framework.** When an update includes a newer framework, Settings → GearSwap framework shows
**Update available**. See [Updating the framework](#updating-the-framework).

## Troubleshooting

**The top bar still says "Game not connected".**
- Check the addon is loaded: type `//vn` in game. You should see the command list. If not, run
  `//lua load vanadielnexus`.
- Open the Setup checklist (top bar or Settings) and make sure all three steps say Done.
- If the status line says *Another program is using port 5017*, something else on your PC holds that port.
  Close it, or close any second copy of the app, and restart.
- If a firewall or antivirus asks about the app, allow it. The connection only listens on `127.0.0.1` and
  never leaves your PC.

**Inventory is empty or old.** Click **Refresh from game** or type `//vn scan`. A full scan happens after
the game finishes loading your bags, so give it a few seconds after you log in or zone.

**The Sets page says it found no GearSwap file.** It lists every folder it searched. Check your job file is
named the way GearSwap expects, such as `YourName_BLU.lua` or `BLU.lua`, and is in one of those folders.
If the page says *Read incomplete*, click **Details** to see the Lua error, then **Retry**.

**An item I own shows as Not owned on Sets.** Refresh your inventory, and check the spelling in your Lua
matches the in-game name. **Unknown item** means the name matches nothing in the game's data.

**Fill from Guides or Apply is missing on Sets.** They only appear for jobs set up with the
[GearSwap framework](#the-gearswap-framework). For a file you wrote yourself, use **Review changes…** and
**Copy**.

**My G13 keys do nothing.** Check you ran **Set up G13 keys…** and then `//exec nexus-g13.txt` (or restarted
Windower), and that `//gs c ps controls on` says Controls are on. If the page listed other files that set G13
keys, keep only one of them.

**Load, Unload or Reload does nothing.** Those buttons need the game running with the addon loaded. The
app can't tell which addons are currently running, only which ones start with the game.

**My layout didn't move an addon.** Only addons in the Layout list can be positioned. Make sure the
addon's settings file exists (load the addon once), then save the layout again.

**SmartScreen blocks the exe.** Choose **More info**, then **Run anyway**. If your antivirus quarantines it,
restore it and add an exception for the app's folder. Download it only from the project's
[Releases page](https://github.com/Grimdarts/VanadielNexus/releases).

**Something else.** Open an issue on [GitHub](https://github.com/Grimdarts/VanadielNexus/issues). Say what
you did, what you expected, and what happened instead, and include a screenshot if you can. Don't attach your
`data` folder unless you're happy for others to see your character names and inventory.

## Known issues and what's next

**Known issues:**

- **Layout:** windows you drag in game aren't picked up automatically. Use **Capture current** or
  `//vn layout`. The boxes are close estimates of each window's size, and the real windows move when you
  save, not while you drag a box.
- **Sets:** long set names are shortened in the middle of the set list. Hover a set, or drag the divider to
  widen the list, to see the full name.
- **Auto-Build** only fills slots the gear guides name. Slots where you use your own picks start empty.
- **World Map:** some zones (mostly battlefields, Dynamis and instanced areas) have no zone map yet, and a few
  maps may be the wrong one. Sortie's **Map & Objectives** shows a grid and links, not floor maps yet.

**Fixed since 2.3.0:**

- **Update window:** the full release notes show as formatted text that scrolls, with **Update now** and **Later**.
- **Sets:** **New set…** uses checkboxes with Select all / Clear all, and fits narrow windows and large text.
- **Mouse wheel:** over a dropdown you haven't clicked, the wheel scrolls the page and leaves the dropdown alone.
- **JSE & PREMA:** Artifact and Relic armor go to +4; Empyrean stays at +3.
- **Sets:** a job set up by Nexus whose install record is missing says so plainly instead of showing a Lua error.
- **In-game G13 picture:** dragging it could freeze the game. Fixed, and it now remembers where you put it.
- **Framework:** on /NIN or /DNC your Engaged set goes on under the DW set, and your Idle set under the Town set
  (before, only the DW or Town pieces went on).
- **Framework:** the CP mantle comes off when CP mode goes off; a mantle you put on by hand stays.
- **Framework:** one bad hotkey is skipped with a note instead of stopping your whole profile from loading.
- **Inventory:** a half-finished scan can no longer replace your full saved inventory.

**Fixed in 2.3.0:**

- **Wishlist → Add item:** picking a different suggestion now changes the **Slot** to the new item's slot.
- **Sets:** the selection in **Owned replacements** stays picked when you switch to another page and back.
- **Sets:** the ↑ upgrade badge no longer suggests a copy that another slot in the same set already uses.
- **Sets:** the tabs read **Needs attention** and **Compare swaps**, with no stray underline.
- **Sets:** the highlight stays on group headings when you move with the arrow keys; **Reload files** picks up
  new jobs.
- **Keyboard focus:** every button shows a clear outline when focused, the cyan ones too.
- **Setup badge:** it clears by itself after you update the addon, without a restart.
- **Guides:** set names show abbreviations in capitals (DT, JA, SIRD).
- **Previews** no longer show raw augment codes.
- **Inventory:** Empyrean upgrade materials are listed as materials, not gear.
- **Framework 1.2.1:** Scholar Klimaform and weather gear swap in on live nukes; the Ninja low-tools warning counts
  Shikanofuda; the G13 **Warp to Home Point** key works; Job Point Gift spells work at level 99; lockstyle comes
  back after a subjob change; a missing optional set no longer prints a red chat line.

**Planned next:**

- A cleaner, more visual Skillchain Calculator results view, then live skillchains in game.
- World Map endgame pass: Sortie floor maps, and missing or wrong Dynamis and Abyssea maps.
- **G13 screen:** the G13's screen shows your status, timers and the Vana'diel clock for every job, and the in-game
  picture of your G13 keys shows full spell names, with cooldowns.
- More weapon routes in the GearSwap framework, starting with Summoner.
- Plainer Guide Upgrades: bigger, labelled text areas; no internal IDs; the 4×4 gear grid instead of the list.
- Layout picks up windows you move in game, shows a live preview, and uses true window sizes.

Found something else? Open an issue on [GitHub](https://github.com/Grimdarts/VanadielNexus/issues).

## Uninstalling

1. In game, `//lua unload vanadielnexus`. On the app's Addons page, select **VanadielNexus** and click
   **Don't start with game** (or delete the `lua load VanadielNexus` line from `Windower4\scripts\init.txt`).
2. Delete the `Windower4\addons\VanadielNexus` folder.
3. Delete the app's folder (the exe and `data`). If the app ever used `%APPDATA%\VanadielNexus`, delete that
   too, along with `Documents\VanadielNexus` if you made your own addons and no longer want them.
4. Jobs set up with the GearSwap framework need its files in `GearSwap\data`. Leave them if you still want
   those sets.

The app installs nothing else and leaves no registry entries.

---

Final Fantasy XI is a trademark of Square Enix. Vana'diel Nexus is an unofficial fan project and isn't
affiliated with Square Enix or Windower.
