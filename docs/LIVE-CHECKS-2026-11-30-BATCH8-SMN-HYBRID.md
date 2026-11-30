# Live checks: SMN hybrid pacts in framework 1.2.12 (relay batch 8)

Framework 1.2.12 keeps Burning Strike and Flaming Crush on your Hybrid gear at every pet TP. Before, low pet TP
could pull in your Physical TP Bonus gear for them. Other pacts keep their TP Bonus gear as before.
(Your choice on NOVA-20261129-05, option 1.)

**Before you start:** update the framework from the test app (Settings → GearSwap framework) to 1.2.12 and
`//gs reload`. In a test SMN profile, pick clearly different pieces you own for Hybrid, Flaming Crush, Physical TP
Bonus and Magical TP Bonus. Put the Hybrid piece and the Physical TP Bonus piece in the **same slot**, so you can
tell which one wins. `//gs showswaps` shows what the avatar action equips. Keep pet TP low (inside the TP Bonus
threshold) unless a step says otherwise.

| # | Do | Expect | OK? |
|---|---|---|---|
| 1 | Summon Ifrit. Use Burning Strike at low TP in Pact Normal, then in Pact Accuracy. | The Hybrid piece is in the shared slot both times (not the Physical TP Bonus piece). | |
| 2 | Use Flaming Crush at low TP in Pact Normal and Accuracy. If you can, repeat above the TP Bonus threshold. | Hybrid gear plus your Flaming Crush piece in its slot, at both TP ranges. | |
| 3 | Summon Garuda. Use Predator Claws below and then above the Physical TP Bonus threshold. | Below: the Physical TP Bonus piece. Above: your regular Physical piece. (Unchanged from before.) | |
| 4 | Summon Ifrit. Use Conflag Strike below and above its Magical TP Bonus threshold. Try Pact Accuracy if you made the Ifrit Accuracy set. | Low TP: the Magical TP Bonus piece. In Accuracy, the Ifrit Accuracy piece still wins any shared slot. | |
