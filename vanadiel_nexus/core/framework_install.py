"""B2 minimal framework install (contract §§2, 3, 6; plan D1 fix 7). Qt-free.

`install()` for slice 1:
1. checks the bundled `PlayerSystem/` against trusted package metadata shipped in this module (the manifest alone is
   not trusted, contract §3), then every file against the verified manifest;
2. plans each job entry with GearSwap's own directory-first search (`gearswap_files.find_job_file`): an entry is
   created only when no file wins for that character and job today, so it can't be shadowed, replace the effective
   incumbent or clash with another entry (§2). Nexus never renames, overwrites or deletes a player's file;
3. copies `PlayerSystem/` (or keeps an identical one; a different one is refused here, `update()` replaces it);
4. creates `PlayerProfiles/<profile>/` with `Profile.lua` plus the data files from `source_dir` (default the bundled
   `gearswap/examples`), every file created exclusively;
5. reads the new profile back through the trusted reader (`framework_read`, op `managed_read`) with the expected
   identity, and verifies the installed `PlayerSystem/` against the manifest;
6. creates each entry exclusively and checks it is now GearSwap's winner;
7. writes the install record in app data (`framework_installs.json`): the provenance that grants write access (§5).

If a step fails, the files this run created are removed again (only while they still hold the bytes it wrote), so a
failed install leaves the folder as it found it. Tests always pass tmp folders; nothing here runs on its own.
"""
import hashlib
import json
import os
import re
import tempfile
import time
from dataclasses import dataclass, field

from . import gearswap_files
from .framework_read import payload_dir

