#!/usr/bin/env python3
"""Turn the balance trial into web packs.
usage: build.py GAME_ROOT STAGE GODOT OUT [EXTRA]
GAME_ROOT is a checkout of the game, which is only read. STAGE and OUT must not exist.
OUT gets base.pck (the game rig, its scripts and the viewer), sets/<ID>.pck (one machine type each: its model and
picture, read only when somebody picks it) and receipt.json.
EXTRA is a folder with another viewer built on this one: its viewer.json says {"scene": script, "files": [names]} (see ../shoulder_relay)."""
import hashlib, json, re, shutil, subprocess, sys
from pathlib import Path
root, stage, godot, out = [Path(a).resolve() for a in sys.argv[1:5]]; here = Path(__file__).resolve().parent
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
stage.mkdir(parents=True); (out/"sets").mkdir(parents=True)
extra = Path(sys.argv[5]).resolve() if len(sys.argv) > 5 else None; more = json.loads((extra/"viewer.json").read_text()) if extra else dict(scene="balance_viewer.gd", files=[])
MINE = {n: here/n for n in ("balance_viewer.gd", "balance_puppet.gd", "fit.json")} | {n: extra/n for n in more["files"]}
for name, src in (*MINE.items(), ("set_packs.gd", here/"set_packs.gd")): shutil.copy2(src, stage/name)
refs = lambda p: re.findall(r'res://([^"\'\s]+)', p.read_text(encoding="utf-8"))
todo, seen = [r for n in MINE if n.endswith(".gd") for r in refs(stage/n)]+["models/modular/SERA_Sword_1000T.glb", "models/modular/SERA_Shield_1000T.glb"], {}
while todo:
    rel = todo.pop(); src = root/rel
    if rel in seen or rel in MINE or not src.is_file(): continue
    seen[rel] = sha(src); (stage/rel).parent.mkdir(parents=True, exist_ok=True); shutil.copy2(src, stage/rel)
    if src.with_name(src.name+".import").is_file(): shutil.copy2(src.with_name(src.name+".import"), stage/(rel+".import"))
    if src.suffix in (".gd", ".gdshader", ".gdshaderinc", ".tres", ".tscn"): todo += refs(src)
# The Grave head is no GLB: its own mesh and pictures, opened by a path made at run time.
shutil.copytree(root/"assets/grave_h05", stage/"assets/grave_h05")
# The game reads one GLB per type: ModularArmor.SOURCES. Everything else goes into the base pack.
gd = (root/"scripts/sera_modular_armor.gd").read_text(encoding="utf-8"); sources = {}
names = dict(re.findall(r'^const (\w+)\s*(?::=|: String =|=)\s*"(\w+)"', gd, re.M)); links = dict(re.findall(r'^const (\w+)\s*(?::=|: String =|=)\s*"res://(models/modular/[^"]+\.glb)"', gd, re.M))
for key, value in re.findall(r'([\w.]+|"\w+")\s*:\s*([\w.]+|"res://[^"]+")', re.search(r"^const SOURCES[^{]*\{(.*?)^\}", gd, re.M | re.S)[1]):
    if key in ("NeonArmor.SET", "SET"): key = "NEON"
    sources[names.get(key, key.strip('"'))] = value.strip('"').removeprefix("res://") if value[0] == '"' else links[value]
for p in seen: # the pictures taken out of the models, with the game's own import settings
    for f in (root/p).parent.glob(Path(p).stem+"_*") if p.endswith(".glb") else ():
        if f.suffix in (".png", ".jpg", ".import") and not f.name.endswith(".glb.import"): shutil.copy2(f, (stage/p).parent/f.name)
assert len(sources) >= 49 and "NEON" in sources and all((stage/p).is_file() for p in sources.values()), sources
# The damaged white keeps its picture unpacked inside the model (11 MB). Store the same pixels as the other types do.
damaged = stage/(sources["D02"]+".import"); text = damaged.read_text(); assert "gltf/embedded_image_handling=3" in text
damaged.write_text(text.replace("gltf/embedded_image_handling=3", "gltf/embedded_image_handling=1"))
(stage/"viewer.tscn").write_text('[gd_scene load_steps=2 format=3]\n[ext_resource type="Script" path="res://'+more["scene"]+'" id="1"]\n[node name="BalanceViewer" type="Node3D"]\nscript = ExtResource("1")\n')
cel = re.search(r"\[shader_globals\]\n.*?(?=\n\[|\Z)", (root/"project.godot").read_text(encoding="utf-8"), re.S)[0]
(stage/"project.godot").write_text('config_version=5\n[application]\nconfig/name="SERA balance trial"\nrun/main_scene="res://viewer.tscn"\nconfig/features=PackedStringArray("4.7","GL Compatibility")\n[display]\nwindow/size/viewport_width=720\nwindow/size/viewport_height=960\nwindow/stretch/mode="disabled"\n[input_devices]\npointing/emulate_mouse_from_touch=false\n[rendering]\nrenderer/rendering_method="gl_compatibility"\nrenderer/rendering_method.mobile="gl_compatibility"\n'+cel+"\n")
def run(*args):
    done = subprocess.run([godot, "--headless", *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=stage)
    bad = [l for l in done.stdout.splitlines() if re.search(r"SCRIPT ERROR|Parse Error|SHADER ERROR|Failed|Assertion", l)]
    assert done.returncode == 0 and not bad, (done.returncode, bad[:5], done.stdout[-600:])
    return done.stdout
run("--editor", "--path", stage, "--import", "--quit")
files = {k: [v] for k, v in sources.items() if k != "ORG"} # ORG and the Grave head are in the base pack: see _begin in balance_viewer.gd
(stage/"sources.json").write_text(json.dumps(files)); run("--path", stage, "-s", "res://set_packs.gd", "--", out/"sets", stage/"sources.json")
held = json.loads((out/"sets/files.json").read_text()); (out/"sets/files.json").unlink()
skip = ",".join(sorted({p.removeprefix("res://") for v in held.values() for p in v})+["set_packs.gd", "sources.json"])
(stage/"export_presets.cfg").write_text(f'[preset.0]\nname="Web"\nplatform="Web"\nrunnable=true\nexport_filter="all_resources"\ninclude_filter="*.json,*.bbmodel,*.bin"\nexclude_filter="{skip}"\nexport_path=""\n[preset.0.options]\nvariant/extensions_support=false\nvariant/thread_support=false\nvram_texture_compression/for_desktop=true\nvram_texture_compression/for_mobile=false\n')
run("--path", stage, "--export-pack", "Web", out/"base.pck")
packs = {p.stem: dict(bytes=p.stat().st_size, sha256=sha(p)) for p in sorted((out/"sets").glob("*.pck"))}
receipt = dict(game_version=re.search(r'config/name="([^"]+)"', (root/"project.godot").read_text(encoding="utf-8"))[1],
    game_commit=subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip(),
    game_sources=len(seen), viewer_sha256={n: sha(p) for n, p in MINE.items()}, base=dict(bytes=(out/"base.pck").stat().st_size, sha256=sha(out/"base.pck")), sets=packs)
(out/"receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=1)+"\n")
print(receipt["game_version"], receipt["game_commit"][:8], "base", round(receipt["base"]["bytes"]/1e6, 2), "MB, sets", len(packs), round(sum(p["bytes"] for p in packs.values())/1e6, 1), "MB, D02", round(packs["D02"]["bytes"]/1e6, 2))
