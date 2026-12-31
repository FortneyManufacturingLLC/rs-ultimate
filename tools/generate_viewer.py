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

from rs_ultimate.chassis import CHASSIS_PRESETS, build_chassis_overlay
from rs_ultimate.model import build_instances

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models"
MANIFEST = ROOT / "viewer.json"

#: Chassis preset shown by the optional ``chassis_overlay`` viewer node.
OVERLAY_PRESET = "tk-racing-pro"

NODE_ORDER = (
    "bottom_frame",
    "upper_frame",
    "corner_brackets",
    "sliding_plates",
    "slick_tires",
    "suspension_pucks",
    "omni_pod",
    "pivot_bridge",
    "vertical_actuators",
    "horizontal_actuators",
    "actuator_mounts",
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
    "rs-actuator-vertical": "vertical_actuators",
    "rs-actuator-horizontal": "horizontal_actuators",
    "tl-clevis": "actuator_mounts",
    "tl-saddle": "actuator_mounts",
    "surge-clevis": "actuator_mounts",
    "surge-riser": "actuator_mounts",
    "amc-controller": "electronics",
    "servo-driver": "electronics",
    "power-unit": "electronics",
}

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
        "vertical_actuators": ("actuator_red_black", (0.26, 0.045, 0.040), 0.62, 0.40),
        "horizontal_actuators": ("actuator_black", (0.035, 0.036, 0.040), 0.62, 0.42),
        "actuator_mounts": ("mounts_black", (0.045, 0.047, 0.052), 0.70, 0.42),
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
        "vertical_actuators": ("actuator_black", (0.032, 0.033, 0.037), 0.62, 0.42),
        "horizontal_actuators": ("actuator_black", (0.032, 0.033, 0.037), 0.62, 0.42),
        "actuator_mounts": ("mounts_black", (0.045, 0.047, 0.052), 0.70, 0.42),
        "electronics": ("electronics_charcoal", (0.075, 0.078, 0.085), 0.55, 0.50),
        "chassis_overlay": ("chassis_reference_blue", (0.10, 0.22, 0.50), 0.60, 0.45),
    },
}


