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
 * Actuators (two-piece: cylinder assembly + piston rod that slides):
 *   4 vertical actuators at the suspension pucks (+/-376, +/-510 mm), 150 mm stroke -> +/-75 mm.
 *     Cylinder bodies move with the rig (heave/pitch/roll about the foot plane Z = 200 mm);
 *     piston rods + conical feet stay seated in the pucks (upper layer), so the rod visibly
 *     extends out of the body as the rig rises.
 *   2 Traction-Loss actuators: neutral rod-eye at (-/+168, -/+255, 82) mm, trunnion (motor
 *     mount centre) 450 mm behind the eye along the actuator axis; 100 mm working stroke -> +/-50 mm.
 *     The cylinder assembly pivots about its trunnion; the piston rod + eyelet follows the upper
 *     layer clevis, so the rod both extends and stays attached to the clevis as the platform
 *     sways, yaws or surges.
 *   1 Surge actuator: neutral rod-eye at (0, -520, 172) mm, trunnion 450 mm behind, +/-50 mm.
 *
 * Stroke limits used by the constrain() solver:
 *   vertical corners:  |heave -/+ 510*pitch -/+ 376*roll| <= 75 mm
 *   horizontal:        ||T_upper(eye_i) - trunnion_i| - 450| <= 50 mm   (exact geometric extension)
 * Slider ranges equal the pure-axis feasible travel, so a dragged slider can always reach the
 * pointer; constrain() then pulls the OTHER sliders back toward centre just far enough that
 * every actuator stays inside its stroke (e.g. full lean-back 8.4 deg, then raise heave: pitch
 * returns to 0 deg as heave reaches +75 mm).
 */
