# SMN routes proposal

The App branch carries this design only. The current behavior below is from the bundled framework 1.2.6. Build after the RUN and BLU checks, once the two player choices below are recorded. See [the missing-routes survey](missing-routes-survey.md) for the original inventory.

Every proposed set is optional and sparse. In each chain, later layers supply only the slots they define. An explicit empty slot still clears that slot. Keep the existing weapon selection, locks, final utility layers and held Blood Pact behavior in their current order. Leave the archive's full inherited copies out of starter sets and Auto-Build until each intended slot has been reviewed.

## 1. Idle perpetuation

At status restore, the master must be idle with Idle set to Normal or Perpetuation and a valid summoned pet. The current framework takes its day and effective weather elements from the action context, including storm-adjusted weather when available. No buff is required for named perpetuation. Avatar's Favor affects its own layers, using buff 431 or the existing name check.

| Pet and trigger | Current behavior and proposed path | Fallback and precedence |
| --- | --- | --- |
| An avatar with an exact English name | The runtime already looks up `idle.Perpetuation.<Avatar>`. Carbuncle, Cait Sith, Diabolos and Alexander are declared. Declare the seven named avatars already in the element table that lack picker entries, Ifrit, Shiva, Garuda, Titan, Ramuh, Leviathan and Fenrir. | Current idle base selection, including its Perpetuation fallback to idle in Normal mode, then the existing Favor base as applicable. Apply the engaged-avatar layer if the pet is engaged, Day if its element matches the current day, Weather if it matches effective weather, the named avatar, then the active Favor variant. Keep the current order. |
| A valid Air Spirit, Fire Spirit or Light Spirit | The runtime currently adds `idle.Spirit` and returns early. Keep that behavior and add, respectively, `idle.Spirit.Air Spirit`, `idle.Spirit.Fire Spirit` and `idle.Spirit.Light Spirit` immediately before that return. These are the three named roles identified in the archived set table. | Current idle base selection → existing `idle.Spirit` → matching named spirit. When no named row is defined, the existing spirit gear still supplies the same slots. Other spirits keep the existing generic spirit path. |

Preserve the current town and Idle mode selection. Day and Weather keep their existing avatar checks. A spirit's named layer needs no weather, day or pet-combat condition. Pet casting and Elemental Siphon retain their own action phases. A player without new sets gets the same slots, and a player who already hand-authored a recognized avatar path gets the same gear with a declared destination in the picker.

**Runtime tests.** Assert each new declared path is sparse. Equip different slots for day, weather, name and Favor and make one slot overlap to verify their order. Cover no pet, an unrecognized pet, Defensive and PetDT modes, pet and master engaged independently, matching day and storm-adjusted weather, named vs. generic spirits and dismissal. Run the idle restore cases again with the new definitions absent. Confirm Siphon, spirit white/elemental pet midcast and pet restoration still use their existing routes.

## 2. Ifrit magical pact accuracy

At `pet_midcast`, require a valid Ifrit, `BloodPactRage`, a pact in SMN's existing magical-pact name table and Pact mode Accuracy. There is no day or weather gate. No buff is required. Astral Conduit still suppresses normal pact recast swaps during master precast, and its Hold mode retains its current pet-midcast capture rules.

Today the base is `pet_midcast.Magical` or the existing `pet_midcast.Magical.Accuracy` variant if defined and selected. Current overlays can add `pet_midcast.Magical.Ifrit`, then Merit and TPBonus as applicable. The archive combined its Ifrit magical set with its generic accuracy gear, and its non-accuracy Ifrit role aliased the generic magical set. That supports an optional specialization.

Append sparse `pet_midcast.Magical.Ifrit.Accuracy` after the eligible magical overlays. Its fallback is the entire existing chain with the Ifrit and TP/merit layers applied where eligible. With the new set absent, gear selection stays the same even if no generic Accuracy set exists. Flaming Crush stays in the Hybrid route. Other avatars, wards and ImpactDebuff keep their existing paths.

The survey also calls out TP plus accuracy. Treat `pet_midcast.Magical.TPBonus.Accuracy` and `pet_midcast.Physical.TPBonus.Accuracy` as follow-up optional layers for the current magical or physical TPBonus route, only at pet midcast for a valid pet when that Rage route qualifies and Pact is Accuracy. Reuse the existing valid pet TP and configured merit/Rage limits. Put each immediately after its TPBonus layer and before Ifrit Accuracy if both are eligible. Verify the pact classification before moving archived gear. In particular the runtime currently derives the non-magical TP route from its magical name check, so test hybrid exclusions explicitly before adding an accuracy layer to the physical branch.

