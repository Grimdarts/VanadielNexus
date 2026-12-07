# Vana'diel Nexus 2.4.0 (draft release notes)

Draft, not published.

## A new Hotkeys page

- Pick an action in plain words (switch idle or TP gear, lock weapons, use Echo Drops or a warp ring, cast a
  spell), press the key you want, and press **Apply**. If Nexus reaches your character on a job that uses the
  framework, your keys work straight away; otherwise they load when you next change to that job or log in.
- Keys only work while the chat line is closed, so they never get in the way of typing.
- Keys can be for every job or for one job.
- An on-screen keyboard shows your keys, the keys the game and Windower use, and clashes. Click it to set keys
  Windows keeps for itself, like Win+D. Six keyboard sizes, from full size down to 60%.
- Search finds spells, abilities, weapon skills and items to put on a key. Ones you add without a key yet stay
  under **My actions** for that profile, even after you close the app.
- See the keys Nexus finds in the game, Windower, addons and your job files (tick **Show files GearSwap never
  loads** for the hidden ones). Choose **Move to Nexus hotkeys** beside a key from a job file or init.txt, confirm,
  then press Apply: the old bind is turned off in its file, with a backup, and other calls on the same line keep
  working. If the file changes first, Nexus only goes ahead when it can still tell which line you meant, and says
  so when it can't. Read the status line for any binds left on; if a file changed or couldn't be saved, More ▾ →
  Open file shows what is still there.
- Key changes are saved when you press Apply. Closing the app or switching profile asks about unapplied keys,
  and the update window warns you. Apply before switching Windower folders.
- Keys you put over the game's own F1–F10 keys are marked **Overrides FFXI** instead of as clashes.
- If a key seems to work only every other press, set FFXI's Keyboard type to a Compact one (Compact 2 works).
- Needs the GearSwap framework. Without it, the page still shows the keys Nexus finds.

## Easier to get around

- New sidebar order: JSE & PREMA, Inventory, Wishlist, Sets, Guide upgrades, then the rest as before.
- New sidebar icons, drawn for Vana'diel Nexus. They light up when you hover or pick a page, and stay readable when
  the window is narrow and the sidebar shrinks to icons.
- A clearer update window: the full release notes, scrolling, and **Update now** / **Later** buttons.
- The player guide has new pictures of every page.
- The bars between panels (Sets, Hotkeys and the other split pages) are wider and easier to drag.

## G13 controls

- Give your M1–M3 pages your own names, for every job or one job. The name shows in game.
- **Turn Controls on/off** button in the toolbar.
- **Controls start on**: remembers whether the G-keys are on when you log in or change job.

## Sets and gear

- Auto-Build offers empty Town, Kiting and utility sets when no guide covers them.
- **New set…** uses checkboxes with Select all / Clear all, and fits small windows and large text.
- The mouse wheel over a dropdown you haven't clicked scrolls the page instead of changing it.
- JSE & PREMA: Artifact and Relic armor now go to +4 (Empyrean stays at +3).

## Weapon Sets

- Name the weapon pairs you use (for example Naegling + Genmei Shield) and switch between them with one key.
  **Win+F8** steps through Default and your single-weapon sets; **Win+Shift+F8** steps through your dual wield
  sets. The G13 has matching Next Weapon Set and Next DW Weapon Set actions.
- The set you land on stays locked on, so your other sets leave your weapons alone. **Default** gives control back
  to your sets. **Weapon Lock** (Win+W) unlocks a picked set, or with none picked freezes whatever you are holding.
- Dual wield sets only show up when your subjob can dual wield (/NIN, /DNC, or a job with the trait).
- On Default, each situation (idle, cures, buffs, nukes, melee) can put on its own best weapons.
- **In a fight your weapons stay put:** while you are engaged, spell and ability sets never change your weapons, so
  you keep your TP. Ranged attack sets still change guns and bows.
- Fill from Guide and Auto-Build now write the guide's weapons too (only ones you own), except on weapon skill and
  job ability sets, where changing weapons would wipe your TP.
- The Sets page lists Weapon Sets in their own **Weapons** group, marks the dual wield ones, and says which
  subjobs each one fits when you hover it.
- How to add your own: [Weapon Sets](https://github.com/Grimdarts/VanadielNexus/blob/main/docs/USER-GUIDE.md#weapon-sets)
  in the player guide.

## GearSwap framework 1.2.19

Update it from Settings → GearSwap framework, then `//gs reload` in game.

- Chat lines in plain English: switching a mode, a Weapon Set or the lock says what changed, and a key that can't
  work on your job says why and what to add.
- One bad hotkey no longer stops your whole profile loading. It is skipped, chat says which one, and the Sets page
  shows a note.
- Your Hotkeys page keys, bound when your job loads.
- Warp Ring and Dimensional rings on a key: the framework equips the ring, uses it, and puts your gear back.
- A smaller in-game G13 picture, and your G13 page names.
- New weapon routes: RUN with Epeolatry (Aftermath 3), BLU with Tizona (Aftermath 3), SAM with Dojikiri and DRK
  with great swords.
- New optional SMN sets. You only get them if you make them:
  - An idle set for each of Ifrit, Shiva, Garuda, Titan, Ramuh, Leviathan and Fenrir.
  - An idle set for each of Air Spirit, Fire Spirit and Light Spirit, over your usual Spirit set.
  - Ifrit accuracy gear for Meteor Strike and Conflag Strike in Pact Accuracy.
  - Perpetuation gear while you fight. It's off until you type `//gs c ps mode EngagedPerpetuation On`.
- SMN: Burning Strike and Flaming Crush always use your Hybrid set, even at low pet TP.

## Fixes

- **The game could freeze when you dragged the in-game G13 picture.** Fixed, and the picture now remembers where
  you put it.
- **Melee and town gear missing pieces:** on /NIN or /DNC your Engaged set now goes on first with the DW set on top
  (before, only the DW set's few pieces went on, often not even your weapons). Town gear is laid over your Idle set
  the same way.
- **The CP mantle stayed on after CP mode went off.** It now comes off, while a mantle you put on by hand stays.
- A half-finished inventory scan (for example while the game is busy or freezing) no longer replaces your full
  saved inventory.
- Hotkeys page fixes from the pre-release review: Enter can be set as a key, Change key on the on-screen keyboard
  replaces the old key, and Apply won't write over a hotkeys file you changed by hand.
- Turning off or moving one key on a job-file line that sets two keys now leaves the other key working.
- Backups in a character's `.backups` folder no longer pile up: the newest 20 of each file stay, and older ones
  move to `.backups\archive`. Nothing is deleted.

## Known issues

See [Known issues and what's next](https://github.com/Grimdarts/VanadielNexus/blob/main/docs/USER-GUIDE.md#known-issues-and-whats-next)
in the player guide.
