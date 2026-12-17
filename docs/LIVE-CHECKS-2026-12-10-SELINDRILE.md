# Live checks: Selindrile GearSwap files on the Sets page (2026-12-10)

Running list row 15. The owner's friend uses Selindrile's GearSwap files and the app showed none of his sets.
The app reads a job file by running it in a locked-down copy of GearSwap; Selindrile's files needed five things it
didn't have (a Windower library loaded twice, an old-style `"\/"` in a string, a settings file read with
`'*all*'`, job points / merits / buff details on the player, and gear files named `<Name>_<JOB>_Gear.lua`
in the Character list). All five are fixed; Selindrile's public files read for all 22 jobs.

The Sets page shows these sets **read-only** ("From your Lua (read-only)"). Changing gear from the app still
needs the Nexus framework, so nothing writes into Selindrile's files.

## Before the checks

- Close the desktop app (`Games\VanadielNexus\VanadielNexus.exe`): the test build uses the same ports.
- Test folder: `%USERPROFILE%\Games\Selindrile-Test\Windower4` (Selindrile's public files, example character
  **Mytha**, plus copies of `res\` and `addons\libs\`). It isn't a real Windower install.

## Checks (test build `VN-app\VanadielNexus.exe`, no game needed)

1. **Settings → Windower folder** = `%USERPROFILE%\Games\Selindrile-Test\Windower4`. Open **Sets**.
   Expect: **Character** lists **Mytha**; pick it, Main job **RDM**. The tree fills (about 157 sets), the caption
   says *From your Lua (read-only)*, and **precast.FC** shows Atrophy Chapeau +3, Viti. Tabard +3, Malignance
   Earring and so on. No red error.
2. Same page, Main job **WAR**, then **BST**, then **BLU**. Expect sets each time (about 77, 169 and 187), no error.
3. **Settings → Windower folder** back to `%USERPROFILE%\Games\Windower4`. Open **Sets** on Someonesmall RDM.
   Expect: your Nexus sets as before (caption names your Nexus profile).

## Before release

4. Your friend's own files: copy his `Windower4\addons\GearSwap\data\<his character>\` folder (and his
   `GearSwap\libs\` if he changed anything there) into the test folder; Claude runs every job through the reader.
   Anything his own files use that the example files don't shows up here.

## After release (your friend)

5. Log in with the Nexus addon running, open **Sets**: his character and current job show his gear sets.

## Results

| # | Result | Notes |
|---|---|---|
| 1 | Pass (2026-12-11) | Mytha RDM read, read-only caption, no error |
| 2 | Pass (2026-12-11) | WAR, BST, BLU all read, no error; aliases (↪) show under their sets |
| 3 | Pass (2026-12-11) | Back on real Windower4: Someonesmall RDM shows Nexus sets as before |
| 4 | Skipped (2026-12-11) | Friend's files not available; he tests after release (check 5) |
| 5 | | |