RECORD_FILE = 'framework_installs.json'
RECORD_VERSION = 1
# Trusted package metadata (§3): framework version -> sha256 of the bundled manifest.lua. Kept outside the manifest,
# so a changed payload needs a change here too (tests pin the bundled manifest to this table).
TRUSTED_MANIFESTS = {
    # 1.2.18 = 1.2.17 + Weapon Sets rework (owner, 2026-12-06): Win+F8 cycles Default and the sets that fit the
    # subjob, a picked set is locked on, Default and Weapon Lock unlock; DW and Town sets are laid over
    # engaged and idle (F6); CP gear comes off when CP goes off (F7).
    # 1.2.19 = 1.2.18 + Live test 0c fixes (owner, 2026-12-06): Win+F8 cycles the single-weapon Weapon Sets and
    # Win+Shift+F8 (ps cycle weapondw) the dual-wield ones; spell and ability sets keep the engaged
    # weapons while engaged, so TP is kept.
    # 1.2.20 = 1.2.19 + RDM/SCH midcast & precast fixes: gate Enhancing.Duration off skill/potency sets, drop RDM QuickMagic dead branch, route SCH StatusRemoval, weather-gate SCH Grimoire Celerity/Alacrity.
    # 1.2.21 = 1.2.20 + a mode set (Regen.Duration, Enfeebling.Skill, idle.Defensive...) is laid over its base set
    # instead of replacing it (live test 2026-12-08: SCH Regen V went off in fast-cast gear).
    # 1.2.22 = 1.2.21 + Batch 1 bug fixes: S1/S3 hotkey lines, mode-over-base on RDM/BLM/WHM/BLU, GEO PetHP/Refresh, StatusRemoval on RDM/BLM/BRD, and declared-set/mode routing fixes across 12 jobs.
    # 1.2.23 = 1.2.22 + Batch 2 additions (VESPER-20261208-02): All jobs (#1-#4, #6), RDM (#42-#44), SCH (#52), BLM (#45-#47), WHM (#48-#50).
    # 1.2.24 = 1.2.23 + Batch 3 additions (VESPER-20261208-02): tier1 item lookup cache (#0), BLU (#53-#56), BRD (#57-#59), GEO (#60-#62), SMN (#63-#65).
    # 1.2.25 = 1.2.24 + Batch 4 additions (VESPER-20261208-02): WAR (#14), PLD (#7-#9), RUN (#11-#13), DRK (#17), SAM (#18-#19), DRG (#21-#24), MNK (#25); #10/#20/#26 pending NOVA-20261209-01.
    # 1.2.26 = 1.2.25 + Batch 4 leftovers (PLD #10, SAM #20, MNK #26) + Batch 5 final additions (THF #27-#29, NIN #30-#31, DNC #32-#34 + closed_position fix, RNG #35-#37, COR #38-#41, BST #66-#68, PUP #69-#72).
    # 1.2.27 = 1.2.26 + Fix Batch 1 (I16 item hotkeys count Satchel/Sack/Case, I17 empty sets count as missing + silent passive Kiting, I19 inform 207 for status lines, S15 RUN rune resist/ailment lines in element colours).
    # 1.2.28 = 1.2.27 + I18 macro map edit targets (blu.spellset_macros and smn.avatar_macros) and macro_maps feature gate.
    # 1.2.29 = 1.2.28 + RUN rune select/cycle lines print in normal status colour (207, via inform) instead of element colours.
    # 1.2.30 = 1.2.29 + G13 overlay header reads NEXUS instead of NOVA.
    # 1.2.31 = 1.2.30 + teleport rings (Ctrl+W Warp Ring) ignore the defense lock and no_swap gear, fall back to the left ring, equip with the game's /equip, and come out of Satchel/Sack/Case via windower.ffxi.move_item (get_item/put_item fallback; moved back afterwards, after a real warp too; no Itemizer).
    # 1.2.32 = 1.2.31 + Ctrl+W order: a teleport on cooldown (or without charges) says how long is left and tries the next: Warp Ring, Warp Cudgel, Instant Warp; a Dim. Ring tries the other two Dim. Rings.
    # 1.2.33 = 1.2.32 + BLU macro page follows AzureSets' own "equipped" line (typed //aset loads too); rune commands work on /RUN.
    # 1.2.34 = 1.2.33 + Ctrl+W casts Warp first on BLM main or sub (says why when it can't), and Warp II on a targeted party member (never a ring fallback then).
    # 1.2.35 = 1.2.34 + I34 teleport cooldowns read with the game's own clock start (were 5 hours early, so every ring looked ready); Warp and Warp II wait 3 seconds (Warp II says so in party chat) and a second Ctrl+W cancels; the wait is the shared setting features.warp_spells.delay (0-10, default 3).
    # 1.2.36 = 1.2.35 + I37 an Instant Warp scroll is used as the last Ctrl+W fallback (its all-zero item data read as no charges); I38 long chat lines are split so every row keeps its colour, and teleport lines print in the normal colour.
    # 1.3.1 polishes the G13 overlay (S49): 48px two-row header, 7-category action palette, top/left marker, Box ON/OFF, and roomier keycaps.
    # 1.2.40 lets keyboard hotkeys run the registered Windower addon actions.
    # 1.3.2 adds edge docking for the G13 overlay.
    # 1.3.3 = 1.3.2 + 1.2.40 (the 2.11.0 hotkey addon actions merged into the 1.3.x line).
    '1.4.9': '971ef5709da71ad477d3243d535b3ff9a521642d0b12909610c0a25a30425a59',
}
# Earlier bundled manifests (sha256 -> version), so an update can tell a known older framework from an unknown one.
# Update-from only: nothing here is ever installed.
PRIOR_MANIFESTS = {
    '116bf3241bb6b5c9fdd49c48b115484e347d440ec28bc31d40f6a28dac9e2d89': '1.4.9',
    '89cf2e841aec574d6f862faebe5ee46fc486358384db60d7a8c989f06169fec1': '1.4.8',
    '7ceca6849aba830cfb0972dec42a6bb561afc37b07ab12bf4232247b62db7808': '1.4.7',
    '39815175b8494662aa154cd05d7ffc5cf945405bfb13f3199f644a8753605a57': '1.4.6',
    'b5e317bef9082f454aef72a47343c4c8f8f08f334c857315ed2ebcb74996d0e8': '1.4.5',
    '0927dd0314ff0035ae4303e7e47d86c070a3c4f7a5b84554a2836444f9f01033': '1.4.4',
    '7c98bfd16a3c96457b7ae7219ee2202d97e5baa73aea1a74ea56ec51b8d8e50b': '1.4.3',
    'b66d7dd97c722025418d2f9d5c37e7e1cc50d5a1a093eb587496f8987d60c800': '1.4.2',
    'b0ad53285dc1124e6201b0b1e4ca1b6ba20665475448533090ee773caba7f0c2': '1.4.1',
    '5b82fda410bb901eb0e3b4f5d0d36c4eea05f2ce84bd1052dcde835ecdf2c7b2': '1.4.0',
    '7470401bfbd0d65c08960be8d71362b21305a6f556cddae9c551dce67950ecf7': '1.3.3',
    'b2a1a823c9b99dbb482eb0a079999c42f4d690b34d3ba32ed77dcae3b01e44fd': '1.3.2',
    '5f229e7d3bf9a9dee1e51744415e3a57f0b5b9ad1f8d2dad95c3386cbccdb3bc': '1.2.40',
    'ae6d5c5e3878636defae7a38cf770ba139678d2881201eca3c31f71f13e96d07': '1.3.1',
    '8bd7822ed13b353fed99ca034db77af4a419534f30a9e9c8423f7df0a85a6048': '1.3.0',
    '7530fabd59be3a4374812785f728dbd112b131a94e8595f79e0542a41e41f6f6': '1.2.39',
    '6c08ad7193341394e445b895bb468a602376061469702b41335347aab21c7df8': '1.2.38',
    '1ae8cfddf9eb3280a09f150719af2c2ec1f1369f3b7a7728b4b40e2ab568537f': '1.2.37',
    '72fa78b65b25a9b0fbe7ed857b497575459f0077a2071df8e60d0f941c5c436c': '1.2.36',
    'f0b0c674630c037e92b7160e372b9ed25d26de57c95ba49e9c53f467048dba0a': '1.2.35',
    'b1c9875890603eb196f77703c127a4d0144ace98f1c4c3efa2bc4c1fd7944309': '1.2.35',  # 1.2.35 test builds before the line-ending fix (same code, Windows line endings)
    '5d72ad5b1ffe34a72f91b39baf8e3ae0ba9d140cdc620ad30fc7c301419028ea': '1.2.34',
    '83fd53413830f36242acf238d1ee20fddae304b50c1343db3422774e291fed2f': '1.2.33',
    '38447edcb0143fd0100ed350b9f5cbeaeda253cea4bb34a205a24a57f58d9c58': '1.2.32',
    'caa89d5f78bb5e35b3c1259e92105007d610ccc5b649fd85b2e497de7ebc2c05': '1.2.31',
    '0ae6c6bddc5c289306e1e942378001b2ec076aa1df991e03ab2a2f50e813a58d': '1.2.30',
    '893122abc217196be5a0903248fb2943bdc46c8a5c138d6f19d91ae0e07629b3': '1.2.29',
    'b645933cb8dfd53330292ce1c86ff26701cdbe3b562ea8d7ae0a25a69dda48b3': '1.2.28',
    '91660cfe98d95e4147d4b79e2f376f5ffd9d9e5f646f334ef8a0887fc373d3dd': '1.2.27',
    '51b80e91959d475392580eb0b23ab7393d4fc3b341164502ff178969bc218c79': '1.2.26',
    '22e62b3a8ff0bc4e55c230c623c9fe4765353bcb191260b16b3a49877c47bbc0': '1.2.25',
    'ab1261ce6f21c3b1cbb2d2d92fea3405f4920a3872c595e1d010c54c5ac0b3a4': '1.2.24',
    'fd853978cffb496ce38316f4c0efb5b2bd4a046e7a46626dae1b041c9a78127b': '1.2.23',
    '116a9d52c7ff344bdf7905326a3abb5b2ebf0a43e8a15f78503fb84bc4b93c69': '1.2.22',
    '52e4b83cff62094d958d3309cf8a0c6a8a2f8bb51ca0ccc1fb8d56ef18fbf978': '1.2.21',
    'e58565bbd1c2bd10c6836b5356a7012336e8f5eeb2b04d9f99310f3bc4fb622c': '1.2.20',
    '863a0ee0673c29b885a25d02dcbf5def115ca4d6dbde0e02a78a9a205295d098': '1.2.19',
    '4daad08e58559887b1cad2a690bfe5306717df99866e535f8d86e24bf33313d2': '1.2.18',
    '59dd290160b67534969ed4b8a5a144638d3c58a7f093ed9a44c9091c8c8ab457': '1.2.17',
    'f087cb051d48cc3a63191c236b7cde4f7b98a0f135bf12bfe9a24a8253b3323b': '1.2.16',
    '0d39b55a118301f88d839864685b782cf18575b43311d37d775562fa1897882d': '1.2.15',
    '17807c406b35d2fb9d629670f2a54c4ea334ad602f2164f8535a3a94f7274419': '1.2.14',
    'c684102c9fb8ee656c6f45381d3031305916059560c90f3e937e2ac89b2e70df': '1.2.13',
    '313e736f27510b9db7c9c458c9a1cc8470080a9fc82dae60e53ff4e37a0a8b06': '1.2.12',
    '9e7a7b1f049b0df5ee0a7067e87283b0b67a57b7e4736b155fcf640c081ca258': '1.2.11',
    '74767111f1e3c4c19cc683a860fe0c2692a87ab21df057eb7fc5c735f8ea01b8': '1.2.10',
    'b51fc6b46127954ee2322cc0b611cce3a8125858f4e0482229799cd78f945357': '1.2.9',
    '0c6ea8f568db61cdbd9d673c9ac2fcd0e8eed010a3045031bbcb4bc8ce09cdac': '1.2.8',
    'e6a64759f1dc06eee064c4bd14b9b31828e671dd65a9f2eededf68a4c394e98a': '1.2.7',
    'c0df744a4914f8d3c8582faa688edc014449641c24f2df859b414e7314796b17': '1.2.6',
    '31269189546fe59c905b6501535ccbb7244a144f95aab250fc5bc641d7aa4563': '1.2.5',
    'e4848f2348e991c6d32cdf77dbb5d3da4bfbab13aa8c209bf498fa6de4102633': '1.2.4',
    '00da17de5747657ced191d4fc780546cf061bdd2cc3f97854ec82efd3bbcbdb5': '1.2.3',
    '7d1ec5b4623ece9e5a9ba7f7ef080cec67e387bf2b36cd1abddf84a11c334fc8': '1.2.2',
    '58db139f992a6bff6c65181b7c8a93639a7918762bf63c51db59e17a64a3137b': '1.2.1',
    '77e8eeea0069b32af4c8059260410b0ff37ffd0316fc29665e8be0e376917b23': '1.2.0',
    '137c0ea43c1011176d5511fbc7419668482080625a923aaf0ba99e1cc1e8814b': '1.1.0',
    '2d920f18d2676fe897d2823c1a48e34239e064f5bed499fd7253e385ddade8ea': '1.0.15',
    '76288f287a493a597f83bbbf8c209f4e7e186e6ad80139e090a8fa67af3cc867': '1.0.14',
    '24d78a8c35c2eeb466c749eb45af3db3673e3d6ce96d7eb272430887ade95b94': '1.0.13',
    'd0d89fd9a404082ace48be08be401374366f79eefa30e9ba1be8d0de34f396fd': '1.0.12',
    'b7c3bac3c06c9a8bd503f93297f2b168a956f18c9f5b85ac2c5a57fed6658274': '1.0.11',
    'b0f2345451836d97e62e8300159d8cda21e279b7b60a3f52d8675079e2a71595': '1.0.10',
    '16b03888e2c60fde907bde4a5c9c67714b2d8489dbf61a683d828174ccea60f8': '1.0.9',
    '79a2aa38f6c6068cb49041d1d4d5befa54779c1f59b47db37b266f5593e6f736': '1.0.8',
    '8cb8279bdb3afa9974ec8c1ee9dfe53f294d05ac7b80381bb0ead28dc454b670': '1.0.7',
    '92d25fcd83d50e15aa6d282038d9bb40beab79613359851385c94bb4fb569ff2': '1.0.6',
    'f1d9286a860a434ef7ac914fa1c6c9ab6c10d6823f594058d4c10c7f338da58c': '1.0.6',
    'f22a7d2814a6fd7f503835b8625053a0af594ffe891e5bdd3aee31bcf66d2669': '1.0.6',
    'e802a8df757469e970a050c30bcee379628b3264893cb217566906ed857da24c': '1.0.0',
}
BACKUPS_DIR = 'PlayerSystem.backups'
DATA_FILES = ('Equipment.lua', 'Settings.lua', 'Hotkeys.lua')
_PROFILE_ID_RE = re.compile(r'^[A-Za-z0-9_-]{1,64}$')
_CHARACTER_RE = re.compile(r'^[A-Za-z]{3,15}$')
_MAX_SERVER = 9007199254740991