(function (root) {
  "use strict";

  // Keep in sync with rs_ultimate.params.RSParams (checked by tests/test_motion_js.py).
  const CFG = {
    "puckX": 376, "puckY": 510, "pivotZ": 200,
    "verticalStroke": 150, "horizontalStroke": 100, "yawLimitDeg": 10,
    "tlArm": 255, "tlEyeX": 168, "tlAxisZ": 82,
    "surgeEyeY": -520, "surgeAxisZ": 172, "trunnionZ": 450
  };

  const D2R = Math.PI / 180;
  const IDS = ["heave", "pitch", "roll", "surge", "sway", "yaw"];
  const IX = { heave: 0, pitchW: 1, rollW: 2, surge: 3, sway: 4, yawW: 5 };
  const HX = CFG.puckX;            // half left-right actuator spacing (mm)
  const HY = CFG.puckY;            // half front-rear actuator spacing (mm)
  const V_LIM = CFG.verticalStroke / 2;    // 75 mm
  const H_LIM = CFG.horizontalStroke / 2;  // 50 mm
  const ARM = CFG.tlArm;           // TL actuator Y offsets (mm)
  const L0 = CFG.trunnionZ;        // neutral eye-to-trunnion length (mm)
  // Scale slider units to actuator-relevant millimetres so projection in this space is the
  // smallest physical slider correction: pitchW = pitchRad * HY, rollW = rollRad * HX,
  // yawW = yawRad * ARM.
  const SCALE = { heave: 1, pitch: HY * D2R, roll: HX * D2R, surge: 1, sway: 1, yaw: ARM * D2R };

  // |a . w| <= b   (w = [heave, pitchW, rollW, surge, sway, yawW] in mm) - vertical actuators
  const V_ROWS = [
    { name: "FL", a: [1, 1, 1, 0, 0, 0], b: V_LIM },
    { name: "FR", a: [1, 1, -1, 0, 0, 0], b: V_LIM },
    { name: "RR", a: [1, -1, -1, 0, 0, 0], b: V_LIM },
    { name: "RL", a: [1, -1, 1, 0, 0, 0], b: V_LIM }
  ];

  // Horizontal actuators in the upper-layer's plan view (model mm, Z is unaffected by surge/sway/yaw).
  // eye = neutral rod-eye centre (upper layer); trunnion = A = eye + L0 * axis (fixed to the lower layer).
  const H_ACT = [
    { id: "tlRear", eye: [-CFG.tlEyeX, CFG.tlArm], trunnion: [-CFG.tlEyeX + L0, CFG.tlArm] },
    { id: "tlFront", eye: [CFG.tlEyeX, -CFG.tlArm], trunnion: [CFG.tlEyeX - L0, -CFG.tlArm] },
    { id: "surge", eye: [0, CFG.surgeEyeY], trunnion: [0, CFG.surgeEyeY + L0] }
  ];

  function toW(values) {
    return IDS.map((id) => (Number(values && values[id]) || 0) * SCALE[id]);
  }
  function fromW(w) {
    const o = {};
    IDS.forEach((id, i) => { o[id] = w[i] / SCALE[id]; });
    return o;
  }
  function dot(a, b) {
    let c = 0;
    for (let j = 0; j < a.length; j++) c += a[j] * b[j];
    return c;
  }

  /** Upper-layer plan transform of a model XY point: Rz(yaw) * p + (sway, surge). */
  function upperXY(x, y, w) {
    const surge = w[IX.surge], sway = w[IX.sway], psi = w[IX.yawW] / ARM;
    const c = Math.cos(psi), s = Math.sin(psi);
    return [c * x - s * y + sway, s * x + c * y + surge];
  }

  /** Signed geometric extension (mm; + = rod extends out of the body) of a horizontal actuator. */
  function horizontalExtension(act, w) {
    const b = upperXY(act.eye[0], act.eye[1], w);
    const dx = b[0] - act.trunnion[0], dy = b[1] - act.trunnion[1];
    return Math.hypot(dx, dy) - L0;
  }

  /** Gradient of the extension wrt w components [surge, sway, yawW]. */
  function horizontalGradient(act, w) {
    const b = upperXY(act.eye[0], act.eye[1], w);
    const dx = b[0] - act.trunnion[0], dy = b[1] - act.trunnion[1];
    const len = Math.hypot(dx, dy) || 1;
    const ux = dx / len, uy = dy / len;
    const psi = w[IX.yawW] / ARM, c = Math.cos(psi), s = Math.sin(psi);
    const ex = act.eye[0], ey = act.eye[1];
    // d B / d psi = (-s*ex - c*ey, c*ex - s*ey);  d psi / d yawW = 1/ARM
    const dbx = (-s * ex - c * ey) / ARM, dby = (c * ex - s * ey) / ARM;
    return [uy, ux, ux * dbx + uy * dby]; // wrt [surge, sway, yawW]
  }

  // Cyclic projection of w onto the stroke constraints while holding w[fixed] (if fixed >= 0).
  function project(w, fixed) {
    for (let iter = 0; iter < 900; iter++) {
      let worst = 0;
      // 1. vertical actuator slabs
      for (let r = 0; r < V_ROWS.length; r++) {
        const a = V_ROWS[r].a, b = V_ROWS[r].b;
        const c = dot(a, w);
        const excess = Math.abs(c) - b;
        if (excess > 1e-9) {
          const sgn = c > 0 ? 1 : -1;
          let denom = 0;
          for (let j = 0; j < 6; j++) if (j !== fixed) denom += a[j] * a[j];
          if (denom > 0) {
            const f = (excess * sgn) / denom;
            for (let j = 0; j < 6; j++) if (j !== fixed) w[j] -= f * a[j];
          }
          if (excess > worst) worst = excess;
        }
      }
      // 2. horizontal actuators (exact eye-to-trunnion distance)
      const idx = [IX.surge, IX.sway, IX.yawW];
      for (let k = 0; k < H_ACT.length; k++) {
        const act = H_ACT[k];
        const g = horizontalExtension(act, w);
        const excess = Math.abs(g) - H_LIM;
        if (excess > 1e-9) {
          const grad = horizontalGradient(act, w); // along [surge, sway, yawW]
          let denom = 0;
          for (let j = 0; j < 3; j++) if (idx[j] !== fixed) denom += grad[j] * grad[j];
          if (denom > 1e-12) {
            const sgn = g > 0 ? 1 : -1;
            const f = (excess * sgn) / denom;
            for (let j = 0; j < 3; j++) if (idx[j] !== fixed) w[idx[j]] -= f * grad[j];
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
    const w = toW(values || {});
    const h = w[IX.heave], pW = w[IX.pitchW], rW = w[IX.rollW];
    return {
      vertical: { FL: h + pW + rW, FR: h + pW - rW, RR: h - pW - rW, RL: h - pW + rW },
      surge: horizontalExtension(H_ACT[2], w),
      tlFront: horizontalExtension(H_ACT[1], w),
      tlRear: horizontalExtension(H_ACT[0], w)
    };
  }

  // ---------------------------------------------------------------- model-space rigid transforms (mm, column-major)
  function identity() {
    return new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]);
  }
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
  function applyPoint(m, p) {
    return [
      m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12],
      m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13],
      m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14]
    ];
  }
  /** Rotation matrix (model space) taking unit vector a to unit vector b. */
  function rotFromTo(a, b) {
    const v = [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
    const c = dot(a, b);
    let kx = v[0], ky = v[1], kz = v[2];
    if (c > 1 - 1e-12) return identity();
    if (c < -1 + 1e-12) {
      // 180 degrees: any axis perpendicular to a
      let ax = [1, 0, 0];
      if (Math.abs(a[0]) > 0.9) ax = [0, 1, 0];
      kx = a[1] * ax[2] - a[2] * ax[1]; ky = a[2] * ax[0] - a[0] * ax[2]; kz = a[0] * ax[1] - a[1] * ax[0];
      const l = Math.hypot(kx, ky, kz) || 1; kx /= l; ky /= l; kz /= l;
      return new Float32Array([2 * kx * kx - 1, 2 * kx * ky, 2 * kx * kz, 0, 2 * kx * ky, 2 * ky * ky - 1, 2 * ky * kz, 0, 2 * kx * kz, 2 * ky * kz, 2 * kz * kz - 1, 0, 0, 0, 0, 1]);
    }
    // Rodrigues: R = I + [v]x + [v]x^2 / (1 + c)
    const f = 1 / (1 + c);
    const r00 = 1 - f * (ky * ky + kz * kz), r01 = -kz + f * kx * ky, r02 = ky + f * kx * kz;
    const r10 = kz + f * kx * ky, r11 = 1 - f * (kx * kx + kz * kz), r12 = -kx + f * ky * kz;
    const r20 = -ky + f * kx * kz, r21 = kx + f * ky * kz, r22 = 1 - f * (kx * kx + ky * ky);
    return new Float32Array([r00, r10, r20, 0, r01, r11, r21, 0, r02, r12, r22, 0, 0, 0, 0, 1]);
  }

  /**
   * Convert a model-space rigid transform (mm; x = X right, y = Y rear, z = Z up) to a glTF-space
   * matrix in metres (x = X, y = Z up, z = -Y).
   */
  function toGltf(m) {
    const tx = m[12] / 1000, ty = m[14] / 1000, tz = -m[13] / 1000;
    // glTF basis x = model X, glTF basis y = model Z, glTF basis z = -model Y
    return new Float32Array([
      m[0], m[2], -m[1], 0,      // glTF column 0 = P * R * (1,0,0)
      m[8], m[10], -m[9], 0,     // glTF column 1 = P * R * (0,0,1)
      -m[4], -m[6], m[5], 0,     // glTF column 2 = P * R * (0,-1,0)
      tx, ty, tz, 1
    ]);
  }

  // ---------------------------------------------------------------- pose transforms (model space, mm)
  function upperModel(w) {
    const yaw = w[IX.yawW] / ARM;
    return mul(translation(w[IX.sway], w[IX.surge], 0), rotZ(yaw));
  }
  function rigModel(w) {
    const heave = w[IX.heave];
    const pitch = w[IX.pitchW] / HY; // rad
    const roll = w[IX.rollW] / HX;   // rad
    const vertical = mul(translation(0, 0, heave), aboutPivot(mul(rotX(-pitch), rotY(roll)), 0, 0, CFG.pivotZ));
    return mul(upperModel(w), vertical);
  }
  /** Pivoting horizontal actuator: body rotates about its trunnion A; rod maps the eye B0 to B'. */
  function horizontalModels(act, w) {
    const z = act.id === "surge" ? CFG.surgeAxisZ : CFG.tlAxisZ;
    const b0 = [act.eye[0], act.eye[1], z];
    const a = [act.trunnion[0], act.trunnion[1], z];
    const u0 = [act.trunnion[0] - act.eye[0], act.trunnion[1] - act.eye[1], 0];
    const l0 = Math.hypot(u0[0], u0[1]);
    u0[0] /= l0; u0[1] /= l0;
    const up = upperModel(w);
    const bp = applyPoint(up, b0);
    const d = [bp[0] - a[0], bp[1] - a[1], bp[2] - a[2]];
    const len = Math.hypot(d[0], d[1], d[2]) || 1;
    const u = [d[0] / len, d[1] / len, d[2] / len];
    const R = rotFromTo(u0, u);
    const body = mul(translation(a[0], a[1], a[2]), mul(R, translation(-a[0], -a[1], -a[2])));
    const rod = mul(translation(bp[0], bp[1], bp[2]), mul(R, translation(-b0[0], -b0[1], -b0[2])));
    return { body: body, rod: rod };
  }

  const GROUPS = {
    upper: (w) => upperModel(w),
    rig: (w) => rigModel(w),
    tl_rear_body: (w) => horizontalModels(H_ACT[0], w).body,
    tl_rear_rod: (w) => horizontalModels(H_ACT[0], w).rod,
    tl_front_body: (w) => horizontalModels(H_ACT[1], w).body,
    tl_front_rod: (w) => horizontalModels(H_ACT[1], w).rod,
    surge_body: (w) => horizontalModels(H_ACT[2], w).body,
    surge_rod: (w) => horizontalModels(H_ACT[2], w).rod
  };

  /**
   * glTF-space 4x4 matrix (metres, column-major) for a motion group, or null for static groups.
   *   "upper"        sway/surge translation + yaw about the vertical centre axis (upper layer,
   *                  slick rings, pucks, Omni Pod, pivot bridge, clevises, vertical actuator rods)
   *   "rig"          upper + heave and pitch/roll about the actuator-foot plane (Z = 200 mm):
   *                  vertical actuator bodies and the chassis overlay
   *   "tl_rear_body", "tl_rear_rod", "tl_front_body", "tl_front_rod", "surge_body", "surge_rod"
   *                  horizontal actuator cylinders (pivot about the trunnion) and piston rods
   */
  function matrix(group, values) {
    const fn = GROUPS[group];
    if (!fn) return null;
    return toGltf(fn(toW(values || {})));
  }

  function signed(x) {
    const v = Math.abs(x) < 5e-10 ? 0 : x;
    return (v >= 0 ? "+" : "") + v.toFixed(1);
  }
  /** Two-line stroke read-out for the sidebar status line. */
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
