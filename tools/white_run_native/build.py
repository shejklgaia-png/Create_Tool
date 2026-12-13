import argparse, importlib.util, json, os, subprocess, shutil, gzip, hashlib
from pathlib import Path
p=argparse.ArgumentParser()
for name in ("game","portal","work","out"): p.add_argument("--"+name,type=Path,required=True)
a=p.parse_args()
game,portal,work,out=[getattr(a,n).resolve() for n in ("game","portal","work","out")]
source=portal/"tools/white_run_native"
assert subprocess.check_output(["git","-C",str(game),"rev-parse","HEAD"],text=True).strip()=="99b8bb98b510eed139cc535996717a0d15e7e803"
spec=importlib.util.spec_from_file_location("pose",portal/"tools/nexus_pose/build.py")
pose=importlib.util.module_from_spec(spec);spec.loader.exec_module(pose)
stage=work/"stage"
pose.prepare(game,stage,out)
# R4 is an isolated preview candidate. Never edit the canonical game checkout.
for key in ("sera_rig.gd","sera_v107_locomotion.gd"):
    shutil.copy2(source/"r4_candidate"/key,stage/"scripts"/key)
shutil.copy2(source/"viewer.gd",stage/"pose_editor.gd")
shutil.copy2(game/"scripts/sera_motion_direction.gd",stage/"scripts/sera_motion_direction.gd")
project=(stage/"project.godot").read_text().replace("SERA NEXUS Pose Editor","SERA White Run Native").replace("viewport_width=660","viewport_width=540").replace("viewport_height=660","viewport_height=960")
(stage/"project.godot").write_text(project)
receipt=json.loads((work/"runtime_receipt.json").read_text())
env=dict(os.environ,XDG_DATA_HOME=receipt["xdg_data_home"])
godot=receipt["godot"]
def run(args,name):
    with (work/name).open("w") as log:
        result=subprocess.run([godot,*args],stdout=log,stderr=subprocess.STDOUT,env=env,timeout=240)
    print((work/name).read_text()[-14000:])
    if result.returncode or "Parse Error:" in (work/name).read_text(): raise RuntimeError(name+" failed")
run(["--headless","--path",str(stage),"--editor","--import","--quit"],"import.log")
run(["--headless","--path",str(stage),"--export-pack","NEXUS Web",str(out/"index.pck")],"export.log")
with (out/"index.pck").open("rb") as i,(out/"index.pck.gz").open("wb") as raw:
    with gzip.GzipFile(fileobj=raw,mode="wb",mtime=0) as o: shutil.copyfileobj(i,o)
(out/"index.pck").unlink()
shutil.copy2(source/"index.html",out/"index.html")
shutil.copy2(source/"viewer.js",out/"viewer.js")
ref=json.loads((out/"source.json").read_text())
ref["baseline_sources"] = {key:hashlib.sha256((game/key).read_bytes()).hexdigest() for key in ("scripts/sera_rig.gd","scripts/sera_v107_locomotion.gd")}
ref.update({"baseline_clip":"R17.6 / V107","candidate":"R4 local neck/head stops on R3 head smoothing and leading-foot braking; not adopted in game","arena":"isolated native production viewer, R4 overlay on pinned canonical rig","native_engine":receipt["engine_version"],"sources":{**ref["sources"],**{x:hashlib.sha256((stage/x).read_bytes()).hexdigest() for x in ["scripts/sera_rig.gd","scripts/sera_v107_locomotion.gd","scripts/sera_r176_run.gd","assets/sera_r176_motion_data.gd","scripts/sera_motion_direction.gd"]}}})
(out/"source.json").write_text(json.dumps(ref,ensure_ascii=False,indent=2)+"\n")
