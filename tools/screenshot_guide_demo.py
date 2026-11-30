"""Capture the player-guide pages with the fictional Adventurer profile.

    py -3 tools/screenshot_guide_demo.py [output folder] [width] [height]

With no output folder, the PNGs are kept under a new temporary directory.
VN_PAGES and VN_TEXT_SCALE work as in screenshot_pages.py. VN_SETS defaults
to RDM:sets.Idle. Use setup in VN_PAGES to capture the setup checklist.
"""
from screenshot_pages import main


if __name__ == "__main__":
    main(demo=True)
