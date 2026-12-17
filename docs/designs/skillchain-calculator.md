# Skillchain Calculator (idea, not yet scheduled)

Captured 2026-11-15 from the owner. Status: **idea, needs a design talk before any build.** Target: one of the patches after the current next cycle.

## The idea in one line

Pick the weapon each party member will skillchain with, pick how many steps you want, and the app lists the skillchains you can make, who weaponskills in which order, and what each step makes.

## How a player would use it

1. **Party rows.** Add 2 to 6 members. For each, choose a job (optional) and a weapon type (Sword, Great Axe, Katana and so on). Later we could fill this from the player's own gear or let them pick a specific weapon (relic, mythic, empyrean, aeonic) so its special weaponskill counts.
2. **Steps.** Choose how long a chain: 2-step (open + close), 3-step, 4-step and up.
3. **Optional goal.** "I want Light" / "I want Darkness" / "I want something that bursts Fire", or leave it open to see everything.
4. **Results.** A list of working chains, for example:
   - Step 1: Member A, Savage Blade (opens)
   - Step 2: Member B, Tachi: Kasha (makes Fusion)
   - Step 3: Member A, Savage Blade (makes Light)
   - Shows the element(s) a magic burst would need at each step.

## What it needs underneath

- **Weaponskill data:** every weaponskill, the weapon type it belongs to, its skillchain properties in order, and any weapon/job/quest it needs. Source to verify against: BG-Wiki.
- **The skillchain rules:** which property pairs make which chain (level 1, 2, 3, and level 4 Radiance/Umbra), and that the order of a weaponskill's properties matters. We check these against BG-Wiki when we build, not from memory.
- **Solver:** tries every order of party members and weaponskills for the chosen number of steps and keeps the chains that never break. Small enough to brute-force for a 6-person party.

## Questions to settle in the design talk

- Weapon type only, or pick specific weapons (so relic/mythic/empyrean/aeonic weaponskills appear)?
- Can the same person go twice (like the example above), or should each step be a different person?
- Rank results how? Highest level reached, fewest people needed, ends on a chosen element?
- Should it know about timing (the window to land the next weaponskill) or just the order?
- Read party members/weapons from the game via the addon, or manual entry only for v1?
- Where it lives in the app: its own tab, or inside an existing screen?

## Not doing yet

No code, no data scraping, no schedule until the owner and Claude talk it through.
