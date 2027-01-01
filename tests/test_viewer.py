# SPDX-License-Identifier: GPL-3.0-only
"""Checks for the interactive hardware-viewer assets and manifest."""
from __future__ import annotations

import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "viewer.json"
MODELS = ROOT / "models"

CORNERS = ("fl", "fr", "rr", "rl")

#: Sidebar layers (one checkbox each) -> GLB node names.  The four vertical-actuator stations
#: are split per corner so the viewer can move them with the adjustable actuator spacing.
LAYER_NODES = {
    "bottom_frame": ("bottom_frame",),
    "upper_frame": ("upper_frame",),
    "corner_brackets": ("corner_brackets",),
    "sliding_plates": ("sliding_plates",),
    "slick_tires": tuple(f"slick_tire_{k}" for k in CORNERS),
    "suspension_pucks": tuple(f"suspension_puck_{k}" for k in CORNERS),
    "omni_pod": ("omni_pod",),
    "pivot_bridge": ("pivot_bridge",),
    "vertical_actuator_bodies": tuple(f"vertical_actuator_body_{k}" for k in CORNERS),
    "vertical_actuator_rods": tuple(f"vertical_actuator_rod_{k}" for k in CORNERS),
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
EXPECTED_CATEGORIES = set(LAYER_NODES)
EXPECTED_NODES = {node for nodes in LAYER_NODES.values() for node in nodes}
NODE_CATEGORY = {node: cat for cat, nodes in LAYER_NODES.items() for node in nodes}
FINISHES = ("red-black", "all-black")


def _glb_node_names(path: Path) -> set[str]:
    blob = path.read_bytes()
    assert blob[:4] == b"glTF", f"{path} is not a binary GLB"
    chunk_length = struct.unpack_from("<I", blob, 12)[0]
    document = json.loads(blob[20 : 20 + chunk_length])
    return {node.get("name") for node in document.get("nodes", []) if node.get("name")}


def test_glbs_contain_all_nodes_for_both_finishes() -> None:
    for finish in FINISHES:
        glb = MODELS / f"rs-ultimate-{finish}.glb"
        assert glb.is_file(), f"missing {glb}"
        assert _glb_node_names(glb) >= EXPECTED_NODES


def test_manifest_covers_finishes_and_nodes() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert manifest["schema"] == "fortney.hardware-viewer/v1"
    controls = {c["id"]: c for c in manifest["controls"]}
    assert controls["finish"]["default"] == "red-black"
    assert {o["value"] for o in controls["finish"]["options"]} == set(FINISHES)
    assert len(EXPECTED_NODES) == 32 and len(EXPECTED_CATEGORIES) == 20
    assert set(controls) == {"finish"} | {f"show_{cat}" for cat in EXPECTED_CATEGORIES}
    layers = manifest["layers"]
    assert len(layers) == len(FINISHES) * len(EXPECTED_NODES)
    seen = set()
    for layer in layers:
        finish = layer["when"]["finish"]
        node = layer["node"]
        assert finish in FINISHES and node in EXPECTED_NODES
        assert layer["glb"] == f"models/rs-ultimate-{finish}.glb"
        assert layer["when"][f"show_{NODE_CATEGORY[node]}"] is True
        seen.add((finish, node))
    assert seen == {(f, n) for f in FINISHES for n in EXPECTED_NODES}


def test_presets_are_valid_control_values() -> None:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    controls = {c["id"]: c for c in manifest["controls"]}
    assert len(manifest["presets"]) >= 4
    for preset in manifest["presets"]:
        for cid, value in preset["controls"].items():
            control = controls[cid]
            if control["type"] == "select":
                assert value in {o["value"] for o in control["options"]}
            else:
                assert isinstance(value, bool)
    on_tk = {p["id"]: p for p in manifest["presets"]}["on-tk-racing-pro"]
    assert on_tk["controls"]["show_chassis_overlay"] is True


def test_built_viewer_pages_exist() -> None:
    for rel in ("docs/index.html", "exports/rs-ultimate-viewer.html"):
        page = ROOT / rel
        assert page.is_file() and page.stat().st_size > 1_000_000
        text = page.read_text(encoding="utf-8", errors="ignore")
        assert "RS ULTIMATE" in text
        assert "viewer" in text.lower()
