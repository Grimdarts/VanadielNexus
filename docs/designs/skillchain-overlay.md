# Skillchain overlay, overlay themes and target bar (Phase 1)

Design talk between the owner and Claude, 2026-12-12. **Status: decided by the owner 2026-12-12; nothing built yet.** Builds start
after 2.9.0 ships. Part of Phase 1 of `docs/ADDONS-INTO-NEXUS-PLAN.md`. Mock-up pictures:
`Games/Archive/Screenshots/Skillchain-Overlay-2026-12-12/` (outside the repo).

Already decided before this talk: the overlay follows the **whole party's** skillchains; every addon
replacement has an on/off switch in Settings and is **off by default**; overlays are polished, clean and
themeable; the enemy target bar is built in Phase 1 next to the skillchain overlay (debuff timers stay in
Phase 5); everything lives in the one Nexus overlay addon with a Settings switch and a Layout box each.

## 1. What the skillchain overlay shows (decided)

- **Which mob:** whatever is open on your target, else your battle target, whoever started the chain.
  Fades out when the window closes.
- **Title row:** SKILLCHAIN and a coloured phase pill with seconds: **WAIT** (red, until the next weapon skill
  can land), **GO!** (green, window open), **BURST** (blue, chain can't go further or burst-only time).
- **Time left:** the pill's number **and** a thin bar under the title that drains in the phase colour.
- **The chain:** name in its colour, level pill (Lv.1-4), step, and who made it with what
  ("Dawn · Savage Blade (after Night · Last Stand)"). An opener shows its properties instead.
- **Burst row:** the burst elements as coloured pills in game colours. **Light is white**, Lightning purple,
  Dark deep violet.
- **Close with / Keep going:** every party member who can carry the chain on: name, weapon skill, what it
  makes and its level, their TP and a ready light (dim when under 1000 TP). Your own Nexus characters are
  exact (weapons and weapon skills from Nexus); other players come from the Skillchains page's saved party.
- **Timing numbers:** start from about 3 s WAIT, then a window that shrinks by about 1 s per step, plus a short
  burst-only grace after a closed chain. Checked against BG-Wiki at build time and tuned in game.
- **Sounds:** two optional sounds (GO! opens, BURST opens), **off by default**, our own sound files.
- **Burst look** (one Settings switch): on mage jobs (BLM, SCH, GEO, RDM, SMN, BLU, WHM) the box refocuses
  on bursting: the burst row moves to the top and gets bigger, and an **element aura** glows from behind
  the window:
  - One light source behind the **centre** of the window, shining out evenly all round (not from the corners).
  - 1 element: all the way round. 2 elements: **top and bottom**. 4 elements (Light, Darkness): **quarters**,
    each element owning one corner (top left, top right, bottom right, bottom left in the game's element order).
  - The parts **touch**, with no gaps; each part carries its element's picture (flames, ice, wind, rock,
    lightning, water, white light, dark smoke) and moves gently (a Settings box turns the motion off).
  - Windower can't blur live, so the aura is pre-drawn picture frames the overlay cycles. Our own art: the
    builder draws it and the owner approves from pictures before anything goes in game.

## 2. The Skillchains page and the overlay (decided)

Plan in the app, see it live in game. One party setup serves both.

- **The party follows the game** while you're logged in (joins and leaves update it); members can still be
  added by hand to plan offline.
- **Built from what you own:** for your own characters the page knows every weapon you own (from the bag
  scans, not only what's equipped) and which weapon skills each gives from your skill levels; quest and
  merit weapon skills are confirmed once. Other players' weapons are entered once and saved by name. A friend
  who runs Nexus can share their own weapon list instead.
- **Use in game:** each route the page finds can be sent to the overlay as a **plan strip** (optional):
  done steps ticked, whose turn is next. Without a plan, the overlay shows the live Close with list.
- **Off plan:** if someone uses a different weapon skill, the strip says "Off plan", then waits for the
  plan's opener again. The live Close with list keeps working.
- **Works with the app closed:** the addon keeps its own copy of the party data and the current plan; TP
  always comes live from the game.
- **Sharing a plan with the group (vote):**
  - Anyone builds a plan and presses **Share with party**.
  - Between PCs it travels as short **party chat lines** (plan and votes). Nexus hides these lines from the
    chat log and shows them on the overlay; players without Nexus see one short readable line.
    Between characters on the same PC, Nexus uses its own link.
  - Everyone **with a step in the plan** votes **Accept / Decline** on their overlay; a player without Nexus
    votes by typing a short reply in party ("ok" / "no"), which Nexus reads.
  - Any Decline drops the plan ("Declined by <name>") so a new one can be made. **No answer within 30 s
    counts as Accept.** Once accepted, the plan is set for everyone and waits for the opener.
  - Only lines from names on a trusted list in Settings can start a vote.
- **Later, not Phase 1:** a chain log on the page (what the party made this fight); handing an agreed plan to
  an automation addon that fires the weapon skills and bursts (lives outside this repo).

## 3. Overlay themes (decided)

- **Nine themes, our own:** Nexus (default, matches the app), Vana'diel (navy and gold), Gunmetal, Crimson,
  Emerald, Amethyst, Midnight, Parchment (light) and Frost (light).
- **What a theme changes:** panel colour and how see-through it is, edge, header strip, text colours and text
  outline. Element and skillchain colours stay the game's in every theme; light themes use a deeper shade of
  them for text so it stays readable.
- **One theme for every overlay**, with an optional different theme for any single overlay.
- **Where:** an **Overlay look** section on Settings with a picture of each theme, a text size slider and a
  see-through slider. Changes show in game straight away.
- **G13 overlay:** the app also writes the theme into the GearSwap framework's settings; the G13 overlay picks
  it up on the next GearSwap reload (the app can send it). The G13 overlay is rebuilt in the same look (rounded
  panel, header strip), not only recoloured.
- All shapes (rounded corners, pills, bars) are our own pictures, made by a script in this repo.

## 4. Enemy target bar (decided)

Kept from the old target bar addons: name in claim colour, level from a quiet /check (kept out of chat; on by
default, Settings box to turn it off) and from widescan, the mob's ID, HP bar with a fading trail turning
yellow then red, who the mob is after with their HP, the cast / readying bar, and buff and debuff **icons**.
The icons are the game's own pictures, read from the player's FFXI install the first time (never shipped in
this repo). Known fixes carried over: party pets are not enemies; damaging job abilities (Shield Bash, Jumps)
are not read as weapon skills; sleep comes off when the mob takes damage; effects with no known length clear
after a few minutes.

Changes: themed like every Nexus overlay; Settings and Layout replace typed commands; no skillchain line (it
has its own overlay). **No debuff timers in Phase 1** (icons only): exact timers that count Saboteur, merits
and gear come in Phase 5, so the bar never shows a wrong number. Nothing extra for now; adjust after it runs.

## 5. Swapping from the old addons with no gap (decided)

1. Nexus's versions arrive **off**. Switched on, they can run beside the old ones for a side-by-side check.
2. **Automatic hand-off:** while a Nexus overlay is on, the Nexus addon tells other addons (a general
   Windower message, no addon named) that Nexus is drawing the skillchain box or the target bar. An addon that
   listens can hide its own copy and bring it back when the Nexus one is switched off.
3. Other addons' own copies are only retired once **every player in the group** uses the Nexus versions.
4. **Clean screen key:** one key hides every Nexus overlay (and asks listening addons to hide theirs).
5. The **Addons** page marks Skillchains and EnemyHUD "Nexus does this now" and offers to stop starting them
   with the game. Their files are never removed.

## 6. Slices, in order

Each slice is tested in game before the next; releases at most every day or two.

| # | Slice | Test |
|---|---|---|
| 1 | **Theme system + target bar:** shared panel pieces, Overlay look on Settings (9 themes, text size, see-through, live preview), the on/off switch and Layout box, clean screen key, Addons page line | Town: switch, themes, drag. Field: mobs, casts, debuff icons |
| 2 | **Skillchain overlay, live:** whole party, WAIT / GO! / BURST with the bar, chain and level, burst pills, Close with for your own Nexus characters; the hand-off message | Field with your second character or trusts |
| 3 | **Party from the Skillchains page:** follows the game, owned weapons and skill levels, others saved by name; Close with covers everyone | Party with a friend |
| 4 | **Plans in game:** Use in game, plan strip, Off plan | Two characters |
| 5 | **Burst look:** aura art (pictures approved first), gentle movement, optional sounds | Mage job, field |
| 6 | **Share with party + vote** over party chat, trusted names, 30 s silence = Accept | With friends running Nexus |
| 7 | **G13 overlay in the new look** (GearSwap side; can run alongside 2-6) | Any job with the G13 |
| 8 | **Swap:** turn Skillchains and EnemyHUD off from the Addons page, play a few sessions, release | Normal play |

Later, not Phase 1: chain log on the page; handing an agreed plan to an automation addon (outside this repo).

## 7. Later choices, answered (owner, 2026-12-12)

From decision CLAUDE-20261212-02 (now resolved):

1. **Element aura art (slice 5):** yes. Pictures go to the owner for approval before anything goes in game.
   **2026-12-13, first pictures:** the player chooses between all three looks: **Astral Halo** (element shapes),
   **Crystal Lattice** (crystal frame) and **Ember Veil** (soft glow, the light one). The owner
   approved the round 2 art with four fixes (Water, Fire's cut-off tips, Light on snow, Parchment button text).
   He approved
   the fixed set (round 3) as final the same day. Nova builds it on `nova/burst-look`. Overlays must stay as light as possible so they
   don't slow down people running several characters on one PC.
2. **Target bar extras:** none for now. Ideas (the party's target when you have none, a second character's
   target, a thicker HP bar) come back after the in-game test of slice 1.
3. **Friends without Nexus (slice 6):** yes, keep the typed `ok` / `no` vote in party chat. Some friends may
   never install Nexus, so that path has to stay first-class, not a stopgap.
4. **Handing an agreed plan to an automation addon:** yes, that's the goal (outside this repo, later).
5. **Chain log (S37):** yes, and widen it: a tracker of what each player used and the damage dealt, not only
   which chains were made.
