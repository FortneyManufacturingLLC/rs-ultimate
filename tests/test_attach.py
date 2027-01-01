# SPDX-License-Identifier: GPL-3.0-only
"""Placement of the RS ULTIMATE Gen 2 beneath the TK Racing Pro rig."""
from __future__ import annotations

import pytest

from rs_ultimate import RS
from rs_ultimate.attach import (
    RIG_BOTTOM_ASSEMBLY_NODE,
    RIG_VERTICAL_ACTUATORS_NODE,
    TK_RACING_PRO_BASE_LENGTH_MM,
    TK_RACING_PRO_BASE_WIDTH_MM,
    TK_RACING_PRO_OFFSET_MM,
    rs_instances_in_tk_frame,
    rs_nodes_in_tk_frame,
)


@pytest.fixture(scope="module")
def nodes():
    return rs_nodes_in_tk_frame()


@pytest.fixture(scope="module")
def instances():
    return rs_instances_in_tk_frame()


def test_offset_and_node_names() -> None:
    assert (TK_RACING_PRO_BASE_WIDTH_MM, TK_RACING_PRO_BASE_LENGTH_MM) == (580.0, 1450.0)
    assert TK_RACING_PRO_OFFSET_MM == (290.0, 725.0, -300.0)
    assert -TK_RACING_PRO_OFFSET_MM[2] == pytest.approx(RS.z_mounted_base_mm)
    assert (RIG_VERTICAL_ACTUATORS_NODE, RIG_BOTTOM_ASSEMBLY_NODE) == (
        "rs_vertical_actuators",
        "rs_bottom_assembly",
    )


def test_two_viewer_groups(nodes, instances) -> None:
    assert set(nodes) == {"rs_vertical_actuators", "rs_bottom_assembly"}
    assert len(nodes["rs_vertical_actuators"]) == 8  # 4 cylinder assemblies + 4 piston rods
    assert len(nodes["rs_bottom_assembly"]) == 45  # 53 mechanical solids - 8 vertical actuator pieces
    assert len(instances) == 53
    for key, shapes in nodes.items():
        assert shapes, key
        assert all(len(s.solids()) == 1 and s.is_valid for s in shapes), key
    keys = [i.part_key for i in instances]
    assert keys.count("rs-actuator-body") == 7  # the same cylinder assembly on all 7 actuators
    assert keys.count("rs-actuator-rod") == 7  # the same piston rod + conical foot on all 7
    assert keys.count("extrusion-40120-1100") == 4
    assert "amc-controller" not in keys  # electronics are not part of the rig layers


def test_bottom_assembly_lands_under_the_rig_base_frame(nodes, instances) -> None:
    bottom = nodes["rs_bottom_assembly"]
    xs = [s.bounding_box().min.X for s in bottom] + [s.bounding_box().max.X for s in bottom]
    ys = [s.bounding_box().min.Y for s in bottom] + [s.bounding_box().max.Y for s in bottom]
    zs = [s.bounding_box().min.Z for s in bottom] + [s.bounding_box().max.Z for s in bottom]
    # platform footprint 1100 x 1390 centred under the 580 x 1450 rig
    assert min(xs) == pytest.approx(-260.0, abs=1e-3)  # -550 + 290
    assert max(xs) == pytest.approx(840.0, abs=1e-3)  # +550 + 290
    assert min(ys) == pytest.approx(30.0, abs=1e-3)  # -695 + 725
    assert max(ys) == pytest.approx(1420.0, abs=1e-3)  # +695 + 725
    assert min(zs) == pytest.approx(-300.0, abs=1e-3)  # platform underside on the floor (RS Z 0)
    assert max(zs) == pytest.approx(-84.0, abs=1e-3)  # surge mount block top (RS Z 216)
    assert max(zs) < 0.0  # clears the rig base frame, which starts at rig Z 0 (RS Z 300)

    by_name = {i.name: i.body.bounding_box() for i in instances}
    # E-rail top at rig Z -130: the rig base frame (rig Z 0..120, RS Z 300..420) is
    # clamped along the vertical actuator bodies 130 mm above the E rails, high
    # enough to clear the pucks (RS Z 200) through the full heave/pitch/roll envelope
    assert by_name["upper-rail-E-left"].max.Z == pytest.approx(-130.0, abs=1e-3)
    assert by_name["upper-rail-E-left"].min.Z == pytest.approx(-170.0, abs=1e-3)
    # TK Racing Pro base side rails (X 0..40 and 540..580, Y 0..1450, Z 0..120)
    # sit above the E rails: in the rig frame the 80 mm wide E rails span X 0..80
    # (left) and 500..580 (right); the rig's 40 mm side rails are directly above the
    # outer 40 mm of each E rail, matching the tk-racing-pro chassis overlay preset.
    e_left = by_name["upper-rail-E-left"]
    e_right = by_name["upper-rail-E-right"]
    assert (e_left.min.X, e_left.max.X) == (pytest.approx(0.0, abs=1e-3), pytest.approx(80.0, abs=1e-3))
    assert (e_right.min.X, e_right.max.X) == (
        pytest.approx(500.0, abs=1e-3),
        pytest.approx(580.0, abs=1e-3),
    )