ENTRY_TEMPLATE = """local data_root = lua_base_path .. 'data'
local bootstrap = dofile(data_root .. '/PlayerSystem/core/bootstrap.lua')
return bootstrap.install(_G, data_root, {{
    profile_id = '{profile_id}', character = '{character}', server = {server}, job = '{job}',
}})
"""


class InstallError(Exception):
    """Install refused or failed. The message is player-facing."""


@dataclass
class Manifest:
    framework_version: str
    files: dict                      # path relative to PlayerSystem/ (forward slashes) -> sha256
    manifest_sha256: str


@dataclass
class EntryPlan:
    job: str
    path: str                        # the entry Nexus would create: data/<Character>_<JOB>.lua
    current_winner: str | None       # the file GearSwap loads for this character and job today
    ok: bool
    reason: str = ''


@dataclass
class InstallResult:
    record: dict
    entries: list = field(default_factory=list)       # EntryPlan per job (all ok on success)
    reused_payload: bool = False                      # an identical PlayerSystem/ was already there


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def data_root(windower_dir: str) -> str:
    return os.path.join(gearswap_files.gearswap_dir(windower_dir), 'data')


# ---- trusted payload --------------------------------------------------------------------------------------------

def _parse_manifest(data: bytes) -> dict:
    """The manifest through the bundled strict validator (literal data, never run as code)."""
    try:
        from lupa import luajit21 as lupa
    except ImportError as error:
        raise InstallError('The Lua runtime (lupa) is missing, so the framework files cannot be checked.') from error
    lua = lupa.LuaRuntime(encoding=None, unpack_returned_tuples=True, register_eval=False, register_builtins=False)
    try:
        with open(os.path.join(payload_dir(), 'core', 'managed_data.lua'), 'rb') as handle:
            reader = lua.execute(handle.read())
        manifest = reader[b'manifest'](reader[b'parse'](data, b'manifest.lua'))
    except (OSError, lupa.LuaError) as error:
        raise InstallError(f'The framework manifest is not valid: {str(error).splitlines()[0] if str(error) else error}'
                           ) from error
    return {'framework_version': manifest[b'framework_version'].decode('utf-8'),
            'files': {k.decode('utf-8'): v.decode('ascii') for k, v in manifest[b'files'].items()}}


