# Live checks: Nova's small batch, framework 1.2.33 (2026-12-11)

What changed:

- **BLU:** typing `//aset set <name>` now switches the macro page too, like the G13 keys and hotkeys. The
  framework waits for AzureSets' own line (`AzureSets: <name> has been equipped.` or `… was already
  equipped.`), so the page only changes when the set really loaded. G13 keys and hotkeys use the same line now,
  so they switch once.
- **/RUN:** the rune commands (select, Next rune, Apply rune) work when RUN is your subjob, with the same chat
  lines as RUN main. **Hotkeys → Add action…** and **G13 → GearSwap Controls** offer Next rune on /RUN.
- **Setup:** setting up a character who already has a profile folder Nexus didn't make now stops with a message,
  instead of quietly making a second `_2` profile.

**Setup:** test build, update the framework to **1.2.33** from the app, `//gs reload` in game.

| # | Do this | You should see | Result |
|---|---|---|---|
| 1 | BLU in town. Type `//aset set <name>` for a spell set that has a macro page in **Spell set macros** | AzureSets loads the set, then the macro book/page switches to that set's page | |
| 2 | Load a spell set with a G13 key or hotkey (Load BLU Set) | The page switches **once**, as before | |
| 3 | Type `//aset set <name>` for a spell set with **no** macro page in Spell set macros | The set loads; the macro page stays where it is; no error line | |
| 4 | A main job with **RUN subjob** (e.g. WAR/RUN) in town. **Hotkeys → Add action…** | **Next rune** is in the list. Give it a key | |
| 5 | Press that key a few times, then your Apply rune key | Each press prints the next rune in the normal colour, like on RUN main. Apply uses the selected rune | |
| 6 | **G13**: pick this job with **Sub → RUN**, open **GearSwap Controls** | **Next rune** is there | |
| 7 | *(Look only)* Open Nova's screenshot `Archive\Screenshots\Small-Batch-2026-12-11\1-existing-gearswap-profile.png` | The setup message names the folder and says to move or rename it; wording reads fine to you. Tested on a fake folder, never on your Windower | |

If check 1 doesn't switch: AzureSets' chat line may be hidden by a chat filter. Tell Claude what the chat
showed when the set loaded.