def test_vertical_actuators_beside_the_base_rails(nodes, instances) -> None:
    actuators = nodes["rs_vertical_actuators"]
    all_boxes = sorted(
        (s.bounding_box() for s in actuators), key=lambda b: (round(b.min.Y), round(b.min.X), round(b.max.Z))
    )
    # each of the 4 corners has a cylinder assembly + a piston rod (same centre)
    centres = sorted(
        {((round((b.min.X + b.max.X) / 2, 3), round((b.min.Y + b.max.Y) / 2, 3))) for b in all_boxes}
    )
    assert centres == [(-86.0, 215.0), (-86.0, 1235.0), (666.0, 215.0), (666.0, 1235.0)]
    bodies = [b for b in all_boxes if b.max.Z > 400.0]
    rods = [b for b in all_boxes if b.max.Z <= 400.0]
    assert len(bodies) == 4 and len(rods) == 4
    for b in rods:
        assert b.min.Z == pytest.approx(-100.0, abs=1e-3)  # RS puck top 200 -> rig Z -100
        assert b.max.Z == pytest.approx(115.0, abs=1e-3)  # RS rod top 415 -> rig Z 115
    for b in bodies:
        assert b.min.Z == pytest.approx(18.0, abs=1e-3)  # RS front cap 318 -> rig Z 18
        assert b.max.Z == pytest.approx(480.0, abs=1e-3)  # RS motor top 780 -> rig Z 480
    # clearance checks below use the 4 cylinder assemblies (the widest pieces)
    boxes = bodies
    # 46 mm body clearance / 44 mm mount-block clearance to the rig base side rails
    # (TK X 0..40 and 540..580)
    left = boxes[0]
    right = boxes[1]
    assert 0.0 - left.max.X == pytest.approx(44.0, abs=1e-3)  # 84 mm mount block inboard face
    assert right.min.X - 580.0 == pytest.approx(44.0, abs=1e-3)
    lc = (left.min.X + left.max.X) / 2.0
    rc = (right.min.X + right.max.X) / 2.0
    assert (lc + 40.0) - 0.0 == pytest.approx(-46.0, abs=1e-3)  # 80 mm body inner face
    assert (rc - 40.0) - 580.0 == pytest.approx(46.0, abs=1e-3)
    # one eRacing-Lab 40 mm universal spacer suggested by the chassis fit check
    from rs_ultimate.chassis import CHASSIS_PRESETS, check_chassis

    report = check_chassis(CHASSIS_PRESETS["tk-racing-pro"], RS)
    assert report.ok
    clearance = next(c for c in report.checks if c.name == "actuator-to-rail clearance")
    assert "46.0 mm" in clearance.message and "1 x 40 mm spacer" in clearance.message
