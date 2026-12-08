# Live checks: S11 JSE & PREMA read from the game (2026-12-08)

Plan: `docs/S11-JSE-FROM-GAME-PLAN.md`. Weapons follow your answer to CLAUDE-20261208-01 ("Owned + Add weapon").
Test app: `C:\Users\Jason\Games\VN-app\VanadielNexus.exe`, logged in on Someonesmall, after a fresh `//vn scan`.
One check at a time; say pass or what you saw.

| # | Do this | You should see | Result |
|---|---|---|---|
| 1 | **JSE & PREMA** → **JSE armor** → **RDM** | 15 rows: Atrophy, Vitiation, Lethargy, each Head/Body/Hands/Legs/Feet. Tiers match your gear (on the 12-08 scan: Atrophy Chapeau +3, Tights and Boots NQ, Tabard and Gloves None; all Vitiation +3; all Lethargy +2). The line above the table says "Tiers come from Someonesmall's last inventory scan." | |
| 2 | Same list, look at **Where** | The bag each piece is in (Wardrobe 3, Wardrobe 7...) | |
| 3 | A piece you don't have at all | Tier says **None**, Where is empty | |
| 4 | Pick any other job, e.g. GEO | All 15 of its pieces listed, with no typing needed | |
| 5 | Select a row → **Edit** | A **Notes for …** window with **Next step** and **Materials needed**. Change **Next step** and click **Save**. The text shows in the list | |
| 6 | Your old notes (e.g. RDM, BLU, SMN rows you typed before) | The Next step text you typed is still there, on the right piece | |
| 7 | Move a JSE piece to another bag in game, `//vn scan` | Where (and Tier, if you upgraded) changes by itself | |
| 8 | **Weapons** tab → **All jobs** | Nirvana, Tizona, Lionheart and Epeolatry show **Owned**, with your notes. Weapons you typed but don't have in this scan (Chango, Burtgang, Laphria...) say **Not owned** with your notes kept | |
| 9 | **Weapons** → **SMN** → **Add weapon** | A list of only the weapons SMN can use (Relic first, Prime last). Pick one, fill in **Next step**, and click **Save**. It appears as **Not owned** with your note | |
| 10 | Select the weapon you added in check 9 and click **Remove**. Then select an owned weapon with saved notes and click **Remove** | **Remove from tracker** asks before removing the unowned weapon. For the owned weapon it asks to clear your notes, and the weapon stays | |
