#!/usr/bin/env python3
"""Cut a boss that the game draws as one welded mesh (TUSKER, game v840) back into one shape per joint, for Motion Studio.
usage: unweld_glb.py GAME.glb OUT.glb      then make_studio_glb.py game OUT.glb model.glb
The rules of the welded mesh are the game's tusker_gate/tusker_paint.gdshader: UV.x = joint, UV.y = what the face is, COLOR = its paint.
Motion Studio has one formula for every surface, so the faces go to four materials: paint (vertex colours), window, amber lamp, red lamp."""
import json, struct, sys
import numpy as np
from make_studio_glb import write
KIND = {5120: "<i1", 5121: "<u1", 5122: "<i2", 5123: "<u2", 5125: "<u4", 5126: "<f4"}; WIDE = dict(SCALAR=1, VEC2=2, VEC3=3, VEC4=4)

def main(src, out):
    b = open(src, "rb").read(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20+n]); d = bytearray(b[28+n:]); N = j["nodes"]
    def read(i):
        a = j["accessors"][i]; v = j["bufferViews"][a["bufferView"]]; t = np.dtype(KIND[a["componentType"]]); w = WIDE[a["type"]]; at = v.get("byteOffset", 0)+a.get("byteOffset", 0)
        x = np.ndarray((a["count"], w), t, d, at, (v.get("byteStride", t.itemsize*w), t.itemsize)).copy()
        return x if t.kind == "f" or not a.get("normalized") else x/np.iinfo(t).max
    def put(x, target):
        while len(d) % 4: d.append(0)
        x = np.asarray(x); f = x.dtype.kind == "f"; x = x.astype("<f4" if f else "<u4"); j["bufferViews"].append(dict(buffer=0, byteOffset=len(d), byteLength=x.nbytes, target=target)); d.extend(x.tobytes())
        a = dict(bufferView=len(j["bufferViews"])-1, componentType=5126 if f else 5125, count=len(x), type="SCALAR" if x.ndim == 1 else f"VEC{x.shape[1]}")
        if f and x.shape[1] == 3: a.update(min=x.min(0).tolist(), max=x.max(0).tolist())
        j["accessors"].append(a); return len(j["accessors"])-1
    whole = next(x for x in N if x.get("name") == "Joined"); info = json.loads(whole["extras"]["join"]); p = j["meshes"][whole["mesh"]]["primitives"][0]; A = p["attributes"]
    pos, nor, col, uv = (read(A[k]) for k in ("POSITION", "NORMAL", "COLOR_0", "TEXCOORD_0")); idx = read(p["indices"]).reshape(-1, 3).astype(int)
    joint = np.floor(uv[idx[:, 0], 0]+.5).astype(int); y = uv[idx[:, 0], 1]; kind = np.zeros(len(idx), int); kind[(y > 1.5) & (y < 9.5)] = 1; lamp = y > 9.5; kind[lamp] = np.where(np.floor(y[lamp]-10) % 4 == 2, 3, 2)
    kind[(y > .5) & (y <= 1.5)] = 2
    paint = lambda name, c, glow=None: dict(name=name, pbrMetallicRoughness=dict(baseColorFactor=[*c, 1], metallicFactor=0.0, roughnessFactor=.6), **(dict(emissiveFactor=glow) if glow else {}))
    j["materials"] = [paint("Paint", (1, 1, 1)), paint("Window", (.01, .30, .40), [.02, .48, .60]), paint("Lamp", (1, .55, .12), [1, .50, .10]), paint("LampRed", (.60, .03, .02), [.80, .04, .02])]
    where = {x.get("name"): i for i, x in enumerate(N)}; j["meshes"] = []
    for x in N:
        if x.get("name") in ("Joined", "Ink"): x.pop("mesh"); x["drop"] = True
    for k, name in enumerate(info["joints"]):
        prims = []
        for m in range(4):
            f = idx[(joint == k) & (kind == m)]
            if not len(f): continue
            use, to = np.unique(f, return_inverse=True); at = dict(POSITION=put(pos[use].astype("f4"), 34962), NORMAL=put(nor[use].astype("f4"), 34962))
            if m == 0: at["COLOR_0"] = put(np.c_[col[use, :3], np.ones(len(use))].astype("f4"), 34962)
            prims.append(dict(attributes=at, indices=put(to.reshape(-1).astype("u4"), 34963), material=m))
        if prims: j["meshes"].append(dict(primitives=prims)); N.append(dict(mesh=len(j["meshes"])-1)); N[where[name]].setdefault("children", []).append(len(N)-1)
    # the two welded nodes go; the numbers after them move up
    gone = [i for i, x in enumerate(N) if x.pop("drop", None)]; new = {}; 
    for i in range(len(N)):
        if i not in gone: new[i] = len(new)
    j["nodes"] = [x for i, x in enumerate(N) if i not in gone]
    for x in j["nodes"]:
        if "children" in x:
            x["children"] = [new[c] for c in x["children"] if c in new]
            if not x["children"]: del x["children"]
    for s in j["scenes"]: s["nodes"] = [new[c] for c in s["nodes"] if c in new]
    for a in j["animations"]:
        a["channels"] = [c for c in a["channels"] if c["target"]["node"] in new]
        for c in a["channels"]: c["target"]["node"] = new[c["target"]["node"]]
    # keep only the bytes something still points at
    used = sorted({*(a["input"] for x in j["animations"] for a in x["samplers"]), *(a["output"] for x in j["animations"] for a in x["samplers"]), *(v for m in j["meshes"] for q in m["primitives"] for v in [*q["attributes"].values(), q["indices"]])})
    data = bytearray(); views = []; seen = {}
    for i in used:
        a = j["accessors"][i]; v = a["bufferView"]
        if v not in seen:
            while len(data) % 4: data.append(0)
            o = dict(j["bufferViews"][v]); start = o.get("byteOffset", 0); o["byteOffset"] = len(data); data += d[start:start+o["byteLength"]]; seen[v] = len(views); views.append(o)
        a["bufferView"] = seen[v]
    to = {i: k for k, i in enumerate(used)}; j["accessors"] = [j["accessors"][i] for i in used]; j["bufferViews"] = views
    for x in j["animations"]:
        for a in x["samplers"]: a["input"] = to[a["input"]]; a["output"] = to[a["output"]]
    for m in j["meshes"]:
        for q in m["primitives"]: q["attributes"] = {k: to[v] for k, v in q["attributes"].items()}; q["indices"] = to[q["indices"]]
    for k in ("images", "textures", "samplers"): j.pop(k, None)
    write(out, j, data); print(len(idx), "triangles", np.bincount(kind).tolist(), len(j["meshes"]), "shapes", len(data)//1024, "KB")

if __name__ == "__main__":
    if len(sys.argv) != 3: sys.exit(__doc__)
    main(*sys.argv[1:])
