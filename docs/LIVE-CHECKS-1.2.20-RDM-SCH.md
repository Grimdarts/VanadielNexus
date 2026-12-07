# Live Checks — Framework 1.2.20 (RDM & SCH)

Quick in-game verification steps after updating `PlayerSystem` to `1.2.20`. Turn on GearSwap showswaps (`//gs showswaps`) or watch your equipped pieces during each cast.

## RDM

1. **Phalanx (self) & Phalanx II (other):** Cast `Phalanx` on yourself (and `Phalanx II` on a trust/party member). Confirm your `midcast.Phalanx` / `midcast.Phalanx.Others` gear equips and is **not** overwritten by `midcast.Enhancing.Duration`.
2. **Stoneskin & Aquaveil:** Cast `Stoneskin` and `Aquaveil`. Confirm each equips its own dedicated set (`midcast.Stoneskin`, `midcast.Aquaveil`) without `midcast.Enhancing.Duration` overwriting slots.
3. **Gain-\*, Enspell, Temper:** Cast `Gain-MND` (or any `Gain-*`), `Enfire II` (or any `En*`), and `Temper II`. Confirm `midcast.Enhancing.Gain` and `midcast.Enhancing.Skill` stay intact without `midcast.Enhancing.Duration` overwriting them.
4. **Duration buffs (Haste II / Flurry II / Refresh III):** Cast `Haste II` (self) and `Flurry II` (other) — confirm `midcast.Enhancing.Duration` still layers onto `midcast.Enhancing` / `midcast.Enhancing.Others`. Cast `Refresh III` — confirm your `midcast.Refresh` set stays intact.

## SCH

5. **Status removal (-na & Erase):** Under Light Arts / Addendum: White, cast a `-na` spell (e.g. `Paralyna` or `Silena`) and `Erase`. Confirm `midcast.StatusRemoval` equips (not `midcast.Cure` or `midcast.Enhancing.Duration`). Cast `Cursna` and `Cure IV` to confirm they still use `midcast.Cursna` and `midcast.Cure`.
6. **Enhancing non-duration sets:** Cast `Regen V`, `Stoneskin`, `Aquaveil`, `Phalanx`, and a Storm (e.g. `Firestorm II`). Confirm `midcast.Enhancing.Duration` does **not** overwrite their specific sets. Cast `Haste` or `Protect V` to confirm `midcast.Enhancing.Duration` still applies to duration buffs.
7. **Grimoire Celerity / Alacrity weather gate (clear or mismatched weather):** With `Alacrity` up in clear weather (or mismatched weather/Storm), cast `Fire V`. Confirm `midcast.Grimoire.Alacrity` does **not** equip.
8. **Grimoire Celerity / Alacrity weather gate (matching Storm/weather):** Put up `Firestorm` (or `Firestorm II`) with `Alacrity` and cast `Fire V` (or `Aurorastorm` + `Celerity` + `Cure IV`). Confirm `midcast.Grimoire.Alacrity` / `midcast.Grimoire.Celerity` **does** equip.
9. **SCH JA precast sanity check:** Use `Sublimation` (and `Enlightenment` / `Tabula Rasa` when convenient). Confirm the corresponding `precast.JA.*` set flashes.
