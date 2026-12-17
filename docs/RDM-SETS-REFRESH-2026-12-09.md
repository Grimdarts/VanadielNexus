# RDM sets refresh — Someonesmall (2026-12-09)

The owner asked for a full refresh of his RDM sets while he was out, so row 6 can test real sets. Claude rebuilt
`PlayerProfiles\someonesmall\Sets\RDM.lua` around the gear in the 2026-12-09 scan, following the app's RDM gear
guides (Nexus guide sets) and swapping in the closest piece he owns where a guide piece isn't owned.

## Rules used

- **Only gear you own that's in Inventory or a Wardrobe** (so it swaps in the field). Nothing from the Safe,
  Storage or slips. A script checked all 587 piece names and 125 shared-gear links against the scan: 0 problems.
- **Augmented pieces use their exact copy** from `Equipment.lua` (Taeon Phalanx +3, Telchine duration, Psycloth
  Fast Cast, Moonshade, the two Varar Rings...).
- **One new shared entry in `Equipment.lua`:** `ghostfyreCapeDur`, your second Ghostfyre Cape (Enh. Mag. eff.
  dur. +11). No set used it before; now the enhancing-duration sets do. Your other Ghostfyre (Enfeebling/Enhancing
  skill) stays on skill and enfeebling sets.
- **`utility.Kiting` stays empty on purpose.** It is the I17 bug; we need the empty set to re-check the fix.
  Carmine Cuisses +1 goes there after.

## What changed

**New sets (16):** base **Enfeebling** (row 6 check 2 needs it), **StatusRemoval** (row 6 check 3), Saboteur,
Stymie, Sleep duration, Composure on others (full Lethargy), Spikes, Regen, Bar-element, Dark, Drain, Aspir,
Dispelga, Quick Magic (Impatiens).

**Filled sets that were empty (12):** Refresh idle (Jhakri Robe +2), Latent Refresh idle (Fucho-no-Obi),
Recovery idle, Capacity Points (Mecisto. Mantle), Cursna received and Doom (Saida Ring + Purity Ring), Treasure
Hunter (Volte Bracers + Chaac Belt), light-day Cure (Twilight Cape), Cure and Enhancing fast cast, Dispelga fast
cast (Daybreak), Requiescat, WS Accuracy and Savage Blade Accuracy (Varar Rings).

**Rebuilt around your newer gear (the big ones):**