def verify_payload(payload: str = None) -> Manifest:
    """The bundled PlayerSystem's manifest, after checking it against TRUSTED_MANIFESTS and every file against it."""
    payload = payload or payload_dir()
    try:
        with open(os.path.join(payload, 'manifest.lua'), 'rb') as handle:
            raw = handle.read()
    except OSError as error:
        raise InstallError('The framework files are missing from this build of Nexus.') from error
    digest = _sha(raw)
    parsed = _parse_manifest(raw)
    version = parsed['framework_version']
    if TRUSTED_MANIFESTS.get(version) != digest:
        raise InstallError(f'The bundled framework {version} does not match what this build of Nexus trusts.')
    for rel, expected in parsed['files'].items():
        path = os.path.join(payload, *rel.split('/'))
        try:
            with open(path, 'rb') as handle:
                actual = _sha(handle.read())
        except OSError as error:
            raise InstallError(f'The bundled framework file {rel} is missing.') from error
        if actual != expected:
            raise InstallError(f'The bundled framework file {rel} does not match its manifest.')
    return Manifest(version, parsed['files'], digest)


def _payload_files(manifest: Manifest) -> list[str]:
    return sorted(manifest.files) + ['manifest.lua']


def check_installed(root: str, manifest: Manifest) -> list[str]:
    """Problems with `<data>/PlayerSystem` against the verified manifest ([] = identical, readback ok)."""
    problems = []
    base = os.path.join(root, 'PlayerSystem')
    for rel in _payload_files(manifest):
        try:
            with open(os.path.join(base, *rel.split('/')), 'rb') as handle:
                digest = _sha(handle.read())
        except OSError:
            problems.append(f'{rel} is missing')
            continue
        expected = manifest.manifest_sha256 if rel == 'manifest.lua' else manifest.files[rel]
        if digest != expected:
            problems.append(f'{rel} differs')
    return problems


# ---- entries ----------------------------------------------------------------------------------------------------

def entry_path(windower_dir: str, character: str, job: str) -> str:
    return os.path.join(data_root(windower_dir), f'{character}_{job.upper()}.lua')


def plan_entry(windower_dir: str, character: str, job: str, appdata: str = None) -> EntryPlan:
    """Whether Nexus may create `<Character>_<JOB>.lua` (contract §2 entry rules).

    GearSwap searches directory by directory, and the entry's folder (`data`) comes after `libs-dev`, `libs`,
    `data/<Character>` and `data/common`. Any file that wins today would either shadow the entry or be replaced by
    it, so the only safe case is "no file wins today". The player resolves anything else; Nexus never moves files.
    """
    job = job.upper()
    path = entry_path(windower_dir, character, job)
    winner = gearswap_files.find_job_file(windower_dir, character, job, appdata).path
    if winner is None:
        return EntryPlan(job, path, None, True)
    if os.path.normcase(os.path.abspath(winner)) == os.path.normcase(os.path.abspath(path)):
        reason = f'{os.path.basename(path)} already exists. Nexus never overwrites it.'
    else:
        shadow = os.path.normcase(os.path.dirname(os.path.abspath(winner))) != os.path.normcase(
            os.path.abspath(data_root(windower_dir))) and _searched_before(windower_dir, character, winner)
        reason = (f'GearSwap loads {winner} for {character} {job}' +
                  (', which comes first, so a new entry would never load.' if shadow else
                   '. A new entry would take its place.') +
                  ' Move or rename that file yourself first if you want the framework here.')
    return EntryPlan(job, path, winner, False, reason)


def _searched_before(windower_dir, character, winner):
    """True when the winner's folder is searched before `data` (so it would shadow a new entry there)."""
    dirs = [os.path.normcase(os.path.abspath(d)) for d in gearswap_files.search_dirs(windower_dir, character)]
    data = os.path.normcase(os.path.abspath(data_root(windower_dir)))
    folder = os.path.normcase(os.path.dirname(os.path.abspath(winner)))
    return folder in dirs and dirs.index(folder) < dirs.index(data)


def render_entry(profile_id: str, character: str, server: int, job: str) -> bytes:
    return ENTRY_TEMPLATE.format(profile_id=profile_id, character=character, server=int(server),
                                 job=job.upper()).encode('utf-8')


def render_profile(profile_id: str, character: str, server: int, jobs, framework_version: str) -> bytes:
    job_list = ', '.join(f"'{job}'" for job in jobs)
    return ('-- Created by Vana\'diel Nexus. Identifies this profile; edit your gear in the other files.\n'
            'return {\n'
            "    schema = 1, kind = 'profile',\n"
            f"    profile_id = '{profile_id}', character = '{character}', server = {int(server)},\n"
            f"    created_by = 'nexus', framework_version = '{framework_version}', jobs = {{{job_list}}},\n"
            '}\n').encode('utf-8')


# ---- install record ---------------------------------------------------------------------------------------------

