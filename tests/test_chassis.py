# SPDX-License-Identifier: GPL-3.0-only
"""Chassis adaptation and actuator-spacing checks."""
from __future__ import annotations

from dataclasses import replace

import pytest

from rs_ultimate import RS, build_instances
from rs_ultimate.chassis import (
    CHASSIS_PRESETS,
    build_chassis_overlay,
    check_all_presets,
    check_chassis,
)
from rs_ultimate.params import (
    ERACING_SPACING_X_RANGE_MM,
    ERACING_SPACING_Y_RANGE_MM,
    RSParams,
)


def test_published_and_effective_spacing_ranges() -> None:
    lim = RS.spacing_limits_mm()
    assert ERACING_SPACING_X_RANGE_MM == (660.0, 830.0)
    assert ERACING_SPACING_Y_RANGE_MM == (1020.0, 1100.0)
    assert lim["x_spec"] == (660.0, 830.0)
    assert lim["y_spec"] == (1020.0, 1100.0)
    # geometry limits: puck / slick ring (r = 52) on the D beams, clear of E rails
    assert lim["x_model"] == pytest.approx((684.0, 826.0))
    assert lim["y_model"] == pytest.approx((1004.0, 1116.0))
    assert lim["x_effective"] == pytest.approx((684.0, 826.0))
    assert lim["y_effective"] == pytest.approx((1020.0, 1100.0))
    assert RS.validate() is RS


@pytest.mark.parametrize(
    "x,y",
    [
        (660.0, 1040.0),  # inside eRacing range but puck would hit the E rails here
        (830.0, 1040.0),  # inside eRacing range but puck would leave the D beam
        (683.9, 1040.0),
        (826.1, 1040.0),
        (752.0, 1019.9),  # below eRacing's front-rear range
        (752.0, 1100.1),  # above eRacing's front-rear range
        (840.0, 1040.0),  # above eRacing's left-right range
    ],
)
def test_invalid_spacing_is_rejected(x: float, y: float) -> None:
    with pytest.raises(ValueError):
        RS.with_spacing(x, y)


def test_spacing_moves_pucks_rings_and_actuators_not_the_plates() -> None:
    custom = RS.with_spacing(800.0, 1080.0)
    assert isinstance(custom, RSParams) and custom is not RS
    assert (RS.actuator_spacing_x_mm, RS.actuator_spacing_y_mm) == (752.0, 1020.0)
    instances = build_instances(custom)
    assert len(instances) == 53
    assert all(len(i.body.solids()) == 1 and i.body.is_valid for i in instances)
    by_name = {i.name: i.body.bounding_box() for i in instances}

    for corner, (sx, sy) in (
        ("front-left", (-400.0, -540.0)),
        ("front-right", (400.0, -540.0)),
        ("rear-right", (400.0, 540.0)),
        ("rear-left", (-400.0, 540.0)),
    ):
        names = (
            f"suspension-puck-{corner}",
            f"slick-tire-{corner}",
            f"vertical-actuator-{corner}-body",
            f"vertical-actuator-{corner}-rod",
        )
        for name in names:
            bb = by_name[name]
            assert (bb.min.X + bb.max.X) / 2 == pytest.approx(sx, abs=1e-6), name
            assert (bb.min.Y + bb.max.Y) / 2 == pytest.approx(sy, abs=1e-6), name
    # sliding plates stay bolted to the bottom-layer A sleds
    plate = by_name["sliding-plate-front-left"]
    assert (plate.min.X + plate.max.X) / 2 == pytest.approx(-283.0, abs=1e-6)
    assert (plate.min.Y + plate.max.Y) / 2 == pytest.approx(-559.5, abs=1e-6)
    # the central hardware does not depend on the actuator spacing
    base_boxes = {i.name: i.body.bounding_box() for i in build_instances(RS)}
    for name in (
        "omni-pod",
        "pivot-bridge",
        "surge-actuator-body",
        "surge-actuator-rod",
        "tl-actuator-rear-body",
        "tl-actuator-rear-rod",
        "tl-actuator-front-body",
        "tl-actuator-front-rod",
    ):
        base = base_boxes[name]
        moved = by_name[name]
        assert moved.min.X == pytest.approx(base.min.X, abs=1e-6)
        assert moved.min.Y == pytest.approx(base.min.Y, abs=1e-6)
        assert moved.min.Z == pytest.approx(base.min.Z, abs=1e-6)


