import json
import time

import pytest

from vanadiel_nexus.core import addon_panels


def sample(character="Luma", *, updated=None, running=True):
    return {
        "format": 1, "addon": "SamplePanel", "title": "Sample Panel", "command": "sample",
        "character": character, "job": "RDM/NIN", "updated": int(time.time()) if updated is None else updated,
        "running": running,
        "sections": [
            {"id": "controls", "title": "Controls", "rows": [
                {"id": "active", "kind": "switch", "label": "Automation", "value": "Ready",
                 "on": True, "tone": "on", "click": "toggle"},
                {"id": "range", "kind": "number", "label": "Follow distance", "value": "5 yalms",
                 "minus": "distance down", "plus": "distance up"},
                {"id": "element", "kind": "button", "label": "Element", "value": "Fire",
                 "click": "element next"},
            ]},
            {"id": "display", "title": "Display", "rows": [
                {"id": "status", "kind": "line", "label": "Status", "value": "In town", "tone": "dim"},
                {"id": "box", "kind": "switch", "label": "In-game boxes", "on": False,
                 "value": "Hidden", "tone": "off", "click": "box show"},
            ]},
        ],
    }


def write_panel(root, payload):
    path = root / "addons" / "SamplePanel" / "data" / f"nexus_panel_{payload['character']}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(payload), encoding="utf-8")
    temp.replace(path)
    return path


def test_discovery_liveness_and_replacement(tmp_path):
    now = int(time.time())
    catalog = addon_panels.PanelCatalog()
    assert catalog.scan(str(tmp_path)) == {}
    write_panel(tmp_path, sample(updated=now))
    write_panel(tmp_path, sample("Pippin", updated=now - 16))
    live, stale = catalog.scan(str(tmp_path))["samplepanel"]
    assert [live.character, stale.character] == ["Luma", "Pippin"]
    assert live.is_live(now) and not stale.is_live(now)
    write_panel(tmp_path, sample(updated=now, running=False))
    stopped, _ = catalog.scan(str(tmp_path))["samplepanel"]
    assert not stopped.is_live(now)


def test_brief_missing_file_keeps_last_snapshot(tmp_path):
    # Some writers park the old file and rename the new one in, so it is absent for an instant.
    catalog = addon_panels.PanelCatalog()
    path = write_panel(tmp_path, sample())
    assert [p.character for p in catalog.scan(str(tmp_path), now=100.0)["samplepanel"]] == ["Luma"]
    path.unlink()
    assert [p.character for p in catalog.scan(str(tmp_path), now=101.0)["samplepanel"]] == ["Luma"]
    assert catalog.scan(str(tmp_path), now=102.5) == {}


@pytest.mark.parametrize("damage", ["json", "size", "format", "kind", "identity", "sections", "tone"])
def test_discovery_ignores_malformed_files(tmp_path, damage, caplog):
    payload = sample()
    path = write_panel(tmp_path, payload)
    if damage == "json":
        path.write_text('{"format":', encoding="utf-8")
    elif damage == "size":
        path.write_bytes(b" " * (addon_panels.MAX_BYTES + 1))
    else:
        if damage == "format":
            payload["format"] = True
        elif damage == "kind":
            payload["sections"][0]["rows"][0]["kind"] = "unknown"
        elif damage == "tone":
            payload["sections"][0]["rows"][0]["tone"] = ["on"]
        elif damage == "identity":
            payload["character"] = "Pippin"
        else:
            payload["sections"] = {"id": "controls"}
        path.write_text(json.dumps(payload), encoding="utf-8")
    assert addon_panels.PanelCatalog().scan(str(tmp_path)) == {}
    assert not caplog.records


@pytest.mark.parametrize("command, click", [
    ("sample", "toggle; wait 2"), ("sample", "//toggle"), ("sample", "toggle|other"),
    ("sample", "toggle\nother"), ("sample", "x" * 121), ("sample extra", "toggle"),
])
def test_refused_click_is_logged(tmp_path, caplog, command, click):
    class Bridge:
        def sessions(self):
            pytest.fail("A refused command looked up a session")

    payload = sample()
    payload["command"] = command
    payload["sections"][0]["rows"][0]["click"] = click
    panel = addon_panels.read_panel(write_panel(tmp_path, payload))
    row = panel.sections[0].rows[0]
    assert addon_panels.send_action(Bridge(), panel, "controls", row, "click", log_dir=tmp_path)
    assert "Refused an invalid addon panel command" in caplog.text
    assert "Refused an invalid addon panel command" in (tmp_path / "addon-panel.log").read_text()


def test_command_cannot_change_under_a_visible_control(tmp_path, caplog):
    class Bridge:
        def sessions(self):
            pytest.fail("A changed command looked up a session")

    payload = sample()
    path = write_panel(tmp_path, payload)
    panel = addon_panels.read_panel(path)
    payload["command"] = "different"
    write_panel(tmp_path, payload)
    assert addon_panels.send_action(Bridge(), panel, "controls", panel.sections[0].rows[0], "click")
    assert "identity changed" in caplog.text
