# SPDX-License-Identifier: GPL-3.0-only
"""Checks for the 6-DOF motion + actuator-spacing sliders: manifest wiring and tools/motion.js."""
from __future__ import annotations

import itertools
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

CORNERS = ("fl", "fr", "rr", "rl")
EXPECTED_VIEWER_NODES = {
    "bottom_frame",
    "upper_frame",
    "corner_brackets",
    "sliding_plates",
    "omni_pod",
    "pivot_bridge",
    *(f"slick_tire_{k}" for k in CORNERS),
    *(f"suspension_puck_{k}" for k in CORNERS),
    *(f"vertical_actuator_body_{k}" for k in CORNERS),
    *(f"vertical_actuator_rod_{k}" for k in CORNERS),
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
EXPECTED_LAYER_CATEGORIES = {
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
    "omni_pod": "centre",  # Slick Pod: sway + yaw, stays put in surge
    "pivot_bridge": "centre",
    "actuator_upper_mounts": "upper",
    "chassis_overlay": "rig",
    "tl_actuator_rear_body": "tl_rear_body",
    "tl_actuator_rear_rod": "tl_rear_rod",
    "tl_actuator_front_body": "tl_front_body",
    "tl_actuator_front_rod": "tl_front_rod",
    "surge_actuator_body": "surge_body",
    "surge_actuator_rod": "surge_rod",
}
for _k in CORNERS:
    EXPECTED_MOTION_GROUPS[f"slick_tire_{_k}"] = f"upper_corner_{_k}"
    EXPECTED_MOTION_GROUPS[f"suspension_puck_{_k}"] = f"upper_corner_{_k}"
    EXPECTED_MOTION_GROUPS[f"vertical_actuator_body_{_k}"] = f"rig_corner_{_k}"
    EXPECTED_MOTION_GROUPS[f"vertical_actuator_rod_{_k}"] = f"rod_{_k}"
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
    limits = RS.spacing_limits_mm()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    sliders = {s["id"]: s for s in manifest["motion"]["sliders"]}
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
    assert cfg["surgeAxisZ"] == pytest.approx(RS.surge_axis_z_mm)  # 174
    assert cfg["trunnionZ"] == pytest.approx(RS.actuator_trunnion_z_mm)  # 450
    # adjustable vertical-actuator spacing: defaults and realisable range come from RSParams
    assert cfg["spanXDefault"] == pytest.approx(RS.actuator_spacing_x_mm)
    assert cfg["spanYDefault"] == pytest.approx(RS.actuator_spacing_y_mm)
    assert (cfg["spanXMin"], cfg["spanXMax"]) == pytest.approx(limits["x_effective"])
    assert (cfg["spanYMin"], cfg["spanYMax"]) == pytest.approx(limits["y_effective"])
    assert (cfg["spanXMin"], cfg["spanXMax"]) == pytest.approx((684.0, 826.0))
    assert (cfg["spanYMin"], cfg["spanYMax"]) == pytest.approx((1020.0, 1100.0))
    # angle lattice steps match the manifest sliders
    assert cfg["pitchStep"] == pytest.approx(sliders["pitch"]["step"])
    assert cfg["rollStep"] == pytest.approx(sliders["roll"]["step"])


def test_viewer_manifest_motion_wiring() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    motion = manifest["motion"]
    assert motion["script"] == "tools/motion.js"
    assert (ROOT / motion["script"]).is_file()
    sliders = {s["id"]: s for s in motion["sliders"]}
    assert list(sliders) == ["heave", "pitch", "roll", "surge", "sway", "yaw", "spanX", "spanY"]
    limits = RS.spacing_limits_mm()

    # pose sliders are centred on 0, symmetric and on the slider step lattice
    for sid in ("heave", "pitch", "roll", "surge", "sway", "yaw"):
        s = sliders[sid]
        assert s["default"] == 0.0
        assert s["min"] == pytest.approx(-s["max"])
        assert abs(s["min"] / s["step"] - round(s["min"] / s["step"])) < 1e-9
        assert not s.get("keep", False)
    assert sliders["heave"]["max"] == pytest.approx(RS.actuator_stroke_mm / 2.0)  # 75 mm
    assert sliders["surge"]["max"] == pytest.approx(RS.auxiliary_stroke_mm / 2.0)  # 50 mm
    assert sliders["sway"]["max"] == pytest.approx(RS.auxiliary_stroke_mm / 2.0)
    assert sliders["yaw"]["max"] == pytest.approx(10.0)  # published 20 deg total
    # static pitch range = pure-axis travel at the default 1020 mm spacing (8.4 deg)
    assert sliders["pitch"]["max"] == pytest.approx(8.4)
    assert 510.0 * math.radians(sliders["pitch"]["max"]) <= 75.0
    # static roll range covers the widest spacing (684 mm -> 12.55 deg); motion.js narrows it live
    assert sliders["roll"]["max"] == pytest.approx(12.55)
    assert 342.0 * math.radians(sliders["roll"]["max"]) <= 75.0
    assert 255.0 * math.radians(sliders["yaw"]["max"]) <= 50.0

    # spacing sliders: setup values (kept across pose presets), defaults 752 x 1020, fitted range
    for sid, default, (lo, hi) in (
        ("spanX", RS.actuator_spacing_x_mm, limits["x_effective"]),
        ("spanY", RS.actuator_spacing_y_mm, limits["y_effective"]),
    ):
        s = sliders[sid]
        assert s["default"] == pytest.approx(default)
        assert (s["min"], s["max"]) == pytest.approx((lo, hi))
        assert s["keep"] is True
        assert s["show_sign"] is False
        assert s["step"] == 1.0
        assert s["group"]
        assert abs(s["default"] / s["step"] - round(s["default"] / s["step"])) < 1e-9
    assert sliders["spanX"]["default"] == pytest.approx(752.0)
    assert sliders["spanY"]["default"] == pytest.approx(1020.0)

    # layers: 32 GLB nodes x 2 finishes; the 4 vertical stations are split per corner,
    # but the sidebar still exposes 20 category checkboxes.
    nodes = {layer["node"] for layer in manifest["layers"] if layer["node"]}
    assert nodes == EXPECTED_VIEWER_NODES
    assert len(EXPECTED_VIEWER_NODES) == 32
    assert len(manifest["layers"]) == 2 * len(EXPECTED_VIEWER_NODES)
    seen = {}
    for layer in manifest["layers"]:
        node = layer["node"]
        seen.setdefault(node, set())
        if "motion" in layer:
            seen[node].add(layer["motion"])
        cats = [k for k in layer["when"] if k.startswith("show_")]
        assert len(cats) == 1
        assert layer["when"][cats[0]] is True
    assert seen == {
        node: ({EXPECTED_MOTION_GROUPS[node]} if node in EXPECTED_MOTION_GROUPS else set())
        for node in EXPECTED_VIEWER_NODES
    }
    assert STATIC_NODES | set(EXPECTED_MOTION_GROUPS) == EXPECTED_VIEWER_NODES
    show_ids = {c["id"] for c in manifest["controls"] if c["type"] == "checkbox"}
    assert show_ids == {f"show_{cat}" for cat in EXPECTED_LAYER_CATEGORIES}
    layer_cats = {k for layer in manifest["layers"] for k in layer["when"] if k.startswith("show_")}
    assert layer_cats == show_ids

    # presets: motion values are within the static slider ranges and reference known sliders
    presets = {p["id"]: p for p in manifest["presets"]}
    for preset in presets.values():
        for sid, val in preset.get("motion", {}).items():
            assert sid in sliders
            assert sliders[sid]["min"] <= val <= sliders[sid]["max"]
        assert show_ids <= set(preset["controls"])
    assert presets["pose-lean-back"]["motion"] == {"pitch": 8.4, "roll": 0.0}
    assert presets["pose-heave-up"]["motion"] == {"heave": 75.0}
    assert presets["pose-yaw-right"]["motion"] == {"yaw": 10.0}
    assert presets["spacing-wide"]["motion"] == {"spanX": 826.0, "spanY": 1100.0}
    assert presets["spacing-narrow"]["motion"] == {"spanX": 684.0, "spanY": 1020.0}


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
    proc = subprocess.run(
        [node, "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=120, check=False
    )
    assert proc.returncode == 0, proc.stderr
    return proc.stdout.strip()


def test_motion_solver_in_node() -> None:
    js = MOTION_JS.as_posix()
    script = r"""
const m = require("__MOTION_JS__");
const D2R = Math.PI / 180;
const P_MAX = 8.4, R_MAX = 11.4, Y_MAX = 10, H_MAX = 75, X_MAX = 50;
const SPAN = { heave: H_MAX, pitch: P_MAX, roll: R_MAX, surge: X_MAX, sway: X_MAX, yaw: Y_MAX };
const zero = (o) => Object.assign({ heave: 0, pitch: 0, roll: 0, surge: 0, sway: 0, yaw: 0, spanX: 752, spanY: 1020 }, o || {});
const out = {};

function measure(pose) {
  const st = m.strokes(pose);
  const vmax = Math.max(...["FL", "FR", "RR", "RL"].map(k => Math.abs(st.vertical[k])));
  const hmax = Math.max(Math.abs(st.surge), Math.abs(st.tlFront), Math.abs(st.tlRear));
  return { vmax, hmax, st };
}

// 1. pure-axis extremes at the default spacing: dragged axis held exactly, strokes at/inside the limit
out.pure = {};
for (const id of Object.keys(SPAN)) {
  for (const sgn of [-1, 1]) {
    const lim = m.limits(zero())[id];
    const val = sgn > 0 ? lim.max : lim.min;
    const req = zero({ [id]: val });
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
  const r = m.constrain(zero({ heave: h, pitch: P_MAX }), "heave");
  out.lean_then_heave.push([h, +r.pitch.toFixed(4), +r.roll.toFixed(4), +r.heave.toFixed(4)]);
}
const rr = m.constrain(zero({ heave: 75, roll: R_MAX }), "heave");
out.roll_then_heave75 = [+rr.roll.toFixed(4), +rr.heave.toFixed(4)];

// 3. coupled horizontal sliders (exact geometric stroke)
let s = m.constrain(zero({ sway: 50, yaw: Y_MAX }), "sway");
out.sway50_yaw_req = { sway: +s.sway.toFixed(4), yaw: +s.yaw.toFixed(4) };
s = m.constrain(zero({ sway: 50, yaw: Y_MAX }), "yaw");
out.yaw10_sway_req = { sway: +s.sway.toFixed(4), yaw: +s.yaw.toFixed(4) };
s = m.constrain(zero({ surge: 50, sway: 30, yaw: Y_MAX }), "surge");
out.surge50_sway30_yaw_req = { surge: +s.surge.toFixed(4), sway: +s.sway.toFixed(4), yaw: +s.yaw.toFixed(4) };

// 4. actuator spacing: limits, clamping, pitch/roll travel and coupled pose at the extremes
out.span = {
  default: m.limits(zero()),
  wide: m.limits(zero({ spanX: 826, spanY: 1100 })),
  narrow: m.limits(zero({ spanX: 684, spanY: 1020 }))
};
out.spacing_clamp = m.constrain({ spanX: 600, spanY: 2000 }, "spanX");
out.spacing_clamp.spanX = +out.spacing_clamp.spanX.toFixed(4);
out.spacing_clamp.spanY = +out.spacing_clamp.spanY.toFixed(4);
out.pitch_at_wide_spacing = m.constrain(zero({ pitch: 8.4, spanY: 1100 }), "spanY");
out.pitch_at_wide_spacing.pitch = +out.pitch_at_wide_spacing.pitch.toFixed(4);
out.pitch_at_wide_spacing.spanY = +out.pitch_at_wide_spacing.spanY.toFixed(4);
out.pitch_request_wide = m.constrain(zero({ pitch: 8.4, spanY: 1100 }), "pitch");
out.pitch_request_wide.pitch = +out.pitch_request_wide.pitch.toFixed(4);
out.pure_span = [];
const combos = [[684, 1020], [752, 1020], [826, 1020], [752, 1100], [684, 1100], [826, 1100]];
for (const [x, y] of combos) {
  const lim = m.limits(zero({ spanX: x, spanY: y }));
  for (const id of ["pitch", "roll"]) {
    const val = lim[id].max;
    const res = m.constrain(zero({ spanX: x, spanY: y, [id]: val }), id);
    const mm = measure(res);
    out.pure_span.push({
      x, y, id, val: +val.toFixed(4), held: Math.abs(res[id] - val) < 1e-6,
      vmax: +mm.vmax.toFixed(3), hmax: +mm.hmax.toFixed(3)
    });
  }
}
out.lean_heave_wide = [];
for (const h of [0, 20, 40, 60, 75]) {
  const r = m.constrain(zero({ spanX: 826, spanY: 1100, heave: h, pitch: 7.8 }), "heave");
  out.lean_heave_wide.push([h, +r.pitch.toFixed(4), +r.heave.toFixed(4)]);
}

// 5. randomised slider drags including spacing changes: dragged axis held, all limits respected
function rnd(seed) { let x = seed; return () => (x = (x * 1664525 + 1013904223) >>> 0) / 4294967296; }
const r = rnd(2028);
const ids = ["heave", "pitch", "roll", "surge", "sway", "yaw", "spanX", "spanY"];
let cur = zero();
let worstExcess = 0, worstHold = 0;
for (let trial = 0; trial < 1000; trial++) {
  const id = ids[Math.floor(r() * ids.length)];
  let val;
  if (id === "spanX") val = 684 + r() * (826 - 684);
  else if (id === "spanY") val = 1020 + r() * (1100 - 1020);
  else { const lim = m.limits(cur)[id]; val = (r() * 2 - 1) * lim.max; }
  const req = Object.assign({}, cur, { [id]: val });
  const limNow = m.limits(req)[id];
  const expected = Math.max(limNow.min, Math.min(limNow.max, val));
  cur = m.constrain(req, id);
  worstHold = Math.max(worstHold, Math.abs(cur[id] - expected));
  const mm = measure(cur);
  worstExcess = Math.max(worstExcess, mm.vmax - H_MAX, mm.hmax - X_MAX);
}
out.worst_excess_mm = worstExcess;
out.worst_hold_error = worstHold;
out.final_spacing = { spanX: +cur.spanX.toFixed(3), spanY: +cur.spanY.toFixed(3) };
out.final_spacing_ok = cur.spanX >= 684 && cur.spanX <= 826 && cur.spanY >= 1020 && cur.spanY <= 1100;

// 6. transforms: glTF metres, x = model X, y = model Z up, z = -model Y
const app = (mm, p) => [0, 1, 2].map(i => +(mm[i] * p[0] + mm[4 + i] * p[1] + mm[8 + i] * p[2] + mm[12 + i]).toFixed(5));
const pose = (o) => zero(o);
let M = m.matrix("upper", pose({ surge: 30, sway: 20 }));
out.upper_translate = app(M, [0, 0, 0]);
M = m.matrix("upper", pose({ yaw: 10 }));
out.upper_yaw = app(M, [0.4, 0, 0]);
M = m.matrix("rig", pose({ heave: 75 }));
out.rig_heave = app(M, [0, 0.24, 0]);
M = m.matrix("rig", pose({ pitch: P_MAX }));
out.rig_pitch_front = app(M, [0, 0.2, 0.51]);
out.rig_pitch_rear = app(M, [0, 0.2, -0.51]);
M = m.matrix("rig", pose({ roll: R_MAX }));
out.rig_roll_right = app(M, [0.376, 0.2, 0]);
out.rig_roll_left = app(M, [-0.376, 0.2, 0]);
// centre group (Slick Pod + pivot bridge): sway + yaw only, no surge / heave / pitch / roll
const ident = (M0) => Array.from(M0).every((v, i) => Math.abs(v - (i % 5 === 0 ? 1 : 0)) < 1e-6);
out.centre = {
  surge_noop: ident(m.matrix("centre", pose({ surge: 50 }))),
  heave_noop: ident(m.matrix("centre", pose({ heave: 75, pitch: 8.4, roll: 11.4 }))),
  matches_upper_without_surge: Array.from(m.matrix("centre", pose({ sway: 15, surge: -20, yaw: 7 }))).every((v, i) => Math.abs(v - m.matrix("upper", pose({ sway: 15, surge: 0, yaw: 7 }))[i]) < 1e-6),
  origin_sway_yaw: app(m.matrix("centre", pose({ sway: 20, yaw: 10 })), [0, 0, 0])
};

// 7. two-piece actuators: cylinder bodies pivot on fixed trunnions, rods follow the upper layer
out.actuators_neutral_identity = ["tl_rear_body", "tl_rear_rod", "tl_front_body", "tl_front_rod", "surge_body", "surge_rod"].map(g => {
  const M0 = m.matrix(g, zero());
  return Array.from(M0).every((v, i) => Math.abs(v - (i % 5 === 0 ? 1 : 0)) < 1e-6);
});
const tlTrunnion = [0.282, 0.082, -0.255];   // rear TL trunnion, model (282, 255, 82)
const tlEye = [-0.168, 0.082, -0.255];       // rear TL rod end, model (-168, 255, 82)
const surgeTrunnion = [0, 0.174, 0.07];      // model (0, -70, 174)
const surgeEye = [0, 0.174, 0.52];           // model (0, -520, 174)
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
const combo = pose({ sway: 18, surge: -12, yaw: 7 });
for (const [grp, eye] of [["tl_rear_rod", tlEye], ["tl_front_rod", [0.168, 0.082, 0.255]], ["surge_rod", surgeEye]]) {
  out.actuators[grp + "_combo_eye"] = app(m.matrix(grp, combo), eye);
  out.actuators[grp + "_combo_upper"] = app(m.matrix("upper", combo), eye);
}
out.actuators.sway40_strokes = m.strokes(sway40);
out.actuators.surge40_strokes = m.strokes(surge40);
out.actuators.combo_strokes = m.strokes(combo);
// body front cap centre and the rod at local z = 118 + extension must coincide under a
// lateral offset (proves the pieces are collinear and not flipped); sway 40 pushes the
// surge eye sideways so the surge actuator swings in plan and extends by ~1.77 mm.
const sway40strokes = m.strokes(sway40);
const extSurge = sway40strokes.surge;
const bodyCapNeutral = [0, 0.174, 0.520 - 0.118];                       // model (0, -402, 174)
const rodPointNeutral = [0, 0.174, 0.520 - (0.118 + extSurge / 1000)];  // model (0, -402+ext, 174)
out.actuators.surge_sway40_bodycap = app(m.matrix("surge_body", sway40), bodyCapNeutral);
out.actuators.surge_sway40_rodpt = app(m.matrix("surge_rod", sway40), rodPointNeutral);
out.actuators.surge_sway40_ext = +extSurge.toFixed(4);
const sway12 = pose({ sway: 12 });
const sway12strokes = m.strokes(sway12);
out.actuators.sway12_strokes = { tlRear: +sway12strokes.tlRear.toFixed(4), tlFront: +sway12strokes.tlFront.toFixed(4) };
// horizontal actuator matrices do not depend on the vertical-actuator spacing
const same = (a, b) => a.length === b.length && Array.from(a).every((v, i) => Math.abs(v - b[i]) < 1e-12);
out.horizontal_spacing_independent =
  same(m.matrix("tl_rear_body", pose({ spanX: 684, spanY: 1100 })), m.matrix("tl_rear_body", zero())) &&
  same(m.matrix("tl_rear_rod", pose({ spanX: 826, spanY: 1100, sway: 12 })), m.matrix("tl_rear_rod", pose({ sway: 12 }))) &&
  same(m.matrix("surge_body", pose({ spanX: 684, spanY: 1020 })), m.matrix("surge_body", zero()));

// 8. vertical actuators are per-corner two-piece nodes: spacing + rig motion for bodies, rods
//    anchored on their pucks but taking the rig rotation (so they stay collinear with the body)
const P_TOP = [-0.376, 0.2, 0.51];       // FL puck top / rod foot at default spacing (model -376,-510,200)
const P_SLICK = [-0.376, 0.045, 0.51];   // FL slick ring centre (model -376,-510,45)
const P_PUCK_FR = [0.376, 0.130, 0.51];  // FR puck bottom (model 376,-510,130)
out.corners = {
  slick_fl_default: app(m.matrix("upper_corner_fl", zero()), P_SLICK),
  slick_fl_wide: app(m.matrix("upper_corner_fl", pose({ spanX: 826, spanY: 1100 })), P_SLICK),
  puck_fr_narrow: app(m.matrix("upper_corner_fr", pose({ spanX: 684, spanY: 1020 })), P_PUCK_FR),
  rod_fl_foot_wide: app(m.matrix("rod_fl", pose({ spanX: 826, spanY: 1100 })), P_TOP),
  body_fl_bottom_wide: app(m.matrix("rig_corner_fl", pose({ spanX: 826, spanY: 1100 })), P_TOP),
  rod_fl_foot_heave75: app(m.matrix("rod_fl", pose({ spanX: 826, spanY: 1100, heave: 75 })), P_TOP),
  body_fl_bottom_heave75: app(m.matrix("rig_corner_fl", pose({ spanX: 826, spanY: 1100, heave: 75 })), P_TOP),
  slick_fl_yaw7: app(m.matrix("upper_corner_fl", pose({ yaw: 7 })), P_SLICK),
  slick_fl_yaw7_upper: app(m.matrix("upper", pose({ yaw: 7 })), P_SLICK),
  body_top_heave75_default: app(m.matrix("rig_corner_fl", pose({ heave: 75 })), [-0.376, 0.58, 0.51]),
  foot_heave75_default: app(m.matrix("rod_fl", pose({ heave: 75 })), P_TOP)
};
// tilted pose at wide spacing: rod foot == puck top, rod axis == body axis
const tilt = pose({ heave: 20, pitch: 5, roll: 3, spanX: 826, spanY: 1100 });
const rodM = m.matrix("rod_fl", tilt), bodyM = m.matrix("rig_corner_fl", tilt), upperM = m.matrix("upper_corner_fl", tilt);
const foot = app(rodM, P_TOP), rodTop = app(rodM, [-0.376, 0.318, 0.51]);
const bodyBot = app(bodyM, P_TOP), bodyCap = app(bodyM, [-0.376, 0.318, 0.51]);
const sub = (a, b) => a.map((v, i) => v - b[i]);
out.tilt = {
  foot, puck: app(upperM, P_TOP),
  rod_axis: sub(rodTop, foot), body_axis: sub(bodyCap, bodyBot),
  body_bottom: bodyBot
};
// slick ring + puck follow upper yaw/sway at any spacing (same rigid motion as the upper frame)
const yawCombo = pose({ spanX: 826, spanY: 1100, sway: 15, surge: -20, yaw: 6 });
out.tilt.slick_combo = app(m.matrix("upper_corner_rr", yawCombo), [0.376, 0.045, -0.51]);
// expected: upper( T_spacing(P0) ) for the RR slick ring: moved neutral = (0.413, 0.045, -0.55)
out.tilt.slick_combo_expected = app(m.matrix("upper", yawCombo), [0.413, 0.045, -0.55]);
out.status_wide = m.status(pose({ spanX: 826, spanY: 1100, pitch: 7.8 }));
out.status_default = m.status(zero());

// 9. static groups
out.static_null = ["bottom_frame", "sliding_plates", "electronics", "actuator_lower_mounts"].map(g => m.matrix(g, pose({ heave: 75 })));
console.log(JSON.stringify(out));
"""
    script = script.replace("__MOTION_JS__", js)
    res = json.loads(_run_node(script))

    # 1. pure-axis extremes at default spacing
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
    combo3 = res["surge50_sway30_yaw_req"]
    assert combo3["surge"] == pytest.approx(50.0, abs=1e-6)
    assert 0.0 < combo3["sway"] < 30.0 and 0.0 < combo3["yaw"] < 10.0

    # 4. actuator spacing limits / coupling
    span = res["span"]
    assert (span["default"]["pitch"]["max"], span["default"]["roll"]["max"]) == pytest.approx((8.4, 11.4))
    assert (span["wide"]["pitch"]["max"], span["wide"]["roll"]["max"]) == pytest.approx((7.8, 10.4))
    assert (span["narrow"]["pitch"]["max"], span["narrow"]["roll"]["max"]) == pytest.approx((8.4, 12.55))
    assert (span["default"]["spanX"]["min"], span["default"]["spanX"]["max"]) == pytest.approx((684.0, 826.0))
    assert (span["default"]["spanY"]["min"], span["default"]["spanY"]["max"]) == pytest.approx((1020.0, 1100.0))
    sc = res["spacing_clamp"]
    assert (sc["spanX"], sc["spanY"]) == pytest.approx((684.0, 1100.0))
    # widening front-rear from the default spacing pulls pitch back from 8.4 to 7.8 deg
    pw = res["pitch_at_wide_spacing"]
    assert pw["spanY"] == pytest.approx(1100.0) and pw["pitch"] == pytest.approx(7.8)
    # a pitch request beyond the wide-spacing limit is clamped to 7.8 deg
    assert res["pitch_request_wide"]["pitch"] == pytest.approx(7.8)
    # pure pitch/roll at every spacing extreme is held exactly and stays inside the stroke
    for row in res["pure_span"]:
        assert row["held"] is True, row
        assert row["vmax"] <= 75.0 + 1e-6, row
        assert row["hmax"] <= 50.0 + 1e-6, row
        if row["id"] == "pitch":
            assert row["val"] == pytest.approx(8.4 if row["y"] == 1020 else 7.8)
        else:
            assert row["val"] == pytest.approx(10.4 if row["x"] == 826 else 12.55 if row["x"] == 684 else 11.4)
    # wide spacing + lean back 7.8 -> heave up returns pitch to centre by +75 mm
    wide = res["lean_heave_wide"]
    assert wide[0] == pytest.approx([0, 7.8, 0], abs=1e-3)
    assert wide[-1][0] == pytest.approx(75.0)
    assert wide[-1][1] == pytest.approx(0.0, abs=1e-3)
    assert all(a[1] > b[1] for a, b in itertools.pairwise(wide))

    # 5. random drags incl. spacing changes
    assert res["worst_excess_mm"] < 1e-6
    assert res["worst_hold_error"] < 1e-6
    assert res["final_spacing_ok"] is True

    # 6. rigid transforms (fraction comparisons only on compared vectors)
    assert res["upper_translate"][0] == pytest.approx(0.02, abs=1e-6)
    assert res["upper_translate"][1] == pytest.approx(0.0, abs=1e-6)
    assert res["upper_translate"][2] == pytest.approx(-0.03, abs=1e-6)
    assert res["upper_yaw"][0] == pytest.approx(0.4 * math.cos(math.radians(10)), abs=2e-5)
    assert res["upper_yaw"][2] == pytest.approx(-0.4 * math.sin(math.radians(10)), abs=2e-5)
    assert res["rig_heave"][1] == pytest.approx(0.315, abs=1e-5)
    assert res["rig_pitch_front"][1] == pytest.approx(0.2 + 0.51 * math.sin(math.radians(8.4)), abs=1e-4)
    assert res["rig_pitch_rear"][1] == pytest.approx(0.2 - 0.51 * math.sin(math.radians(8.4)), abs=1e-4)
    assert res["rig_roll_right"][1] == pytest.approx(0.2 - 0.376 * math.sin(math.radians(11.4)), abs=1e-4)
    assert res["rig_roll_left"][1] == pytest.approx(0.2 + 0.376 * math.sin(math.radians(11.4)), abs=1e-4)
    # centre group (Slick Pod + pivot bridge): sway + yaw, never surge/heave/pitch/roll
    assert res["centre"]["surge_noop"] is True
    assert res["centre"]["heave_noop"] is True
    assert res["centre"]["matches_upper_without_surge"] is True
    assert res["centre"]["origin_sway_yaw"] == pytest.approx([0.02, 0.0, 0.0], abs=1e-6)

    # 7. horizontal two-piece actuators
    act = res["actuators"]
    # at neutral the bodies and rods sit exactly where the CAD places them (no 180-degree flip)
    assert res["actuators_neutral_identity"] == [True] * 6
    # body front cap and the rod at local z = 118 + extension coincide while the surge actuator swings
    assert act["surge_sway40_ext"] == pytest.approx(1.7743, abs=2e-3)
    assert act["surge_sway40_bodycap"] == pytest.approx(act["surge_sway40_rodpt"], abs=1e-5)
    # rear TL eye moves toward its trunnion with +sway (compresses), front TL moves away (extends)
    assert act["sway12_strokes"]["tlRear"] == pytest.approx(-12.0, abs=0.02)
    assert act["sway12_strokes"]["tlFront"] == pytest.approx(12.0, abs=0.02)
    assert act["tl_neutral"][0] == pytest.approx([0.282, 0.082, -0.255], abs=1e-5)
    assert act["tl_neutral"][1] == pytest.approx([-0.168, 0.082, -0.255], abs=1e-5)
    assert act["tl_body_sway40"] == pytest.approx([0.282, 0.082, -0.255], abs=1e-5)
    assert act["tl_rod_sway40"] == pytest.approx([-0.128, 0.082, -0.255], abs=1e-5)
    assert act["tl_rod_sway40"] == pytest.approx(act["tl_rod_sway40_expected_upper"], abs=1e-5)
    assert act["sway40_strokes"]["tlFront"] == pytest.approx(40.0, abs=1e-3)
    assert act["sway40_strokes"]["tlRear"] == pytest.approx(-40.0, abs=1e-3)
    assert act["surge_body_neutral"] == pytest.approx([0.0, 0.174, 0.07], abs=1e-5)
    assert act["surge_body_surge40"] == pytest.approx([0.0, 0.174, 0.07], abs=1e-5)
    assert act["surge_rod_surge40"] == pytest.approx([0.0, 0.174, 0.48], abs=1e-5)
    assert act["surge40_strokes"]["surge"] == pytest.approx(-40.0, abs=1e-3)
    assert act["sway40_strokes"]["surge"] == pytest.approx(1.7743, abs=2e-3)
    for grp in ("tl_rear_rod", "tl_front_rod", "surge_rod"):
        assert act[f"{grp}_combo_eye"] == pytest.approx(act[f"{grp}_combo_upper"], abs=1e-5), grp
    com = act["combo_strokes"]
    assert max(abs(com["surge"]), abs(com["tlFront"]), abs(com["tlRear"])) <= 50.0 + 1e-6
    assert res["horizontal_spacing_independent"] is True

    # 8. per-corner vertical two-piece nodes + spacing
    c = res["corners"]
    assert c["slick_fl_default"] == pytest.approx([-0.376, 0.045, 0.51], abs=1e-6)
    assert c["slick_fl_wide"] == pytest.approx([-0.413, 0.045, 0.55], abs=1e-6)  # spacing 826 x 1100
    assert c["puck_fr_narrow"] == pytest.approx([0.342, 0.130, 0.51], abs=1e-6)  # spacing 684 x 1020
    assert c["rod_fl_foot_wide"] == pytest.approx([-0.413, 0.2, 0.55], abs=1e-6)
    assert c["body_fl_bottom_wide"] == pytest.approx([-0.413, 0.2, 0.55], abs=1e-6)
    # heave +75: rod foot stays on the puck, cylinder bottom rises 75 mm
    assert c["rod_fl_foot_heave75"] == pytest.approx([-0.413, 0.2, 0.55], abs=1e-6)
    assert c["body_fl_bottom_heave75"] == pytest.approx([-0.413, 0.275, 0.55], abs=1e-6)
    assert c["body_top_heave75_default"] == pytest.approx([-0.376, 0.655, 0.51], abs=1e-6)
    assert c["foot_heave75_default"] == pytest.approx([-0.376, 0.2, 0.51], abs=1e-6)
    # slick rings follow the upper layer's surge/sway/yaw
    assert c["slick_fl_yaw7"] == pytest.approx(c["slick_fl_yaw7_upper"], abs=1e-6)
    t = res["tilt"]
    assert t["foot"] == pytest.approx(t["puck"], abs=1e-5)  # rod foot stays in the puck
    assert t["rod_axis"] == pytest.approx(t["body_axis"], abs=2e-5)  # rod collinear with cylinder
    assert t["rod_axis"][1] > 0.1  # still pointing up along the tilted cylinder
    assert t["slick_combo"] == pytest.approx(t["slick_combo_expected"], abs=1e-5)
    assert "Spacing 826 × 1100 mm" in res["status_wide"]
    assert "pitch ±7.80°" in res["status_wide"] and "roll ±10.40°" in res["status_wide"]
    assert "Spacing 752 × 1020 mm" in res["status_default"]

    # 9. static
    assert res["static_null"] == [None, None, None, None]


def test_mounted_cockpit_base_height_clears_the_full_motion_envelope() -> None:
    # The cockpit base frame is carried on the vertical actuator bodies with its underside at
    # RS Z 300: at heave -75 the underside is at 225 mm, 25 mm above the pucks (top RS 200),
    # and a numeric sweep of the tilted 40120 frame over the whole heave/pitch/roll envelope
    # and spacing range keeps at least ~25 mm (the previous 220 mm mount failed by ~55 mm).
    assert RS.z_mounted_base_mm == pytest.approx(300.0)
    assert RS.z_mounted_base_mm - RS.actuator_stroke_mm / 2.0 >= RS.z_puck_top_mm + 20.0
    # the frame still overlaps the vertical actuator front cap / body (cap starts at 318 mm)
    assert RS.z_mounted_base_mm + 120.0 > RS.z_puck_top_mm + RS.actuator_front_cap_z_mm


def test_published_spacing_ranges_still_bound_the_spacing_sliders() -> None:
    # The spacing sliders use the realisable model range inside eRacing-Lab's chassis requirement.
    limits = RS.spacing_limits_mm()
    for eff, spec in (
        (limits["x_effective"], ERACING_SPACING_X_RANGE_MM),
        (limits["y_effective"], ERACING_SPACING_Y_RANGE_MM),
    ):
        assert spec[0] <= eff[0] <= eff[1] <= spec[1]
    assert ERACING_SPACING_X_RANGE_MM == (660.0, 830.0)
    assert ERACING_SPACING_Y_RANGE_MM == (1020.0, 1100.0)
    assert 75.0 * 2.0 == RS.actuator_stroke_mm
    assert 50.0 * 2.0 == RS.auxiliary_stroke_mm
