# Live checks: SMN spirit idle sets in framework 1.2.11 (relay batch 6)

Framework 1.2.11 adds optional idle sets for Air Spirit, Fire Spirit and Light Spirit. They go over your usual
Spirit idle set and only change the slots you put in them.

**Before you start:** update the framework from the test app (Settings → GearSwap framework) to 1.2.11 and
`//gs reload`. Put an easy-to-spot piece in one slot of the generic Spirit set and a different one in the same slot
of each named set. Leave at least one slot only in the generic Spirit set.

| # | Do | Expect | OK? |
|---|---|---|---|
| 1 | Sets page → SMN → **New set…**. Look under Idle → Spirit. Make Air, Fire and Light Spirit sets with one slot each. | All three are listed with those exact names, and each saves with only the slot you picked. | |
| 2 | Idle, summon Air, Fire and Light Spirit one at a time in Idle Normal, then again in Perpetuation. | Each spirit wears its own piece in the shared slot and keeps the generic Spirit piece in the slot its set leaves out. | |
| 3 | Leave one named set empty and summon that spirit. Then summon Dark Spirit, then Carbuncle. | The spirit with no set and Dark Spirit use the generic Spirit gear. Carbuncle uses your usual avatar idle gear. | |
| 4 | Light Spirit out: switch to Idle Defensive, then PetDT, then back to Normal. Release it. Repeat the release in Perpetuation. | Defensive and PetDT use their own idle gear; Normal puts the Light Spirit gear back. Release goes back to normal idle (or your Perpetuation gear in Perpetuation). | |
| 5 | A named spirit out: engage with EngagedPerpetuation Off, then On, then disengage. | Off: normal engaged gear. On: the 1.2.10 engaged perpetuation gear. Disengaging puts the spirit idle gear back. | |
