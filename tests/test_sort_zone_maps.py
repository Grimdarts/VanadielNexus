"""Sorting FFXIclopedia map candidates into labelled tabs (tools/sort_zone_maps.py). Offline: sizes are given."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import sort_zone_maps as szm  # noqa: E402

SQUARE = (512, 512)


def sizes(*files, size=SQUARE):
    return {f: size for f in files}


def labels(tabs):
    return [t["label"] for t in tabs]


def test_annotated_tabs_come_first_and_get_plain_labels():
    files = ["BatalliaDownsFishing.gif", "Batallia-downs.png", "BatalliaDownsElementals.png", "Batallia-downs_NM.png"]
    tabs, dropped = szm.sort_zone("Batallia Downs", files, sizes(*files))
    assert labels(tabs) == ["NMs", "Map", "Elementals", "Fishing"]
    assert tabs[0]["file"] == "Batallia-downs_NM.png" and tabs[0]["source"] == "ffxiclopedia"
    assert dropped == []


def test_numbered_maps_say_which_map_and_extra_words_survive():
    files = ["GarlaigeCitadelNMs2.png", "GarlaigeCitadel1.png", "GarlaigeCitadel2.png",
             "Bibiki-bay-Purgonorgo-Isle_nm.png", "Alzadaal_Undersea_Ruins_Silver_Sea.jpg"]
    tabs, _ = szm.sort_zone("Garlaige Citadel", files[:3], sizes(*files))
    assert labels(tabs) == ["NMs", "Map 1", "Map 2"]
    tabs, _ = szm.sort_zone("Bibiki Bay", [files[3]], sizes(*files))
    assert labels(tabs) == ["NMs (Purgonorgo Isle)"]
    tabs, _ = szm.sort_zone("Alzadaal Undersea Ruins", [files[4]], sizes(*files))
    assert labels(tabs) == ["Map (Silver Sea)"]


def test_revision_suffix_is_the_same_map_number():
    files = ["Halvung1-2.png", "Halvung2-3.png", "Halvung3.png"]
    tabs, _ = szm.sort_zone("Halvung", files, sizes(*files))
    assert labels(tabs) == ["Map 1", "Map 2", "Map 3"]


def test_covers_tiny_and_banner_pictures_are_dropped():
    s = {"La_Vaule_cover.jpg": SQUARE, "Delkfutt's-Tower-lower.jpg": (512, 190), "Icon.png": (64, 64),
         "Rabao.png": SQUARE}
    tabs, dropped = szm.sort_zone("Rabao", list(s), s)
    assert labels(tabs) == ["Map"]
    assert {d["file"] for d in dropped} == {"La_Vaule_cover.jpg", "Delkfutt's-Tower-lower.jpg", "Icon.png"}


def test_missing_picture_is_dropped():
    tabs, dropped = szm.sort_zone("Mount Zhayolm", ["MountZhayolmElementals.png"], {})
    assert tabs == [] and dropped[0]["why"] == "the wiki has no such picture"


def test_largest_copy_wins():
    s = {"Valkurm_Dunes.png": (400, 400), "ValkurmDunes.png": (900, 900)}
    tabs, dropped = szm.sort_zone("Valkurm Dunes", list(s), s)
    assert [t["file"] for t in tabs] == ["ValkurmDunes.png"]
    assert "smaller copy" in dropped[0]["why"]


def test_past_zone_drops_present_day_maps_only_when_a_present_zone_exists():
    files = ["Beadeaux1.png", "Beadeaux2.png"]
    tabs, _ = szm.sort_zone("Beadeaux [S]", files, sizes(*files), {"Beadeaux", "Beadeaux [S]"})
    assert tabs == []
    files = ["Fort-Karugo-Narugo-1.png", "FortKarugo-Narugo-S-Logging.png", "FortKarugo-Narugo-S_Ratatoskr.png"]
    tabs, _ = szm.sort_zone("Fort Karugo-Narugo [S]", files, sizes(*files), {"Fort Karugo-Narugo [S]"})
    assert labels(tabs) == ["NMs (Ratatoskr)", "Map", "Logging"]
    files = ["Garlaige-Citadel-S-1.png", "GarlaigeCitadel1.png"]
    tabs, _ = szm.sort_zone("Garlaige Citadel [S]", files, sizes(*files), {"Garlaige Citadel", "Garlaige Citadel [S]"})
    assert [t["file"] for t in tabs] == ["Garlaige-Citadel-S-1.png"]


def test_overrides_relabel_current_dynamis_maps_and_drop_the_old_one():
    files = ["Dynamis-Bastok-NMs.gif", "DynamisBastok.png", "New_dynamis_bastok.gif"]
    tabs, dropped = szm.sort_zone("Dynamis - Bastok", files, sizes(*files))
    assert [(t["label"], t["file"]) for t in tabs] == [("NMs", "New_dynamis_bastok.gif"), ("Map", "DynamisBastok.png")]
    assert dropped[0]["file"] == "Dynamis-Bastok-NMs.gif"


def test_image_prefix_duplicates_are_merged():
    files = ["Image:YahseHuntingGroundsFishing.gif", "YahseHuntingGroundsFishing.gif"]
    tabs, _ = szm.sort_zone("Yahse Hunting Grounds", files, sizes(*files))
    assert labels(tabs) == ["Fishing"]


def test_shipped_data_rows_are_well_formed_and_annotated_first():
    with open(os.path.join(ROOT, "vanadiel_nexus", "resources", "world_map_data.json"), encoding="utf-8") as f:
        zones = json.load(f)["zones"]
    with_maps = [z for z in zones if z.get("maps")]
    assert len(with_maps) >= 150
    order = {k: i for i, k in enumerate(["NMs", "Map"])}
    for z in with_maps:
        for row in z["maps"]:
            assert set(row) == {"label", "file", "source"} and row["source"] == "ffxiclopedia" and row["label"]
        firsts = [order.get(r["label"].split(",")[0].split(" (")[0].split(" ")[0], 9) for r in z["maps"]]
        assert firsts == sorted(firsts), z["name"]
