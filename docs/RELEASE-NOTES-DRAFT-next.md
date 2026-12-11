# Vana'diel Nexus (next update) — draft

2.8.0 shipped 2026-12-11; its notes are in `docs/archive/RELEASE-NOTES-2.8.0.md`.

## GearSwap framework 1.2.32

- **Teleports on cooldown pick the next one.** If your Warp Ring is on cooldown, Ctrl+W tells you how long is
  left and uses a Warp Cudgel instead, or an Instant Warp scroll if you have no Cudgel. If a Dim. Ring is on
  cooldown, its key uses one of your other Dim. Rings, since all three get you to Reisenjima. When nothing is
  ready you get one line with every wait, instead of a "timed out" message 30 seconds later.
