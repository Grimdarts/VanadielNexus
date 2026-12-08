# Vana'diel Nexus 2.5.0

## Make Weapon Sets in the app

- No more editing files by hand. On the **Sets** page, open a job and use **Weapon Sets ▾** → **New Weapon Set…**:
  type a name, pick your main hand, off-hand and (if you want) ranged weapon from the weapons you own, and press
  **Create**.
- Nexus works out whether it is a dual wield set from the off-hand, and tells you which key will offer it
  (**Win+F8** for single-weapon sets, **Win+Shift+F8** for dual wield sets).
- Leave it for every subjob it fits, or choose **Only on:** and tick the subjobs it is for (for example a healing
  club only on /WHM and /SCH).
- **Rename** and **Delete** are in the same menu, and on the right-click menu of a Weapon Set in the list. Deleting a
  set never touches the weapons themselves.
- A backup of your sets file is kept before every change. If the game is on that job, the new set loads straight
  away; otherwise it loads the next time you change to that job (or `//gs reload`).
- How to: [Weapon Sets](https://github.com/Grimdarts/VanadielNexus/blob/main/docs/USER-GUIDE.md#weapon-sets) in the
  player guide.

## Add one piece to your Wishlist from Guide upgrades

- Before, **Track this set** was the only way, and it added every piece in the set. Now click one piece in a guide
  set and press **Add to Wishlist**, or right-click it. Just that piece is added, with its augment target already
  filled in.
- A piece already on your Wishlist for that job shows **On Wishlist** instead, in every set it appears in, so you
  never add it twice.

## Move items and use supplies from your bags

Tick items on **Inventory**, pick **Move to…**, then run the list for moves you can do anywhere or moves
that need your Mog House. In the field, use your usual medicine, food or tool macro. If the item is in your
Satchel, Sack or Case, Nexus can grab it and put any leftovers back. Both field-item options are on by
default and live under **Settings → Field items**.

## Easier to read at large text sizes

- At 130% text size the Sets page buttons now wrap onto a second line instead of being cut off.

## GearSwap framework 1.2.21

Update the app first, then update the framework from Settings → GearSwap framework, and `//gs reload` in game.

- **Mode sets add to your gear instead of replacing it.** A mode set (for example Regen Duration, Enfeebling Skill,
  Defensive idle or Accuracy melee) now goes on top of its main set, so pieces it doesn't list stay as the main set
  has them. Before, only the mode set's few pieces went on: SCH Regen V could go off in fast-cast gear, and RDM
  enfeebles in Skill mode left fast-cast body and hands on. This is the same fix 2.4.0 made for dual wield melee
  and Town gear.
- **RDM:** Phalanx, Stoneskin, Aquaveil, Gain spells, Enspells, Refresh and Temper keep their own sets. Your
  Enhancing Duration gear no longer covers them; it still goes on for duration buffs like Haste and Flurry.
- **SCH:**
  - -na spells and Erase use your Status Removal set.
  - Regen, Storms, Stoneskin and Aquaveil keep their own sets instead of getting your Enhancing Duration gear.
  - Your Celerity and Alacrity sets only go on when the weather or your Storm matches the spell's element (for
    example Firestorm with Fire V). Otherwise your normal casting set is used.

## Known issues

See [Known issues and what's next](https://github.com/Grimdarts/VanadielNexus/blob/main/docs/USER-GUIDE.md#known-issues-and-whats-next)
in the player guide.
