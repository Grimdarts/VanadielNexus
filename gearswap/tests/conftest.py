from pathlib import Path

import pytest
from lupa.luajit21 import LuaRuntime


FRAMEWORK = Path(__file__).resolve().parents[1]
PAYLOAD = FRAMEWORK / 'PlayerSystem'
FIXTURE = FRAMEWORK / 'tests' / 'fixtures' / 'rdm_slice1'
PROFILE_FILES = ('Profile.lua', 'Equipment.lua', 'Settings.lua', 'Hotkeys.lua', 'Sets/RDM.lua')


@pytest.fixture
def sources():
    return {name.encode(): (FIXTURE / name).read_bytes() for name in PROFILE_FILES}


@pytest.fixture
def lua():
    return LuaRuntime(encoding=None, unpack_returned_tuples=True, register_eval=False,
                      register_builtins=False)
