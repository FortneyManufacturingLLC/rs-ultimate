# SPDX-License-Identifier: GPL-3.0-only
"""Checks for the reusable 40-series extrusion builders."""
from __future__ import annotations

import pytest
from build123d import Face

from rs_ultimate.profile_sections import SECTION_4080, SECTIONS, _family_section
from rs_ultimate.profiles import (
    PROFILES,
    _wire_from_loop,
    extrude_profile,
    profile_4040,
    profile_4080,
    profile_40120,
    profile_40160,
    section_face,
)

# profile: (section width, section height, cross-section area, side face count)
EXPECTED = {
    "4040": (40.0, 40.0, 666.033071, 143),
    "4080": (80.0, 40.0, 1262.264889, 222),
    "40120": (120.0, 40.0, 1858.385596, 307),
    "40160": (160.0, 40.0, 2454.819744, 393),
}


@pytest.mark.parametrize("profile", sorted(EXPECTED))
def test_section_matches_catalogue(profile: str) -> None:
    width, height, area, _ = EXPECTED[profile]
    face = section_face(profile)
    assert face.is_valid
    assert face.area == pytest.approx(area, rel=1e-6)
    bb = face.bounding_box()
    assert bb.min.X == pytest.approx(0.0, abs=1e-6)
    assert bb.min.Y == pytest.approx(0.0, abs=1e-6)
    assert bb.size.X == pytest.approx(width, abs=1e-6)
    assert bb.size.Y == pytest.approx(height, abs=1e-6)
    assert PROFILES[profile].section_area_mm2 == pytest.approx(area, rel=1e-6)


@pytest.mark.parametrize("profile", sorted(EXPECTED))
@pytest.mark.parametrize("length", [1.0, 137.5, 1100.0])
def test_extrusion_has_custom_length(profile: str, length: float) -> None:
    width, height, area, _ = EXPECTED[profile]
    part = extrude_profile(profile, length)
    assert len(part.solids()) == 1
    assert part.is_valid
    bb = part.bounding_box()
    assert bb.min.X == pytest.approx(0.0, abs=1e-6)
    assert bb.min.Y == pytest.approx(0.0, abs=1e-6)
    assert bb.min.Z == pytest.approx(0.0, abs=1e-9)
    assert bb.size.X == pytest.approx(width, abs=1e-6)
    assert bb.size.Y == pytest.approx(height, abs=1e-6)
    assert bb.size.Z == pytest.approx(length, abs=1e-6)
    assert part.volume == pytest.approx(area * length, rel=1e-6)


def test_convenience_builders_use_the_right_sections() -> None:
    assert profile_4040(580.0).volume == pytest.approx(666.033071 * 580.0, rel=1e-6)
    assert profile_4080(100.0).volume == pytest.approx(1262.264889 * 100.0, rel=1e-6)
    assert profile_40120(1450.0).volume == pytest.approx(1858.385596 * 1450.0, rel=1e-6)
    assert profile_40160(500.0).volume == pytest.approx(2454.819744 * 500.0, rel=1e-6)


def test_family_generator_reproduces_reference_sections() -> None:
    def area(loops) -> float:
        face = Face(_wire_from_loop(loops[0]), [_wire_from_loop(loop) for loop in loops[1:]])
        return face.area

    assert area(_family_section(2)) == pytest.approx(area(SECTION_4080), abs=0.05)
    assert len(_family_section(2)) == len(SECTION_4080) == 8
    four = _family_section(4)
    assert len(four) == 12  # outer + 4 corner cavities + 4 bores + 3 lattice voids
    assert four == SECTIONS["40160"]
    assert area(four) == pytest.approx(2454.819744, rel=1e-6)
    # 4-module area = 2-module + 2 x one-module increment
    assert area(four) == pytest.approx(area(_family_section(2)) + 2 * (area(_family_section(2)) - 666.033071), abs=0.1)


def test_validates_arguments() -> None:
    with pytest.raises(ValueError):
        extrude_profile("4040", 0.0)
    with pytest.raises(ValueError):
        extrude_profile("4040", -10.0)
    with pytest.raises(KeyError):
        extrude_profile("3030", 100.0)
    with pytest.raises(KeyError):
        section_face("3060")