| Set | Main change |
|---|---|
| Enfeebling Accuracy / Skill / MND / INT / Duration / Immunobreak | Jhakri out; Lethargy Sayon/Ganth./Fuseau +2, Atrophy Chapeau and Tabard +3, Vitiation Boots +3, Ghostfyre, Luminary Sash. Duration keeps Viti. Chapeau +3 (your copy has the Enfeebling duration augment) and Kishar Ring; Immunobreak keeps Chironic Hose and your Vitiation Boots +3 (Immunobreak augment) |
| Enhancing (self, others, duration layer), Refresh | Atrophy Gloves +2, Leth. Houseaux +2 (duration +35%), Lethargy Earring, the duration Ghostfyre; Refresh adds Atrophy Tabard +3 and Leth. Fuseau +2 (Refresh potency) |
| Enhancing skill, Gain, Phalanx, Stoneskin, Aquaveil | Leth. Houseaux +2 and Atrophy Tights +2 for skill; Phalanx now has all four Taeon Phalanx +3 pieces (Taeon Tights replaces Chironic Hose) |
| Fast Cast | Atrophy Chapeau +3 (FC 16%), Lethargy Earring (7%), Leyline Gloves, Psycloth Lappas (FC +7), Amalric Nails +1: about 76% from gear |
| Nuking and Magic Burst | Jhakri out; Lethargy +2 pieces, Vitiation Boots +3, Toro Cape, Eschan Stone; Burst keeps Mizu., Amalric Gages, Mujin Band, Jhakri feet and adds Atrophy Chapeau +3 (Burst +10) |
| Idle / Defensive idle | Lethargy Sayon +2 (Refresh +3, DT -13%) replaces Nyame Mail; Solemnity Cape; Defensive adds Murky Ring and Flume Belt +1 |
| TP / Accuracy / DW | TP: Sherida, Ilabrat, Windbuffet, Battlecast Gaiters, Ginsen. Accuracy: Lethargy +2 set and both Varar Rings. DW layer (you're /NIN): Eabani, Reiki Yotai, Carmine Cuisses +1, Taeon Boots, about 21 Dual Wield |
| Weapon skills | Leth. Houseaux +2 (WSD +8%) on every WS; Moonshade moved to the right ear on TP-scaling WS so the Max-TP swap works; Max-TP ear is now Regal Earring. Sanguine/Seraph Blade use the Lethargy legs and feet |
| Cure, Cursna, SIRD | Cure: Lethargy body/hands for MND and DT, Atrophy Tights +2. Cursna: Gende. Galosh. +1, Sirona's Ring. SIRD: Culminus and Carmine Cuisses +1 |

**Emptied:** the Orpheus overlay held Austerity Belt +1 (a placeholder from the 2.3.0 test). You don't own an
Orpheus Sash, and Austerity Belt would lower your nukes, so it's empty now.

**Left empty (19):** Kiting (I17), Sublimation, Sleep wake-up, Weakness, the six Aftermath sets (no mythic or
empyrean weapon), Hachirin and Lugra overlays, Elemental, Storm and Magic Accuracy fast cast, Impact (needs a
careful test with Twilight Cloak first), Chant du Cygne (needs a weapon you don't have).

## Checked

- The app's own reader loads the file through the framework: **91 sets, 0 warnings**.
- A dry run in the framework's test host with your real sets: Paralyze II in Duration mode fills every slot
  from the new base set with Kishar Ring on top, Paralyna and Erase use StatusRemoval only (no Enhancing duration
  layer), Haste on yourself or others gets Telchine and Lethargy duration gear, Phalanx wears all four Taeon pieces.
- Not checked yet: in game. `//gs reload` loads it.

## Biggest upgrades you don't own yet (from the guide)

Sucellos's Capes (the guide uses one on almost every set), Lethargy +3, Snotra Earring, Obstinate Sash, Regal
Cuffs, Chirich Ring +1, Malignance Boots, Amar Cluster, Crepuscular Earring, Mimir Earring, Embla Sash.

## Undo

The whole profile before this change is in `%USERPROFILE%\Games\FFXI-Backups\rdm-full-refresh-before-2026-12-09`
(with a hash list), plus the app-style copies `.backups\RDM.20261209T161757Z.lua` and
`.backups\Equipment.20261209T161757Z.lua` in the profile.

## Added later 2026-12-09: Dual Wield tier sets (owner asked, for field check DW tiers)

Backup: `%USERPROFILE%\Games\FFXI-Backups\rdm-before-dw-tiers-2026-12-09\RDM.lua`. These layer over `engaged.DW` (Eabani, Reiki Yotai, Carmine Cuisses +1: DW 17) when `DWTier = Auto` picks a tier.

- `engaged.DW.DWCap`: Suppanomimi (ear2): DW 22, all the Dual Wield gear RDM can wear.
- `engaged.DW.DW35`: Suppanomimi in ear1 over Eabani (ear2 back to Telos): DW 18.
- First version put Adhemar Jacket +1 in DWCap/DW35; RDM can't wear it, and the framework refused the file in game (`not eligible for this job`). The app's reader passed it (I21).
- `engaged.DW.DW15`: Sherida Earring (ear1, over Eabani): DW 13.

DW0 and DW30 left undeclared (DW30 falls back to plain `engaged.DW`). Reader: OK, no diagnostics. Note: `engaged.DW` feet are Taeon Boots with Phalanx +3, not Dual Wield; worth a look later.
