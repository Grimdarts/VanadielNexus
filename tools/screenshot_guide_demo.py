"""Capture the player-guide pages with the fictional Adventurer profile.

    py -3 tools/screenshot_guide_demo.py [output folder] [width] [height]

With no output folder, the PNGs are kept under a new temporary directory.
VN_PAGES and VN_TEXT_SCALE work as in screenshot_pages.py. VN_SETS defaults
to RDM:sets.Idle. Use setup in VN_PAGES to capture the setup checklist.
VN_GUIDE_SET=1 captures all eight pages at their guide image dimensions.
It uses the guide filenames and accepts output folders only under the system
temporary directory. It ignores VN_PAGES and the positional width and height.
"""
import os

from screenshot_pages import main


GUIDE_SIZES = {
    "gear": (1920, 1200),
    "inventory": (1920, 1200),
    "wishlist": (1920, 1200),
    "sets": (1920, 1200),
    "guides": (1920, 1200),
    "addons": (1920, 1200),
    "hotkeys": (1600, 1145),   # 1.2.19 adds a seventh "switch" row (dual-wield weapons)
    "setup": (840, 642),
}


if __name__ == "__main__":
    main(demo=True, guide_sizes=GUIDE_SIZES if os.environ.get("VN_GUIDE_SET") == "1" else None)
