# Live checks: SMN sets in framework 1.2.10 (relay batch 5)

Framework 1.2.8 to 1.2.10 add three kinds of optional SMN sets. None of them change your gear until you make the
set (and, for the engaged ones, turn the switch on).

**Before you start:** update the framework from the test app (Settings → GearSwap framework) to 1.2.10 and
`//gs reload`. For each check, use one easy-to-spot piece you own in one or two slots, so you can see which set
won. Run `//gs showswaps` if you want to watch the swaps in chat.

| # | Do | Expect | OK? |
|---|---|---|---|
| 1 | Sets page → SMN → **New set…**. Look under Idle → Perpetuation. Make an Ifrit set with just one slot. | Ifrit, Shiva, Garuda, Titan, Ramuh, Leviathan and Fenrir are listed (except any you already made). The Ifrit set saves with only that one slot. | |
| 2 | Stand idle in Idle Normal, summon Ifrit, then send it to fight. Try on Firesday or in fire weather too. Turn Favor on, then release Ifrit. | Ifrit's slot wins over the avatar-fighting, Day and Weather sets in that slot. A Favor set you made still wins its slot. Slots you left out come from the sets before it. Releasing Ifrit puts your normal idle gear back. | |
| 3 | Make a set at Pet midcast → Magical → Ifrit → Accuracy with one slot. With Ifrit out, use Meteor Strike and Conflag Strike in Pact Normal, then in Pact Accuracy. Then try Flaming Crush, and another avatar's magic pact. | In Normal, your usual pact gear. In Accuracy, Ifrit's two magic pacts also wear the new slot. Flaming Crush keeps its usual Hybrid gear, and other avatars don't use the Ifrit set. The pact cast itself (before the avatar acts) still uses your usual recast gear. | |
| 4 | With Ifrit in Pact Accuracy and Astral Conduit up, set Conduit to Hold and land a magic pact. Release Ifrit afterwards. | No recast swap while Conduit is up. The pact gear stays on, including the new accuracy slot. Releasing Ifrit lets go of the hold. | |
| 5 | Find the Engaged → Perpetuation sets in New set…. Make a base set, an AvatarEngaged set, a Weather set and a Carbuncle set, each with a different piece. Summon Carbuncle and engage. First leave the switch off, then type `//gs c ps mode EngagedPerpetuation On`. Send Carbuncle to fight, and try light weather too. | Off: your normal engaged gear. On: the base set's slots go on. AvatarEngaged only goes on while Carbuncle fights. Weather goes on before the Carbuncle set, so Carbuncle wins a shared slot. Slots you left out keep your engaged gear. | |
| 6 | With the switch on, summon a Light, Fire or Air Spirit, make a set for it, and engage. Let the weather end, then cast something. Last, release the pet or turn the switch Off. | The spirit uses its own set and the Weather set, but never AvatarEngaged. After the weather ends, the next cast puts on gear for the new weather. Releasing the pet or turning the switch off puts your normal engaged gear back. | |

Notes for Claude, if something fails: Ifrit accuracy is applied last in `jobs/SMN.lua` `action_overlays`, and
engaged perpetuation is in `status_overlays`. Weather is checked again whenever gear goes back after an action;
no separate weather event watches it.
