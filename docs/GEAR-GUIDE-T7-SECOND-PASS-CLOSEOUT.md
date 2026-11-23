# T7 second-pass closeout

November 18, 2026. The post-release handoff named DRG, PUP and DNC as pending job audits. RUN already had a correctness pass on its twenty compositions and still had action variants open. SMN already had the master-engaged and Hasso slices. This pass reviewed those five jobs for actionable additions and reconciled the existing issue register across all 22 jobs.

## Candidate changes

| Job | New compositions | Scope |
|---|---|---|
| DRG | Angon, Ancient Circle, Healing Breath Trigger | Shining One and Utu Grip. Angon uses the consumable and exact Pteroslaver +1 hands. Ancient Circle uses Vishap Brais +3. Defensive-wyvern spell completion uses Vishap Armet +1 in a separate trigger set. [Sigurd’s Descendants](https://www.ffxiah.com/forum/topic/44396/sigurds-descendants-the-art-of-dragon-slaying/2/) |
| PUP | Howling Fist, Overdrive Valoredge | Godhands and Neo Animator for the master WS. Sakpata’s Fists and Animator P +1 for a deployed Valoredge-head/Valoredge-frame automaton during Overdrive. [PUP Gearsets](https://www.ffxiah.com/node/426) |
| DNC | Engaged Single-Wield Fencer, Engaged Low Haste, Curing Waltz (Self) | The DNC/WAR pairing uses exact i119 III Twashtar and Airy Buckler. Low haste keeps the Terpsichore/Twashtar pair and uses printed Dual Wield gear. Self-Waltz adds received potency on the wearer. [The Last Dance III](https://www.ffxiah.com/node/373) |
| RUN | Pflug | Aettir and Refined Grip +1 with Runeist Bottes +3 at activation. The protection depends on actual runes and the status effect. [Rune Fencer adjustment notes](https://forum.square-enix.com/ffxi/archive/index.php/t-34674.html) · [Runeist Bottes +3](https://www.ffxiah.com/item/23665/runeist-bottes-3) |
| SMN | Healing Ruby II | Carbuncle and Seraphicaller with base Enticer’s Pants for avatar TP Bonus at Ward resolution. [Player testing](https://www.ffxiah.com/forum/topic/46440/the-6th-ministrys-secret-a-summoners-guide-v2/46/) · [Enticer’s Pants](https://www.ffxiah.com/item/27323/enticers-pants) |

The [candidate](catalog/gear-guide-t7-candidate.json) now has **522 effective recommendations** across 22 jobs and **234 included coverage rows**. The file has 530 set identities, 557 historical revisions, 1,353 sources, 27 retired revisions and eight unresolved originals. All pre-pass set, revision and source records match their prior content and ordering. The ten new compositions use base items and each declares all 16 slots. Ten exact public item records and one shield classification were added. The shipped v2 catalog still has 512 effective recommendations.

## Evidence review

- Compared 125 prior observations to 124 retrieved original FFXIAH grids, covering 2,000 slot positions counted by observation. DRG 402152 matches the second historical reader variant. The SMN 366342 and 366319 macros still contain competing values and the visible equipment grids select a single cell. The older observations, ordered macro lines and observed grids are recorded in the [readback packet](catalog/gear-guide-t7-second-pass-closeout.json). [DRG 402152](https://www.ffxiah.com/item-sets/402152) · [SMN 366342](https://www.ffxiah.com/item-sets/366342) · [SMN 366319](https://www.ffxiah.com/item-sets/366319)
- Two upstream Windower resource files changed since the November 5 snapshot. All 863 previously detached item records and descriptions matched the current files. New revisions carry the current fingerprint and prior revisions retain their original fingerprint.
- Reconciled all 493 entries from the [original issue register](catalog/gear-guide-t7-second-pass-inventory.json). The three initial fixable-now entries have prior resolutions for DNC readback, BST source-grid provenance and bounded SMN master-engaged coverage. Seven grouped deferral entries received partial coverage from this pass. The audit packet maps each issue ID to its disposition and names the parts still open.

## Open scope

- Current BG Wiki refresh for DRG, PUP, DNC and RUN remains source-limited. Direct requests returned HTTP 403. The ordinary Chrome attempt detached and the in-app browser was unavailable. Prior captured revisions remain historical references.
- Remaining authoring includes other DRG actions and weapons, PUP attachments and automaton actions, further DNC haste and Waltz variants, additional RUN actions and recipient variants, and other SMN Wards and pact modes. The all-job register retains each declared scope and source limitation, including those outside these five jobs.
- Numeric effects and caps, HP/MP continuity, owned copies, and live swap timing remain outside offline composition verification. The work is staged in the repository candidate for later publication.

## Validation

Whole-candidate preparation against current public resources and the immutable baseline passed. Independent readback passed **36 checks**.

Native Windows Python 3.14 runs used isolated temporary and fictional data roots. The focused guide suite passed **815**, the broad offline suite passed **1,551**, and the targeted persistence retry passed **3**. All three final runs had **zero failures and zero skips**. The broad offline suite excluded 21 tests in the two installed-profile GearSwap modules. The initial broad run inadvertently collected those modules and two assertions failed when the older sandbox reader reached the current RDM profile's `dofile` entry. The installed-file integrity checks passed.

The Git whitespace check passed while respecting the existing CRLF evidence file. Validation covers repository source and candidate data.
