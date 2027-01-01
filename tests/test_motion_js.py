# SPDX-License-Identifier: GPL-3.0-only
"""Checks for the 6-DOF motion sliders: manifest wiring and the tools/motion.js solver."""
from __future__ import annotations

import json
import math
import shutil
import subprocess
from pathlib import Path

import pytest

from rs_ultimate import RS
from rs_ultimate.params import ERACING_SPACING_X_RANGE_MM, ERACING_SPACING_Y_RANGE_MM

ROOT = Path(__file__).resolve().parents[1]
MOTION_JS = ROOT / "tools" / "motion.js"
MANIFEST = ROOT / "viewer.json"

EXPECTED_VIEWER_NODES = {
    "bottom_frame",
    "upper_frame",
    "corner_brackets",
    "sliding_plates",
    "slick_tires",
    "suspension_pucks",
    "omni_pod",
    "pivot_bridge",
    "vertical_actuator_bodies",
    "vertical_actuator_rods",
    "tl_actuator_rear_body",
    "tl_actuator_rear_rod",
    "tl_actuator_front_body",
    "tl_actuator_front_rod",
    "surge_actuator_body",
    "surge_actuator_rod",
    "actuator_upper_mounts",
    "actuator_lower_mounts",
    "electronics",
    "chassis_overlay",
}

EXPECTED_MOTION_GROUPS = {
    "upper_frame": "upper",
    "slick_tires": "upper",  # the black slick rings ride with the upper layer
    "suspension_pucks": "upper",
    "omni_pod": "upper",
    "pivot_bridge": "upper",
    "actuator_upper_mounts": "upper",
    "vertical_actuator_rods": "upper",
    "vertical_actuator_bodies": "rig",
    "chassis_overlay": "rig",
    "tl_actuator_rear_body": "tl_rear_body",
    "tl_actuator_rear_rod": "tl_rear_rod",
    "tl_actuator_front_body": "tl_front_body",
    "tl_actuator_front_rod": "tl_front_rod",
    "surge_actuator_body": "surge_body",
    "surge_actuator_rod": "surge_rod",
}
STATIC_NODES = {
    "bottom_frame",
    "corner_brackets",
    "sliding_plates",
    "actuator_lower_mounts",
    "electronics",
}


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
    assert cfg["pivotZ"] == pytest.approx(RS.z_puck_top_mm)  # 200
    assert cfg["verticalStroke"] == pytest.approx(RS.actuator_stroke_mm)  # 150
    assert cfg["horizontalStroke"] == pytest.approx(RS.auxiliary_stroke_mm)  # 100
    assert cfg["yawLimitDeg"] == 10.0
    assert cfg["tlArm"] == pytest.approx(RS.tl_axis_y_mm)  # 255
    assert cfg["tlEyeX"] == pytest.approx(RS.profiles.e_rail_gap_mm / 2.0 - 42.0)  # 168
    assert cfg["tlAxisZ"] == pytest.approx(RS.tl_axis_z_mm)  # 82
    assert cfg["surgeEyeY"] == pytest.approx(RS.surge_rod_end_y_mm)  # -520
    assert cfg["surgeAxisZ"] == pytest.approx(RS.surge_axis_z_mm)  # 172
    assert cfg["trunnionZ"] == pytest.approx(RS.actuator_trunnion_z_mm)  # 450
    assert cfg["trunnionZ"] == pytest.approx(RS.actuator_trunnion_z_mm)