def record_path(app_data_dir: str) -> str:
    return os.path.join(app_data_dir, RECORD_FILE)


def load_records(app_data_dir: str) -> list[dict]:
    try:
        with open(record_path(app_data_dir), 'r', encoding='utf-8') as handle:
            data = json.load(handle)
    except FileNotFoundError:
        return []
    except (OSError, ValueError):
        return []
    if not isinstance(data, dict) or data.get('version') != RECORD_VERSION or not isinstance(data.get('installs'), list):
        return []
    return [r for r in data['installs'] if isinstance(r, dict)]


def records_problem(app_data_dir: str) -> str:
    """'' when the record file is absent or readable by this version; else why an install must not replace it.

    `load_records` treats an unreadable file as no records, which is right for reading (nothing is editable) but
    would let the next install save over it and drop every earlier profile's write provenance."""
    path = record_path(app_data_dir)
    try:
        with open(path, 'r', encoding='utf-8') as handle:
            data = json.load(handle)
    except FileNotFoundError:
        return ''
    except (OSError, ValueError) as error:
        return f"The install record ({RECORD_FILE}) could not be read ({error}). Nexus won't replace it; move that file aside to install."
    if not isinstance(data, dict) or not isinstance(data.get('installs'), list):
        return f"The install record ({RECORD_FILE}) is not in a form Nexus knows. Nexus won't replace it; move that file aside to install."
    if data.get('version') != RECORD_VERSION:
        return (f"The install record ({RECORD_FILE}) was written by another version of Nexus. "
                "Nexus won't replace it; move that file aside to install.")
    return ''


def _save_records(app_data_dir: str, records: list[dict]) -> None:
    os.makedirs(app_data_dir, exist_ok=True)
    target = record_path(app_data_dir)
    fd, tmp = tempfile.mkstemp(prefix='framework_installs.', suffix='.tmp', dir=app_data_dir)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            json.dump({'version': RECORD_VERSION, 'installs': records}, handle, indent=1, sort_keys=True)
        os.replace(tmp, target)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def find_record(app_data_dir: str, windower_dir: str, path: str) -> tuple[dict, dict] | tuple[None, None]:
    """(install record, file entry) when Nexus created this file (by GearSwap-data-relative path), else (None, None).

    Provenance only: the caller still compares the file's bytes and validates it (contract §5)."""
    root = os.path.normcase(os.path.abspath(data_root(windower_dir)))
    target = os.path.normcase(os.path.abspath(path))
    for record in load_records(app_data_dir):
        if os.path.normcase(os.path.abspath(record.get('data_root', ''))) != root:
            continue
        for entry in record.get('files', []):
            if os.path.normcase(os.path.join(root, *entry.get('path', '').split('/'))) == target:
                return record, entry
    return None, None


# ---- install ----------------------------------------------------------------------------------------------------

class _Created:
    """Files and folders this run created, so a failure can take exactly those back."""

    def __init__(self, root):
        self.root = root
        self.files = []     # (path, sha256)
        self.dirs = []

    def mkdirs(self, folder):
        missing = []
        current = folder
        while not os.path.isdir(current):
            missing.append(current)
            parent = os.path.dirname(current)
            if parent == current:
                break
            current = parent
        for path in reversed(missing):
            _no_redirect(self.root, path)
            os.mkdir(path)
            self.dirs.append(path)

    def write(self, path, data):
        _no_redirect(self.root, path)
        self.mkdirs(os.path.dirname(path))
        try:
            with open(path, 'xb') as handle:   # exclusive: fail if the file appeared meanwhile
                handle.write(data)
        except FileExistsError as error:
            raise InstallError(f'{os.path.relpath(path, self.root)} appeared while installing; nothing was '
                               'overwritten.') from error
        self.files.append((path, _sha(data)))

    def undo(self):
        for path, digest in reversed(self.files):
            try:
                with open(path, 'rb') as handle:
                    if _sha(handle.read()) != digest:
                        continue            # someone changed it: keep it
                os.unlink(path)
            except OSError:
                pass
        for path in reversed(self.dirs):
            try:
                os.rmdir(path)              # only when empty
            except OSError:
                pass


def _no_redirect(root, path):
    from .framework_writer import WriterRefused, _check_no_redirect
    try:
        _check_no_redirect(root, path)
    except WriterRefused as error:
        raise InstallError(str(error)) from error


def _rel(root, path):
    return os.path.relpath(path, root).replace(os.sep, '/')


def _source_bytes(source_dir: str, name: str, *, optional: bool = False) -> bytes | None:
    try:
        with open(os.path.join(source_dir, *name.split('/')), 'rb') as handle:
            return handle.read()
    except OSError as error:
        if optional and isinstance(error, FileNotFoundError):
            return None
        raise InstallError(f'The starter file {name} is missing.') from error


def examples_dir() -> str:
    return os.path.join(os.path.dirname(payload_dir()), 'examples')


