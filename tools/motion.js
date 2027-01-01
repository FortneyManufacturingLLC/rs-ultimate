/* SPDX-License-Identifier: GPL-3.0-only */
/* Copyright (c) 2026 Fortney Manufacturing LLC */
/*
 * RS ULTIMATE Gen 2 - 6-DOF kinematics driver for the hardware-viewer "motion" feature.
 *
 * Pose inputs (degrees / millimetres, each slider centred on 0):
 *   heave  mm   + up
 *   pitch  deg  + lean back (rear down, front up)        rotation about X through the actuator feet
 *   roll   deg  + right side down (left side up)         rotation about Y through the actuator feet
 *   surge  mm   + rearward
 *   sway   mm   + right
 *   yaw    deg  + nose right (clockwise seen from above) rotation about the vertical centre axis
 *
 * Actuator model (RS ULTIMATE Gen 2 full kit):
 *   4 vertical actuators (+/-376, +/-510 mm) at the suspension pucks, 150 mm stroke -> +/-75 mm
 *   2 Traction-Loss actuators at Y = +/-255 mm, 100 mm working stroke -> +/-50 mm:
 *       e = sway -/+ yaw * 255 mm  (yaw in rad)
 *   1 Surge actuator on the centreline, 100 mm working stroke -> +/-50 mm: e = surge
 *
 * The slider ranges equal the pure-axis feasible travel, so a dragged slider can always reach
 * the pointer; the constrain() solver then pulls the OTHER sliders back toward centre just far
 * enough that every actuator stays inside its stroke (e.g. full lean-back 8.4 deg, then raise
 * heave: the lean automatically returns to 0 deg as heave reaches +75 mm).
 */
