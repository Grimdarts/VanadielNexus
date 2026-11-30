"""Regression checks for GUI-thread disposal of test AppContext and GameBridge instances."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from shiboken6 import isValid  # noqa: E402

from tests.conftest import dispose_qobject, register_for_disposal  # noqa: E402
from vanadiel_nexus import __version__  # noqa: E402
from vanadiel_nexus.bridge.udp import GameBridge  # noqa: E402
from vanadiel_nexus.ui.context import AppContext  # noqa: E402


@pytest.fixture
def sample_ctx(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("VN_DATA_DIR", str(tmp_path / "data"))
    ctx = AppContext(__version__)
    yield ctx
    dispose_qobject(ctx)


def test_setup_disposes_the_bridge_timer_on_teardown(request):
    def verify_disposed():
        assert not isValid(ctx)
        assert not isValid(bridge)
        assert not isValid(sweep)

    # Register before requesting sample_ctx so this check runs right after its teardown.
    request.addfinalizer(verify_disposed)
    ctx = request.getfixturevalue("sample_ctx")
    bridge = ctx.bridge
    sweep = bridge._sweep
    assert not sweep.isActive()


def test_dispose_qobject_destroys_standalone_bridge_and_timer(qapp):
    bridge = GameBridge(listen_port=0)
    sweep = bridge._sweep
    try:
        assert sweep.isActive()
    finally:
        dispose_qobject(bridge)
    assert not isValid(bridge)
    assert not isValid(sweep)


_QUEUED_REFS: list = []


def test_register_for_disposal_queues_context_for_teardown_step1(qtbot, tmp_path, monkeypatch):
    monkeypatch.setenv("VN_DATA_DIR", str(tmp_path / "data"))
    ctx = register_for_disposal(AppContext(__version__))
    assert not ctx.bridge._sweep.isActive()
    _QUEUED_REFS[:] = [ctx, ctx.bridge, ctx.bridge._sweep]


def test_register_for_disposal_flushed_before_next_test_step2():
    assert len(_QUEUED_REFS) == 3
    for obj in _QUEUED_REFS:
        assert not isValid(obj)
    _QUEUED_REFS.clear()
