"""Exercise the default filesystem guard without entering the protected directories."""
import os
import sys
from pathlib import Path

import pytest


@pytest.mark.skipif(os.environ.get("VN_TESTS_ALLOW_LIVE") == "1", reason="Live override enabled")
@pytest.mark.parametrize("mode", ["r", "w"])
def test_player_paths_are_rejected(mode):
    repo = Path(__file__).resolve().parents[1]
    games = Path.home() / "Games"
    for root in (repo / "data", games / "VN-app" / "data", games / "Windower4"):
        probe = root / "pytest-guard-probe"
        with pytest.raises(AssertionError, match="protected path") as error:
            sys.audit("open", str(probe), mode, 0)
        assert str(probe) in str(error.value)
