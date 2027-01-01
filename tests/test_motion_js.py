# SPDX-License-Identifier: GPL-3.0-only
"""Checks for the 6-DOF motion sliders: manifest wiring and the tools/motion.js solver."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from rs_ultimate import RS
from rs_ultimate.params import ERACING_SPACING_X_RANGE_MM, ERACING_SPACING_Y_RANGE_MM

ROOT = Path(__file__).resolve().parents[1]
MOTION_JS = ROOT / "tools" / "motion.js"
MANIFEST = ROOT / "viewer.json"


def _js_config() -> dict:
    text = MOTION_JS.read_text(encoding="utf-8")
    marker = "const CFG = "
    start = text.index(marker) + len(marker)
    end = text.index("};", start) + 1
    return json.loads(text[start:end])


def test_motion_js_config_matches_rs_params() -> None:
    cfg = _js_config()
    assert cfg["puckX"] == pytest.approx(RS.actuator_spacing_x_mm / 2.0)  # 376
    assert cfg["puckY"] == pytest.approx(RS.actuator_spacing_y_mm / 2.0)  # 510
    assert cfg["tlArm"] == pytest.approx(RS.tl_axis_y_mm)  # 255
    assert cfg["verticalStroke"] == pytest.approx(RS.actuator_stroke_mm)  # 150
    assert cfg["horizontalStroke"] == pytest.approx(RS.auxiliary_stroke_mm)  # 100
    assert cfg["pivotZ"] == pytest.approx(RS.z_puck_top_mm)  # 200
    assert cfg["yawLimitDeg"] == 10.0


def test_viewer_manifest_motion_wiring() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    motion = manifest["motion"]
    assert motion["script"] == "tools/motion.js"
    assert (ROOT / motion["script"]).is_file()
    sliders = {s["id"]: s for s in motion["sliders"]}
    assert list(sliders) == ["heave", "pitch", "roll", "surge", "sway", "yaw"]
    # every slider is centred on neutral (default 0) and symmetric
    for s in sliders.values():
        assert s["default"] == 0.0
        assert s["min"] == pytest.approx(-s["max"])
    # pure-axis travel = actuator limits (slider ranges rounded to the step lattice so 0 is on it)
    assert sliders["heave"]["max"] == pytest.approx(RS.actuator_stroke_mm / 2.0)  # 75 mm
    assert sliders["pitch"]["max"] == pytest.approx(75.0 / 510.0 * 180.0 / 3.141592653589793, abs=0.05)  # 8.43 -> 8.40
    assert sliders["roll"]["max"] == pytest.approx(75.0 / 376.0 * 180.0 / 3.141592653589793, abs=0.05)  # 11.43 -> 11.40
    # every slider stays strictly inside its actuator limit at full travel (small-angle constraint)
    import math

    for sid in ("pitch", "roll", "yaw"):
        s = sliders[sid]
        ratio = s["min"] / s["step"]
        assert abs(ratio - round(ratio)) < 1e-9  # min, max and 0 lie on the step lattice
    assert 510.0 * math.radians(sliders["pitch"]["max"]) <= 75.0
    assert 376.0 * math.radians(sliders["roll"]["max"]) <= 75.0
    assert 255.0 * math.radians(sliders["yaw"]["max"]) <= 50.0
    assert sliders["surge"]["max"] == pytest.approx(RS.auxiliary_stroke_mm / 2.0)  # 50 mm
    assert sliders["sway"]["max"] == pytest.approx(RS.auxiliary_stroke_mm / 2.0)  # 50 mm
    assert sliders["yaw"]["max"] == pytest.approx(10.0)  # published 20 deg total

    # layers carry motion groups: moving nodes only; static nodes have none
    moving = {}
    for layer in manifest["layers"]:
        node = layer["node"]
        if "motion" in layer:
            moving.setdefault(node, set()).add(layer["motion"])
    expected = {
        "upper_frame": "upper",
        "suspension_pucks": "upper",
        "omni_pod": "upper",
        "pivot_bridge": "upper",
        "horizontal_actuators": "upper",
        "actuator_mounts": "upper",
        "vertical_actuators": "rig",
        "chassis_overlay": "rig",
    }
    assert moving == {k: {v} for k, v in expected.items()}
    for static_node in ("bottom_frame", "corner_brackets", "sliding_plates", "slick_tires", "electronics"):
        assert static_node not in moving
    # finish-agnostic: every layer of a moving node is tagged
    for layer in manifest["layers"]:
        assert ("motion" in layer) == (layer["node"] in expected)

    # presets: motion values are within slider ranges and reference known sliders
    presets = {p["id"]: p for p in manifest["presets"]}
    for preset in presets.values():
        for sid, val in preset.get("motion", {}).items():
            assert sid in sliders
            assert sliders[sid]["min"] <= val <= sliders[sid]["max"]
    assert presets["pose-lean-back"]["motion"] == {"pitch": 8.4, "roll": 0.0}
    assert presets["pose-heave-up"]["motion"] == {"heave": 75.0}
    assert presets["pose-yaw-right"]["motion"] == {"yaw": 10.0}
    # all presets still carry every show_* control
    show_ids = {c["id"] for c in manifest["controls"] if c["type"] == "checkbox"}
    for preset in presets.values():
        assert show_ids <= set(preset["controls"])


def test_embedded_script_in_built_viewer() -> None:
    for rel in ("docs/index.html", "exports/rs-ultimate-viewer.html"):
        text = (ROOT / rel).read_text(encoding="utf-8", errors="ignore")
        assert "FORTNEY_VIEWER_MOTION" in text
        assert "motion_heave" in text or "motion_${s.id}" in text
        assert '"motion":' in text or '"motion": ' in text
        assert "m_pitch" in text or "m_${s.id}" in text


def _run_node(script: str) -> str:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    proc = subprocess.run(
        [node, "-e", script], capture_output=True, text=True, timeout=120, check=False
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.strip()


def test_motion_solver_in_node() -> None:
    js = MOTION_JS.as_posix()
    script = r"""
