# SPDX-License-Identifier: GPL-3.0-only
"""Generate the GLB assets and viewer manifest for the RS ULTIMATE Gen 2.

Run from the repository root::

    uv run python tools/generate_viewer.py
    python ../hardware-viewer/tools/build_viewer.py viewer.json

Writes ``models/rs-ultimate-red-black.glb``, ``models/rs-ultimate-all-black.glb``
and ``viewer.json``.  The manifest's ``build.outputs`` then point the
hardware-viewer builder at ``docs/index.html`` and
``exports/rs-ultimate-viewer.html``.  The ``chassis_overlay`` node shows the
TK Racing Pro base frame on top of the platform as a reference.
"""
from __future__ import annotations

import argparse
import json
import struct
import tempfile
from pathlib import Path

import numpy as np
from build123d import export_stl
from pygltflib import (
    GLTF2,
    Accessor,
    Asset,
    Attributes,
    Buffer,
    BufferView,
    Material,
    Mesh,
    Node,
    PbrMetallicRoughness,
    Primitive,
    Scene,
)

from rs_ultimate import RS
from rs_ultimate.chassis import CHASSIS_PRESETS, build_chassis_overlay
from rs_ultimate.model import build_instances

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models"
MANIFEST = ROOT / "viewer.json"

#: Chassis preset shown by the optional ``chassis_overlay`` viewer node.
OVERLAY_PRESET = "tk-racing-pro"

#: RS-frame height of the mounted chassis overlay: its base-frame underside sits at RS Z 300
#: (the mounted configuration of rs_ultimate.attach).  The 40120 frame is clamped along the
#: vertical actuator bodies and clears the pucks / E rails through the whole heave, pitch and
#: roll envelope (worst case ~25 mm at full heave-down + tilt, narrow spacing).
OVERLAY_Z_BASE_MM = RS.z_mounted_base_mm

#: Corner name (assembly instance suffix) -> short viewer key.
CORNER_KEYS: dict[str, str] = {
    "front-left": "fl",
    "front-right": "fr",
    "rear-right": "rr",
    "rear-left": "rl",
}

_ACTUATOR_SPACING_LIMITS = RS.spacing_limits_mm()
_SPAN_X_LO, _SPAN_X_HI = _ACTUATOR_SPACING_LIMITS["x_effective"]
_SPAN_Y_LO, _SPAN_Y_HI = _ACTUATOR_SPACING_LIMITS["y_effective"]

#: Sidebar layer categories (one checkbox each) -> GLB node names.  The four vertical-actuator
#: stations (slick ring, suspension puck, cylinder assembly, piston rod) are split per corner so
#: the viewer can move them when the actuator spacing changes and anchor each vertical rod on its
#: own puck.  Spacing-independent hardware stays one node per category.
LAYER_NODES: dict[str, tuple[str, ...]] = {
    "bottom_frame": ("bottom_frame",),
    "upper_frame": ("upper_frame",),
    "corner_brackets": ("corner_brackets",),
    "sliding_plates": ("sliding_plates",),
    "slick_tires": tuple(f"slick_tire_{k}" for k in CORNER_KEYS.values()),
    "suspension_pucks": tuple(f"suspension_puck_{k}" for k in CORNER_KEYS.values()),
    "omni_pod": ("omni_pod",),
    "pivot_bridge": ("pivot_bridge",),
    "vertical_actuator_bodies": tuple(f"vertical_actuator_body_{k}" for k in CORNER_KEYS.values()),
    "vertical_actuator_rods": tuple(f"vertical_actuator_rod_{k}" for k in CORNER_KEYS.values()),
    "tl_actuator_rear_body": ("tl_actuator_rear_body",),
    "tl_actuator_rear_rod": ("tl_actuator_rear_rod",),
    "tl_actuator_front_body": ("tl_actuator_front_body",),
    "tl_actuator_front_rod": ("tl_actuator_front_rod",),
    "surge_actuator_body": ("surge_actuator_body",),
    "surge_actuator_rod": ("surge_actuator_rod",),
    "actuator_upper_mounts": ("actuator_upper_mounts",),
    "actuator_lower_mounts": ("actuator_lower_mounts",),
    "electronics": ("electronics",),
    "chassis_overlay": ("chassis_overlay",),
}
LAYER_ORDER: tuple[str, ...] = tuple(LAYER_NODES)
NODE_ORDER: tuple[str, ...] = tuple(n for layer in LAYER_ORDER for n in LAYER_NODES[layer])
NODE_TO_LAYER: dict[str, str] = {n: layer for layer, nodes in LAYER_NODES.items() for n in nodes}

