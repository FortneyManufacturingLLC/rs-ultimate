# SPDX-License-Identifier: GPL-3.0-only
"""Assembly-level checks for the eRacing-Lab RS ULTIMATE Gen 2 model."""
from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest

from rs_ultimate import (
    RS,
    bom,
    build_instances,
    build_platform_assembly,
    build_platform_instances,
    build_unique_parts,
    sled_y_ranges,
)

ROOT = Path(__file__).resolve().parents[1]
EXPORTS = ROOT / "exports"

# Official "RS COMPETITION - Aluminum Profile requirement" schedule (11 pieces).
EXPECTED_EXTRUSION_QUANTITIES = {
    "extrusion-40120-1100": 4,  # A
    "extrusion-40160-500": 1,  # B
    "extrusion-4080-830": 2,  # C
    "extrusion-40160-930": 2,  # D
    "extrusion-4080-1220": 2,  # E
}

EXPECTED_MECHANICAL_QUANTITIES = {
    **EXPECTED_EXTRUSION_QUANTITIES,
    "corner-bracket": 8,  # 8 of the 12 supplied are located in the official top view
    "sliding-plate": 4,
    "slick-tire": 4,
    "suspension-puck": 4,
    "omni-pod": 1,
    "pivot-bridge": 1,
    "rs-actuator-body": 7,  # 4 vertical + 2 TL + 1 surge cylinder assemblies
    "rs-actuator-rod-vertical": 4,  # piston rods + conical feet
    "rs-actuator-rod-horizontal": 3,  # piston rods + eyelets (2 TL + surge)
    "tl-clevis": 2,
    "tl-saddle": 2,
    "surge-clevis": 1,
    "surge-riser": 1,
}


def _compound(instances):
    from build123d import Compound

    return Compound(children=[i.body for i in instances])


@pytest.fixture(scope="module")
def platform_instances():
    return build_platform_instances()


@pytest.fixture(scope="module")
def platform(platform_instances):
    return build_platform_assembly()


@pytest.fixture(scope="module")
def instances():
    return build_instances()


@pytest.fixture(scope="module")
def assembly(instances):
    return _compound(instances)


@pytest.fixture(scope="module")
def with_electronics_instances():
    return build_instances(include_electronics=True)


@pytest.fixture(scope="module")
def parts():
    return build_unique_parts()


def test_profile_schedule_matches_official_drawing() -> None:
    s = RS.profiles
    assert (s.sled_length_mm, s.b_cross_length_mm, s.inner_span_mm) == (1100.0, 500.0, 830.0)
    assert (s.d_beam_length_mm, s.e_rail_length_mm) == (930.0, 1220.0)
    assert s.bottom_width_mm == 1100.0 and s.bottom_length_mm == 1390.0
    assert s.sled_depth_mm == 280.0
    assert 2 * s.sled_depth_mm + s.inner_span_mm == pytest.approx(s.bottom_length_mm)  # 1390
    # 160 + 900 + 160 = 1220 (E rails flush with D beam outer edges)
    assert 2 * s.d_beam_width_mm + s.d_beam_gap_mm == pytest.approx(s.e_rail_length_mm)
    # 80 + 420 + 80 = 580 overall across the E rails; D is 930 overall
    assert 2 * 80.0 + s.e_rail_gap_mm == 580.0
    assert sum(m.quantity for m in s.layers) == 11
    assert [m.mark for m in s.layers] == ["A", "B", "C", "D", "E"]


def test_bottom_layer_layout() -> None:
    assert sled_y_ranges(RS) == [(-695.0, -575.0), (-535.0, -415.0), (415.0, 535.0), (575.0, 695.0)]