def test_viewer_manifest_motion_wiring() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    motion = manifest["motion"]
    assert motion["script"] == "tools/motion.js"
    assert (ROOT / motion["script"]).is_file()
    sliders = {s["id"]: s for s in motion["sliders"]}
    assert list(sliders) == ["heave", "pitch", "roll", "surge", "sway", "yaw"]
    # every slider is centred on neutral (default 0), symmetric and on the step lattice
    for s in sliders.values():
        assert s["default"] == 0.0
        assert s["min"] == pytest.approx(-s["max"])
        ratio = s["min"] / s["step"]
        assert abs(ratio - round(ratio)) < 1e-9
    # pure-axis travel = actuator limits (pitch/roll rounded down to the 0.05 deg step)
    assert sliders["heave"]["max"] == pytest.approx(RS.actuator_stroke_mm / 2.0)  # 75 mm
    assert sliders["pitch"]["max"] == pytest.approx(8.4)
    assert sliders["roll"]["max"] == pytest.approx(11.4)
    assert sliders["surge"]["max"] == pytest.approx(RS.auxiliary_stroke_mm / 2.0)  # 50 mm
    assert sliders["sway"]["max"] == pytest.approx(RS.auxiliary_stroke_mm / 2.0)  # 50 mm
    assert sliders["yaw"]["max"] == pytest.approx(10.0)  # published 20 deg total
    assert 510.0 * math.radians(sliders["pitch"]["max"]) <= 75.0
    assert 376.0 * math.radians(sliders["roll"]["max"]) <= 75.0
    assert 255.0 * math.radians(sliders["yaw"]["max"]) <= 50.0

    # layers: 20 nodes x 2 finishes, moving nodes tagged with their motion group
    nodes = {layer["node"] for layer in manifest["layers"] if layer["node"]}
    assert nodes == EXPECTED_VIEWER_NODES
    assert len(manifest["layers"]) == 2 * len(EXPECTED_VIEWER_NODES)
    seen = {}
    for layer in manifest["layers"]:
        node = layer["node"]
        seen.setdefault(node, set())
        if "motion" in layer:
            seen[node].add(layer["motion"])
    assert seen == {node: ({EXPECTED_MOTION_GROUPS[node]} if node in EXPECTED_MOTION_GROUPS else set()) for node in EXPECTED_VIEWER_NODES}
    assert STATIC_NODES | set(EXPECTED_MOTION_GROUPS) == EXPECTED_VIEWER_NODES

    # presets: motion values are within slider ranges and reference known sliders
    presets = {p["id"]: p for p in manifest["presets"]}
    for preset in presets.values():
        for sid, val in preset.get("motion", {}).items():
            assert sid in sliders
            assert sliders[sid]["min"] <= val <= sliders[sid]["max"]
    assert presets["pose-lean-back"]["motion"] == {"pitch": 8.4, "roll": 0.0}
    assert presets["pose-heave-up"]["motion"] == {"heave": 75.0}
    assert presets["pose-yaw-right"]["motion"] == {"yaw": 10.0}
    show_ids = {c["id"] for c in manifest["controls"] if c["type"] == "checkbox"}
    assert show_ids == {f"show_{node}" for node in EXPECTED_VIEWER_NODES}
    for preset in presets.values():
        assert show_ids <= set(preset["controls"])


def test_embedded_script_in_built_viewer() -> None:
    for rel in ("docs/index.html", "exports/rs-ultimate-viewer.html"):
        text = (ROOT / rel).read_text(encoding="utf-8", errors="ignore")
        assert "FORTNEY_VIEWER_MOTION" in text
        assert "motion_${s.id}" in text
        assert '"motion":' in text or '"motion": ' in text
        assert "m_${s.id}" in text


def _run_node(script: str) -> str:
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not installed")
    proc = subprocess.run([node, "-e", script], capture_output=True, text=True, timeout=120, check=False)
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.strip()


