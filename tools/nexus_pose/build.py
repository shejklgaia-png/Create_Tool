#!/usr/bin/env python3
"""Stage only the main SERA rig, its actual equipment, and the pose editor."""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNTIME_MODELS = (
    "models/modular/white_r9.glb",
    "models/modular/aria_r8.glb",
    "models/modular/SERA_Sword_1000T.glb",
    "models/modular/SERA_Shield_1000T.glb",
)
DEPENDENCY = re.compile(
    r'(?:preload\(\s*|load\(\s*|extends\s+|#include\s+|path\s*=\s*)["\']res://([^"\']+)["\']'
)
LIVE = (
    "models/core/Standard.bbmodel", "models/core/Equipment.bbmodel",
    "models/core/BirdLeg.bbmodel", "models/core/Katana.bbmodel",
    "assets/sera_source.json", "tools/equipment_intake/bst_s01_r03.glb",
) + RUNTIME_MODELS

PROJECT = """config_version=5

[application]
config/name="SERA NEXUS Pose Editor"
run/main_scene="res://pose_editor.tscn"
config/features=PackedStringArray("4.7", "GL Compatibility")

[display]
window/size/viewport_width=660
window/size/viewport_height=660
window/stretch/mode="disabled"

[input_devices]
pointing/emulate_mouse_from_touch=false

[rendering]
renderer/rendering_method="gl_compatibility"
renderer/rendering_method.mobile="gl_compatibility"
textures/vram_compression/import_etc2_astc=true
"""

PRESET = """[preset.0]
name="NEXUS Web"
platform="Web"
runnable=true
export_filter="all_resources"
include_filter="*.bbmodel,*.json,assets/grave_h05/*.bin"
exclude_filter=""
encrypt_pck=false
encrypt_directory=false
script_export_mode=0

[preset.0.options]
variant/extensions_support=false
variant/thread_support=false
vram_texture_compression/for_desktop=true
vram_texture_compression/for_mobile=true
html/canvas_resize_policy=2
progressive_web_app/enabled=false
"""

def git_file(game, key):
    return subprocess.check_output(["git","show",f"HEAD:{key}"], cwd=game)

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def prepare(game, stage, out):
    stage.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    build_base = [HERE / "pose_editor.gd", HERE / "pose_editor.tscn", HERE / "pose_rig.gd"]
    pending = set(LIVE)
    for main in build_base:
        shutil.copy2(main, stage / main.name)
        pending.update(DEPENDENCY.findall(main.read_text()))
    pending.update([
        "models/storage/Head_C.bbmodel", "models/storage/LowerBody_D.bbmodel",
        "models/storage/カメラアイ頭部.bbmodel",
        "tools/modeling_studio/torso_r24.json", "tools/equipment_intake/r24_model.scn",
        "tools/modeling_studio/f1_mechanical_r31_bilateral.json",
        "assets/grave_h05/mesh.json", "assets/grave_h05/mesh.bin",
        "assets/grave_h05/detail.png", "assets/grave_h05/fastener.png",
        *(f"assets/grave_h05/wear_{stage}.png" for stage in range(6)),
    ])
    seen = {main.name for main in build_base}
    while pending:
        key = pending.pop()
        if key in seen:
            continue
        seen.add(key)
        src = game / key
        dest = stage / key
        dest.parent.mkdir(parents=True, exist_ok=True)
        if src.is_file():
            shutil.copy2(src, dest)
        else:
            dest.write_bytes(git_file(game, key))
        if dest.suffix in {".gd", ".tscn", ".tres", ".gdshader", ".gdshaderinc"}:
            pending.update(DEPENDENCY.findall(dest.read_text()))
    (stage / "project.godot").write_text(PROJECT)
    (stage / "export_presets.cfg").write_text(PRESET)
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=game, text=True).strip()
    sources = {key: digest(stage / key) for key in LIVE}
    for key in (
        "scripts/sera_rig.gd", "scripts/sera_equipment.gd",
        "scripts/sera_view_edges.gd", "scripts/sera_nexus_arm_clearance.gd",
        "scripts/sera_outline_standard.gd", "scripts/sera_fullbody_material_preview.gd",
        "scripts/sera_part_preview_lighting.gd"
    ):
        sources[key] = digest(stage / key)
    (out / "source.json").write_text(json.dumps({
        "revision": revision, "renderer": "Godot Web GL Compatibility",
        "baseline_clip": "NEXUS_pose", "sources": sources,
    }, ensure_ascii=False, indent=2) + "\n")
    print(f"Staged {len(seen)} canonical resources from {revision[:12]}.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("game", "stage", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.game.resolve(), args.stage.resolve(), args.out.resolve())
