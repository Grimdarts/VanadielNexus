"""Owner 2026-12-18 (B1): the Setup step names the installed and the new addon version."""

import pytest

from vanadiel_nexus.core import setup_check, windower


def _addon_step(root):
    return next(step for step in setup_check.run_checks(str(root)) if step["id"] == "addon")


def test_setup_step_names_both_versions(tmp_path, monkeypatch):
    assert "_addon.version = '1.24.12'" in setup_check.bundled_addon_lua()
    (tmp_path / "windower.exe").write_bytes(b"")
    monkeypatch.setattr(setup_check, "bundled_addon_lua", lambda: "_addon.version = '1.21.0'\n")
    lua = tmp_path / "addons" / windower.ADDON_NAME / f"{windower.ADDON_NAME}.lua"
    assert "Installs version 1.21.0" in _addon_step(tmp_path)["detail"]
    lua.parent.mkdir(parents=True)
    lua.write_text("_addon.version = '1.20.6'\n", encoding="utf-8")
    assert _addon_step(tmp_path)["detail"] == "Version 1.20.6 is installed; this app installs 1.21.0."


def test_a_game_window_still_running_the_old_addon_is_named(tmp_path, monkeypatch):
    """2026-12-28: party bars kept blinking after an update because a game window kept its old addon."""
    (tmp_path / "windower.exe").write_bytes(b"")
    monkeypatch.setattr(setup_check, "bundled_addon_lua", lambda: "_addon.version = '1.24.11'\n")

    def step(*running):
        return next(s for s in setup_check.run_checks(str(tmp_path), running) if s["id"] == "addon")

    assert step(("Dawn", ""))["fix"] == "install_addon"   # the files come first
    setup_check.install_addon(str(tmp_path))
    assert step()["ok"] and step(("Dawn", "1.24.11"))["ok"]
    one = step(("Dawn", "1.24.11"), ("Pippin", ""))
    assert not one["ok"] and one["fix"] is None
    assert "Pippin still runs an older one" in one["detail"] and "Dawn" not in one["detail"]
    assert "Dawn and Pippin still run an older one" in step(("Dawn", "1.24.10"), ("Pippin", ""))["detail"]
    # Running a newer one than the installed files isn't "older".
    assert "Dawn still runs a different one" in step(("Dawn", "1.25.0"))["detail"]


@pytest.mark.parametrize("version, than, newer", [
    ("1.24.10", "1.24.9", True), ("1.24.9", "1.24.10", False), ("2.0", "1.99.99", True), ("1.24", "1.24.0", False),
    ("1.24.1", "1.24", True), ("", "1.0", False), ("1.0", "", False), ("1.x", "1.0", False), ("2.0-test", "1.0", False),
])
def test_versions_are_compared_as_numbers(version, than, newer):
    assert setup_check.is_newer(version, than) is newer


def _installed(root, monkeypatch, text, bundled="1.24.9"):
    (root / "windower.exe").write_bytes(b"")
    monkeypatch.setattr(setup_check, "bundled_addon_lua", lambda: f"_addon.version = '{bundled}'\n")
    lua = root / "addons" / windower.ADDON_NAME / f"{windower.ADDON_NAME}.lua"
    lua.parent.mkdir(parents=True)
    if text is not None:
        lua.write_text(text, encoding="utf-8")
    return lua


def test_a_newer_addon_is_never_replaced_unasked(tmp_path, monkeypatch):
    """2026-12-27: an older app's Install put 1.24.9 back over 1.24.10."""
    newer = "_addon.version = '1.24.10'\n"
    lua = _installed(tmp_path, monkeypatch, newer)
    step = _addon_step(tmp_path)
    assert step["ok"] and step["fix"] == "install_older_addon" and "newer than this app" in step["label"]
    assert "1.24.10 is installed" in step["detail"] and "older 1.24.9" in step["detail"]
    assert setup_check.newer_addon_installed(str(tmp_path)) == ("1.24.10", "1.24.9")
    assert not setup_check.install_addon(str(tmp_path))
    assert lua.read_text(encoding="utf-8") == newer and [p.name for p in lua.parent.iterdir()] == [lua.name]
    assert setup_check.install_addon(str(tmp_path), replace_newer=True)
    assert "1.24.9" in lua.read_text(encoding="utf-8") and _addon_step(tmp_path)["ok"]


@pytest.mark.parametrize("text", [
    None, "_addon.version = '1.24.8'\n", "_addon.version = '1.24.9'\n-- edited", "no version here", "_addon.version = 'mine'"])
def test_every_other_install_works_as_before(tmp_path, monkeypatch, text):
    lua = _installed(tmp_path, monkeypatch, text)
    step = _addon_step(tmp_path)
    assert not step["ok"] and step["fix"] == "install_addon"
    assert setup_check.install_addon(str(tmp_path))
    assert lua.read_text(encoding="utf-8") == "_addon.version = '1.24.9'\n" and _addon_step(tmp_path)["ok"]
