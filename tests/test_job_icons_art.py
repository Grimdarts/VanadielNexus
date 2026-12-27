"""Verify all 22 S78 job icon tiles exist, match spec (64x64 RGBA transparent), and read on dark & snow."""
from pathlib import Path

from PIL import Image

from tools.make_overlay_art import ALL_JOBS, JOBS_OUT, draw_job_icons, render_job_icon_sheet


def test_all_22_job_icons_exist_and_match_contract():
    assert len(ALL_JOBS) == 22
    for job in ALL_JOBS:
        path = JOBS_OUT / f"{job}.png"
        assert path.is_file(), f"Missing job icon: {path}"
        im = Image.open(path)
        assert im.mode == "RGBA", f"{job}: expected RGBA, got {im.mode}"
        assert im.size == (64, 64), f"{job}: expected 64x64, got {im.size}"
        # Transparent rounded outer corners
        for pt in ((0, 0), (63, 0), (0, 63), (63, 63)):
            assert im.getpixel(pt)[3] == 0, f"{job}: corner {pt} should be transparent"
        # Opaque center tile
        assert im.getpixel((32, 32))[3] == 255, f"{job}: center should be opaque"
        # Distinct bright & dark pixels survive downsampling to 16x16
        small = im.resize((16, 16), Image.Resampling.LANCZOS)
        lumas = [
            0.299 * r + 0.587 * g + 0.114 * b
            for y in range(16)
            for x in range(16)
            for r, g, b, a in (small.getpixel((x, y)),)
            if a >= 200
        ]
        assert lumas, f"{job}: empty 16x16 icon"
        assert max(lumas) - min(lumas) >= 120, f"{job}: low contrast at 16x16 ({min(lumas):.1f}..{max(lumas):.1f})"


def test_draw_job_icons_and_sheet_into_temp_dir(tmp_path: Path):
    written = draw_job_icons(tmp_path / "jobs")
    assert len(written) == 22
    sheet = render_job_icon_sheet(tmp_path / "01-job-icons.png", tmp_path / "jobs")
    assert sheet.is_file()
    im = Image.open(sheet)
    assert im.width >= 900 and im.height >= 400
