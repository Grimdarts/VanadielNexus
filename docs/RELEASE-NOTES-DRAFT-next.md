# Vana'diel Nexus 2.6.0

## Guide upgrades, Wishlist and screen fixes

- When a guide asks for a higher tier of gear you have, **Guide upgrades** and **Wishlist** can show
  **Upgrade (have +2)**. Hand-added Wishlist items also show whether you own them, they're missing, or
  another character has them.
- At 130% text size, the sidebar widens to fit its labels. On **Sets**, **Fill from Guides ▾** and
  **Weapon Sets ▾** each have one arrow, and subjob boxes are dimmed until you pick **Only on:**.
- How to use [Guide upgrades](https://github.com/Grimdarts/VanadielNexus/blob/main/docs/USER-GUIDE.md#guide-upgrades) and [Wishlist](https://github.com/Grimdarts/VanadielNexus/blob/main/docs/USER-GUIDE.md#wishlist).

## A crystal while Nexus starts

- A floating blue crystal appears while Nexus loads and fades away when the main window opens.

## See your armour and weapons from the game

- In **JSE & PREMA**, pick a job on **JSE armor** to see its Artifact, Relic and Empyrean pieces. Nexus
  shows your highest owned tier of each piece and the bag it was in at your last inventory scan.
- **Weapons** shows the weapons you own and the ones you plan to make. Use **Add weapon** to track
  one you’re working toward. Your saved notes carry over.
- How to use [JSE & PREMA](https://github.com/Grimdarts/VanadielNexus/blob/main/docs/USER-GUIDE.md#jse--prema).

## Move items from Inventory

- On **Inventory**, click **Choose items to move**, tick your items, pick a bag and click **Move to…**.
  In **Planned moves**, run the list for moves you can do anywhere or moves that need your Mog House.
  Use **Stop** to end a run early and check the report to see what moved.
- How to [move items](https://github.com/Grimdarts/VanadielNexus/blob/main/docs/USER-GUIDE.md#moving-items-and-using-items-from-your-bags).

## Use field items from your bags

- Use your usual medicine, food or tool macro. If you have none in Inventory, Nexus can pull the item
  from Satchel, Sack or Case and put the leftovers back.
- In **Settings → Field items**, **Use items from Satchel, Sack and Case** and **Put leftovers back** are
  on by default. If the Itemizer notice appears, use **Turn off Itemizer AutoItems** so only Nexus pulls
  the item (if Itemizer is running, reload it in game afterwards).
- How to [use items from your bags](https://github.com/Grimdarts/VanadielNexus/blob/main/docs/USER-GUIDE.md#moving-items-and-using-items-from-your-bags).

## GearSwap framework

- **1.2.22** keeps base gear in slots your selected mode leaves empty, fixes gear swaps across multiple jobs, and gives clearer chat messages for unavailable hotkeys and movement-speed gear.
- **1.2.23** adds a hotkey or G13 action to open one ammo pouch, quiver, or toolbag. Turn on **Enable Unpack hotkeys** in GearSwap settings to use it. This update also expands elemental belt and high-TP earring swaps and improves gear handling on RDM, SCH, BLM, and WHM.

- **1.2.24** improves BLU, BRD, GEO, and SMN gear handling and adds optional Blue Magic and song timers, automatic Pianissimo, and an SMN hotkey or G13 action that summons the matching spirit, uses Elemental Siphon, and releases it. Turn on **Enable the Elemental Siphon shortcut** in GearSwap settings to use the action.

- **1.2.25** updates melee jobs. WAR can switch between Berserk and Defender in one press. PLD gets Blue Magic enmity swaps and can hold max-HP gear after a self-Cure. RUN gets more status coverage for Vivacious Pulse, optional Rayke and Gambit timers, and a **Next rune** shortcut for Hotkeys and G13 on RUN main that selects the next element for your Apply rune key. DRK can fall back to a ready Drain or Aspir. SAM gets Meikyo Shisui gear handling and an Attack Capped weapon skill mode. DRG gets Healing Breath and Stardiver gear updates and optional wyvern guards. MNK can hold Boost gear briefly and warn when Boost and Warcry conflict.

- **1.2.26** finishes the job-by-job pass. THF, NIN, DNC, RNG, COR, BST and PUP get new gear rules: critical and attack-capped weapon skill gear, Utsusemi casting gear, True Shot distance help on RNG and COR, Roll and Flurry gear modes on COR, jug broth and Oil equipping on BST and PUP, and automaton role and enmity gear on PUP. Optional extras start off, such as DNC stance cancels, NIN shadow cancel, and Shadowbind and Light Shot timers. PLD, SAM and MNK get the last melee fixes. PUP also gets a **Refresh Maneuver** shortcut for Hotkeys and G13 that reuses the active Maneuver with the least time left. Turn on **Enable the Maneuver refresh shortcut** in GearSwap settings to use it.

- **1.2.27 to 1.2.30** fix item hotkeys such as Echo Drops so they also find items in Satchel, Sack and Case, treat an empty set as "no set" (an empty Kiting set leaves its key free), and print mode and rune lines in the normal chat colour, with each rune naming the element it resists. **GearSwap settings** gains **Spell set macros** on BLU and **Avatar macros** on SMN: loading a spell set or avatar from a Nexus hotkey or G13 key switches your macro book and set. The G13 overlay header now reads **NEXUS**.

## Fixes

- A bag move cut off by zoning no longer leaves a copy of the item listed in two bags, and a planned move whose item turns up in the right bag is marked done.
- Right after zoning, a move the game hasn't confirmed yet says your bags are still loading.
- **Hotkeys**: **Add action…** sits beside **Job**, and **Unpack** lists the pouches and toolbags you own first.
- **Inventory** with **All characters** shows how old each character's scan is.
- Instructions such as the Itemizer reload line stay beside their controls instead of fading away.
- The party pill shows a job without a subjob as just the job (e.g. **WHM**).
- At 130% text size, JSE armour and Wishlist columns stay readable and long messages wrap.