**Runtime tests.** Compare Ifrit Meteor Strike and Conflag Strike in Normal and Accuracy, with and without the new set and the generic Accuracy variant. Use another avatar and Flaming Crush as negative controls. Exercise TP at the configured limit, above it and unavailable. Let the new layer overlap one TP or Ifrit slot and omit a second slot. Test interrupted and successful pet aftercast during Conduit Hold, pet dismissal and master precast.

## 3. TP-bonus healing ward

The archived allowlist contains Healing Ruby and a misspelled Healing Ruby II. Its healing branch appears before the TP ward branch, so the archive establishes the intended gear role and leaves the actual trigger and cutoff unproven. The archived TP set adds skill and TP-bonus gear. Today SMN uses `pet_midcast.Ward.Healing` if defined, with `pet_midcast.Ward` as its fallback. Hostile wards use `Ward.Debuff` where defined. The existing Rage TP thresholds apply to Rage.

Subject to open question 1, add sparse `pet_midcast.Ward.TPBonus` for a valid Carbuncle at `pet_midcast` on friendly-target `BloodPactWard`, with exact English name Healing Ruby or Healing Ruby II. Require target type `SELF` or `PLAYER` from the accepted healing Ward action. Leave unknown and other target types on the existing healing route. The proposed first trigger has no separate pet TP cutoff and no mode, weather, day or buff gate. It applies only if the player has authored the layer. The chain is `pet_midcast.Ward.Healing` if present, otherwise `pet_midcast.Ward`, then the new TP layer. Missing that layer gives today's healing gear. Whispering Wind, Spring Water, debuffs, Wind's Blessing and pre-action recast keep their current routes.

**Runtime tests.** Verify the two canonical names, a non-Carbuncle pet, wrong and missing target type, both a friendly self target and an ally, and exact phase/type checks. Cover missing healing base, missing TP set, omitted legs or body, explicit empty, unknown and high TP under the proposed trigger, Wind's Blessing and hostile wards including Mewing Lullaby. Verify that Conduit still controls precast and capture independently.

## 4. Master engaged with perpetuation gear

Today the engaged master uses the ordinary engaged route and the selected Engaged variant. Pet combat gear at `idle.Avatar.Engaged` triggers when the master is idle and the avatar is engaged. The archived `engaged` and `engaged.Perp` both start from avatar perpetuation gear. The latter aliases the same table as the idle perpetuation overlays. The old melee customization specifically checks Perp mode plus pet engaged for Avatar Haste. The shared name and weather subtables establish how the archived gear was stored. Their use in the melee resolver remains unverified. A separate engaged route would let players author these slots for combat.

Subject to open question 2, add an independent `EngagedPerpetuation=Off|On` mode with Off as default. Require an engaged master and valid recognized avatar or the named spirits above. Maintain the current selection of the ordinary engaged base and its Accuracy or Defensive variants. Apply the following sparse overlays in order before the existing final status layers.

| Path | Additional condition |
| --- | --- |
| `engaged.Perpetuation` | Any eligible pet under the opt-in mode. This is the candidate for the archived master `engaged` / `engaged.Perp` role. |
| `engaged.Perpetuation.AvatarEngaged` | An avatar also reports Engaged or status 1. This is an optional pet-combat overlay associated with the old Avatar Haste role. |
| `engaged.Perpetuation.Weather` | The avatar's or named spirit's element matches effective weather. Use the resource element for the exact name, including Air Spirit (wind), Fire Spirit (fire) and Light Spirit (light). |
| `engaged.Perpetuation.<Pet>` | An exact match for Cait Sith, Carbuncle, Air Spirit, Fire Spirit or Light Spirit. |

No matching-day change or Favor buff requirement is proposed for these engaged layers. Use existing weapon and defense locks and review armor/accessory slots when carrying gear over. The shorter layers supply omitted slots in the order shown. Idle paths keep their own triggers and a missing engaged set falls back to current engaged gear, including while the opt-in is on.

**Runtime tests.** Cross master Idle/Engaged with avatar Idle/Engaged, valid/absent pet and the opt-in On/Off. Distinguish weather and named-slot precedence, storm wear-off, day-only matches, the three named spirits and an unrelated pet. Exercise turning the mode off, release and resummon, status refresh after an action, and a defense or weapon lock with a held pact. For weather, verify re-evaluation on an eligible restore and verify any eventual weather-driven refresh follows the existing action-busy deferral. Check the same events with all new sets absent.

## Open questions for the owner

1. **NOVA-20261129-03.** Should the two Carbuncle heals use the authored TP layer on every eligible cast, should the TP rule wait for verified cutoff evidence, or should the existing healing route stay as it is?
2. **NOVA-20261129-04.** Should the master get the independent opt-in engaged perpetuation mode, or should this pass cover only idle and pact routes?
