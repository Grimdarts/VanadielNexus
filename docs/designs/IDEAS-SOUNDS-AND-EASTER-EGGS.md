# Idea parking lot: sounds and Easter eggs (after 2.3.0)

Raised by the owner on 2026-11-24. Nothing decided yet. The owner is thinking it over.

## Where it came from

The owner loved the player guide line "Remove deletes it without the celebration" (Wishlist, Got it!). It made him
think of the classic Final Fantasy victory fanfare, and of adding more playful touches like that to the app.

## Sounds

- The real victory fanfare is Square Enix's music. The repo is public and the app ships to every player, so it
  can't be bundled, not even a few notes.
- Option 1 (Claude's recommendation): original short jingles made for Nexus, such as a "Got it!" fanfare, a
  chime when a set saves, or a blip for the Setup badge. Classic RPG feel, no copied tune.
- Option 2: a setting where the player picks their own sound file for each event. A player can use any sound
  they like on their own PC. Nothing is shipped.
- Either way: a Sounds on/off switch and a volume setting, quiet by default (the app runs beside the game). It
  needs Qt's sound module in the exe; check the exe size and run the frozen check.

## Easter eggs

The owner may have his own ideas. Claude's suggestions:

- The Konami code on the Gear page: a chocobo runs across the window.
- Click the logo seven times: the status line speaks moogle for a minute ("..., kupo!").
- A rare "Obtained!" with a sparkle instead of "Got it!".
- Something on the Vana'diel clock, such as a message at Vana'diel midnight on certain days.

## The owner, 2026-11-29

- Yes to Easter eggs and sounds, but **only after the app is polished** (the window-by-window polish pass
  comes first).
- Asked whether the app could download the victory fanfare into a sound folder instead of shipping it. Claude's
  answer: no, that doesn't get around it. Whoever hosts the file is still sharing Square Enix's music, and an
  app that fetches it on purpose is helping that along, so it could get the repo taken down. What does work is
  option 2 above: a "Use my own sound" picker per event. Nexus ships original jingles by default and downloads
  nothing, and a player who has a copy of a sound on their own PC can choose it. (Not legal advice.)

## Next step

When the owner is ready: he lists his Easter egg ideas and picks option 1, 2 or both for sounds, then Claude writes
a short plan.