def test_boundary_spacing_fits_exactly() -> None:
    # 826 x 1100: pucks just fit on the D beams (X edge at 465, Y edge at 602 <= 610)
    wide = RS.with_spacing(826.0, 1100.0)
    instances = build_instances(wide)
    by_name = {i.name: i.body.bounding_box() for i in instances}
    puck = by_name["suspension-puck-rear-right"]
    assert puck.max.X == pytest.approx(413.0 + 52.0)  # == D-beam end 465
    assert puck.max.X == pytest.approx(RS.profiles.d_beam_length_mm / 2.0)
    assert puck.max.Y == pytest.approx(550.0 + 52.0)
    assert puck.max.Y < RS.profiles.d_beam_centre_y_mm + RS.profiles.d_beam_width_mm / 2.0
    assert all(len(i.body.solids()) == 1 and i.body.is_valid for i in instances)

    # 684 x 1020: ring just touches the E-rail outer face without overlapping in plan
    narrow = RS.with_spacing(684.0, 1020.0)
    bb = {i.name: i.body.bounding_box() for i in build_instances(narrow)}
    puck = bb["suspension-puck-front-right"]
    assert puck.min.X == pytest.approx(290.0)  # E-rail outer face
    assert puck.min.X == pytest.approx(RS.profiles.e_rail_outer_x_mm)


def test_preset_fit_reports() -> None:
    reports = check_all_presets()
    assert set(reports) == set(CHASSIS_PRESETS)
    for key, report in reports.items():
        assert report.ok, f"{key}: {[c.message for c in report.errors]}"
        assert report.to_dict()["ok"] is True
    tk = {c.name: c for c in reports["tk-racing-pro"].checks}
    assert "46.0 mm" in tk["actuator-to-rail clearance"].message
    assert "1 x 40 mm spacer" in tk["actuator-to-rail clearance"].message
    assert tk["actuator spacing (left-right)"].status == "ok"
    assert "40.0 mm per side" in tk["E-rail support"].message
    assert "3 crossmember" in tk["crossmembers"].message
    # P1X Pro and TR160 overlays draw side rails only (no published crossmembers)
    p1 = {c.name for c in reports["sim-lab-p1x-pro"].checks}
    assert "crossmembers" not in p1
    assert "chassis side rails" in {
        c.name: c for c in reports["sim-lab-p1x-pro"].checks
    }["E-rail support"].message.lower()


