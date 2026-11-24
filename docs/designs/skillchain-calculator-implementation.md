# Skillchain Calculator

The calculator plans weaponskill sequences for one to six players. Use one party setup to explore reachable results or to find routes ending in a chosen skillchain. A player can act on more than one step. Include main-hand and ranged weapons and distinguish exact items by Windower ID, including items that share a displayed name.

## Desktop workflow

- Add party members manually and choose the job and level. Select a main-hand weapon, ranged weapon, spells, pet moves, or a combination. Keep the same party when switching search modes.
- Let players confirm the weaponskills they have available in game. As verified rules are added, prefill ordinary skills and explain the conditions on quest, merit, weapon-granted, and area-dependent skills.
- Search up to a chosen number of actions, including the opener. In Explore, group by final skillchain so short routes cannot crowd other outcomes off the screen. For a target, show shortest routes first. Keep the visible result set bounded.
- Show player, weaponskill, intermediate skillchain, and burst elements in execution order. If the party changes, clear the previous results. Explain missing Windower data, incomplete party setup, and a search with no matching routes.

## Rules and validation

Read names, equipment job and level restrictions, and base skillchain properties from the local Windower resources. The weapon picker uses a job's equip restrictions and the exact item ID. The base weaponskill resource has no per-job skill threshold, quest unlock, weapon grant, or area rule. A matching weapon type is therefore a candidate for confirmation.

The preview reads Prime grants from the exact Windower item description. A Sortie-only grant appears only when Plan for Sortie is enabled. The May 2023 [Square Enix update](https://forum.square-enix.com/ffxi/threads/60795) identifies the Prime weaponskill roster. The preview also reads exact Aeonic merit weaponskill grants and plans Radiance or Umbra if the corresponding Aeonic aftermath is selected as active before the opener. It assumes the effect remains up until the close and leaves the activation sequence to the player. Remaining first-release work includes broader automatic eligibility, other exact REMA grants and restrictions, and planning the activation of aftermath within a route. Test weapon-granted and permanently unlocked paths independently and verify Prime stages by item ID. Square Enix documents the Aeonic aftermath behavior in its [December 2015 update notes](https://forum.square-enix.com/ffxi/threads/49425) and the [Freshly Picked Vana'diel 23 digest](https://forum.square-enix.com/ffxi/threads/49509-Freshly-Picked-Vana-diel-23-Digest). Spells and pet moves use the same ordered action model. Scholar uses available Immanence charges. Blue Mage uses one Chain Affinity spell per route, with repeated casts available when Azure Lore is active. Summoner selects one avatar and normally uses one pact per route, with repeated pacts available during Astral Conduit. Beastmaster confirms moves from one active pet and allocates its available Ready charges. Puppetmaster selects a frame and confirms the moves available with the chosen head, frame, and skill.

Action attributes come from local Windower data where available. Blue Magic uses a bundled, ID-keyed attributes table cross-checked against the [Windower Skillchains implementation](https://github.com/Ivaar/Skillchains/blob/master/skills.lua). [Square Enix documented Azure Lore skillchains](https://forum.square-enix.com/ffxi/threads/9211) and the [Astral Conduit recast effect](https://forum.square-enix.com/ffxi/threads/38100). The route solver assumes parties can meet execution timing, TP, and pet AI requirements. Charges are the amounts available at the opener, with no regeneration during the planned route.

The page uses the existing Nexus UI components and is available from the **Skillchain Calculator** sidebar entry. The standalone preview stays available for offline testing.

## Open the offline preview

From the app worktree, run the preview with your Windower folder.

```powershell
py -3 -m vanadiel_nexus.ui.pages.skillchains 'C:\Users\Jason\Games\Windower4'
```

The preview saves no party data and starts no connection to the game. Add each player, select their exact weapons, and confirm the weaponskills they can use. Both search modes use that party. For Radiance or Umbra, select the equipped Aeonic weapon and the aftermath level that will already be active before the opener. Broader automatic weaponskill eligibility remains pending. For the supported spell and pet jobs, use the extra action tab in the member editor to confirm spell or pet moves.

### Preview checks

Set **Maximum actions** to 2 for the first four checks.

| Setup | Expected result |
| --- | --- |
| RDM with Naegling and Savage Blade. COR with Fomalhaut and Last Stand. Leave aftermath unset. | Find Light in Explore and again when Light is selected as the target. The close displays Fire, Wind, Lightning, and Light. |
| COR with Fomalhaut, Last Stand, and level 3 aftermath already active. | Last Stand twice produces Radiance. |
| Lower the COR's aftermath to level 1 and run the same two-action search. | Radiance has no route. Double Light is available with the same two actions. |
| THF with Aeneas, Rudra's Storm, and level 3 aftermath from Exenterator already active. | Rudra's Storm twice produces Umbra. The close displays Ice, Earth, Water, and Dark. |
| WAR with Sortie-only Helheim (ID 21652). | Fimbulvetr can be selected with **Plan for Sortie** enabled. Turning it off clears results and asks you to update the weaponskill selection. |

The Aeonic preview assumes the closer uses the weapon supplying that player's selected aftermath. It does not model gaining, refreshing, or expiring the effect during the route.

### Spell and pet checks

Use the extra action tab for each job. A member can participate without selecting a weapon.

| Setup | Expected result |
| --- | --- |
| SCH with Fire, Thunder, and two Immanence charges. | Fire then Thunder produces Fusion. With one charge, the same solo route is unavailable. |
| BLU with Bludgeon and Head Butt. | Both spells can form Fusion with Azure Lore selected. With Chain Affinity alone, the same member cannot spend it twice. |
| SMN with Ifrit and Flaming Crush. PUP with Valoredge and Bone Crusher. | Bone Crusher then Flaming Crush produces Light. Choosing a different avatar or frame filters out those actions. |
| SMN with Ifrit, Punch, and Burning Strike. | Punch then Burning Strike produces Fusion with Astral Conduit selected. The planner allocates only one pact without it. |
| SCH with Fire. BST with Tickling Tendrils and one Ready charge. | Fire then Tickling Tendrils produces Fusion. A three-charge move such as Pentapeck needs three charges selected. |

Confirm in-game spell access, including unlocks or equipment requirements for spells such as Impact. Confirm pet unlocks and the available moves for the selected avatar, jug, or automaton. Spell casting times, action timing, and pet AI are left for live testing.