def test_platform_instances_and_envelope(platform_instances, platform) -> None:
    assert len(platform_instances) == 19
    keys = Counter(i.part_key for i in platform_instances)
    assert keys == Counter({**EXPECTED_EXTRUSION_QUANTITIES, "corner-bracket": 8})
    assert all(len(i.body.solids()) == 1 and i.body.is_valid for i in platform_instances)
    assert len(platform.solids()) == 19

    bb = platform.bounding_box()
    assert bb.min.X == pytest.approx(-550.0, abs=1e-3)
    assert bb.max.X == pytest.approx(550.0, abs=1e-3)
    assert bb.min.Y == pytest.approx(-695.0, abs=1e-3)
    assert bb.max.Y == pytest.approx(695.0, abs=1e-3)
    assert bb.min.Z == pytest.approx(0.0, abs=1e-3)
    assert bb.max.Z == pytest.approx(170.0, abs=1e-3)

    by_name = {i.name: i.body.bounding_box() for i in platform_instances}
    assert by_name["bottom-sled-front-outer"].min.Z == pytest.approx(0.0)
    assert by_name["bottom-sled-front-outer"].max.Z == pytest.approx(40.0)
    assert by_name["bottom-sled-front-outer"].size.X == pytest.approx(1100.0)
    assert by_name["bottom-crossmember-B"].size.X == pytest.approx(500.0)
    assert by_name["bottom-rail-C-left"].size.Y == pytest.approx(830.0)
    assert by_name["upper-beam-D-front"].size.X == pytest.approx(930.0)
    assert by_name["upper-beam-D-front"].min.Z == pytest.approx(90.0)
    assert by_name["upper-beam-D-front"].max.Z == pytest.approx(130.0)
    assert by_name["upper-rail-E-left"].size.Y == pytest.approx(1220.0)
    assert by_name["upper-rail-E-left"].min.Z == pytest.approx(130.0)
    assert by_name["upper-rail-E-left"].max.Z == pytest.approx(170.0)


def test_assembly_instances_and_envelope(instances, assembly) -> None:
    assert len(instances) == 53
    assert Counter(i.part_key for i in instances) == Counter(EXPECTED_MECHANICAL_QUANTITIES)
    assert all(len(i.body.solids()) == 1 and i.body.is_valid for i in instances)
    assert len({i.name for i in instances}) == len(instances)
    assert len(assembly.solids()) == 53

    bb = assembly.bounding_box()
    assert bb.min.X == pytest.approx(-550.0, abs=1e-3)
    assert bb.max.X == pytest.approx(550.0, abs=1e-3)
    assert bb.min.Y == pytest.approx(-695.0, abs=1e-3)
    assert bb.max.Y == pytest.approx(695.0, abs=1e-3)
    assert bb.min.Z == pytest.approx(0.0, abs=1e-3)
    assert bb.max.Z == pytest.approx(780.0, abs=1e-3)  # 200 puck top + 580 actuator

    by_name = {i.name: i.body.bounding_box() for i in instances}
    # two-piece actuators: vertical cylinder assemblies sit at 200 + 118..580 mm
    for corner in ("front-left", "front-right", "rear-right", "rear-left"):
        body = by_name[f"vertical-actuator-{corner}-body"]
        rod = by_name[f"vertical-actuator-{corner}-rod"]
        assert body.min.Z == pytest.approx(318.0, abs=1e-3)
        assert body.max.Z == pytest.approx(780.0, abs=1e-3)
        assert (body.min.X + body.max.X) / 2 == pytest.approx((rod.min.X + rod.max.X) / 2, abs=1e-6)
        assert rod.min.Z == pytest.approx(200.0, abs=1e-3)  # foot tip on the puck
        assert rod.max.Z == pytest.approx(415.0, abs=1e-3)  # hidden rod top (215 mm)
    # horizontal actuators: 3 bodies + 3 rods; rods carry the eye ring at z = 0
    horizontals = [i for i in instances if i.part_key.startswith("rs-actuator-")]
    assert Counter(i.part_key for i in horizontals) == Counter(
        {"rs-actuator-body": 7, "rs-actuator-rod-vertical": 4, "rs-actuator-rod-horizontal": 3}
    )
    surge_rod = by_name["surge-actuator-rod"]
    assert surge_rod.size.X == pytest.approx(24.0, abs=1e-3)  # eye hub Ø24 across the ring axis
    assert surge_rod.size.Z == pytest.approx(40.0, abs=1e-3)  # eye ring Ø40
    assert surge_rod.size.Y == pytest.approx(235.0, abs=1e-3)  # -20 .. 215 along the surge axis
    surge_body = by_name["surge-actuator-body"]
    assert surge_body.size.Y == pytest.approx(462.0, abs=1e-3)  # 118 .. 580 along the axis


def test_default_hardware_positions(instances) -> None:
    by_name = {i.name: i for i in instances}
    for corner, (sx, sy) in zip(
        ("front-left", "front-right", "rear-right", "rear-left"),
        ((-376.0, -510.0), (376.0, -510.0), (376.0, 510.0), (-376.0, 510.0)),
    ):
        names = [
            f"suspension-puck-{corner}",
            f"slick-tire-{corner}",
            f"vertical-actuator-{corner}-body",
            f"vertical-actuator-{corner}-rod",
        ]
        for name in names:
            bb = by_name[name].body.bounding_box()
            assert (bb.min.X + bb.max.X) / 2 == pytest.approx(sx, abs=1e-6), name
            assert (bb.min.Y + bb.max.Y) / 2 == pytest.approx(sy, abs=1e-6), name
    # sliding plates stay on the A sleds regardless of actuator spacing
    plate = by_name["sliding-plate-front-left"].body.bounding_box()
    assert (plate.min.X + plate.max.X) / 2 == pytest.approx(-283.0, abs=1e-6)
    assert (plate.min.Y + plate.max.Y) / 2 == pytest.approx(-559.5, abs=1e-6)


