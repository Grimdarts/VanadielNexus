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
- Needs the GearSwap framework. Without it, the page still shows the keys Nexus finds.

## Easier to get around

- New sidebar order: JSE & PREMA, Inventory, Wishlist, Sets, Guide upgrades, then the rest as before.
- New sidebar icons, drawn for Vana'diel Nexus. They light up when you hover or pick a page, and stay readable when
  the window is narrow and the sidebar shrinks to icons.
- A clearer update window: the full release notes, scrolling, and **Update now** / **Later** buttons.
- The player guide has new pictures of every page.

## G13 controls

- Give your M1–M3 pages your own names, for every job or one job. The name shows in game.
- **Turn Controls on/off** button in the toolbar.
- **Controls start on**: remembers whether the G-keys are on when you log in or change job.

## Sets and gear

- Auto-Build offers empty Town, Kiting and utility sets when no guide covers them.
- **New set…** uses checkboxes with Select all / Clear all, and fits small windows and large text.
- The mouse wheel over a dropdown you haven't clicked scrolls the page instead of changing it.
- JSE & PREMA: Artifact and Relic armor now go to +4 (Empyrean stays at +3).

## GearSwap framework 1.2.12

Update it from Settings → GearSwap framework, then `//gs reload` in game.

- Your Hotkeys page keys, bound when your job loads.
- Warp Ring and Dimensional rings on a key: the framework equips the ring, uses it, and puts your gear back.
- A smaller in-game G13 picture, and your G13 page names.
- New weapon routes: RUN with Epeolatry (Aftermath 3), BLU with Tizona (Aftermath 3), SAM with Dojikiri and DRK
  with great swords.
- New optional SMN sets. You only get them if you make them:
  - An idle set for each of Ifrit, Shiva, Garuda, Titan, Ramuh, Leviathan and Fenrir.
  - An idle set for each of Air Spirit, Fire Spirit and Light Spirit, over your usual Spirit set.
  - Ifrit accuracy gear for Meteor Strike and Conflag Strike in Pact Accuracy.
- SMN: Burning Strike and Flaming Crush always use your Hybrid set, even at low pet TP.
  - Perpetuation gear while you fight. It's off until you type `//gs c ps mode EngagedPerpetuation On`.

## Fixes

- Hotkeys page fixes from the pre-release review: Enter can be set as a key, Change key on the on-screen keyboard
  replaces the old key, and Apply won't write over a hotkeys file you changed by hand.
- Turning off or moving one key on a job-file line that sets two keys now leaves the other key working.
- Backups in a character's `.backups` folder no longer pile up: the newest 20 of each file stay, and older ones
  move to `.backups\archive`. Nothing is deleted.

## Known issues

See [Known issues and what's next](https://github.com/Grimdarts/VanadielNexus/blob/main/docs/USER-GUIDE.md#known-issues-and-whats-next)
in the player guide.