const m = require("__MOTION_JS__");
const D2R = Math.PI / 180;
const pitchMax = (75 / 510) / D2R;
const rollMax = (75 / 376) / D2R;
const out = {};
const near = (a, b, tol) => Math.abs(a - b) <= tol;

// 1. pure-axis extremes are exactly the actuator limits
let s = m.constrain({heave: 75, pitch: 0, roll: 0, surge: 0, sway: 0, yaw: 0}, "heave");
let st = m.strokes(s);
out.heave_up = s.heave;
out.heave_all_corners = [st.vertical.FL, st.vertical.FR, st.vertical.RR, st.vertical.RL].every(v => near(v, 75, 1e-6));
s = m.constrain({heave: 0, pitch: pitchMax, roll: 0, surge: 0, sway: 0, yaw: 0}, "pitch");
st = m.strokes(s);
out.pitch_full = near(s.pitch, pitchMax, 1e-3);
out.pitch_front_up = near(st.vertical.FL, 75, 0.05) && near(st.vertical.FR, 75, 0.05);
out.pitch_rear_down = near(st.vertical.RL, -75, 0.05) && near(st.vertical.RR, -75, 0.05);
s = m.constrain({heave: 0, pitch: 0, roll: rollMax, surge: 0, sway: 0, yaw: 0}, "roll");
st = m.strokes(s);
out.roll_full = near(s.roll, rollMax, 1e-3);
out.roll_right_down = near(st.vertical.FR, -75, 0.05) && near(st.vertical.RR, -75, 0.05);
out.roll_left_up = near(st.vertical.FL, 75, 0.05) && near(st.vertical.RL, 75, 0.05);

// 2. full lean back, then heave up: pitch must return to centre as heave rises
out.lean_then_heave = [];
for (const h of [0, 20, 40, 60, 75]) {
  const r = m.constrain({heave: h, pitch: pitchMax, roll: 0, surge: 0, sway: 0, yaw: 0}, "heave");
  out.lean_then_heave.push([h, +r.pitch.toFixed(4), +r.roll.toFixed(4), +r.heave.toFixed(4)]);
}
// 3. full roll then heave up: roll returns to centre too
const rr = m.constrain({heave: 75, pitch: 0, roll: rollMax, surge: 0, sway: 0, yaw: 0}, "heave");
out.roll_then_heave75 = [+rr.roll.toFixed(4), +rr.heave.toFixed(4)];
// 4. yaw 10 deg leaves ~5.5 mm sway at most; sway 50 forces yaw back to 0
s = m.constrain({heave: 0, pitch: 0, roll: 0, surge: 0, sway: 50, yaw: 10}, "yaw");
out.yaw_then_sway50 = {yaw: +s.yaw.toFixed(3), sway: +s.sway.toFixed(3)};
s = m.constrain({heave: 0, pitch: 0, roll: 0, surge: 0, sway: 50, yaw: 10}, "sway");
out.sway_then_yaw10 = {yaw: +s.yaw.toFixed(3), sway: +s.sway.toFixed(3)};

// 5. randomised slider drags: dragged axis always held, all actuator limits respected
function rnd(seed) { let x = seed; return () => (x = (x * 1664525 + 1013904223) >>> 0) / 4294967296; }
const r = rnd(12345);
const ids = ["heave", "pitch", "roll", "surge", "sway", "yaw"];
const span = {heave: 75, pitch: pitchMax, roll: rollMax, surge: 50, sway: 50, yaw: 10};
let cur = {heave: 0, pitch: 0, roll: 0, surge: 0, sway: 0, yaw: 0};
let worstExcess = 0, worstHold = 0;
for (let trial = 0; trial < 600; trial++) {
  const id = ids[Math.floor(r() * 6)];
  const val = (r() * 2 - 1) * span[id];
  cur = m.constrain(Object.assign({}, cur, {[id]: val}), id);
  worstHold = Math.max(worstHold, Math.abs(cur[id] - val));
  const q = m.strokes(cur);
  for (const k of ["FL", "FR", "RR", "RL"]) worstExcess = Math.max(worstExcess, Math.abs(q.vertical[k]) - 75);
  for (const k of ["surge", "tlFront", "tlRear"]) worstExcess = Math.max(worstExcess, Math.abs(q[k]) - 50);
}
out.worst_excess_mm = worstExcess;
out.worst_hold_error = worstHold;