def test_electronic_display_layout(with_electronics_instances) -> None:
    with_e = with_electronics_instances
    assert len(with_e) == 53 + 9
    keys = Counter(i.part_key for i in with_e)
    assert keys["servo-driver"] == 7 and keys["amc-controller"] == 1 and keys["power-unit"] == 1
    bb = _compound(with_e).bounding_box()
    assert bb.max.Y > 1000.0  # laid out behind the platform for display only


def test_unique_parts_are_single_valid_solids(parts) -> None:
    expected = set(EXPECTED_MECHANICAL_QUANTITIES) | {"amc-controller", "servo-driver", "power-unit"}
    assert set(parts) == expected
    assert len(parts) == 21
    for key, part in parts.items():
        assert len(part.solids()) == 1, key
        assert part.is_valid, key
        assert part.volume > 0.0, key
    body = parts["rs-actuator-body"].bounding_box()
    assert (body.min.Z, body.max.Z) == (pytest.approx(118.0), pytest.approx(580.0))
    assert body.size.Y == pytest.approx(84.0, abs=1e-6)
    knob = parts["rs-actuator-rod-vertical"].bounding_box()
    assert (knob.min.Z, knob.max.Z) == (pytest.approx(0.0), pytest.approx(215.0))
    eye = parts["rs-actuator-rod-horizontal"].bounding_box()
    assert (eye.min.Z, eye.max.Z) == (pytest.approx(-20.0), pytest.approx(215.0))
    assert eye.size.X == pytest.approx(40.0, abs=1e-6)


def test_bom() -> None:
    rows = {row["part"]: row for row in bom()}
    assert rows["corner-bracket"]["quantity"] == 12
    assert rows["corner-bracket"]["modelled"] == 8
    for key, qty in EXPECTED_MECHANICAL_QUANTITIES.items():
        if key == "corner-bracket":
            continue
        assert rows[key]["quantity"] == qty, key
        assert rows[key]["modelled"] == qty, key
    assert rows["servo-driver"]["quantity"] == 7
    assert rows["amc-controller"]["quantity"] == 1
    assert rows["power-unit"]["quantity"] == 1
    assert sum(row["modelled"] for row in rows.values()) == 53 + 9
    assert len(rows) == 21


def test_committed_exports_exist_and_match(instances, platform) -> None:
    for rel in (
        "rs-ultimate.step",
        "rs-ultimate-platform.step",
        "rs-ultimate-with-electronics.step",
        "rs-ultimate-viewer.html",
        "metrics.json",
        "bom.json",
    ):
        path = EXPORTS / rel
        assert path.is_file(), f"missing exports/{rel}"
        assert path.stat().st_size > 100
    metrics = json.loads((EXPORTS / "metrics.json").read_text(encoding="utf-8"))
    assert metrics["platform"]["solid_count"] == 19
    assert metrics["assembly"]["solid_count"] == 53
    assert metrics["assembly_with_electronics"]["solid_count"] == 62
    assert metrics["assembly"]["size_mm"][2] == pytest.approx(780.0, abs=1e-3)
    assert metrics["platform"]["size_mm"] == pytest.approx([1100.0, 1390.0, 170.0], abs=1e-3)
    assert len(metrics["parts"]) == 21
    # metrics agree with the freshly built assemblies (volumes in mm^3)
    assert metrics["platform"]["volume_mm3"] == pytest.approx(platform.volume, rel=1e-6)
    assert metrics["assembly"]["volume_mm3"] == pytest.approx(
        sum(i.body.volume for i in instances), rel=1e-6
    )
    bom_json = json.loads((EXPORTS / "bom.json").read_text(encoding="utf-8"))
    assert len(bom_json) == 21
    assert len(list((EXPORTS / "parts").glob("*.step"))) == 21
    # chassis exports
    fits = json.loads((EXPORTS / "chassis" / "chassis-fits.json").read_text(encoding="utf-8"))
    assert set(fits) >= {"generic-40-series", "tk-racing-pro", "sim-lab-p1x-pro", "trak-racer-tr160"}
    assert all(report["ok"] for report in fits.values())
