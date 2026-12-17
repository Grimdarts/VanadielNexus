# Live checks: S11 JSE & PREMA read from the game (2026-12-08)

Plan: `docs/S11-JSE-FROM-GAME-PLAN.md`. Weapons follow your answer to CLAUDE-20261208-01 ("Owned + Add weapon").
Test app: `%USERPROFILE%\Games\VN-app\VanadielNexus.exe`, logged in on Someonesmall, after a fresh `//vn scan`.
One check at a time; say pass or what you saw.

| # | Do this | You should see | Result |
|---|---|---|---|
| 1 | **JSE & PREMA** → **JSE armor** → **RDM** | 15 rows: Atrophy, Vitiation, Lethargy, each Head/Body/Hands/Legs/Feet. Tiers match your gear (on the 12-08 scan: Atrophy Chapeau +3, Tights and Boots NQ, Tabard and Gloves None; all Vitiation +3; all Lethargy +2). The line above the table says "Tiers come from Someonesmall's last inventory scan." | **Pass** (2026-12-09): 15 rows, today's tiers (Tabard +3, Gloves/Tights/Boots +2, Vitiation +3, Lethargy +2), line shown. Seen: I7 columns cut at 130%, I8 summary cards' Next |
| 2 | Same list, look at **Where** | The bag each piece is in (Wardrobe 3, Wardrobe 7...) | **Pass** (2026-12-09): every row shows its Wardrobe |
| 3 | A piece you don't have at all | Tier says **None**, Where is empty | **Pass** (2026-12-09): on GEO (0 owned), every piece None with Where empty |
| 4 | Pick any other job, e.g. GEO | All 15 of its pieces listed, with no typing needed | **Pass** (2026-12-09): GEO, 15 rows |
| 5 | Select a row → **Edit** | A **Notes for …** window with **Next step** and **Materials needed**. Change **Next step** and click **Save**. The text shows in the list | **Pass** (2026-12-09): GEO Geomancy Mitaines, note shows in the list and the Upgrade guide panel. Seen: I9 |
| 6 | Your old notes (e.g. RDM, BLU, SMN rows you typed before) | The Next step text you typed is still there, on the right piece | **Pass** (2026-12-09): RDM notes on Atrophy Tabard, Vitiation Chapeau and Lethargy Fuseau (the only ones the owner typed) |
| 7 | Move a JSE piece to another bag in game, `//vn scan` | Where (and Tier, if you upgraded) changes by itself | **Pass** (2026-12-09): Atrophy Gloves +2 moved Wardrobe 5 to Inventory; Where updated after //vn scan |
| 8 | **Weapons** tab → **All jobs** | Nirvana, Tizona, Lionheart and Epeolatry show **Owned**, with your notes. Weapons you typed but don't have in this scan (Chango, Burtgang, Laphria...) say **Not owned** with your notes kept | **Pass** (2026-12-09). Seen: Ukonvasara and Death Penalty are test records in the live tracker (I10); I7 columns |
| 9 | **Weapons** → **SMN** → **Add weapon** | A list of only the weapons SMN can use (Relic first, Prime last). Pick one, fill in **Next step**, and click **Save**. It appears as **Not owned** with your note | **Pass** (2026-12-09): Opashoro (Prime) added, Not owned, note shown |
| 10 | Select the weapon you added in check 9 and click **Remove**. Then select an owned weapon with saved notes and click **Remove** | **Remove from tracker** asks before removing the unowned weapon. For the owned weapon it asks to clear your notes, and the weapon stays | **Pass** (2026-12-09): Opashoro asked and removed; Nirvana asked to clear notes, stays as Owned · Item level 119. Add weapon list: Claustrum (Relic) first, SMN-only |
