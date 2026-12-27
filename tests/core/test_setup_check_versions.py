"""Owner 2026-12-18 (B1): the Setup step names the installed and the new addon version."""

from vanadiel_nexus.core import setup_check, windower


def _addon_step(root):
    return next(step for step in setup_check.run_checks(str(root)) if step["id"] == "addon")


def test_setup_step_names_both_versions(tmp_path, monkeypatch):
    assert "_addon.version = '1.24.10'" in setup_check.bundled_addon_lua()
    (tmp_path / "windower.exe").write_bytes(b"")
    monkeypatch.setattr(setup_check, "bundled_addon_lua", lambda: "_addon.version = '1.21.0'\n")
    lua = tmp_path / "addons" / windower.ADDON_NAME / f"{windower.ADDON_NAME}.lua"
    assert "Installs version 1.21.0" in _addon_step(tmp_path)["detail"]
    lua.parent.mkdir(parents=True)
    lua.write_text("_addon.version = '1.20.6'\n", encoding="utf-8")
    assert _addon_step(tmp_path)["detail"] == "Version 1.20.6 is installed; this app installs 1.21.0."
