"""Check the test guard reaches child and grandchild Python interpreters."""
import subprocess
import sys

import pytest


PROBE = """
import os
import sys

protected, allowed = sys.argv[1:]
# A synthetic audit event checks the live-path rule without attempting I/O.
try:
    sys.audit('open', protected, 'r', os.O_RDONLY)
except AssertionError as error:
    assert 'protected path' in str(error)
else:
    raise AssertionError('child did not install the protected-path audit hook')
with open(allowed, 'rb') as fixture:
    assert fixture.read() == b'fixture'
"""


def test_python_descendants_inherit_path_guard(tmp_path):
    from tests.conftest import _ALLOW_LIVE, ROOT

    if _ALLOW_LIVE:
        pytest.skip('Live path guard explicitly disabled')
    fixture = tmp_path / 'fixture.txt'
    fixture.write_bytes(b'fixture')
    args = [sys.executable, '-c', PROBE, str(ROOT / 'data' / 'guard-probe'), str(fixture)]
    launch = (
        'import subprocess, sys; '
        'subprocess.run(sys.argv[1:], check=True)'
    )
    result = subprocess.run([sys.executable, '-c', launch, *args],
                            cwd=tmp_path, capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