def install(windower_dir: str, app_data_dir: str, *, profile_id: str, character: str, server: int,
            jobs=('RDM',), source_dir: str = None, appdata: str = None, payload: str = None,
            read_profile=None, now: float = None) -> InstallResult:
    """Install the framework and one new profile for `character` on `server`. Raises InstallError (nothing kept).

    `read_profile(profile_dir, expected)` defaults to `framework_read.read` (the spawned trusted reader); tests may
    pass `framework_read.run`-based callables. `source_dir` supplies Equipment/Settings/Hotkeys, Sets/<JOB>.lua
    and optional Controls.lua.
    """
    jobs = [job.upper() for job in jobs]
    if not _PROFILE_ID_RE.match(profile_id or ''):
        raise InstallError('The profile name may use letters, digits, "_" and "-" only.')
    if not _CHARACTER_RE.match(character or ''):
        raise InstallError('The character name must be 3 to 15 letters.')
    if isinstance(server, bool) or not isinstance(server, int) or not 1 <= server <= _MAX_SERVER:
        raise InstallError('The server is unknown. Scan your inventory in game first (//vn scan).')
    if not jobs or len(set(jobs)) != len(jobs):
        raise InstallError('Choose at least one job, each once.')
    payload = payload or payload_dir()
    for job in jobs:
        if not os.path.isfile(os.path.join(payload, 'jobs', f'{job}.lua')):
            raise InstallError(f'The framework does not support {job} yet.')
    problem = records_problem(app_data_dir)
    if problem:
        raise InstallError(problem)
    manifest = verify_payload(payload)
    source_dir = source_dir or examples_dir()
    root = data_root(windower_dir)
    if not os.path.isdir(root):
        raise InstallError("GearSwap's data folder was not found. Install GearSwap in Windower first.")
    _no_redirect(os.path.dirname(root), root)

    plans = [plan_entry(windower_dir, character, job, appdata) for job in jobs]
    blocked = [plan for plan in plans if not plan.ok]
    if blocked:
        raise InstallError(' '.join(plan.reason for plan in blocked))
    profile_dir = os.path.join(root, 'PlayerProfiles', profile_id)
    if os.path.lexists(profile_dir):
        raise InstallError(f'A profile named {profile_id} already exists. Nexus never overwrites a profile.')

    installed = os.path.join(root, 'PlayerSystem')
    reused = False
    if os.path.lexists(installed):
        problems = check_installed(root, manifest)
        if problems:
            raise InstallError('A different PlayerSystem folder is already installed (' + '; '.join(problems[:3]) +
                               '). Update the framework first.')
        reused = True

    created = _Created(root)
    try:
        if not reused:
            for rel in _payload_files(manifest):
                with open(os.path.join(payload, *rel.split('/')), 'rb') as handle:
                    created.write(os.path.join(installed, *rel.split('/')), handle.read())
            problems = check_installed(root, manifest)
            if problems:
                raise InstallError('The framework files did not read back correctly (' + '; '.join(problems[:3]) +
                                   ').')
        player_files = [('Profile.lua', render_profile(profile_id, character, server, jobs,
                                                       manifest.framework_version))]
        player_files += [(name, _source_bytes(source_dir, name)) for name in DATA_FILES]
        player_files += [(f'Sets/{job}.lua', _source_bytes(source_dir, f'Sets/{job}.lua')) for job in jobs]
        controls = _source_bytes(source_dir, 'Controls.lua', optional=True)
        if controls is not None:
            player_files.append(('Controls.lua', controls))
        for name, data in player_files:
            created.write(os.path.join(profile_dir, *name.split('/')), data)

        if read_profile is None:
            from .framework_read import read as read_profile
        expected = {'profile_id': profile_id, 'character': character, 'server': server}
        result = read_profile(profile_dir, expected)
        response = result.get('response') or {}
        if not response.get('ok'):
            diagnostic = (response.get('diagnostics') or [{}])[0]
            where = diagnostic.get('file', '')
            raise InstallError('The new profile did not read back: ' + (f'{where}: ' if where else '') +
                               str(diagnostic.get('message', 'unknown problem')))
        missing = [job for job in jobs if job not in (response.get('jobs') or {})]
        if missing:
            raise InstallError(f'The new profile did not read back for {", ".join(missing)}.')

        for plan in plans:
            created.write(plan.path, render_entry(profile_id, character, server, plan.job))
            winner = gearswap_files.find_job_file(windower_dir, character, plan.job, appdata).path
            if winner is None or os.path.normcase(os.path.abspath(winner)) != os.path.normcase(
                    os.path.abspath(plan.path)):
                raise InstallError(f'After creating {os.path.basename(plan.path)}, GearSwap would load '
                                   f'{winner} instead.')

        record = {
            'windower_dir': os.path.abspath(windower_dir), 'data_root': os.path.abspath(root),
            'framework_version': manifest.framework_version, 'manifest_sha256': manifest.manifest_sha256,
            'profile_id': profile_id, 'character': character, 'server': server, 'jobs': jobs,
            'installed_at': time.time() if now is None else now,
            'payload_reused': reused,
            'files': [{'path': _rel(root, path), 'sha256': digest,
                       'kind': ('entry' if os.path.dirname(path) == root else
                                'payload' if path.startswith(installed + os.sep) else 'profile')}
                      for path, digest in created.files],
        }
        records = [r for r in load_records(app_data_dir)
                   if not (r.get('data_root') == record['data_root'] and r.get('profile_id') == profile_id)]
        _save_records(app_data_dir, records + [record])
    except BaseException:
        created.undo()
        raise
    return InstallResult(record, plans, reused)


# ---- add jobs to an installed profile ---------------------------------------------------------------------------