def test_chassis_spec_errors_and_warnings() -> None:
    tk = CHASSIS_PRESETS["tk-racing-pro"]

    # 660 mm is inside eRacing-Lab's range but not realisable by this geometry
    narrow = replace(tk, actuator_spacing_x_mm=660.0)
    rep = check_chassis(narrow)
    assert not rep.ok
    assert any("realisable" in c.message for c in rep.errors)
    with pytest.raises(ValueError):
        narrow.params()

    # side rails moved outboard to X = 340 collide with the actuator bodies
    clash = replace(tk, rail_centre_x_mm=340.0)
    rep = check_chassis(clash)
    assert not rep.ok and any("overlaps" in c.message for c in rep.errors)

    # rails at X = 315: 1 mm clearance, but they no longer sit over the E rails
    floating = replace(tk, rail_centre_x_mm=315.0)
    rep = check_chassis(floating)
    assert rep.ok and any("E rails" in c.message for c in rep.warnings)

    # rails far inboard: > 4 x 40 mm spacers needed
    far = replace(tk, rail_centre_x_mm=120.0)
    rep = check_chassis(far)
    assert rep.ok and any("spacers" in c.message for c in rep.warnings)

    # fitting 80 mm of spacers into a 46 mm gap is flagged
    over = replace(tk, spacer_mm=80.0)
    rep = check_chassis(over)
    assert rep.ok and any("clash" in c.message for c in rep.warnings)

    # 50 mm is not a valid spacer stack (must be multiples of 40)
    weird = replace(tk, spacer_mm=50.0)
    rep = check_chassis(weird)
    assert any("multiple" in c.message or "should be 0, 40" in c.message for c in rep.warnings)

    # a crossmember outside the rails is flagged
    stray = replace(tk, crossmember_centres_y_mm=(0.0, 900.0))
    rep = check_chassis(stray)
    assert rep.ok and any("outside" in c.message for c in rep.warnings)

    # short side rails do not reach the rear actuator
    short = replace(tk, length_mm=900.0)
    rep = check_chassis(short)
    assert rep.ok and any("side-rail reach" == c.name and c.status == "warning" for c in rep.checks)

    # custom actuator spacing on the chassis is picked up by the fit checks
    wide = replace(tk, actuator_spacing_x_mm=800.0, actuator_spacing_y_mm=1080.0)
    rep = check_chassis(wide)
    assert rep.ok and wide.params().actuator_spacing_x_mm == 800.0


def test_chassis_overlay_geometry() -> None:
    tk = CHASSIS_PRESETS["tk-racing-pro"]
    overlay = build_chassis_overlay(tk)
    assert len(overlay.solids()) == 5  # 2 side rails + 3 crossmembers
    bb = overlay.bounding_box()
    assert bb.min.X == pytest.approx(-290.0, abs=1e-6)
    assert bb.max.X == pytest.approx(290.0, abs=1e-6)
    assert bb.min.Y == pytest.approx(-725.0, abs=1e-6)
    assert bb.max.Y == pytest.approx(725.0, abs=1e-6)
    assert bb.min.Z == pytest.approx(170.0, abs=1e-6)  # sits on the E-rail tops
    assert bb.max.Z == pytest.approx(290.0, abs=1e-6)  # 120 mm tall 40120 rails
    xs = sorted((s.bounding_box().min.X, s.bounding_box().max.X) for s in overlay.solids())
    # side rails occupy X 250..290 and -290..-250 (40 mm wide)
    assert xs[-1] == pytest.approx((250.0, 290.0), abs=1e-6)
    assert xs[0] == pytest.approx((-290.0, -250.0), abs=1e-6)

    p1 = build_chassis_overlay(CHASSIS_PRESETS["sim-lab-p1x-pro"])
    assert len(p1.solids()) == 2
    bb = p1.bounding_box()
    assert bb.max.Z == pytest.approx(330.0, abs=1e-6)  # 160 mm tall 40160 rails
    assert bb.max.Y == pytest.approx(675.0, abs=1e-6)

    # overlay can be placed at another height for reference drawings
    raised = build_chassis_overlay(CHASSIS_PRESETS["generic-40-series"], z_base_mm=0.0)
    bb = raised.bounding_box()
    assert bb.min.Z == pytest.approx(0.0, abs=1e-6)
    assert bb.max.Z == pytest.approx(40.0, abs=1e-6)
    assert len(raised.solids()) == 5


def test_committed_chassis_exports() -> None:
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    chassis_dir = root / "exports" / "chassis"
    for key in CHASSIS_PRESETS:
        assert (chassis_dir / f"{key}-overlay.step").is_file()
        assert (chassis_dir / f"{key}-fit.json").is_file()
    assert (chassis_dir / "tk-racing-pro-on-platform.step").is_file()
    import json

    on_platform = json.loads((root / "exports" / "metrics.json").read_text(encoding="utf-8"))
    assert on_platform["chassis"]["tk-racing-pro-on-platform"]["solid_count"] == 58