def test_motion_solver_in_node() -> None:
    js = MOTION_JS.as_posix()
    script = r"""
const m = require("__MOTION_JS__");
const D2R = Math.PI / 180;
const P_MAX = 8.4, R_MAX = 11.4, Y_MAX = 10, H_MAX = 75, X_MAX = 50;
const SPAN = { heave: H_MAX, pitch: P_MAX, roll: R_MAX, surge: X_MAX, sway: X_MAX, yaw: Y_MAX };
const zero = () => ({ heave: 0, pitch: 0, roll: 0, surge: 0, sway: 0, yaw: 0 });
const out = {};

function measure(pose) {
  const st = m.strokes(pose);
  const vmax = Math.max(...["FL", "FR", "RR", "RL"].map(k => Math.abs(st.vertical[k])));
  const hmax = Math.max(Math.abs(st.surge), Math.abs(st.tlFront), Math.abs(st.tlRear));
  return { vmax, hmax, st };
}

// 1. pure-axis extremes: dragged axis held exactly, strokes at/inside the limit
out.pure = {};
for (const id of Object.keys(SPAN)) {
  for (const sgn of [-1, 1]) {
    const req = Object.assign(zero(), { [id]: sgn * SPAN[id] });
    const res = m.constrain(req, id);
    const mm = measure(res);
    out.pure[id + (sgn > 0 ? "+" : "-")] = {
      held: Math.abs(res[id] - req[id]) < 1e-6, vmax: +mm.vmax.toFixed(3), hmax: +mm.hmax.toFixed(3)
    };
  }
}

// 2. full lean back, then heave up: pitch must return to centre as heave rises
out.lean_then_heave = [];
for (const h of [0, 20, 40, 60, 75]) {
  const r = m.constrain(Object.assign(zero(), { heave: h, pitch: P_MAX }), "heave");
  out.lean_then_heave.push([h, +r.pitch.toFixed(4), +r.roll.toFixed(4), +r.heave.toFixed(4)]);
}
const rr = m.constrain(Object.assign(zero(), { heave: 75, roll: R_MAX }), "heave");
out.roll_then_heave75 = [+rr.roll.toFixed(4), +rr.heave.toFixed(4)];

// 3. coupled horizontal sliders (exact geometric stroke)
let s = m.constrain(Object.assign(zero(), { sway: 50, yaw: Y_MAX }), "sway");
out.sway50_yaw_req = { sway: +s.sway.toFixed(4), yaw: +s.yaw.toFixed(4) };
s = m.constrain(Object.assign(zero(), { sway: 50, yaw: Y_MAX }), "yaw");
out.yaw10_sway_req = { sway: +s.sway.toFixed(4), yaw: +s.yaw.toFixed(4) };
// surge 50 + sway 30 + yaw 10 together exceed the strokes: surge is held, sway and yaw pull back
s = m.constrain(Object.assign(zero(), { surge: 50, sway: 30, yaw: Y_MAX }), "surge");
out.surge50_sway30_yaw_req = { surge: +s.surge.toFixed(4), sway: +s.sway.toFixed(4), yaw: +s.yaw.toFixed(4) };

// 4. randomised slider drags: dragged axis always held, all actuator limits respected
function rnd(seed) { let x = seed; return () => (x = (x * 1664525 + 1013904223) >>> 0) / 4294967296; }
const r = rnd(2027);
const ids = Object.keys(SPAN);
let cur = zero();
let worstExcess = 0, worstHold = 0;
for (let trial = 0; trial < 600; trial++) {
  const id = ids[Math.floor(r() * ids.length)];
  const val = (r() * 2 - 1) * SPAN[id];
  cur = m.constrain(Object.assign({}, cur, { [id]: val }), id);
  worstHold = Math.max(worstHold, Math.abs(cur[id] - val));
  const mm = measure(cur);
  worstExcess = Math.max(worstExcess, mm.vmax - H_MAX, mm.hmax - X_MAX);
}
out.worst_excess_mm = worstExcess;
out.worst_hold_error = worstHold;

// 5. transforms: glTF metres, x = model X, y = model Z up, z = -model Y
const app = (mm, p) => [0, 1, 2].map(i => +(mm[i] * p[0] + mm[4 + i] * p[1] + mm[8 + i] * p[2] + mm[12 + i]).toFixed(5));
const pose = (o) => Object.assign(zero(), o);
let M = m.matrix("upper", pose({ surge: 30, sway: 20 }));
out.upper_translate = app(M, [0, 0, 0]);
M = m.matrix("upper", pose({ yaw: 10 }));
out.upper_yaw = app(M, [0.4, 0, 0]);
M = m.matrix("rig", pose({ heave: 75 }));
out.rig_heave = app(M, [0, 0.2, 0]);
M = m.matrix("rig", pose({ pitch: P_MAX }));
out.rig_pitch_front = app(M, [0, 0.2, 0.51]);
out.rig_pitch_rear = app(M, [0, 0.2, -0.51]);
M = m.matrix("rig", pose({ roll: R_MAX }));
out.rig_roll_right = app(M, [0.376, 0.2, 0]);
out.rig_roll_left = app(M, [-0.376, 0.2, 0]);

// 6. two-piece actuators: cylinder bodies pivot on fixed trunnions, piston rods follow the upper layer
const tlTrunnion = [0.282, 0.082, -0.255];   // rear TL trunnion, model (282, 255, 82)
const tlEye = [-0.168, 0.082, -0.255];       // rear TL eye, model (-168, 255, 82)
const surgeTrunnion = [0, 0.172, 0.07];      // model (0, -70, 172)
const surgeEye = [0, 0.172, 0.52];           // model (0, -520, 172)
out.actuators = {};
out.actuators.tl_neutral = [app(m.matrix("tl_rear_body", zero()), tlTrunnion), app(m.matrix("tl_rear_rod", zero()), tlEye)];
const sway40 = pose({ sway: 40 });
out.actuators.tl_body_sway40 = app(m.matrix("tl_rear_body", sway40), tlTrunnion);
out.actuators.tl_rod_sway40 = app(m.matrix("tl_rear_rod", sway40), tlEye);
out.actuators.tl_rod_sway40_expected_upper = app(m.matrix("upper", sway40), tlEye);
const surge40 = pose({ surge: 40 });
out.actuators.surge_body_surge40 = app(m.matrix("surge_body", surge40), surgeTrunnion);
out.actuators.surge_rod_surge40 = app(m.matrix("surge_rod", surge40), surgeEye);
out.actuators.surge_body_neutral = app(m.matrix("surge_body", zero()), surgeTrunnion);
// yaw + sway: rod eye must land on the upper-layer transform of its neutral eye
const combo = pose({ sway: 18, surge: -12, yaw: 7 });
for (const [grp, eye] of [["tl_rear_rod", tlEye], ["tl_front_rod", [0.168, 0.082, 0.255]], ["surge_rod", surgeEye]]) {
  out.actuators[grp + "_combo_eye"] = app(m.matrix(grp, combo), eye);
  out.actuators[grp + "_combo_upper"] = app(m.matrix("upper", combo), eye);
}
out.actuators.sway40_strokes = m.strokes(sway40);
out.actuators.surge40_strokes = m.strokes(surge40);
out.actuators.combo_strokes = m.strokes(combo);

// 7. static groups and the vertical two-piece setup
out.static_null = ["bottom_frame", "sliding_plates", "electronics", "actuator_lower_mounts"].map(g => m.matrix(g, pose({ heave: 75 })));
// vertical: body top / rod foot in rig pose heave 75 (body rises, foot stays)
out.vertical = {
  body_at_heave75: app(m.matrix("rig", pose({ heave: 75 })), [0.376, 0.58, 0.51]),
  foot_at_heave75: app(m.matrix("upper", pose({ heave: 75 })), [0.376, 0.2, 0.51]),
  rod_follows_upper_under_yaw: app(m.matrix("upper", pose({ yaw: 7 })), [0.376, 0.2, 0.51])
};
console.log(JSON.stringify(out));
"""
    script = script.replace("__MOTION_JS__", js)
    res = json.loads(_run_node(script))
    print(json.dumps(res, indent=1))  # visible with pytest -s on failure debugging

    # 1. pure-axis extremes
    for id in ("heave", "pitch", "roll", "surge", "sway", "yaw"):
        for sgn in ("+", "-"):
            row = res["pure"][id + sgn]
            assert row["held"] is True, (id, sgn)
            assert row["vmax"] <= 75.0 + 1e-6, (id, sgn, row)
            assert row["hmax"] <= 50.0 + 1e-6, (id, sgn, row)
    assert res["pure"]["heave+"]["vmax"] == pytest.approx(75.0, abs=0.01)
    assert res["pure"]["pitch+"]["vmax"] == pytest.approx(74.8, abs=0.05)
    assert res["pure"]["roll+"]["vmax"] == pytest.approx(74.8, abs=0.05)
    assert res["pure"]["sway+"]["hmax"] == pytest.approx(50.0, abs=0.01)
    assert res["pure"]["surge+"]["hmax"] == pytest.approx(50.0, abs=0.01)

    # 2. lean back -> heave up brings the lean back to centre
    expected_pitch = [8.4, 6.1790, 3.9321, 1.6852, 0.0]
    for (h, pitch, roll, heave), exp in zip(res["lean_then_heave"], expected_pitch):
        assert pitch == pytest.approx(exp, abs=2e-3), (h, pitch, exp)
        assert roll == pytest.approx(0.0, abs=1e-3)
        assert heave == pytest.approx(float(h), abs=1e-6)
    assert res["roll_then_heave75"] == pytest.approx([0.0, 75.0], abs=1e-3)

    # 3. coupled horizontal sliders
    assert res["sway50_yaw_req"]["sway"] == pytest.approx(50.0, abs=1e-6)
    assert res["sway50_yaw_req"]["yaw"] == pytest.approx(0.0, abs=0.01)
    assert res["yaw10_sway_req"]["yaw"] == pytest.approx(10.0, abs=1e-6)  # dragged axis held
    assert 6.0 < res["yaw10_sway_req"]["sway"] < 8.0  # reduced from 50 to the geometric stroke limit
    # surge 50 + sway 30 + yaw 10 together are infeasible: surge stays, sway and yaw come back
    combo3 = res["surge50_sway30_yaw_req"]
    assert combo3["surge"] == pytest.approx(50.0, abs=1e-6)
    assert 0.0 < combo3["sway"] < 30.0 and 0.0 < combo3["yaw"] < 10.0

    # 4. random drags
    assert res["worst_excess_mm"] < 1e-6
    assert res["worst_hold_error"] < 1e-6

    # 5. rigid transforms
    assert res["upper_translate"] == pytest.approx([0.02, 0.0, -0.03], abs=1e-6)
    assert res["upper_yaw"][0] == pytest.approx(0.4 * math.cos(math.radians(10)), abs=1e-5)
    assert res["upper_yaw"][2] == pytest.approx(-0.4 * math.sin(math.radians(10)), abs=1e-5)
    assert res["rig_heave"] == pytest.approx([0.0, 0.275, 0.0], abs=1e-6)
    assert res["rig_pitch_front"][1] == pytest.approx(0.2 + 0.51 * math.sin(math.radians(8.4)), abs=1e-4)
    assert res["rig_pitch_rear"][1] == pytest.approx(0.2 - 0.51 * math.sin(math.radians(8.4)), abs=1e-4)
    assert res["rig_roll_right"][1] == pytest.approx(0.2 - 0.376 * math.sin(math.radians(11.4)), abs=1e-4)
    assert res["rig_roll_left"][1] == pytest.approx(0.2 + 0.376 * math.sin(math.radians(11.4)), abs=1e-4)

    # 6. two-piece actuators
    act = res["actuators"]
    assert act["tl_neutral"][0] == pytest.approx([0.282, 0.082, -0.255], abs=1e-6)
    assert act["tl_neutral"][1] == pytest.approx([-0.168, 0.082, -0.255], abs=1e-6)
    # body trunnion never moves; rod eye follows the upper layer
    assert act["tl_body_sway40"] == pytest.approx([0.282, 0.082, -0.255], abs=1e-6)
    assert act["tl_rod_sway40"] == pytest.approx([-0.128, 0.082, -0.255], abs=1e-6)
    assert act["tl_rod_sway40"] == pytest.approx(act["tl_rod_sway40_expected_upper"], abs=1e-6)
    assert act["sway40_strokes"]["tlFront"] == pytest.approx(40.0, abs=1e-3)
    assert act["sway40_strokes"]["tlRear"] == pytest.approx(-40.0, abs=1e-3)
    # surge actuator: trunnion fixed, eye moves 40 mm rearward (+Y -> -z in glTF)
    assert act["surge_body_neutral"] == pytest.approx([0.0, 0.172, 0.07], abs=1e-6)
    assert act["surge_body_surge40"] == pytest.approx([0.0, 0.172, 0.07], abs=1e-6)
    assert act["surge_rod_surge40"] == pytest.approx([0.0, 0.172, 0.48], abs=1e-6)
    # surge +40 (rearward) moves the upper eye toward the fixed trunnion: rod retracts 40 mm
    assert act["surge40_strokes"]["surge"] == pytest.approx(-40.0, abs=1e-3)
    # sway 40 drags the surge eye sideways: geometric extension +1.77 mm, TL rods +/-40 mm
    assert act["sway40_strokes"]["surge"] == pytest.approx(1.7743, abs=2e-3)
    # combined sway/surge/yaw: every rod eye stays on the upper-layer transform of its neutral eye
    for grp in ("tl_rear_rod", "tl_front_rod", "surge_rod"):
        assert act[f"{grp}_combo_eye"] == pytest.approx(act[f"{grp}_combo_upper"], abs=1e-5), grp
    combo = act["combo_strokes"]
    assert max(abs(combo["surge"]), abs(combo["tlFront"]), abs(combo["tlRear"])) <= 50.0 + 1e-6

    # 7. static groups and vertical two-piece behaviour
    assert res["static_null"] == [None, None, None, None]
    v = res["vertical"]
    # at heave +75 the vertical cylinder top rises 75 mm while the rod foot stays on the puck
    assert v["body_at_heave75"] == pytest.approx([0.376, 0.655, 0.51], abs=1e-6)
    assert v["foot_at_heave75"] == pytest.approx([0.376, 0.2, 0.51], abs=1e-6)
    # under yaw the rod foot follows the upper layer (same rigid motion as the puck)
    assert v["rod_follows_upper_under_yaw"][1] == pytest.approx(0.2, abs=1e-6)
    assert v["rod_follows_upper_under_yaw"] != pytest.approx([0.376, 0.2, 0.51], abs=1e-3)


def test_published_spacing_ranges_still_bound_the_motion_constants() -> None:
    # The motion constants come from the default 752 x 1020 mm actuator spacing.
    assert ERACING_SPACING_X_RANGE_MM[0] <= RS.actuator_spacing_x_mm <= ERACING_SPACING_X_RANGE_MM[1]
    assert ERACING_SPACING_Y_RANGE_MM[0] <= RS.actuator_spacing_y_mm <= ERACING_SPACING_Y_RANGE_MM[1]
    assert 75.0 * 2.0 == RS.actuator_stroke_mm
    assert 50.0 * 2.0 == RS.auxiliary_stroke_mm
