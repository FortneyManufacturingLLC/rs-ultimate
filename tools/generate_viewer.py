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

#: Rig-frame position of the mounted chassis overlay: its base-frame underside sits
#: 50 mm above the E-rail tops (the mounted configuration of rs_ultimate.attach).
OVERLAY_Z_BASE_MM = RS.z_e_top_mm + 50.0

#: 6-DOF motion groups driven by tools/motion.js (hardware-viewer "motion" manifest feature).
#: Nodes not listed stay static.  "upper" follows the 3 horizontal actuators (surge/sway/yaw);
#: "rig" additionally follows the 4 vertical actuators (heave/pitch/roll).  Vertical actuator
#: bodies move with the rig while their piston rods stay on the pucks ("upper"), so the rods
#: visibly extend; each TL / Surge cylinder assembly pivots about its trunnion while its piston
#: rod follows the upper-layer clevis.  The black slick rings ride with the upper layer too.
MOTION_GROUPS: dict[str, str] = {
    "upper_frame": "upper",
    "slick_tires": "upper",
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

#: Motion slider definitions: pure-axis travel = actuator limits (vertical 150 mm stroke -> +/-75 mm,
#: auxiliary 100 mm working stroke -> +/-50 mm; yaw +/-10 deg = the published 20 deg total).
MOTION_SLIDERS: list[dict] = [
    {"id": "heave", "label": "Heave (up / down)", "unit": "mm", "min": -75.0, "max": 75.0, "step": 1.0,
     "default": 0.0, "precision": 1, "neg_label": "down 75", "pos_label": "up 75"},
    {"id": "pitch", "label": "Pitch (lean back / nose down)", "unit": "°", "min": -8.4, "max": 8.4, "step": 0.05,
     "default": 0.0, "precision": 2, "neg_label": "nose down", "pos_label": "lean back"},
    {"id": "roll", "label": "Roll (right down / left down)", "unit": "°", "min": -11.4, "max": 11.4, "step": 0.05,
     "default": 0.0, "precision": 2, "neg_label": "left down", "pos_label": "right down"},
    {"id": "surge", "label": "Surge (fore / aft)", "unit": "mm", "min": -50.0, "max": 50.0, "step": 1.0,
     "default": 0.0, "precision": 1, "neg_label": "forward 50", "pos_label": "rear 50"},
    {"id": "sway", "label": "Sway (left / right)", "unit": "mm", "min": -50.0, "max": 50.0, "step": 1.0,
     "default": 0.0, "precision": 1, "neg_label": "left 50", "pos_label": "right 50"},
    {"id": "yaw", "label": "Yaw (traction loss)", "unit": "°", "min": -10.0, "max": 10.0, "step": 0.1,
     "default": 0.0, "precision": 1, "neg_label": "left 10", "pos_label": "right 10"},
]

NODE_ORDER = (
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
)

PART_TO_NODE = {
    "extrusion-40120-1100": "bottom_frame",
    "extrusion-40160-500": "bottom_frame",
    "extrusion-4080-830": "bottom_frame",
    "extrusion-40160-930": "upper_frame",
    "extrusion-4080-1220": "upper_frame",
    "corner-bracket": "corner_brackets",
    "sliding-plate": "sliding_plates",
    "slick-tire": "slick_tires",
    "suspension-puck": "suspension_pucks",
    "omni-pod": "omni_pod",
    "pivot-bridge": "pivot_bridge",
    "amc-controller": "electronics",
    "servo-driver": "electronics",
    "power-unit": "electronics",
}


def _viewer_node(inst) -> str:
    """Viewer node for one assembly instance (actuator pieces are split per piece)."""
    name = inst.name
    if name.startswith("vertical-actuator-"):
        return "vertical_actuator_bodies" if name.endswith("-body") else "vertical_actuator_rods"
    if name.startswith("tl-actuator-rear-"):
        return "tl_actuator_rear_body" if name.endswith("-body") else "tl_actuator_rear_rod"
    if name.startswith("tl-actuator-front-"):
        return "tl_actuator_front_body" if name.endswith("-body") else "tl_actuator_front_rod"
    if name.startswith("surge-actuator-"):
        return "surge_actuator_body" if name.endswith("-body") else "surge_actuator_rod"
    if inst.part_key in ("tl-clevis", "surge-clevis"):
        return "actuator_upper_mounts"
    if inst.part_key in ("tl-saddle", "surge-riser"):
        return "actuator_lower_mounts"
    return PART_TO_NODE[inst.part_key]

# finish -> node -> (material name, linear RGB, metallic, roughness)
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
        "tl_actuator_rear_body": ("actuator_black", (0.035, 0.036, 0.040), 0.62, 0.42),
        "tl_actuator_rear_rod": ("actuator_rod_steel", (0.58, 0.60, 0.64), 0.86, 0.28),
        "tl_actuator_front_body": ("actuator_black", (0.035, 0.036, 0.040), 0.62, 0.42),
        "tl_actuator_front_rod": ("actuator_rod_steel", (0.58, 0.60, 0.64), 0.86, 0.28),
        "surge_actuator_body": ("actuator_black", (0.035, 0.036, 0.040), 0.62, 0.42),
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
        mat_name, rgb, metallic, roughness = materials[node_name]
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
        "slick_tires": ("RS COMPETITION hardware (approx.)", "Slick Tire polymer rings - 4 (ride and slide with the upper layer)"),
        "suspension_pucks": ("RS COMPETITION hardware (approx.)", "Hard/soft suspension pucks - 4 (on the D beams)"),
        "omni_pod": ("RS COMPETITION hardware (approx.)", "Omni Pod centre pivot / lateral slide"),
        "pivot_bridge": ("RS COMPETITION hardware (approx.)", "Pivot bridge plate under the E rails"),
        "vertical_actuator_bodies": ("Actuators & mounts (two pieces, approx.)", "Vertical actuators - 4 cylinder assemblies + motors (rise with the rig)"),
        "vertical_actuator_rods": ("Actuators & mounts (two pieces, approx.)", "Vertical actuators - 4 piston rods + feet (stay on the pucks, extend)"),
        "tl_actuator_rear_body": ("Actuators & mounts (two pieces, approx.)", "Rear TL actuator - cylinder assembly (pivots on its trunnion)"),
        "tl_actuator_rear_rod": ("Actuators & mounts (two pieces, approx.)", "Rear TL actuator - piston rod + eyelet (follows the upper clevis)"),
        "tl_actuator_front_body": ("Actuators & mounts (two pieces, approx.)", "Front TL actuator - cylinder assembly (pivots on its trunnion)"),
        "tl_actuator_front_rod": ("Actuators & mounts (two pieces, approx.)", "Front TL actuator - piston rod + eyelet (follows the upper clevis)"),
        "surge_actuator_body": ("Actuators & mounts (two pieces, approx.)", "Surge actuator - cylinder assembly (pivots on its trunnion)"),
        "surge_actuator_rod": ("Actuators & mounts (two pieces, approx.)", "Surge actuator - piston rod + eyelet (follows the front D-beam clevis)"),
        "actuator_upper_mounts": ("Actuators & mounts (two pieces, approx.)", "TL rod-end clevises (E rails) + surge rod-end clevis (front D beam); move with the upper layer"),
        "actuator_lower_mounts": ("Actuators & mounts (two pieces, approx.)", "TL motor-end saddles (C rails) + surge motor-end riser (B crossmember); fixed to the bottom layer"),
        "electronics": ("Kit electronics (display layout)", "Thanos AMC controller, 7 x servo drivers, power unit"),
        "chassis_overlay": ("Chassis reference overlay", "TK Racing Pro base frame (580 x 1450, 40120) mounted 50 mm above the E rails; moves with the rig"),
    }
    controls: list[dict] = [
        {"id": "finish", "type": "select", "label": "Finish", "section": "Finish", "wide": True,
         "default": "red-black", "options": finishes}
    ]
    for node in NODE_ORDER:
        section, label = node_meta[node]
        controls.append(
            {"id": f"show_{node}", "type": "checkbox", "label": label, "section": section,
             "default": node not in ("electronics", "chassis_overlay")}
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
            layer = {
                "id": f"{node}_{finish}",
                "glb": f"models/rs-ultimate-{finish}.glb",
                "node": node,
                "when": {"finish": finish, f"show_{node}": True},
                "explode": explode[node],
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
        for node in NODE_ORDER:
            vals[f"show_{node}"] = node in visible
        out = {"id": pid, "label": label, "description": description, "view": view, "controls": vals}
        if motion:
            out["motion"] = motion
        return out

    mechanical = set(NODE_ORDER) - {"electronics", "chassis_overlay"}
    on_rig = mechanical | {"chassis_overlay"}
    presets = [
        preset("full-red-black", "RS ULTIMATE - Red on Black",
               "Complete mechanical kit: extrusion platform, slick hardware, Omni Pod, 7 actuators and mounts.", "red-black", mechanical),
        preset("full-all-black", "RS ULTIMATE - All Black",
               "Same full mechanical kit in the All Black finish option.", "all-black", mechanical),
        preset("extrusion-platform", "Aluminium extrusion platform only",
               "Just the 11 cut 40-series extrusions (A-E) and the 8 located corner brackets.", "red-black",
               {"bottom_frame", "upper_frame", "corner_brackets"}),
        preset("on-tk-racing-pro", "On a TK Racing Pro chassis",
               "Full mechanical kit with the TK Racing Pro base frame (40120, 580 x 1450 mm) as a blue reference overlay, mounted 50 mm above the E rails.",
               "red-black", on_rig),
        preset("pose-lean-back", "Pose: full lean back (8.4°)",
               "Full lean back: rear actuators at -75 mm, front at +75 mm. Now drag Heave up - the lean returns to centre automatically as heave rises.",
               "red-black", on_rig, motion={"pitch": 8.4, "roll": 0.0}),
        preset("pose-heave-up", "Pose: heave up (+75 mm)",
               "Full +75 mm heave with pitch and roll centred.", "red-black", on_rig, motion={"heave": 75.0}),
        preset("pose-yaw-right", "Pose: yaw right (10°)",
               "Full +10 deg yaw (20 deg total is the published figure); sway is left at 5.5 mm by the TL actuator stroke.",
               "red-black", on_rig, motion={"yaw": 10.0}),
        preset("everything", "Everything incl. electronics",
               "Full kit plus the electronics display layout (controller, 7 drivers, power unit) behind the platform.",
               "red-black", set(NODE_ORDER)),
    ]
    return {
        "schema": "fortney.hardware-viewer/v1",
        "page": {
            "title": "eRacing-Lab RS ULTIMATE Gen 2 - Interactive Reference | FortneyMFG",
            "eyebrow": ["Open reference", "build123d", "CERN-OHL-S-2.0"],
            "kicker": "ERACING-LAB / RS ULTIMATE GEN 2",
            "heading_html": "eRacing-Lab <span>RS ULTIMATE Gen 2</span>",
            "lead_html": "Best-effort open reference model of the <strong>eRacing-Lab RS ULTIMATE Gen 2</strong> 6DOF motion platform, rebuilt in Python with build123d. All eleven 40-series aluminium extrusions (A-E: 40120, 40160, 4080), the corner brackets and the countersunk upper-layer holes follow eRacing-Lab's published RS COMPETITION profile drawing. The actuators, slick hardware, Omni Pod, mounts and electronics are parametric blockouts measured from product renders and photos &mdash; <strong>not for fabrication</strong>. Use the <strong>6-DOF motion</strong> sliders (centred on neutral) to move the rig one axis at a time inside the real actuator strokes: the upper layer and rig slide and yaw on the 3 horizontal actuators, the rig heaves, pitches and rolls on the 4 vertical actuators, and sliders pull each other back toward centre when the strokes run out. Toggle any layer, switch finishes, show the mounted TK Racing Pro chassis overlay, and try the Explode slider.",
            "specs": [
                {"label": "Platform", "value": "1100 &times; 1390 &times; 170 mm &middot; 11 extrusions"},
                {"label": "Full kit", "value": "1100 &times; 1390 &times; 780 mm &middot; 53 solids (two-piece actuators)"},
                {"label": "6-DOF travel", "value": "&plusmn;75 mm heave &middot; &plusmn;8.4&deg; pitch &middot; &plusmn;11.4&deg; roll &middot; &plusmn;50 mm surge/sway &middot; 10&deg; yaw"},
                {"label": "Chassis fit", "value": "actuators 684-826 &times; 1020-1100 mm"},
            ],
            "hints": ["Drag to orbit", "Scroll to zoom", "Drag the motion sliders to move the rig", "Toggle layers in the sidebar"],
            "mark_html": "FortneyMFG <span class=\"sep\">/</span> RS ULTIMATE Gen 2",
            "note_html": "<strong>Unofficial community reference</strong> &mdash; not affiliated with, sponsored by or endorsed by eRacing-Lab. Dimensions A-E and the 1100 &times; 1390 footprint / 130 mm frame height come from eRacing-Lab's published RS COMPETITION drawings. Unpublished details (actuator internals, slick hardware, Omni Pod, mounts, electronics, the exact 3D placement of the horizontal actuators) are approximate reconstructions for visualisation only &mdash; do not fabricate from them. <strong>Motion model:</strong> every actuator is two solids &mdash; a cylinder assembly and a piston rod that slides in it. The 4 vertical cylinder assemblies rise with the rig, pitch and roll about the actuator-foot plane (&plusmn;376 &times; &plusmn;510 mm, 150 mm stroke -> &plusmn;75 mm); their piston rods + feet stay seated in the red suspension pucks, so the rods visibly extend. The 2 Traction-Loss (Y = &plusmn;255 mm) and 1 Surge actuators (centreline) have 100 mm working stroke -> &plusmn;50 mm: each cylinder assembly pivots about its motor-end trunnion while its piston rod + eyelet follows the upper-layer clevis; stroke is the exact eye-to-trunnion distance change. The upper layer, the black slick rings, pucks, Omni Pod, pivot bridge and upper clevises move with surge/sway/yaw. Slider ranges are the pure-axis travel; combined poses are limited to the actuator strokes (the <code>constrain</code> solver pulls conflicting sliders toward centre). The chassis overlay is the TK Racing Pro base frame mounted 50 mm above the E rails; the actuators do not telescope inside the model files (the neutral CAD shows them at mid-stroke, 88-98 mm of rod exposed). Chassis presets and actuator-spacing checks live in <code>rs_ultimate.chassis</code>; see <code>docs/RS_ULTIMATE_RESEARCH.md</code>.",
            "count_noun": "bodies visible",
            "stage_badge": "eRacing-Lab RS ULTIMATE Gen 2 / build123d / open reference",
        },
        "controls": controls,
        "layers": layers,
        "presets": presets,
        "motion": {
            "section": "6-DOF motion (RS ULTIMATE)",
            "help": "Sliders are centred on neutral. Move the rig one axis at a time; when an actuator reaches its stroke, the other sliders are pulled back toward centre automatically. Double-click a slider to re-centre it.",
            "center_label": "Center all (neutral pose)",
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