// 6. transforms (glTF metres: x = model X, y = model Z up, z = -model Y)
const app = (mm, p) => [0, 1, 2].map(i => +(mm[i] * p[0] + mm[4 + i] * p[1] + mm[8 + i] * p[2] + mm[12 + i]).toFixed(5));
const pose = (o) => Object.assign({heave: 0, pitch: 0, roll: 0, surge: 0, sway: 0, yaw: 0}, o);
let M = m.matrix("upper", pose({surge: 30, sway: 20}));
out.upper_translate = app(M, [0, 0, 0]);                    // [0.02, 0, -0.03]
M = m.matrix("upper", pose({yaw: 10}));
out.upper_yaw = app(M, [0.4, 0, 0]);                         // +X rotates toward +Y model => z more negative
M = m.matrix("rig", pose({heave: 75}));
out.rig_heave = app(M, [0, 0.2, 0]);                         // y +0.075
M = m.matrix("rig", pose({pitch: pitchMax}));
out.rig_pitch_front = app(M, [0, 0.2, 0.51]);                // model Y=-510 front: rises
out.rig_pitch_rear = app(M, [0, 0.2, -0.51]);                // model Y=+510 rear: drops
M = m.matrix("rig", pose({roll: rollMax}));
out.rig_roll_right = app(M, [0.376, 0.2, 0]);                // right side drops
out.rig_roll_left = app(M, [-0.376, 0.2, 0]);
out.static_null = m.matrix("bottom_frame", pose({heave: 75}));
console.log(JSON.stringify(out));
"""
    script = script.replace("__MOTION_JS__", js)
    res = json.loads(_run_node(script))
    assert res["heave_up"] == 75
    assert res["heave_all_corners"] is True
    assert res["pitch_full"] and res["pitch_front_up"] and res["pitch_rear_down"]
    assert res["roll_full"] and res["roll_right_down"] and res["roll_left_up"]
    # heave 0/20/40/60/75 -> pitch 8.4264/6.179/3.932/1.685/0 deg, roll stays 0
    expected_pitch = [8.4264, 6.179, 3.932, 1.685, 0.0]
    for (h, pitch, roll, heave), exp in zip(res["lean_then_heave"], expected_pitch):
        assert pitch == pytest.approx(exp, abs=2e-3), (h, pitch, exp)
        assert roll == pytest.approx(0.0, abs=1e-3)
        assert heave == pytest.approx(float(h), abs=1e-6)
    assert res["roll_then_heave75"] == pytest.approx([0.0, 75.0], abs=1e-3)
    assert res["yaw_then_sway50"]["yaw"] == pytest.approx(10.0, abs=1e-3)
    assert res["yaw_then_sway50"]["sway"] == pytest.approx(5.49, abs=0.02)  # 50 - 255*sin?? (small-angle 44.5)
    assert res["sway_then_yaw10"]["sway"] == pytest.approx(50.0, abs=1e-3)
    assert res["sway_then_yaw10"]["yaw"] == pytest.approx(0.0, abs=1e-3)
    assert res["worst_excess_mm"] < 1e-6
    assert res["worst_hold_error"] < 1e-6
    # matrices
    assert res["upper_translate"] == pytest.approx([0.02, 0.0, -0.03], abs=1e-6)
    assert res["upper_yaw"][0] == pytest.approx(0.4 * 0.98480775, abs=1e-5)
    assert res["upper_yaw"][2] == pytest.approx(-0.4 * 0.17364818, abs=1e-5)  # model +Y (rear) = -z
    assert res["rig_heave"] == pytest.approx([0.0, 0.275, 0.0], abs=1e-6)
    assert res["rig_pitch_front"][1] > 0.27  # front puck rises ~74.6 mm
    assert abs(res["rig_pitch_rear"][1] - 0.125) < 0.002  # rear puck drops ~74.6 mm
    assert res["rig_roll_right"][1] < 0.13 and res["rig_roll_left"][1] > 0.27
    assert res["static_null"] is None


def test_published_spacing_ranges_still_bound_the_motion_constants() -> None:
    # The motion constants come from the default 752 x 1020 mm actuator spacing.
    assert ERACING_SPACING_X_RANGE_MM[0] <= RS.actuator_spacing_x_mm <= ERACING_SPACING_X_RANGE_MM[1]
    assert ERACING_SPACING_Y_RANGE_MM[0] <= RS.actuator_spacing_y_mm <= ERACING_SPACING_Y_RANGE_MM[1]
    assert 75.0 * 2.0 == RS.actuator_stroke_mm
    assert 50.0 * 2.0 == RS.auxiliary_stroke_mm
