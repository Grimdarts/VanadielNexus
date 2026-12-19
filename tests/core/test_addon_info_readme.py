"""Addon card descriptions taken from a README read as plain words (owner 2026-12-18, A10)."""

from vanadiel_nexus.core import addon_info


def test_readme_sentence_drops_markdown_and_reads_across_wrapped_lines(tmp_path):
    (tmp_path / "README.md").write_text(
        "# PetBars\n\n"
        "A pet HP / MP / TP bar for Final Fantasy XI ([Windower 4](https://www.windower.net/)) in\n"
        "[xivbar](https://example.org/xivbar)'s style, with **the pet's name** above it. More text.\n\n"
        "## Commands\n", encoding="utf-8")
    assert addon_info._from_readme(str(tmp_path), "PetBars") == (
        "A pet HP / MP / TP bar for Final Fantasy XI (Windower 4) in xivbar's style, "
        "with the pet's name above it.")
