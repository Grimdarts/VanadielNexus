# Field items live checks (S7)

Use one character in the field with the Nexus 1.9.0 addon and the app connected. Start with both **Field items**
boxes on in Settings, Itemizer’s AutoItems off, and a free Inventory slot. Use an Echo Drops macro with
`/item "Echo Drops" <me>` and Silence when testing successful use. Allow the item action and bag updates to
finish before reading the counts.

1. [ ] **Echo Drops from Satchel.** Put two partial stacks of Echo Drops in Satchel, for example two and three,
   with none in Inventory, Sack or Case. Run the macro in the field. Pass if one Echo Drops is used and Satchel
   ends with one stack of four. With GearSwap active, also try `/item "Holy Water" <me>` from a bag under
   a suitable status effect and check whether your item gear equips.
   **Result 2026-12-09: Pass.** Satchel 2 + 3, none in Inventory/Sack/Case, in Yorcia Weald. Typed `/item "Echo Drops" <me>`: one used, Satchel ends with one stack of 4, none left in Inventory. The Ctrl+E hotkey first said `Echo Drops is out of stock.` (framework bug I16); a typo `"Echo Drop"` gave the game's command error. Holy Water part not tried.
2. [ ] **One already in Inventory.** Leave Echo Drops in Satchel and put one in Inventory. Run the macro again
   while Silenced. Pass if Inventory supplies the item and the Satchel count and stacks stay the same.
   **Result 2026-12-09: Pass** (not Silenced: Echo Drops can be used without it, and the check is about which bag supplies it). Inventory 1 + Satchel 4; typed `/item "Echo Drops" <me>`: chat `flask of echo drops → Someonesmall`, the Inventory one was used, Satchel still one stack of 4.
3. [ ] **Full Inventory.** Keep Echo Drops only in Satchel and fill Inventory. Try the macro. Pass if chat says
   “Inventory is full: free one slot to use Echo Drops from your Satchel.” and the item command does not run.
   Free a slot afterward.
   **Result 2026-12-09: Skipped (owner).** Inventory about 29/80; filling it is a long setup. Covered by `tests/test_inventory_lua.py` (exact chat line).
4. [ ] **Field items off.** Untick **Use items from Satchel, Sack and Case**. With Echo Drops in Satchel only,
   type `/item "Echo Drops" <me>` or use the macro. Pass if the game gives its usual missing-item result
   and Nexus leaves Satchel alone. Turn the setting back on.
   **Result 2026-12-09: Pass.** Box unticked, Echo Drops only in Satchel (4): `/item "Echo Drops" <me>` gave the game's `...A command error occurred.`, Satchel still 4, nothing in Inventory. Box ticked again.
5. [ ] **Itemizer notice.** With Itemizer’s saved AutoItems on, open Settings while still in game. Pass if the
   notice appears by the field-item boxes and **Turn off Itemizer AutoItems** saves it off and removes the notice.
   The status line says to type `//lua reload itemizer` if Itemizer is running; Nexus no longer reloads it
   itself. Run the Echo Drops macro again to check that
   Nexus alone pulls the item. A copy named like `settings.xml.20261208-213000.bak` should sit beside Itemizer's
   `data\settings.xml`.
   **Result 2026-12-09: Pass** (run before check 1, while AutoItems was still on; Itemizer was loaded). Notice `Itemizer's AutoItems is on. If Itemizer is loaded, both addons can try to grab the same item.` with the button by the Field items boxes. The button removed the notice, set `<AutoItems>false</AutoItems>` (only other change: CRLF became LF, which Windower reads fine) and left `settings.xml.20261209-103054.bak` beside it. The owner missed the status line: it only shows for 7 s at the bottom of the window (small note I15). The owner typed `//lua reload itemizer`. The macro part is covered by check 1. Claude's own backup: `FFXI-Backups/itemizer-settings-before-row5-2026-12-09`.
6. [ ] **Itemizer not loaded (Claude, 2026-12-08).** Your Itemizer normally isn't loaded (it isn't in `init.txt`).
   Turn its saved AutoItems back on, check `//lua list` shows no Itemizer, then press **Turn off Itemizer
   AutoItems** while connected. Pass if `//lua list` still shows no Itemizer afterwards (the button never
   reloads Itemizer since Claude's fix after Nova's pre-test check).
   **Result 2026-12-09: Pass.** the owner unloaded Itemizer; Claude put AutoItems back on in its settings.xml (from the check 5 backup). The notice came back; `//lua list` showed no Itemizer before and after **Turn off Itemizer AutoItems**. Status line this time read `Itemizer AutoItems is off. If Itemizer is running now, type //lua reload itemizer in game.` (the check 5 text). File now AutoItems false with a second dated backup beside it.
