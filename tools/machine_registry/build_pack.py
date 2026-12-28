#!/usr/bin/env python3
"""Turn one baked machine into its viewer pack.
usage: build_pack.py GAME_ROOT BAKED/<ID> STAGE GODOT OUT.pck
GAME_ROOT is the same game copy the machine was baked in. STAGE must not exist.
Prints a JSON receipt line with the hashes of the model and of every game source used."""
import hashlib, json, re, shutil, subprocess, sys
from pathlib import Path
import tuning_stamp
root, baked, stage, godot, out = [Path(a).resolve() for a in sys.argv[1:6]]
here = Path(__file__).resolve().parent
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
stage.mkdir(parents=True)
for name in ("model.scn", "machine.json"): shutil.copy2(baked/name, stage/name)
shutil.copy2(here/"machine_viewer.gd", stage/"machine_viewer.gd")
refs = lambda p: re.findall(r'res://([^"\'\s]+)', p.read_text(encoding="utf-8"))
todo, seen = refs(stage/"machine_viewer.gd")+[p[6:] for p in json.loads((baked/"needs.json").read_text())], {}
while todo:
    rel = todo.pop(); src = root/rel
    if rel in seen or rel in ("model.scn", "machine.json") or not src.is_file(): continue
    seen[rel] = sha(src); (stage/rel).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, stage/rel)
    if src.with_name(src.name+".import").is_file(): shutil.copy2(src.with_name(src.name+".import"), stage/(rel+".import"))
    # The large drawing of セラホワイト is in every weapon pack. The source is a JPEG already: keep it as a lossy picture (49 dB against
    # the source) instead of a lossless copy three times that size, or 91 packs would grow by 140 MB.
    if src.name.startswith("white_") and src.suffix == ".jpg":
        note = stage/(rel+".import"); note.write_text(note.read_text(encoding="utf-8").replace("compress/mode=0", "compress/mode=1").replace("compress/lossy_quality=0.7", "compress/lossy_quality=0.95"), encoding="utf-8")
    if src.suffix in (".gd", ".gdshader", ".gdshaderinc", ".tres", ".tscn"): todo += refs(src)
need = {"scripts/sera_view_edges.gd", "scripts/sera_scene_id_outlines.gd", "scripts/sera_outline_standard.gd", "scripts/sera_part_preview_lighting.gd", "shaders/sera_visible_mesh_id_outline_core.gdshaderinc"}
assert need <= seen.keys(), need-seen.keys()
(stage/"viewer.tscn").write_text('[gd_scene load_steps=2 format=3]\n[ext_resource type="Script" path="res://machine_viewer.gd" id="1"]\n[node name="MachineViewer" type="Node3D"]\nscript = ExtResource("1")\n')
(stage/"project.godot").write_text('config_version=5\n[application]\nconfig/name="SERA machine viewer"\nrun/main_scene="res://viewer.tscn"\nconfig/features=PackedStringArray("4.7","GL Compatibility")\n[display]\nwindow/size/viewport_width=720\nwindow/size/viewport_height=960\nwindow/stretch/mode="disabled"\n[input_devices]\npointing/emulate_mouse_from_touch=false\n[rendering]\nrenderer/rendering_method="gl_compatibility"\nrenderer/rendering_method.mobile="gl_compatibility"\n')
# The armor shader reads the game's global cel strength, so carry the same setting.
cel = re.search(r"\[shader_globals\]\n.*?(?=\n\[|\Z)", (root/"project.godot").read_text(encoding="utf-8"), re.S)[0]
with (stage/"project.godot").open("a") as f: f.write(cel+"\n")
(stage/"export_presets.cfg").write_text('[preset.0]\nname="Web"\nplatform="Web"\nrunnable=true\nexport_filter="all_resources"\ninclude_filter="machine.json"\nexclude_filter=""\nexport_path=""\n[preset.0.options]\nvariant/extensions_support=false\nvariant/thread_support=false\nvram_texture_compression/for_desktop=true\nvram_texture_compression/for_mobile=false\n')
for args in (["--headless", "--editor", "--path", stage, "--import", "--quit"], ["--headless", "--path", stage, "--export-pack", "Web", out]):
    done = subprocess.run([godot, *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    bad = [line for line in done.stdout.splitlines() if re.search(r"SCRIPT ERROR|Parse Error|SHADER ERROR|Failed", line)]
    assert done.returncode == 0 and not bad, (done.returncode, bad[:5])
told = json.loads((baked/"machine.json").read_text(encoding="utf-8")); tuned = {}
if "body" in told:   # a player machine, or a weapon in its hands: note the Motion Studio tuning it was recorded with
    tuned = tuning_stamp.stamps(tuning_stamp.entries(root/"assets/sera_part_tuning_data.gd"), told["body"], [c["id"] for c in told["clips"]], told["hand"], told.get("shield", "AMB"))
print(json.dumps({"id": baked.name, "bytes": out.stat().st_size, "pack_sha256": sha(out), "model_sha256": sha(baked/"model.scn"),
    "game_version": re.search(r'config/name="([^"]+)"', (root/"project.godot").read_text(encoding="utf-8"))[1],
    "viewer_sha256": sha(here/"machine_viewer.gd"), "game_sources": len(seen), "tuning": tuned}))