#: Motion groups driven by tools/motion.js (hardware-viewer "motion" manifest feature).
#: Nodes not listed stay static.  "upper" = surge/sway/yaw (upper frame, upper clevises);
#: "centre" = sway + yaw (Slick Pod / pivot bridge, which stays on B during surge);
#: "rig" = upper + heave/pitch/roll (chassis overlay).  The per-corner groups add the
#: vertical-actuator spacing offset (upper for slick rings/pucks, rig for cylinder bodies,
#: rod_<corner> for the rods).  Vertical rods stay anchored
#: on their pucks but take the rig rotation (so they align with the tilted cylinder); each TL /
#: Surge cylinder assembly pivots about its fixed motor-end trunnion while its piston rod
#: follows the upper-layer clevis and stays collinear with the body.
MOTION_GROUPS: dict[str, str] = {
    "upper_frame": "upper",
    "omni_pod": "centre",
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
for _corner_key in CORNER_KEYS.values():
    MOTION_GROUPS[f"slick_tire_{_corner_key}"] = f"upper_corner_{_corner_key}"
    MOTION_GROUPS[f"suspension_puck_{_corner_key}"] = f"upper_corner_{_corner_key}"
    MOTION_GROUPS[f"vertical_actuator_body_{_corner_key}"] = f"rig_corner_{_corner_key}"
    MOTION_GROUPS[f"vertical_actuator_rod_{_corner_key}"] = f"rod_{_corner_key}"

#: Motion slider definitions.  Pose sliders: pure-axis travel = actuator limits (vertical 150 mm
#: stroke -> +/-75 mm, auxiliary 100 mm working stroke -> +/-50 mm; yaw +/-10 deg = the published
#: 20 deg total); the driver script narrows pitch/roll as the actuator spacing grows.  The two
#: spacing sliders are setup values (flagged keep so pose presets do not reset them).
MOTION_SLIDERS: list[dict] = [
    {"id": "heave", "label": "Heave (up / down)", "unit": "mm", "min": -75.0, "max": 75.0, "step": 1.0,
     "default": 0.0, "precision": 1, "neg_label": "down 75", "pos_label": "up 75", "group": "6-DOF pose"},
    {"id": "pitch", "label": "Pitch (lean back / nose down)", "unit": "°", "min": -8.4, "max": 8.4, "step": 0.05,
     "default": 0.0, "precision": 2, "neg_label": "nose down", "pos_label": "lean back", "group": "6-DOF pose"},
    # roll static range covers the widest spacing (684 mm -> +/-12.55 deg); motion.js narrows it live
    {"id": "roll", "label": "Roll (right down / left down)", "unit": "°", "min": -12.55, "max": 12.55, "step": 0.05,
     "default": 0.0, "precision": 2, "neg_label": "left down", "pos_label": "right down", "group": "6-DOF pose"},
    {"id": "surge", "label": "Surge (fore / aft)", "unit": "mm", "min": -50.0, "max": 50.0, "step": 1.0,
     "default": 0.0, "precision": 1, "neg_label": "forward 50", "pos_label": "rear 50", "group": "6-DOF pose"},
    {"id": "sway", "label": "Sway (left / right)", "unit": "mm", "min": -50.0, "max": 50.0, "step": 1.0,
     "default": 0.0, "precision": 1, "neg_label": "left 50", "pos_label": "right 50", "group": "6-DOF pose"},
    {"id": "yaw", "label": "Yaw (traction loss)", "unit": "°", "min": -10.0, "max": 10.0, "step": 0.1,
     "default": 0.0, "precision": 1, "neg_label": "left 10", "pos_label": "right 10", "group": "6-DOF pose"},
    {"id": "spanX", "label": "Actuator spacing, left-right", "unit": "mm", "min": _SPAN_X_LO, "max": _SPAN_X_HI,
     "step": 1.0, "default": RS.actuator_spacing_x_mm, "precision": 0, "show_sign": False,
     "neg_label": f"{_SPAN_X_LO:.0f}", "zero_label": f"{RS.actuator_spacing_x_mm:.0f} (default)",
     "pos_label": f"{_SPAN_X_HI:.0f}", "keep": True, "group": "Vertical-actuator spacing (chassis fit)"},
    {"id": "spanY", "label": "Actuator spacing, front-rear", "unit": "mm", "min": _SPAN_Y_LO, "max": _SPAN_Y_HI,
     "step": 1.0, "default": RS.actuator_spacing_y_mm, "precision": 0, "show_sign": False,
     "neg_label": f"{_SPAN_Y_LO:.0f} (default)", "zero_label": "",
     "pos_label": f"{_SPAN_Y_HI:.0f}", "keep": True, "group": "Vertical-actuator spacing (chassis fit)"},
]

PART_TO_NODE = {
    "extrusion-40120-1100": "bottom_frame",
    "extrusion-40160-500": "bottom_frame",
    "extrusion-4080-830": "bottom_frame",
    "extrusion-40160-930": "upper_frame",
    "extrusion-4080-1220": "upper_frame",
    "corner-bracket": "corner_brackets",
    "sliding-plate": "sliding_plates",
    "omni-pod": "omni_pod",
    "pivot-bridge": "pivot_bridge",
    "amc-controller": "electronics",
    "servo-driver": "electronics",
    "power-unit": "electronics",
}


def _viewer_node(inst) -> str:
    """GLB node for one assembly instance (vertical stations split per corner and per piece)."""
    name = inst.name
    key = inst.part_key
    if key == "slick-tire":
        return f"slick_tire_{CORNER_KEYS[name.removeprefix('slick-tire-')]}"
    if key == "suspension-puck":
        return f"suspension_puck_{CORNER_KEYS[name.removeprefix('suspension-puck-')]}"
    if name.startswith("vertical-actuator-"):
        if name.endswith("-body"):
            corner = name[len("vertical-actuator-"):-len("-body")]
            return f"vertical_actuator_body_{CORNER_KEYS[corner]}"
        corner = name[len("vertical-actuator-"):-len("-rod")]
        return f"vertical_actuator_rod_{CORNER_KEYS[corner]}"
    if name.startswith("tl-actuator-rear-"):
        return "tl_actuator_rear_body" if name.endswith("-body") else "tl_actuator_rear_rod"
    if name.startswith("tl-actuator-front-"):
        return "tl_actuator_front_body" if name.endswith("-body") else "tl_actuator_front_rod"
    if name.startswith("surge-actuator-"):
        return "surge_actuator_body" if name.endswith("-body") else "surge_actuator_rod"
    if key in ("tl-clevis", "surge-clevis"):
        return "actuator_upper_mounts"
    if key in ("tl-saddle", "surge-riser"):
        return "actuator_lower_mounts"
    return PART_TO_NODE[key]

# finish -> layer category -> (material name, linear RGB, metallic, roughness).
# All 7 actuators are the same RS unit, so every cylinder assembly shares one material and every
# piston rod (with its conical foot) shares one material per finish.
MATERIALS: dict[str, dict[str, tuple[str, tuple[float, float, float], float, float]]] = {
    "red-black": {
        "bottom_frame": ("frame_black_anodized", (0.040, 0.042, 0.047), 0.78, 0.42),
        "upper_frame": ("upper_black_anodized", (0.048, 0.050, 0.056), 0.78, 0.42),
        "corner_brackets": ("bracket_red_anodized", (0.72, 0.075, 0.055), 0.72, 0.38),
        "sliding_plates": ("plate_silver_anodized", (0.62, 0.64, 0.67), 0.80, 0.34),
        "slick_tires": ("slick_tire_polymer", (0.018, 0.018, 0.020), 0.05, 0.72),
        "suspension_pucks": ("puck_red_anodized", (0.68, 0.075, 0.060), 0.70, 0.36),
        "omni_pod": ("omni_pod_red", (0.42, 0.060, 0.050), 0.62, 0.40),
        "pivot_bridge": ("bridge_black", (0.040, 0.042, 0.047), 0.75, 0.42),
        "vertical_actuator_bodies": ("actuator_red_black", (0.26, 0.045, 0.040), 0.62, 0.40),
        "vertical_actuator_rods": ("actuator_rod_steel", (0.58, 0.60, 0.64), 0.86, 0.28),
        "tl_actuator_rear_body": ("actuator_red_black", (0.26, 0.045, 0.040), 0.62, 0.40),
        "tl_actuator_rear_rod": ("actuator_rod_steel", (0.58, 0.60, 0.64), 0.86, 0.28),
        "tl_actuator_front_body": ("actuator_red_black", (0.26, 0.045, 0.040), 0.62, 0.40),
        "tl_actuator_front_rod": ("actuator_rod_steel", (0.58, 0.60, 0.64), 0.86, 0.28),
        "surge_actuator_body": ("actuator_red_black", (0.26, 0.045, 0.040), 0.62, 0.40),
        "surge_actuator_rod": ("actuator_rod_steel", (0.58, 0.60, 0.64), 0.86, 0.28),
        "actuator_upper_mounts": ("mounts_black", (0.045, 0.047, 0.052), 0.70, 0.42),
        "actuator_lower_mounts": ("mounts_black", (0.045, 0.047, 0.052), 0.70, 0.42),
        "electronics": ("electronics_charcoal", (0.075, 0.078, 0.085), 0.55, 0.50),
        "chassis_overlay": ("chassis_reference_blue", (0.10, 0.22, 0.50), 0.60, 0.45),
    },
    "all-black": {
        "bottom_frame": ("frame_black_anodized", (0.036, 0.038, 0.042), 0.78, 0.42),
        "upper_frame": ("upper_black_anodized", (0.044, 0.046, 0.050), 0.78, 0.42),
        "corner_brackets": ("bracket_black_anodized", (0.055, 0.057, 0.062), 0.72, 0.40),
        "sliding_plates": ("plate_dark", (0.20, 0.21, 0.23), 0.80, 0.36),
        "slick_tires": ("slick_tire_polymer", (0.018, 0.018, 0.020), 0.05, 0.72),
        "suspension_pucks": ("puck_black_anodized", (0.075, 0.076, 0.082), 0.70, 0.38),
        "omni_pod": ("omni_pod_black", (0.050, 0.052, 0.058), 0.62, 0.42),
        "pivot_bridge": ("bridge_black", (0.040, 0.042, 0.047), 0.75, 0.42),
        "vertical_actuator_bodies": ("actuator_black", (0.032, 0.033, 0.037), 0.62, 0.42),
        "vertical_actuator_rods": ("actuator_rod_dark_steel", (0.36, 0.37, 0.40), 0.86, 0.30),
        "tl_actuator_rear_body": ("actuator_black", (0.032, 0.033, 0.037), 0.62, 0.42),
        "tl_actuator_rear_rod": ("actuator_rod_dark_steel", (0.36, 0.37, 0.40), 0.86, 0.30),
        "tl_actuator_front_body": ("actuator_black", (0.032, 0.033, 0.037), 0.62, 0.42),
        "tl_actuator_front_rod": ("actuator_rod_dark_steel", (0.36, 0.37, 0.40), 0.86, 0.30),
        "surge_actuator_body": ("actuator_black", (0.032, 0.033, 0.037), 0.62, 0.42),
        "surge_actuator_rod": ("actuator_rod_dark_steel", (0.36, 0.37, 0.40), 0.86, 0.30),
        "actuator_upper_mounts": ("mounts_black", (0.045, 0.047, 0.052), 0.70, 0.42),
        "actuator_lower_mounts": ("mounts_black", (0.045, 0.047, 0.052), 0.70, 0.42),
        "electronics": ("electronics_charcoal", (0.075, 0.078, 0.085), 0.55, 0.50),
        "chassis_overlay": ("chassis_reference_blue", (0.10, 0.22, 0.50), 0.60, 0.45),
    },
}


def _node_shapes() -> dict[str, list]:
    node_shapes: dict[str, list] = {name: [] for name in NODE_ORDER}
    for inst in build_instances(include_electronics=True):
        node_shapes[_viewer_node(inst)].append(inst.body)
    overlay = build_chassis_overlay(CHASSIS_PRESETS[OVERLAY_PRESET], z_base_mm=OVERLAY_Z_BASE_MM)
    node_shapes["chassis_overlay"].extend(overlay.solids())
    return node_shapes


def _tessellate(shapes, linear_mm: float, angular: float):
    """Return (positions Nx3, normals Nx3) in the glTF Y-up metre frame."""
    positions = []
    normals = []
    solids: list = []
    for shape in shapes:
        solid_list = shape.solids()
        solids.extend(solid_list if solid_list else [shape])
    with tempfile.TemporaryDirectory(prefix="rs-viewer-") as tmp:
        for index, solid in enumerate(solids):
            stl_path = Path(tmp) / f"shape_{index}.stl"
            export_stl(solid, str(stl_path), tolerance=linear_mm, angular_tolerance=angular)
            blob = stl_path.read_bytes()
            count = struct.unpack_from("<I", blob, 80)[0]
            records = np.frombuffer(
                blob,
                dtype=np.dtype(
                    [("normal", "<f4", (3,)), ("verts", "<f4", (3, 3)), ("attr", "<u2")]
                ),
                count=count,
                offset=84,
            )
            pts = records["verts"].astype(np.float64).reshape(-1, 3)
            nrm = records["normal"].astype(np.float64)
            # model mm (X right, Y rear, Z up) -> glTF metres (Y up, -Z = rear)
            gpts = np.column_stack([pts[:, 0], pts[:, 2], -pts[:, 1]]) / 1000.0
            gn = np.column_stack([nrm[:, 0], nrm[:, 2], -nrm[:, 1]])
            positions.append(gpts)
            normals.append(np.repeat(gn, 3, axis=0))
    pos = np.vstack(positions).astype(np.float32)
    nrm = np.vstack(normals).astype(np.float32)
    nrm = nrm / np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
    return pos, nrm.astype(np.float32)


def write_glb(path: Path, finish: str, linear_mm: float, angular: float) -> None:
    g = GLTF2()
    blob = bytearray()

    def add_view(data: bytes, target: int) -> int:
        while len(blob) % 4:
            blob.append(0)
        offset = len(blob)
        blob.extend(data)
        g.bufferViews.append(
            BufferView(buffer=0, byteOffset=offset, byteLength=len(data), target=target)
        )
        return len(g.bufferViews) - 1

    node_shapes = _node_shapes()
    materials = MATERIALS[finish]
    root_children = []
    tri_total = 0
    for node_name in NODE_ORDER:
        mat_name, rgb, metallic, roughness = materials[NODE_TO_LAYER[node_name]]
        pos, nrm = _tessellate(node_shapes[node_name], linear_mm, angular)
        tri_total += len(pos) // 3
        pv = add_view(pos.tobytes(), 34962)
        nv = add_view(nrm.tobytes(), 34962)
        g.accessors.append(
            Accessor(
                bufferView=pv,
                componentType=5126,
                count=len(pos),
                type="VEC3",
                min=[float(v) for v in pos.min(axis=0)],
                max=[float(v) for v in pos.max(axis=0)],
            )
        )
        g.accessors.append(
            Accessor(bufferView=nv, componentType=5126, count=len(nrm), type="VEC3")
        )
        g.materials.append(
            Material(
                name=mat_name,
                pbrMetallicRoughness=PbrMetallicRoughness(
                    baseColorFactor=[rgb[0], rgb[1], rgb[2], 1.0],
                    metallicFactor=metallic,
                    roughnessFactor=roughness,
                ),
                doubleSided=True,
            )
        )
        g.meshes.append(
            Mesh(
                name=f"{node_name}_mesh",
                primitives=[
                    Primitive(
                        attributes=Attributes(
                            POSITION=len(g.accessors) - 2, NORMAL=len(g.accessors) - 1
                        ),
                        material=len(g.materials) - 1,
                        mode=4,
                    )
                ],
            )
        )
        g.nodes.append(Node(name=node_name, mesh=len(g.meshes) - 1))
        root_children.append(len(g.nodes) - 1)

    root_index = len(g.nodes)
    g.nodes.append(
        Node(
            name=f"rs_ultimate_{finish.replace('-', '_')}",
            children=root_children,
            extras={"product": "eRacing-Lab RS ULTIMATE Gen 2", "finish": finish},
        )
    )
    g.scenes.append(Scene(name=f"rs_ultimate_{finish.replace('-', '_')}", nodes=[root_index]))
    g.scene = 0
    g.assets = [Asset(version="2.0", generator="rs-ultimate tools/generate_viewer.py")]
    g.buffers = [Buffer(byteLength=len(blob))]
    g.set_binary_blob(bytes(blob))
    path.parent.mkdir(parents=True, exist_ok=True)
    g.save_binary(str(path))
    print(
        f"wrote {path.relative_to(ROOT)} ({len(blob) / 1e6:.2f} MB, "
        f"{tri_total} triangles, {len(root_children)} nodes)"
    )


def _manifest() -> dict:
    finishes = [
        {"value": "red-black", "label": "Red on Black - Black anodised profiles, red hardware", "code": "RED-BLK"},
        {"value": "all-black", "label": "All Black - Black anodised profiles and hardware", "code": "ALL-BLK"},
    ]
    node_meta = {
        "bottom_frame": ("Aluminium extrusion platform", "Bottom layer - A 40120 x 4, B 40160, C 4080 x 2"),
        "upper_frame": ("Aluminium extrusion platform", "Upper layer - D 40160 x 2, E 4080 x 2 (drilled); moves with surge/sway/yaw"),
        "corner_brackets": ("Aluminium extrusion platform", "Corner brackets - 8 modelled of 12 supplied"),
        "sliding_plates": ("RS COMPETITION hardware (approx.)", "Slick Tire sliding plates - 4 (fixed to the bottom layer)"),
        "slick_tires": ("RS COMPETITION hardware (approx.)", "Slick Tire polymer rings - 4 (ride and slide with the upper layer; follow actuator spacing)"),
        "suspension_pucks": ("RS COMPETITION hardware (approx.)", "Hard/soft suspension pucks - 4 (on the D beams; follow actuator spacing)"),
        "omni_pod": ("RS COMPETITION hardware (approx.)", "Slick Pod centre pivot + lateral slide on B (follows sway and yaw; stays put in surge)"),
        "pivot_bridge": ("RS COMPETITION hardware (approx.)", "Pivot bridge (Slick Pod top pad under the E rails; follows sway and yaw; upper layer slides over it in surge)"),
        "vertical_actuator_bodies": ("Actuators & mounts (same RS unit x 7, two pieces, approx.)", "Vertical actuators - 4 cylinder assemblies + motors (rise with the rig; follow actuator spacing)"),
        "vertical_actuator_rods": ("Actuators & mounts (same RS unit x 7, two pieces, approx.)", "Vertical actuators - 4 piston rods + conical feet (stay in the pucks, tilt with the cylinder, extend)"),
        "tl_actuator_rear_body": ("Actuators & mounts (same RS unit x 7, two pieces, approx.)", "Rear TL actuator - cylinder assembly (pivots on its trunnion)"),
        "tl_actuator_rear_rod": ("Actuators & mounts (same RS unit x 7, two pieces, approx.)", "Rear TL actuator - piston rod + conical foot (follows the upper clevis)"),
        "tl_actuator_front_body": ("Actuators & mounts (same RS unit x 7, two pieces, approx.)", "Front TL actuator - cylinder assembly (pivots on its trunnion)"),
        "tl_actuator_front_rod": ("Actuators & mounts (same RS unit x 7, two pieces, approx.)", "Front TL actuator - piston rod + conical foot (follows the upper clevis)"),
        "surge_actuator_body": ("Actuators & mounts (same RS unit x 7, two pieces, approx.)", "Surge actuator - cylinder assembly (pivots on its trunnion)"),
        "surge_actuator_rod": ("Actuators & mounts (same RS unit x 7, two pieces, approx.)", "Surge actuator - piston rod + conical foot (follows the front D-beam clevis)"),
        "actuator_upper_mounts": ("Actuators & mounts (same RS unit x 7, two pieces, approx.)", "Clevis forks capturing the TL + surge conical feet (E rails / front D beam); move with the upper layer"),
        "actuator_lower_mounts": ("Actuators & mounts (same RS unit x 7, two pieces, approx.)", "TL motor-end saddles (C rails) + surge motor-end riser (B crossmember); fixed to the bottom layer"),
        "electronics": ("Kit electronics (display layout)", "Thanos AMC controller, 7 x servo drivers, power unit"),
        "chassis_overlay": ("Chassis reference overlay", "TK Racing Pro base frame (580 x 1450, 40120) mounted at RS Z 300, clamped along the vertical actuators; clears the full motion envelope; moves with the rig"),
    }
    controls: list[dict] = [
        {"id": "finish", "type": "select", "label": "Finish", "section": "Finish", "wide": True,
         "default": "red-black", "options": finishes}
    ]
    for layer_name in LAYER_ORDER:
        section, label = node_meta[layer_name]
        controls.append(
            {"id": f"show_{layer_name}", "type": "checkbox", "label": label, "section": section,
             "default": layer_name not in ("electronics", "chassis_overlay")}
        )
    layers = []
    explode = {
        "bottom_frame": 0.0, "upper_frame": 0.35, "corner_brackets": 0.1, "sliding_plates": 0.2,
        "slick_tires": 0.25, "suspension_pucks": 0.45, "omni_pod": 0.15, "pivot_bridge": 0.3,
        "vertical_actuator_bodies": 0.95, "vertical_actuator_rods": 0.95,
        "tl_actuator_rear_body": 0.55, "tl_actuator_rear_rod": 0.55,
        "tl_actuator_front_body": 0.55, "tl_actuator_front_rod": 0.55,
        "surge_actuator_body": 0.55, "surge_actuator_rod": 0.55,
        "actuator_upper_mounts": 0.5, "actuator_lower_mounts": 0.5,
        "electronics": 0.2, "chassis_overlay": 1.25,
    }
    for finish in ("red-black", "all-black"):
        for node in NODE_ORDER:
            layer_name = NODE_TO_LAYER[node]
            layer = {
                "id": f"{node}_{finish}",
                "glb": f"models/rs-ultimate-{finish}.glb",
                "node": node,
                "when": {"finish": finish, f"show_{layer_name}": True},
                "explode": explode[layer_name],
            }
            if node in MOTION_GROUPS:
                layer["motion"] = MOTION_GROUPS[node]
            layers.append(layer)

    def preset(
        pid: str,
        label: str,
        description: str,
        finish: str,
        visible: set[str],
        view: str = "iso",
        motion: dict | None = None,
    ) -> dict:
        vals = {"finish": finish}
        for layer_name in LAYER_ORDER:
            vals[f"show_{layer_name}"] = layer_name in visible
        out = {"id": pid, "label": label, "description": description, "view": view, "controls": vals}
        if motion:
            out["motion"] = motion
        return out

    mechanical = set(LAYER_ORDER) - {"electronics", "chassis_overlay"}
    on_rig = mechanical | {"chassis_overlay"}
    presets = [
        preset("full-red-black", "RS ULTIMATE - Red on Black",
               "Complete mechanical kit: extrusion platform, slick hardware, Omni Pod, 7 identical two-piece RS actuators and mounts.", "red-black", mechanical),
        preset("full-all-black", "RS ULTIMATE - All Black",
               "Same full mechanical kit in the All Black finish option.", "all-black", mechanical),
        preset("extrusion-platform", "Aluminium extrusion platform only",
               "Just the 11 cut 40-series extrusions (A-E) and the 8 located corner brackets.", "red-black",
               {"bottom_frame", "upper_frame", "corner_brackets"}),
        preset("on-tk-racing-pro", "On a TK Racing Pro chassis",
               "Full mechanical kit with the TK Racing Pro base frame (40120, 580 x 1450 mm) as a blue reference overlay, mounted at RS Z 300 (130 mm above the E rails) so it clears every pose and spacing.",
               "red-black", on_rig),
        preset("pose-lean-back", "Pose: full lean back (8.4°)",
               "Full lean back at the default spacing: rear actuators at -75 mm, front at +75 mm. Drag Heave up and the lean returns to centre automatically.",
               "red-black", on_rig, motion={"pitch": 8.4, "roll": 0.0}),
        preset("pose-heave-up", "Pose: heave up (+75 mm)",
               "Full +75 mm heave with pitch and roll centred.", "red-black", on_rig, motion={"heave": 75.0}),
        preset("pose-yaw-right", "Pose: yaw right (10°)",
               "Full +10 deg yaw (20 deg total is the published figure); sway is left at 5.5 mm by the TL actuator stroke.",
               "red-black", on_rig, motion={"yaw": 10.0}),
        preset("spacing-wide", "Spacing: 826 × 1100 mm (max)",
               "Widest realisable vertical-actuator spacing (pucks just fit on the D beams). Pitch travel drops to ±7.8° and roll to ±10.4°.",
               "red-black", on_rig, motion={"spanX": _SPAN_X_HI, "spanY": _SPAN_Y_HI}),
        preset("spacing-narrow", "Spacing: 684 × 1020 mm (min)",
               "Narrowest vertical-actuator spacing (pucks clear the E rails). Roll travel grows to ±12.55°.",
               "red-black", on_rig, motion={"spanX": _SPAN_X_LO, "spanY": _SPAN_Y_LO}),
        preset("everything", "Everything incl. electronics",
               "Full kit plus the electronics display layout (controller, 7 drivers, power unit) behind the platform.",
               "red-black", set(LAYER_ORDER)),
    ]
    return {
        "schema": "fortney.hardware-viewer/v1",
        "page": {
            "title": "eRacing-Lab RS ULTIMATE Gen 2 - Interactive Reference | FortneyMFG",
            "eyebrow": ["Open reference", "build123d", "CERN-OHL-S-2.0"],
            "kicker": "ERACING-LAB / RS ULTIMATE GEN 2",
            "heading_html": "eRacing-Lab <span>RS ULTIMATE Gen 2</span>",
            "lead_html": "Best-effort open reference model of the <strong>eRacing-Lab RS ULTIMATE Gen 2</strong> 6DOF motion platform, rebuilt in Python with build123d. All eleven 40-series aluminium extrusions (A-E: 40120, 40160, 4080), the corner brackets and the countersunk upper-layer holes follow eRacing-Lab's published RS COMPETITION profile drawing. The actuators, slick hardware, Omni Pod, mounts and electronics are parametric blockouts measured from product renders and photos &mdash; <strong>not for fabrication</strong>. All 7 actuators are modelled as the same RS unit (cylinder assembly + piston rod with conical foot). Use the <strong>6-DOF pose</strong> sliders to move the rig inside the real actuator strokes, and the two <strong>vertical-actuator spacing</strong> sliders to place the four vertical actuators (with their pucks and slick rings) anywhere in the chassis-fit range &mdash; the stroke limits and pivot angles follow the spacing. Toggle any layer, switch finishes, show the mounted TK Racing Pro chassis overlay, and try the Explode slider.",
            "specs": [
                {"label": "Platform", "value": "1100 &times; 1390 &times; 170 mm &middot; 11 extrusions"},
                {"label": "Full kit", "value": "1100 &times; 1390 &times; 780 mm &middot; 53 solids &middot; 7 identical two-piece RS actuators"},
                {"label": "6-DOF travel", "value": "&plusmn;75 mm heave &middot; &plusmn;50 mm surge/sway &middot; 10&deg; yaw &middot; pitch/roll depend on spacing (&plusmn;8.4&deg;/&plusmn;11.4&deg; at 752 &times; 1020 mm)"},
                {"label": "Actuator spacing", "value": "684-826 mm L-R &times; 1020-1100 mm F-R (adjustable with the spacing sliders)"},
            ],
            "hints": ["Drag to orbit", "Scroll to zoom", "Drag the motion sliders to move the rig", "Adjust actuator spacing below them", "Toggle layers in the sidebar"],
            "mark_html": "FortneyMFG <span class=\"sep\">/</span> RS ULTIMATE Gen 2",
            "note_html": "<strong>Unofficial community reference</strong> &mdash; not affiliated with, sponsored by or endorsed by eRacing-Lab. Dimensions A-E and the 1100 &times; 1390 footprint / 130 mm frame height come from eRacing-Lab's published RS COMPETITION drawings. Unpublished details (actuator internals, slick hardware, Omni Pod, mounts, electronics, the exact 3D placement of the horizontal actuators) are approximate reconstructions for visualisation only &mdash; do not fabricate from them. <strong>Motion model:</strong> all 7 actuators are the same two-piece RS unit &mdash; a cylinder assembly (body, motor mount, 80 mm servo) and a piston rod with a conical foot. The 4 vertical cylinder assemblies rise with the rig and pitch/roll about the actuator-foot plane (150 mm stroke &rarr; &plusmn;75 mm); their piston rods + feet stay seated in the red suspension pucks, telescope out of the bodies, and tilt with their cylinder (the foot is a ball joint in the puck). The 2 Traction-Loss (Y = &plusmn;255 mm) and 1 Surge actuators (centreline) have 100 mm working stroke &rarr; &plusmn;50 mm: the same actuator fitted horizontally, its conical foot captured in the upper-layer clevis fork; each cylinder assembly pivots about its motor-end trunnion while its piston rod follows the clevis and stays collinear with the body. The upper layer, black slick rings, pucks and upper clevises move with surge/sway/yaw; the Slick Pod (Omni Pod) and pivot bridge at the centre follow sway and yaw but stay on the B crossmember in surge, with the upper layer sliding fore-aft over the pivot bridge. <strong>Actuator spacing:</strong> the two spacing sliders move the 4 vertical actuators, pucks and slick rings over the D beams from 684 to 826 mm (left-right) and 1020 to 1100 mm (front-rear) &mdash; the range this geometry supports inside eRacing-Lab's 660-830 &times; 1020-1100 mm chassis requirement. The vertical stroke constraints use the current half-spacings (heave &plusmn; pitch&middot;spanY/2 &plusmn; roll&middot;spanX/2 &le; 75 mm), so pure pitch travel shrinks from &plusmn;8.4&deg; at 1020 mm to &plusmn;7.8&deg; at 1100 mm and pure roll from &plusmn;12.55&deg; at 684 mm to &plusmn;10.4&deg; at 826 mm; the slider ranges update live and conflicting sliders are pulled back toward centre. The chassis overlay is the TK Racing Pro base frame mounted at RS Z 300 mm (130 mm above the E-rail tops, clamped along the vertical actuator bodies): it clears the pucks (top 200 mm) and E rails through the whole heave/pitch/roll envelope and every spacing with at least ~25 mm to spare (the old 50 mm-above-E-rails position collided at full heave/pitch/roll). Neutral CAD shows the actuators at mid-stroke (88 mm of rod exposed). Chassis presets and spacing checks live in <code>rs_ultimate.chassis</code>; see <code>docs/RS_ULTIMATE_RESEARCH.md</code>.",
            "count_noun": "bodies visible",
            "stage_badge": "eRacing-Lab RS ULTIMATE Gen 2 / build123d / open reference",
        },
        "controls": controls,
        "layers": layers,
        "presets": presets,
        "motion": {
            "section": "6-DOF motion & actuator spacing",
            "help": "Pose sliders are centred on neutral; move the rig one axis at a time and the others are pulled back toward centre when an actuator reaches its stroke. The two spacing sliders move the four vertical actuators, pucks and slick rings over the D beams (684-826 mm left-right × 1020-1100 mm front-rear); pitch/roll travel and the pivot geometry follow the spacing. Double-click a slider to reset just that slider.",
            "center_label": "Reset pose + default spacing",
            "script": "tools/motion.js",
            "sliders": MOTION_SLIDERS,
        },
        "explode": {"enabled": True, "max_mm": 420, "label": "Explode"},
        "camera": {"fov": 32, "default_view": "iso", "view_order": ["iso", "front", "top", "side"], "auto_fit_controls": True, "zoom_min_m": 0.05, "zoom_max_m": 8.0},
        "build": {"outputs": ["docs/index.html", "exports/rs-ultimate-viewer.html"]},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--finish", default="all", choices=["all", *MATERIALS])
    parser.add_argument("--linear", type=float, default=0.7, help="linear tessellation tolerance (mm)")
    parser.add_argument("--angular", type=float, default=0.6, help="angular tolerance (rad)")
    args = parser.parse_args()
    finishes = sorted(MATERIALS) if args.finish == "all" else [args.finish]
    for finish in finishes:
        write_glb(MODELS / f"rs-ultimate-{finish}.glb", finish, args.linear, args.angular)
    MANIFEST.write_text(json.dumps(_manifest(), indent=2) + "\n", encoding="utf-8")
    print(f"wrote {MANIFEST.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
