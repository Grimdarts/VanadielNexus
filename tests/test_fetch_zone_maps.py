"""The map-finder script's picture filter (tools/fetch_zone_maps.py). No network."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import fetch_zone_maps as fzm  # noqa: E402

GARLAIGE_PAGE = ["GarlaigeCitadel1.png", "GarlaigeCitadelChests1.png", "GarlaigeCitadelCoffers.png",
                 "GarlaigeCitadel2.png", "Tractor_Icon.png", "Garlaige-citadel-pic.jpg", "Bastok-mines.png",
                 "Jeuno-lower.png", "GarlaigeCitadel10.png"]


def test_keeps_numbered_maps_in_order_and_drops_chests_photos_and_city_maps():
    assert fzm.map_candidates("Garlaige Citadel", GARLAIGE_PAGE) == [
        "GarlaigeCitadel1.png", "GarlaigeCitadel2.png", "GarlaigeCitadel10.png"]


def test_words_in_any_order():
    page = ["Jeuno-port.png", "Ffxi_gld_01.gif", "Jeuno-port-pic.jpg", "User-Anthoron-Blip-Green.png"]
    assert fzm.map_candidates("Port Jeuno", page) == ["Jeuno-port.png"]


def test_past_zone_titles():
    assert fzm.wiki_title("Batallia Downs [S]") == "Batallia Downs (S)"
    assert fzm.map_candidates("Batallia Downs [S]", ["Batallia_Downs_S.png", "Batallia_Downs.png"]) == [
        "Batallia_Downs.png", "Batallia_Downs_S.png"]
