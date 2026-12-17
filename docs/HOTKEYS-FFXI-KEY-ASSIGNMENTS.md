# Show FFXI key assignments in Nexus Hotkeys

Reported by the owner on 2026-12-12. Target: next Nexus update after the current 2.9.0 test build.

## Problem and minimum fix

Nexus Hotkeys currently lists a small static set of FFXI defaults. Many assignments visible in the game's **Key Assignment** menus are missing. A player can choose a chord in Nexus without seeing the FFXI action it may override.

Show the game's assigned keys under **FFXI Base Game**, including plain movement/camera/cursor keys and modified Shortcut Commands. Use a read-only view for game assignments in the first release. If the active layout or assignments cannot be read, label any reference list by layout and indicate that it may differ from the player's bindings. Preserve the existing client key coverage, including keys outside these two menus.

Compare full chords, including modifiers, in the Hotkeys list and when a player chooses or remaps a bind. Show the underlying FFXI action and any detected overriding bind. An existing override can be deliberate. Keep it visible and require an explicit choice when creating a new one. Blank assignment slots have no chord to reserve.

On the `next/app` baseline reviewed for this report, `vanadiel_nexus/core/hotkeys.py` supplies the static entries through the base-game list and already distinguishes **Overrides FFXI** from other conflicts. Check that the warning also reaches the binding picker before a change is applied.

## Live evidence from the owner

| Input | Observed result |
| --- | --- |
| `J` | Rotates the camera left, like Left Arrow. |
| `Ctrl+J` | Opens Job Abilities. |
| `Alt+J` | Opens Job Abilities. |
| `E` | No visible action. |
| `Ctrl+E` | Uses Echo Drops. |
| `Alt+E` | Opens Equipment. |

The tests establish both modified J chords and the distinct behavior of the three E inputs on the owner's setup. They are sufficient to file the issue. Treat both Ctrl and Alt as candidates when validating each Shortcut Commands assignment. The source of the Echo Drops bind and Equipment's behavior on Ctrl+E without any override still need verification.

## Screenshot transcription

Source: The owner's six screenshots of the two in-game **Key Assignment** menus on 2026-12-12. Overlapping rows are recorded once. The tables describe the captured setup. The Shortcut Commands menu shows a base key without a modifier column.

### Movement/Camera/Cursor, etc. (images 1–3)

| Key shown | Action |
| --- | --- |
| `W` | Move Up |
| `S` | Move Down |
| `A` | Move Left |
| `D` | Move Right |
| `I` | Menu Cursor & Camera Up |
| `K` | Menu Cursor & Camera Down |
| `J` | Menu Cursor & Camera Left |
| `L` | Menu Cursor & Camera Right |
| Blank | Move Camera Up / Down / Left / Right (four rows) |
| `.` | Zoom In |
| `,` | Zoom Out |
| Blank | Menu/Target Cursor Up / Down / Left / Right (four rows) |
| `Y` | Confirm |
| `N` | Cancel |
| `V` | Change View |
| `R` | Autorun |
| `H` | Heal |
| `F` | Select Window |
| `-` | Open Main Menu |
| `Z` | Toggle Walk/Run |
| `]` | Hide/Show Window |
| `[` | Take Screenshot |
| Blank | Turn Right / Turn Left (two rows) |

### Shortcut Commands (images 4–6)

| Key shown | Action |
| --- | --- |
| `A` | Attack |
| `I` | Items |
| `M` | Magic |
| `J` | Abilities |
| `W` | Weapon Skills |
| `B` | Pet Commands |
| `Y` | Confirm |
| `N` | Cancel |
| `-` | Open Main Menu |
| `F` | Select Window |
| `]` | Hide/Show Window |
| `[` | Take Screenshot |
| `Z` | Toggle Walk/Run |
| `.` | Zoom In |
| `,` | Zoom Out |
| Blank | Ranged Attack |
| Blank | Call For Help |
| `E` | Equipment |
| `V` | Change View |
| `H` | Heal |
| `C` | Check |
| `S` | Chat: /Say |
| `P` | Chat: /Party |
| `T` | Chat: /Tell |
| `L` | Chat: /Linkshell |
| `R` | Chat: /Reply to tell |
| `U` | Chat: /Unity |
| `X` | Chat: /Linkshell2 |
| `Q` | Chat: /AssistE or /AssistJ |

## Research and acceptance

- Identify where the Windows FFXI client persists keyboard mode and both assignment tables. Check documented configuration, export mechanisms, and available Windower read interfaces first. If needed, compare read-only snapshots before and after changing and restoring one harmless assignment in the game's menu on a test profile.
- Verify when the client saves and reloads the settings, whether they are per installation, account, character, or keyboard layout, and whether remapped and blank assignments can be read reliably. Verify Ctrl and Alt behavior by layout and with active Windower/GearSwap binds accounted for. Trace Ctrl+E before attributing its behavior to an override.
- Determine separately whether a supported external editor or a reliable offline write is possible. Verify a backed-up test-profile round trip, including restore and whether the client replaces external edits on exit, before proposing write support. The Hotkeys display and override warnings can ship with read-only data or a labeled reference.
- Accept the display fix when plain J, Ctrl+J, and Alt+J appear as distinct inputs with the observed actions; Alt+E shows Equipment; any identified Ctrl+E Echo Drops bind is shown on its own chord, with the underlying game action shown only at the confidence supported by the source. Test a punctuation key and verify blank slots never warn. Confirm the picker exposes a known FFXI override before saving it.


## Slice C implementation

The **Game** tab now shows a read-only reference. It uses the recorded Compact movement and Shortcut Commands,
the documented arrow, confirm, cancel and targeting keys, and each Ctrl and Alt macro slot. Blank slots do
not reserve a key. The game's own Key Assignment menu is the place to check a different layout or custom key.

Square Enix documents that both Ctrl and Alt can activate a shortcut, including Equipment. The list uses that
reference for both combinations. A detected Windower, GearSwap or Nexus key is shown alongside the game
assignment on the same combination. The local file scan found inactive Ctrl+E Echo Drops bindings, so the
scan alone cannot establish which live binding produced the observed Echo Drops use. Check the active
profile in the game before attributing that result to a specific file. A separate read of installed managed
Hotkeys.lua files found Ctrl+E configured for Echo Drops. The Game row shows that action alongside the Equipment
reference when the selected Nexus profile uses it.
[Square Enix keyboard controls and shortcuts](https://forum.square-enix.com/ffxi/archive/index.php/t-22099.html#post298313)

The picker asks before staging a game overlap, including from the on-screen keyboard or when changing a
file's key. For example, plain J and Ctrl+J are compared separately, and Ctrl+- includes its minus sign.
The picker still follows the GearSwap framework's supported keys. The reference also shows game keys such
as brackets that this Nexus hotkey format cannot assign.