def add_jobs(windower_dir: str, app_data_dir: str, *, profile_id: str, jobs, journal_dir: str,
             source_dir: str = None, appdata: str = None, payload: str = None, read_profile=None,
             now: float = None) -> InstallResult:
    """Add jobs to a profile this Nexus installed. Raises InstallError (everything put back).

    Same entry rules as `install`. `Profile.lua` is rewritten through `framework_writer.commit_bytes` (lock, backup
    in the profile's `.backups/`, journal, verified readback) and only while it still holds the bytes the install
    record names. New `Sets/<JOB>.lua` and entries are created exclusively; Equipment, Settings, Hotkeys and the
    existing Sets files are never touched."""
    from . import framework_writer

    jobs = [str(job).upper() for job in jobs]
    if not jobs:
        raise InstallError('Choose at least one job to add.')
    if len(set(jobs)) != len(jobs):
        raise InstallError('Choose each job once.')
    problem = records_problem(app_data_dir)
    if problem:
        raise InstallError(problem)
    root = data_root(windower_dir)
    mine = os.path.normcase(os.path.abspath(root))
    records = load_records(app_data_dir)
    record = next((r for r in records if r.get('profile_id') == profile_id
                   and os.path.normcase(os.path.abspath(r.get('data_root', ''))) == mine), None)
    if record is None:
        raise InstallError(f"Nexus did not set up a profile named {profile_id} here, so it can't add jobs to it.")
    existing = [str(job).upper() for job in record.get('jobs') or []]
    already = [job for job in jobs if job in existing]
    if already:
        raise InstallError(f'{", ".join(already)} {"is" if len(already) == 1 else "are"} already set up for '
                           f'{record.get("character")}.')
    payload = payload or payload_dir()
    for job in jobs:
        if not os.path.isfile(os.path.join(payload, 'jobs', f'{job}.lua')):
            raise InstallError(f'The framework does not support {job} yet.')
    manifest = verify_payload(payload)
    if not os.path.isdir(root):
        raise InstallError("GearSwap's data folder was not found. Install GearSwap in Windower first.")
    _no_redirect(os.path.dirname(root), root)
    if check_installed(root, manifest):
        raise InstallError('The installed framework is not the one in this Nexus. Update the framework first '
                           '(Settings, GearSwap framework, Update).')

    profile_dir = os.path.join(root, 'PlayerProfiles', profile_id)
    profile_lua = os.path.join(profile_dir, 'Profile.lua')
    _no_redirect(root, profile_lua)
    rel_profile = _rel(root, profile_lua)
    expected_sha = next((f.get('sha256') for f in record.get('files', []) if f.get('path') == rel_profile), None)
    try:
        with open(profile_lua, 'rb') as handle:
            preimage = handle.read()
    except OSError as error:
        raise InstallError(f'{rel_profile} could not be read ({error.strerror or error}).') from error
    if expected_sha is None or _sha(preimage) != expected_sha:
        raise InstallError(f"{rel_profile} was changed outside Nexus, so Nexus won't rewrite it. Put the file back "
                           'as Nexus made it, or set up the new jobs yourself.')

    plans = [plan_entry(windower_dir, record['character'], job, appdata) for job in jobs]
    blocked = [plan for plan in plans if not plan.ok]
    if blocked:
        raise InstallError(' '.join(plan.reason for plan in blocked))
    for job in jobs:
        if os.path.lexists(os.path.join(profile_dir, 'Sets', f'{job}.lua')):
            raise InstallError(f'Sets/{job}.lua already exists in this profile. Nexus never overwrites it.')

    all_jobs = existing + jobs
    new_profile = render_profile(profile_id, record['character'], record['server'], all_jobs,
                                 record.get('framework_version') or manifest.framework_version)
    if read_profile is None:
        from .framework_read import read as read_profile
    identity = {'profile_id': profile_id, 'character': record['character'], 'server': record['server']}
    source_dir = source_dir or examples_dir()
    created = _Created(root)
    problems = []

    def readback_ok(_bytes):
        response = read_profile(profile_dir, identity).get('response') or {}
        if not response.get('ok'):
            diagnostic = (response.get('diagnostics') or [{}])[0]
            where = diagnostic.get('file', '')
            problems.append('The profile did not read back: ' + (f'{where}: ' if where else '') +
                            str(diagnostic.get('message', 'unknown problem')) + '.')
            return False
        missing = [job for job in all_jobs if job not in (response.get('jobs') or {})]
        if missing:
            problems.append(f'The profile did not read back for {", ".join(missing)}.')
            return False
        return True

    profile_written = False
    try:
        for job in jobs:
            created.write(os.path.join(profile_dir, 'Sets', f'{job}.lua'),
                          _source_bytes(source_dir, f'Sets/{job}.lua'))
        try:
            framework_writer.commit_bytes(root=root, destination=profile_lua, expected_preimage=preimage,
                                          new_bytes=new_profile, backup_dir=os.path.join(profile_dir, '.backups'),
                                          journal_dir=journal_dir, verify=readback_ok)
        except framework_writer.WriteFailed as error:
            raise InstallError(' '.join(problems + [str(error)])) from error
        except framework_writer.WriterRefused as error:
            raise InstallError(str(error)) from error
        profile_written = True

        for plan in plans:
            created.write(plan.path, render_entry(profile_id, record['character'], record['server'], plan.job))
            winner = gearswap_files.find_job_file(windower_dir, record['character'], plan.job, appdata).path
            if winner is None or os.path.normcase(os.path.abspath(winner)) != os.path.normcase(
                    os.path.abspath(plan.path)):
                raise InstallError(f'After creating {os.path.basename(plan.path)}, GearSwap would load '
                                   f'{winner} instead.')

        files = [dict(item, sha256=_sha(new_profile)) if item.get('path') == rel_profile else item
                 for item in record.get('files', [])]
        files += [{'path': _rel(root, path), 'sha256': digest,
                   'kind': 'entry' if os.path.dirname(path) == root else 'profile'}
                  for path, digest in created.files]
        updated = dict(record, jobs=all_jobs, files=files, updated_at=time.time() if now is None else now)
        _save_records(app_data_dir, [updated if r is record else r for r in records])
    except BaseException:
        created.undo()
        if profile_written:
            try:
                framework_writer.commit_bytes(root=root, destination=profile_lua, expected_preimage=new_profile,
                                              new_bytes=preimage, backup_dir=os.path.join(profile_dir, '.backups'),
                                              journal_dir=journal_dir)
            except (framework_writer.WriteFailed, framework_writer.WriterRefused):
                pass                # the backup in .backups/ still holds the old Profile.lua
        raise
    return InstallResult(updated, plans, True)


# ---- update (contract §6) ---------------------------------------------------------------------------------------

@dataclass
class InstalledFramework:
    version: str                     # '' when manifest.lua is missing or unreadable
    known: bool                      # the manifest is one Nexus shipped (current or PRIOR_MANIFESTS)
    local_changes: list              # files added or changed against that manifest (all files when unknown)


@dataclass
class UpdateResult:
    from_version: str                # '' when the installed framework wasn't one Nexus knows
    to_version: str
    backup_dir: str = ''             # where the previous PlayerSystem/ now lives ('' when nothing changed)
    local_changes: list = field(default_factory=list)   # kept in the backup, not carried over
    up_to_date: bool = False


def _version_key(version: str) -> tuple:
    try:
        return tuple(int(part) for part in version.split('.'))
    except (AttributeError, ValueError):
        return ()


