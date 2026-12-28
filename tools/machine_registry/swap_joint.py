#!/usr/bin/env python3
"""Give a Motion Studio machine the new shape of the parts on some joints; clips, joints and every other part stay as they are.
usage: swap_joint.py NEW.glb MODEL.glb OUT.glb JOINT[,JOINT...]
NEW.glb is make_studio_glb.py data of the same machine recorded in the game with the new shape. The joints have to be where they were."""
import copy, sys
from pathlib import Path
import numpy as np
from make_studio_glb import write
from refresh_tuned import load, pack

def main(new, model, out, joints):
    a, ad = load(new); b, bd = load(model); find = lambda j, name: next(n for n in j["nodes"] if n.get("name") == name and "mesh" not in n); copied = {}
    def blob(view):
        v = a["bufferViews"][view]; start = v.get("byteOffset", 0); row = {k: w for k, w in v.items() if k not in ("buffer", "byteOffset")}
        while len(bd) % 4: bd.append(0)
        b["bufferViews"].append(dict(row, buffer=0, byteOffset=len(bd))); bd.extend(ad[start:start+v["byteLength"]]); return len(b["bufferViews"])-1
    def take(rows, i, change):
        if (rows, i) not in copied:
            o = copy.deepcopy(a[rows][i]); change(o); b.setdefault(rows, []).append(o); copied[rows, i] = len(b[rows])-1
        return copied[rows, i]
    def accessor(i): return take("accessors", i, lambda o: o.update(bufferView=blob(o["bufferView"])))
    def picture(j, d, i): v = j["bufferViews"][j["images"][i]["bufferView"]]; return bytes(d[v.get("byteOffset", 0):v.get("byteOffset", 0)+v["byteLength"]])
    had = {picture(b, bd, i): i for i in range(len(b.get("images", [])))}
    def image(i): return had[picture(a, ad, i)] if picture(a, ad, i) in had else take("images", i, lambda o: o.update(bufferView=blob(o["bufferView"])))
    def texture(i): return take("textures", i, lambda o: o.update(source=image(o["source"]), sampler=0))
    def paint(o):
        for k, v in o.items():
            if k.endswith("Texture"): v["index"] = texture(v["index"])
            elif isinstance(v, dict): paint(v)
    def mesh(o):
        for p in o["primitives"]:
            p["attributes"] = {k: accessor(v) for k, v in p["attributes"].items()}; p["indices"] = accessor(p["indices"])
            if "material" in p: p["material"] = take("materials", p["material"], paint)
    for name in joints:
        old, fresh = find(b, name), find(a, name)
        for k, still in (("translation", [0, 0, 0]), ("rotation", [0, 0, 0, 1])): assert np.abs(np.subtract(old.get(k, still), fresh.get(k, still))).max() < 1e-3, f"{name}: the joint itself moved"
        spots = [i for i in old["children"] if "mesh" in b["nodes"][i] and "children" not in b["nodes"][i]]; pieces = [a["nodes"][i] for i in fresh["children"] if "mesh" in a["nodes"][i]]
        count = len(spots); assert len(pieces) >= count > 0, f"{name}: fewer pieces than before"
        for k, piece in enumerate(pieces):
            node = dict(copy.deepcopy(piece), mesh=take("meshes", piece["mesh"], mesh))
            if k < len(spots): b["nodes"][spots[k]] = node; continue
            at = max(spots)+1; later = lambda i: i+(i >= at); spots.append(at)      # next to its sisters: the weapons have to stay the last joints
            for n in b["nodes"]:
                if "children" in n: n["children"] = [later(i) for i in n["children"]]
            for s in b["scenes"]: s["nodes"] = [later(i) for i in s["nodes"]]
            for c in (c for clip in b["animations"] for c in clip["channels"]): c["target"]["node"] = later(c["target"]["node"])
            b["nodes"].insert(at, node); old["children"].append(at)
        print(name, count, "->", len(pieces), "pieces")
    b["extensionsUsed"] = sorted({*b.get("extensionsUsed", []), *a.get("extensionsUsed", [])}) or b.pop("extensionsUsed", None)
    def keep(rows, spots):
        used = sorted({o[k] for o, k in spots}); order = {x: y for y, x in enumerate(used)}
        for o, k in spots: o[k] = order[o[k]]
        b[rows] = [b[rows][x] for x in used]
    keep("meshes", [(n, "mesh") for n in b["nodes"] if "mesh" in n]); keep("materials", [(p, "material") for m in b["meshes"] for p in m["primitives"] if "material" in p])
    def slots(o): return [x for k, v in o.items() if isinstance(v, dict) for x in ([(v, "index")] if k.endswith("Texture") else slots(v))]
    keep("textures", [x for m in b["materials"] for x in slots(m)]); keep("images", [(t, "source") for t in b["textures"]])
    write(Path(out), *pack(b, bd))

if __name__ == "__main__":
    if len(sys.argv) != 5: sys.exit(__doc__)
    main(*sys.argv[1:4], sys.argv[4].split(","))
