"""Use the pinned Open Painter CPU blend/pack modules on authored 1024px maps.
No Blender add-on startup, network/assistant, procedural masks, or geometry edits.
"""
import argparse,hashlib,importlib, json, math, subprocess,sys,types
from pathlib import Path
import numpy as np
from PIL import Image

REV="6786378c93e4eed4dbfcebb3020813f0801f7b32"
N=1024
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load_image(p,mode):
    with Image.open(p) as im:
        if im.mode!=mode or im.size!=(N,N):raise ValueError("Expected 1024px "+mode+" image")
        return np.asarray(im).copy()
def srgb_to_linear(a):return np.where(a<=.04045,a/12.92,((a+.055)/1.055)**2.4)
def linear_to_srgb(a):
    a=np.clip(a,0,1)
    return np.where(a<=.0031308,a*12.92,1.055*a**(1/2.4)-.055)
def u8(a):return np.rint(np.clip(a,0,1)*255).astype(np.uint8)
def number(v):
    if isinstance(v,bool) or not isinstance(v,(float,int)) or not math.isfinite(v) or not 0<=v<=1:raise ValueError("Expected scalar 0..1")
    return float(v)
def upstream(checkout):
    def git(*args):return subprocess.check_output(["git","-C",str(checkout),*args],text=True,timeout=15).strip()
    if git("rev-parse","HEAD")!=REV or git("status","--porcelain"):raise ValueError("Use a clean reviewed fixed checkout")
    root=checkout/"src/open_painter"
    # Namespace packages isolate the three pure Python modules from Blender UI initialization.
    for name,p in (("sera_open_painter",root),("sera_open_painter.evaluation",root/"evaluation"),("sera_open_painter.export",root/"export")):
        mod=types.ModuleType(name);mod.__path__=[str(p)];sys.modules[name]=mod
    blend=importlib.import_module("sera_open_painter.evaluation.blend_modes").blend
    pack=importlib.import_module("sera_open_painter.export.channel_pack").pack
    return blend,pack,[root/"evaluation/blend_modes.py",root/"evaluation/metrics.py",root/"export/channel_pack.py"]
def paint(checkout,planpath,out):
    checkout,planpath,out=[Path(p).resolve() for p in (checkout,planpath,out)]
    if out.exists():raise ValueError("New output required")
    blend,pack,files=upstream(checkout)
    inputs={str(p):sha(p) for p in [planpath,*files]}
    plan=json.loads(planpath.read_text(encoding="utf-8"))
    if plan.get("format")!="SERA_OPEN_PAINTER_LAYERS_V1":raise ValueError("Invalid plan")
    def read(rel,mode):
        p=(planpath.parent/rel).resolve()
        if Path(rel).is_absolute() or not p.is_relative_to(planpath.parent):raise ValueError("Input outside plan directory")
        inputs.setdefault(str(p),sha(p))
        return load_image(p,mode)
    base=read(plan["albedo"],"RGB");orm=read(plan["orm"],"RGB")
    allowed=read(plan["allowed_mask"],"L")
    if not np.isin(allowed,[0,255]).all():raise ValueError("Allowed mask must be binary")
    allowed=allowed==255
    if not allowed.any():raise ValueError("Empty allowed mask")
    rgb=srgb_to_linear(base.astype(np.float32)/255)
    maps={k:orm[...,i:i+1].astype(np.float32)/255 for i,k in enumerate(("occlusion","roughness","metallic"))}
    modes={"NORMAL","MULTIPLY","SCREEN","OVERLAY","DARKEN","LIGHTEN"}
    layers=plan["layers"]
    if not 1<=len(layers)<=32:raise ValueError("1..32 explicit layers")
    touched=np.zeros((N,N),bool)
    evidence=[]
    for layer in layers:
        mode=layer.get("mode","NORMAL")
        if mode not in modes:raise ValueError("Unsupported mode")
        mask=read(layer["mask"],"L")
        if np.any((mask>0)&~allowed):raise ValueError("Paint mask crosses protected region")
        alpha=mask.astype(np.float32)[...,None]/255*number(layer.get("opacity",1))
        active=alpha[...,0]>0
        values=layer["channels"]
        if not values or set(values)-{"albedo",*maps}:raise ValueError("Invalid channels")
        if "albedo" in values:
            c=values["albedo"]
            if len(c)!=3:raise ValueError("RGB required")
            c=srgb_to_linear(np.array([number(v) for v in c],np.float32))
            rgb=blend(rgb,c,alpha,mode)
        for k in maps:
            if k in values:
                # Scalar maps are linear data; explicit fill only, not color modes.
                maps[k]=blend(maps[k],np.float32(number(values[k])),alpha,"NORMAL")
        touched|=active
        evidence.append({"name":str(layer["name"]),"pixels":int(active.sum()),"mode":mode})
    result=u8(linear_to_srgb(rgb));packed=u8(pack(maps,["occlusion","roughness","metallic"],shape=(N,N,3)))
    # Preserve untouched texels bit-for-bit, including color conversion roundoff.
    result[~touched]=base[~touched];packed[~touched]=orm[~touched]
    if not np.array_equal(result[~allowed],base[~allowed]) or not np.array_equal(packed[~allowed],orm[~allowed]):raise RuntimeError("Protected pixels changed")
    if any(sha(Path(p))!=h for p,h in inputs.items()):raise RuntimeError("Input changed")
    out.mkdir(parents=True,exist_ok=False)
    Image.fromarray(result).save(out/"albedo.png")
    Image.fromarray(packed).save(out/"orm.png")
    for i,k in enumerate(maps):Image.fromarray(packed[...,i]).save(out/(k+".png"))
    report={"engine":"Open Painter Python CPU modules","revision":REV,"inputs_sha256":inputs,
        "layers":evidence,"touched_pixels":int(touched.sum()),"protected_pixels":int((~allowed).sum()),
        "albedo_changed_pixels":int(np.any(result!=base,axis=-1).sum()),
        "orm_changed_pixels":int(np.any(packed!=orm,axis=-1).sum()),
        "outputs":{p.name:sha(p) for p in sorted(out.glob("*.png"))},
        "quality_approved":False,"status":"candidate_pending_visual",
        "limits":["Explicit 2D masks and fill values only; no full Blender UI, brush, smart material or UV bake",
                  "Color blended in linear RGB; ORM scalar normal fill; no automatic dirt or wear",
                  "UV alignment and native render require separate review"]}
    (out/"receipt.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    return report
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("checkout","plan","output"):p.add_argument(k,type=Path)
    a=p.parse_args();print(json.dumps(paint(a.checkout,a.plan,a.output)))
