Replaced by the [app-only live checks](../LIVE-CHECKS-2026-12-08-MOVES-APP.md).

# Inventory moves M1 live checks

Run this on one character after Claude installs the 1.8.0 test addon and reloads it in Windower. Use cheap items. Keep other addon and manual bag moves paused while each check runs. The move reports appear in Vana'diel Nexus chat lines in game. The test app can still scan your bags as usual. If Setup offers to install its bundled addon, leave it alone during this check.

## 1. Move three Echo Drops from Satchel to Case and merge the stacks

1. Put six Echo Drops in one Satchel stack and five in one Case stack. Leave at least one free slot in Case. Count the Echo Drops already in main Inventory, if any. Choose a Case without other items in multiple partial stacks so the test can isolate the Echo Drops.
2. Type `//vn move 5 7 4151 3`. Here 5 is Satchel, 7 is Case, and 4151 is Echo Drops.
3. Look for `Waiting for Mog Case to update`, followed by arrival and a separate stack merge. Pass if Satchel has three, Case has one stack of eight, and the main Inventory count stays the same. If chat first says `Waiting for Inventory to update`, record that the test used the fallback. The direct move still needs a pass.
4. If the move arrives but the stack merge cannot be confirmed, record the chat result and the two bag counts. The transfer and the merge get separate results.

## 2. Check a full Case and ask for the earlier result again

1. Write down the job ID from check 1, such as `chat-1`. Fill the last open space in Case while keeping the partial Echo Drops stack. Note the Echo Drops counts in Satchel and Case.
2. Type `//vn move 5 7 4151 3`. Pass if chat reports `Mog Case is full` and both counts stay the same.
3. Type `//vn move status chat-1`, using your recorded job ID. Pass if chat repeats the result from check 1 and both bag counts stay the same. Free a slot again when done.

## 3. Zone while the move is in progress

1. Restore the bag setup from check 1 near a zone line. Start crossing and submit the same move just before the loading screen. The chat should show the move preparing or waiting for a bag update before the zone finishes loading.
2. After loading, open Satchel, Case and Inventory and type `//vn move status`. If the move had already finished before the zone began, reset and try again.
3. Pass if the addon stops sending further steps and its last confirmed bag agrees with what you see. A transfer already submitted can still finish. If the result says it could not confirm the transfer, record what the bags show and run `//vn scan` to refresh the app. Check the counts before issuing a fresh move.

Record the chat lines and counts for each check in the running list. M2 waits for the M1 live result.