def _tree_files(base: str) -> list[str]:
    out = []
    for folder, dirs, files in os.walk(base):
        dirs.sort()
        for name in sorted(files):
            out.append(_rel(base, os.path.join(folder, name)))
    return out


def inspect_installed(root: str) -> InstalledFramework:
    """What `<data>/PlayerSystem` holds: its version, whether Nexus shipped that manifest, and local changes."""
    base = os.path.join(root, 'PlayerSystem')
    files = _tree_files(base)
    try:
        with open(os.path.join(base, 'manifest.lua'), 'rb') as handle:
            raw = handle.read()
    except OSError:
        return InstalledFramework('', False, files)
    digest = _sha(raw)
    known = digest in PRIOR_MANIFESTS or digest in TRUSTED_MANIFESTS.values()
    try:
        parsed = _parse_manifest(raw)
    except InstallError:
        return InstalledFramework(PRIOR_MANIFESTS.get(digest, ''), False, files)
    version = parsed['framework_version']
    if not known:
        return InstalledFramework(version, False, files)
    changes = []
    for rel in files:
        if rel == 'manifest.lua':
            continue
        expected = parsed['files'].get(rel)
        if expected is None:
            changes.append(rel)
            continue
        with open(os.path.join(base, *rel.split('/')), 'rb') as handle:
            if _sha(handle.read()) != expected:
                changes.append(rel)
    return InstalledFramework(version, True, changes)


def framework_status(windower_dir: str, payload: str = None) -> dict:
    """For a Setup screen: {'state', 'installed', 'bundled'}; state is 'missing', 'current', 'update', 'newer' or
    'unknown' (a PlayerSystem folder Nexus can't identify; Update keeps all of it in the backup)."""
    manifest = verify_payload(payload)
    root = data_root(windower_dir)
    if not os.path.isdir(os.path.join(root, 'PlayerSystem')):
        return {'state': 'missing', 'installed': '', 'bundled': manifest.framework_version}
    if not check_installed(root, manifest):
        return {'state': 'current', 'installed': manifest.framework_version, 'bundled': manifest.framework_version}
    found = inspect_installed(root)
    if found.version and _version_key(found.version) > _version_key(manifest.framework_version):
        state = 'newer'
    else:
        state = 'update' if found.known else 'unknown'
    return {'state': state, 'installed': found.version, 'bundled': manifest.framework_version}


def _backup_path(root: str, version: str, now: float) -> str:
    stamp = time.strftime('%Y%m%d-%H%M%S', time.localtime(now))
    base = os.path.join(root, BACKUPS_DIR, f'{version or "unknown"}-{stamp}')
    path, n = base, 2
    while os.path.lexists(path):
        path, n = f'{base}-{n}', n + 1
    return path


def update(windower_dir: str, app_data_dir: str, *, payload: str = None, now: float = None) -> UpdateResult:
    """Replace `<data>/PlayerSystem` with the bundled framework. Raises InstallError (old framework kept).

    The old folder is moved whole to `PlayerSystem.backups/<version>-<timestamp>/` (never deleted), then the bundled
    files are copied and read back against the verified manifest. If anything fails, the files this run wrote are
    removed and the old folder is moved back. Player files (profiles, entries) are never touched. Install records
    for this GearSwap folder get the new version and payload hashes."""
    problem = records_problem(app_data_dir)
    if problem:
        raise InstallError(problem)
    manifest = verify_payload(payload)
    payload = payload or payload_dir()
    root = data_root(windower_dir)
    installed = os.path.join(root, 'PlayerSystem')
    if not os.path.isdir(root):
        raise InstallError("GearSwap's data folder was not found. Install GearSwap in Windower first.")
    _no_redirect(os.path.dirname(root), root)
    if not os.path.isdir(installed):
        raise InstallError('The GearSwap framework is not installed yet, so there is nothing to update.')
    _no_redirect(root, installed)
    if not check_installed(root, manifest):
        return UpdateResult(manifest.framework_version, manifest.framework_version, up_to_date=True)
    found = inspect_installed(root)
    if found.version and _version_key(found.version) > _version_key(manifest.framework_version):
        raise InstallError(f'The installed framework {found.version} is newer than the one in this Nexus '
                           f'({manifest.framework_version}). Update Nexus first.')
    when = time.time() if now is None else now
    backup = _backup_path(root, found.version, when)
    _no_redirect(root, os.path.dirname(backup))
    os.makedirs(os.path.dirname(backup), exist_ok=True)
    try:
        os.rename(installed, backup)
    except OSError as error:
        raise InstallError('The framework folder is in use, so it could not be updated. Unload GearSwap in game '
                           '(//lua unload gearswap), then try again.') from error

    created = _Created(root)
    try:
        for rel in _payload_files(manifest):
            with open(os.path.join(payload, *rel.split('/')), 'rb') as handle:
                created.write(os.path.join(installed, *rel.split('/')), handle.read())
        problems = check_installed(root, manifest)
        if problems:
            raise InstallError('The new framework files did not read back correctly (' + '; '.join(problems[:3]) +
                               '). The previous framework was put back.')
        _record_update(app_data_dir, root, manifest, installed, created.files, when)
    except BaseException:
        created.undo()
        if not os.path.lexists(installed):
            os.rename(backup, installed)
        raise
    return UpdateResult(found.version if found.known else '', manifest.framework_version, backup,
                        found.local_changes)


def _record_update(app_data_dir, root, manifest, installed, written, when):
    records = load_records(app_data_dir)
    mine = os.path.normcase(os.path.abspath(root))
    payload_entries = [{'path': _rel(root, path), 'sha256': digest, 'kind': 'payload'} for path, digest in written]
    changed = False
    for record in records:
        if os.path.normcase(os.path.abspath(record.get('data_root', ''))) != mine:
            continue
        record['files'] = [f for f in record.get('files', []) if f.get('kind') != 'payload'] + payload_entries
        record['framework_version'] = manifest.framework_version
        record['manifest_sha256'] = manifest.manifest_sha256
        record['updated_at'] = when
        changed = True
    if changed:
        _save_records(app_data_dir, records)
