"""The kit must use the brand values in config/brand.json (docs/BRAND.md), which come from the website."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BRAND = json.loads((ROOT / "config" / "brand.json").read_text())
KIT = (ROOT / "engine" / "kit" / "kit.css").read_text()


def test_core_colours_are_in_the_kit():
    for name in ("ink", "paper", "blue", "blue_dim", "blue_deep", "blue_ink", "amber", "ink_soft"):
        assert BRAND["color"][name].lower() in KIT.lower(), name


def test_retired_colours_are_gone():
    for hexv in BRAND["color"]["retired"]:
        assert hexv.lower() not in KIT.lower(), hexv


def test_default_accent_is_the_brand_blue():
    root = re.search(r":root\{([^}]*)\}", KIT).group(1)
    assert f"--acc:{BRAND['color']['blue']}" in root


def test_display_faces_use_post_letter_spacing():
    # Posts set type far larger than the site, so they keep slightly tighter tracking (docs/BRAND.md, Type).
    post = BRAND["font"]["post_letter_spacing"]
    bs = re.search(r"\.bs\{([^}]*)\}", KIT).group(1)
    serif = re.search(r"\.is\{([^}]*)\}", KIT).group(1)
    assert f"letter-spacing:{post['hook']}!important" in bs
    assert f"letter-spacing:{post['display']}!important" in serif
    assert "Gloock" in serif and "Big Shoulders" in bs


def test_paper_surface_muted_text_matches_site():
    paper = re.search(r"\.slide\.v2\.paper\{([^}]*)\}", KIT).group(1)
    assert f"--dim:{BRAND['surfaces']['paper']['muted']}" in paper


def test_new_specs_default_to_the_current_design():
    for f in ("slides.js", "video.js"):
        src = (ROOT / "engine" / "kit" / f).read_text()
        assert "design || 1" not in src and "design) || 1" not in src, f