(function (root) {
  "use strict";

  // Keep in sync with rs_ultimate.params.RSParams (checked by tests/test_motion_js.py).
  const CFG = {"puckX": 376, "puckY": 510, "tlArm": 255, "verticalStroke": 150, "horizontalStroke": 100, "yawLimitDeg": 10, "pivotZ": 200};

  const D2R = Math.PI / 180;
  const IDS = ["heave", "pitch", "roll", "surge", "sway", "yaw"];
  const HX = CFG.puckX;            // half left-right actuator spacing (mm)
  const HY = CFG.puckY;            // half front-rear actuator spacing (mm)
  const V_LIM = CFG.verticalStroke / 2;    // 75 mm
  const H_LIM = CFG.horizontalStroke / 2;  // 50 mm
  const ARM = CFG.tlArm;           // TL actuator Y offsets (mm)
  // Scale slider units to actuator-relevant millimetres so Euclidean projection in this space is
  // the smallest physical slider correction: pitchW = pitchRad * HY, rollW = rollRad * HX,
  // yawW = yawRad * ARM.
  const SCALE = { heave: 1, pitch: HY * D2R, roll: HX * D2R, surge: 1, sway: 1, yaw: ARM * D2R };

  // |a . w| <= b   (w = [heave, pitchW, rollW, surge, sway, yawW] in mm)
  const ROWS = [
    { name: "FL", a: [1, 1, 1, 0, 0, 0], b: V_LIM },
    { name: "FR", a: [1, 1, -1, 0, 0, 0], b: V_LIM },
    { name: "RR", a: [1, -1, -1, 0, 0, 0], b: V_LIM },
    { name: "RL", a: [1, -1, 1, 0, 0, 0], b: V_LIM },
    { name: "surge", a: [0, 0, 0, 1, 0, 0], b: H_LIM },
    { name: "TL front", a: [0, 0, 0, 0, 1, 1], b: H_LIM },
    { name: "TL rear", a: [0, 0, 0, 0, 1, -1], b: H_LIM }
  ];

  function toW(values) {
    return IDS.map((id) => (Number(values && values[id]) || 0) * SCALE[id]);
  }
  function fromW(w) {
    const o = {};
    IDS.forEach((id, i) => { o[id] = w[i] / SCALE[id]; });
    return o;
  }
  function dot(a, w) {
    let c = 0;
    for (let j = 0; j < a.length; j++) c += a[j] * w[j];
    return c;
  }
  // Cyclic projection of w onto {|a.w| <= b} while holding w[fixed] (or nothing if fixed < 0).
  function project(w, fixed) {
    for (let iter = 0; iter < 600; iter++) {
      let worst = 0;
      for (let r = 0; r < ROWS.length; r++) {
        const a = ROWS[r].a, b = ROWS[r].b;
        const c = dot(a, w);
        const excess = Math.abs(c) - b;
        if (excess > 1e-9) {
          const sgn = c > 0 ? 1 : -1;
          let denom = 0;
          for (let j = 0; j < a.length; j++) if (j !== fixed) denom += a[j] * a[j];
          if (denom > 0) {
            const f = (excess * sgn) / denom;
            for (let j = 0; j < a.length; j++) if (j !== fixed) w[j] -= f * a[j];
          }
          if (excess > worst) worst = excess;
        }
      }
      if (worst < 1e-7) break;
    }
    return w;
  }

  /** Return feasible slider values close to `values`; `changedId` (if given) is held fixed. */
  function constrain(values, changedId) {
    const w = toW(values);
    const fixed = changedId ? IDS.indexOf(changedId) : -1;
    project(w, fixed);
    return fromW(w);
  }

  /** Actuator strokes (mm, signed; + = extension) for a pose. */
  function strokes(values) {
    const v = values || {};
    const h = Number(v.heave) || 0;
    const p = (Number(v.pitch) || 0) * D2R;
    const r = (Number(v.roll) || 0) * D2R;
    const surge = Number(v.surge) || 0;
    const sway = Number(v.sway) || 0;
    const yaw = (Number(v.yaw) || 0) * D2R;
    return {
      vertical: {
        FL: h + HY * p + HX * r,
        FR: h + HY * p - HX * r,
        RR: h - HY * p - HX * r,
        RL: h - HY * p + HX * r
      },
      surge: surge,
      tlFront: sway + ARM * yaw,
      tlRear: sway - ARM * yaw
    };
  }

  // ---------------------------------------------------------------- glTF-space 4x4 matrices (column-major, metres)
  function mul(a, b) {
    const o = new Float32Array(16);
    for (let c = 0; c < 4; c++) {
      for (let r = 0; r < 4; r++) {
        o[c * 4 + r] = a[r] * b[c * 4] + a[4 + r] * b[c * 4 + 1] + a[8 + r] * b[c * 4 + 2] + a[12 + r] * b[c * 4 + 3];
      }
    }
    return o;
  }
  function translation(x, y, z) {
    return new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, x, y, z, 1]);
  }
  function rotX(a) {
    const c = Math.cos(a), s = Math.sin(a);
    return new Float32Array([1, 0, 0, 0, 0, c, s, 0, 0, -s, c, 0, 0, 0, 0, 1]);
  }
  function rotY(a) {
    const c = Math.cos(a), s = Math.sin(a);
    return new Float32Array([c, 0, -s, 0, 0, 1, 0, 0, s, 0, c, 0, 0, 0, 0, 1]);
  }
  function rotZ(a) {
    const c = Math.cos(a), s = Math.sin(a);
    return new Float32Array([c, s, 0, 0, -s, c, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);
  }
  function aboutPivot(m, px, py, pz) {
    return mul(translation(px, py, pz), mul(m, translation(-px, -py, -pz)));
  }

  /*
   * Viewer glTF frame: x = model X (right), y = model Z (up), z = -model Y (forward/rear flips).
   *   upper layer ("upper"): sway/surge translation + yaw rotation about the vertical centre axis
   *   rig ("rig"):           upper-layer motion, then heave + pitch/roll about the actuator-foot
   *                          plane (model Z = CFG.pivotZ = 200 mm -> glTF y = 0.2 m)
   */
  function matrix(group, values) {
    if (group !== "upper" && group !== "rig") return null;
    const v = values || {};
    const sway = (Number(v.sway) || 0) / 1000;
    const surge = (Number(v.surge) || 0) / 1000;
    const yaw = (Number(v.yaw) || 0) * D2R;
    const heave = (Number(v.heave) || 0) / 1000;
    const pitch = (Number(v.pitch) || 0) * D2R;
    const roll = (Number(v.roll) || 0) * D2R;
    const horizontal = mul(translation(sway, 0, -surge), rotY(yaw));
    if (group === "upper") return horizontal;
    const pivotY = CFG.pivotZ / 1000;
    let vertical = mul(rotX(-pitch), rotZ(-roll));
    vertical = aboutPivot(vertical, 0, pivotY, 0);
    vertical = mul(translation(0, heave, 0), vertical);
    return mul(horizontal, vertical);
  }

  function signed(x) {
    return (x >= 0 ? "+" : "") + x.toFixed(1);
  }
  /** One-line-per-group stroke read-out for the sidebar status line. */
  function status(values) {
    const s = strokes(values);
    const v = s.vertical;
    const vmax = Math.max(Math.abs(v.FL), Math.abs(v.FR), Math.abs(v.RR), Math.abs(v.RL));
    const hmax = Math.max(Math.abs(s.surge), Math.abs(s.tlFront), Math.abs(s.tlRear));
    return "Vertical " + vmax.toFixed(1) + "/" + V_LIM + " mm  (FL " + signed(v.FL) + "  FR " + signed(v.FR) +
      "  RR " + signed(v.RR) + "  RL " + signed(v.RL) + ")\n" +
      "TL rear " + signed(s.tlRear) + "  front " + signed(s.tlFront) + " mm  ·  Surge " + signed(s.surge) +
      " mm  (" + H_LIM + " mm limit, max " + hmax.toFixed(1) + ")";
  }

  const api = {
    ids: IDS,
    config: CFG,
    constrain: constrain,
    matrix: matrix,
    strokes: strokes,
    status: status
  };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  root.FORTNEY_VIEWER_MOTION = api;
})(typeof window !== "undefined" ? window : globalThis);