def _node_shapes() -> dict[str, list]:
    node_shapes: dict[str, list] = {name: [] for name in NODE_ORDER}
    for inst in build_instances(include_electronics=True):
        node_shapes[PART_TO_NODE[inst.part_key]].append(inst.body)
    overlay = build_chassis_overlay(CHASSIS_PRESETS[OVERLAY_PRESET])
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
        "upper_frame": ("Aluminium extrusion platform", "Upper layer - D 40160 x 2, E 4080 x 2 (drilled)"),
        "corner_brackets": ("Aluminium extrusion platform", "Corner brackets - 8 modelled of 12 supplied"),
        "sliding_plates": ("RS COMPETITION hardware (approx.)", "Slick Tire sliding plates - 4"),
        "slick_tires": ("RS COMPETITION hardware (approx.)", "Slick Tire polymer rings - 4 (follow actuator spacing)"),
        "suspension_pucks": ("RS COMPETITION hardware (approx.)", "Hard/soft suspension pucks - 4 (follow actuator spacing)"),
        "omni_pod": ("RS COMPETITION hardware (approx.)", "Omni Pod centre pivot / lateral slide"),
        "pivot_bridge": ("RS COMPETITION hardware (approx.)", "Pivot bridge plate under the E rails"),
        "vertical_actuators": ("Actuators & mounts (approx.)", "4 x vertical RS actuators, 80 x 80 x 580 mm (follow actuator spacing)"),
        "horizontal_actuators": ("Actuators & mounts (approx.)", "2 x TL + 1 x Surge RS actuator"),
        "actuator_mounts": ("Actuators & mounts (approx.)", "TL clevises + saddles, surge clevis + riser"),
        "electronics": ("Kit electronics (display layout)", "Thanos AMC controller, 7 x servo drivers, power unit"),
        "chassis_overlay": ("Chassis reference overlay", "TK Racing Pro base frame (580 x 1450, 40120) sitting on the E rails"),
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
        "vertical_actuators": 0.95, "horizontal_actuators": 0.55, "actuator_mounts": 0.5,
        "electronics": 0.2, "chassis_overlay": 1.25,
    }
    for finish in ("red-black", "all-black"):
        for node in NODE_ORDER:
            layers.append(
                {
                    "id": f"{node}_{finish}",
                    "glb": f"models/rs-ultimate-{finish}.glb",
                    "node": node,
                    "when": {"finish": finish, f"show_{node}": True},
                    "explode": explode[node],
                }
            )

    def preset(pid: str, label: str, description: str, finish: str, visible: set[str], view: str = "iso") -> dict:
        vals = {"finish": finish}
        for node in NODE_ORDER:
            vals[f"show_{node}"] = node in visible
        return {"id": pid, "label": label, "description": description, "view": view, "controls": vals}

    mechanical = set(NODE_ORDER) - {"electronics", "chassis_overlay"}
    presets = [
        preset("full-red-black", "RS ULTIMATE - Red on Black",
               "Complete mechanical kit: extrusion platform, slick hardware, Omni Pod, 7 actuators and mounts.", "red-black", mechanical),
        preset("full-all-black", "RS ULTIMATE - All Black",
               "Same full mechanical kit in the All Black finish option.", "all-black", mechanical),
        preset("extrusion-platform", "Aluminium extrusion platform only",
               "Just the 11 cut 40-series extrusions (A-E) and the 8 located corner brackets.", "red-black",
               {"bottom_frame", "upper_frame", "corner_brackets"}),
        preset("on-tk-racing-pro", "On a TK Racing Pro chassis",
               "Full mechanical kit with the TK Racing Pro base frame (40120, 580 x 1450 mm) as a blue reference overlay on the E rails.",
               "red-black", mechanical | {"chassis_overlay"}),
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
            "lead_html": "Best-effort open reference model of the <strong>eRacing-Lab RS ULTIMATE Gen 2</strong> 6DOF motion platform, rebuilt in Python with build123d. All eleven 40-series aluminium extrusions (A-E: 40120, 40160, 4080), the corner brackets and the countersunk upper-layer holes follow eRacing-Lab's published RS COMPETITION profile drawing. The actuators, slick hardware, Omni Pod, mounts and electronics are parametric blockouts measured from product renders and photos &mdash; <strong>not for fabrication</strong>. Toggle any layer, compare the Red on Black and All Black finishes, show the TK Racing Pro chassis overlay, and try the Explode slider.",
            "specs": [
                {"label": "Platform", "value": "1100 &times; 1390 &times; 170 mm &middot; 11 extrusions"},
                {"label": "Full kit", "value": "1100 &times; 1390 &times; 780 mm &middot; 46 bodies"},
                {"label": "Profiles", "value": "40120 &times; 4 &middot; 40160 &times; 3 &middot; 4080 &times; 4"},
                {"label": "Chassis fit", "value": "actuators 684-826 &times; 1020-1100 mm"},
            ],
            "hints": ["Drag to orbit", "Scroll to zoom", "Toggle layers in the sidebar", "Slide Explode for a lifted view"],
            "mark_html": "FortneyMFG <span class=\"sep\">/</span> RS ULTIMATE Gen 2",
            "note_html": "<strong>Unofficial community reference</strong> &mdash; not affiliated with, sponsored by or endorsed by eRacing-Lab. Dimensions A-E and the 1100 &times; 1390 footprint / 130 mm frame height come from eRacing-Lab's published RS COMPETITION drawings. Unpublished details (actuator internals, slick hardware, Omni Pod, mounts, electronics, the exact 3D placement of the horizontal actuators) are approximate reconstructions for visualisation only &mdash; do not fabricate from them. Chassis presets and actuator-spacing checks live in <code>rs_ultimate.chassis</code>; see <code>docs/RS_ULTIMATE_RESEARCH.md</code>.",
            "count_noun": "bodies visible",
            "stage_badge": "eRacing-Lab RS ULTIMATE Gen 2 / build123d / open reference",
        },
        "controls": controls,
        "layers": layers,
        "presets": presets,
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
