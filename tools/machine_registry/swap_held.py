#!/usr/bin/env python3
"""Give the Motion Studio machines the new shape of the sword or shield in their hands; clips, joints and every other part stay.
usage: swap_held.py DUMP STUDIO_ROOT [--check] [OUT_FOLDER]
DUMP is a studio_player.gd folder (raw.json) of any machine recorded in the game with the new shape, e.g. ... studio_player.gd -- raw WHT AMB,AMB
Every machine that carries the same sword and shield as DUMP gets the shape DUMP shows. A machine that has it already is left alone.
--check only lists them, exit 1 if there is one. With OUT_FOLDER the models are written there as <machine>.glb instead of in place."""
import base64, json, sys
from pathlib import Path
import numpy as np
from make_studio_glb import write
from refresh_tuned import load, pack

def main(dump, studio, check, out):
    dump = Path(dump); raw = json.loads((dump/"raw.json").read_text()); told = json.loads((dump/"machine.json").read_text(encoding="utf-8")); names = [x["name"] for x in raw["joints"]]
    f = lambda s, w: np.frombuffer(base64.b64decode(s), "<f4").reshape(-1, w); idx = lambda s: np.frombuffer(base64.b64decode(s), "<i4").reshape(-1, 3)[:, [0, 2, 1]].reshape(-1).astype("<u4")   # Godot winds the other way round
    held = {}
    for joint, slot in (("Sword", "hand"), ("Shield", "shield")):
        parts = [p for p in raw["parts"] if joint in names and p["node"] == names.index(joint)]
        if len(parts) == 1: held[joint] = (told[slot], parts[0])
    found = []
    for folder in sorted((studio/"machines").iterdir()):
        worn = json.loads((folder/"config.json").read_text(encoding="utf-8")).get("parts") if (folder/"config.json").is_file() else None
        if not worn or not (folder/"model.glb").is_file(): continue
        j, d = load(folder/"model.glb"); N = j["nodes"]; changed = []
        def blob(b):
            while len(d) % 4: d.append(0)
            j["bufferViews"].append(dict(buffer=0, byteOffset=len(d), byteLength=len(b))); d.extend(b); return len(j["bufferViews"])-1
        def put(v, kind, target):
            v = np.ascontiguousarray(v); k = blob(v.tobytes()); j["bufferViews"][k]["target"] = target
            a = dict(bufferView=k, componentType=5125 if kind == "SCALAR" else 5126, count=len(v), type=kind)
            if kind == "VEC3": a.update(min=v.min(0).tolist(), max=v.max(0).tolist())
            j["accessors"].append(a); return len(j["accessors"])-1
        def points(prim):
            a = j["accessors"][prim["attributes"]["POSITION"]]; v = j["bufferViews"][a["bufferView"]]
            return np.frombuffer(bytes(d), "<f4", a["count"]*3, v.get("byteOffset", 0)+a.get("byteOffset", 0)).reshape(-1, 3)
        for joint, (item, part) in held.items():
            if worn.get({"Sword": "weapon_r", "Shield": "weapon_l"}[joint], "AMB") != item: continue
            at = [i for i, n in enumerate(N) if n.get("name") == joint and not n.get("extras", {}).get("weapon")]
            kids = [c for i in at for c in N[i].get("children", []) if "mesh" in N[c]]
            if not kids: continue
            assert len(kids) == 1, f"{folder.name}: {joint} has {len(kids)} pieces"
            mesh = j["meshes"][N[kids[0]]["mesh"]]; now = mesh["primitives"]; want = [f(s["position"], 3) for s in part["surfaces"]]
            if len(now) == len(want) and all(points(p).shape == w.shape and np.abs(points(p)-w).max() < 1e-4 for p, w in zip(now, want)): continue
            changed.append(joint)
            if check: continue
            pictures, prims = {}, []
            for s in part["surfaces"]:
                m = raw["materials"][s["material"]]; pbr = dict(baseColorFactor=m["tint"], metallicFactor=0.0, roughnessFactor=0.8); g = dict(pbrMetallicRoughness=pbr, doubleSided=m["both_sides"]); top = max(m["glow"])
                if m["texture"]:
                    if m["texture"] not in pictures:
                        j["images"].append(dict(mimeType="image/png", bufferView=blob((dump/m["texture"]).read_bytes()))); j["textures"].append(dict(sampler=0, source=len(j["images"])-1)); pictures[m["texture"]] = len(j["textures"])-1
                    pbr["baseColorTexture"] = dict(index=pictures[m["texture"]])
                if top > 0: g["emissiveFactor"] = [v/max(top, 1) for v in m["glow"]]
                if top > 1: g["extensions"] = dict(KHR_materials_emissive_strength=dict(emissiveStrength=top)); j["extensionsUsed"] = sorted({*j.get("extensionsUsed", []), "KHR_materials_emissive_strength"})
                if m["tint"][3] < 1: g["alphaMode"] = "BLEND"
                j["materials"].append(g); a = dict(POSITION=put(f(s["position"], 3), "VEC3", 34962), NORMAL=put(f(s["normal"], 3), "VEC3", 34962))
                if s["uv"] and m["texture"]: a["TEXCOORD_0"] = put(f(s["uv"], 2), "VEC2", 34962)
                prims.append(dict(attributes=a, indices=put(idx(s["index"]), "SCALAR", 34963), material=len(j["materials"])-1))
            j["meshes"].append(dict(mesh, primitives=prims)); N[kids[0]]["mesh"] = len(j["meshes"])-1      # its place in the hand is the machine's own and stays
        if not changed: continue
        found.append(folder.name); print(folder.name, *changed)
        if check: continue
        # Leave out the meshes, materials and pictures nothing uses any more.
        def keep(rows, spots):
            used = sorted({o[k] for o, k in spots}); new = {a: b for b, a in enumerate(used)}
            for o, k in spots: o[k] = new[o[k]]
            j[rows] = [j[rows][a] for a in used]
        keep("meshes", [(n, "mesh") for n in N if "mesh" in n]); keep("materials", [(p, "material") for m in j["meshes"] for p in m["primitives"] if "material" in p])
        def slots(o): return [(v, "index") if k.endswith("Texture") else x for k, v in o.items() if isinstance(v, dict) for x in ([None] if k.endswith("Texture") else slots(v))]
        keep("textures", [x for m in j["materials"] for x in slots(m)]); keep("images", [(t, "source") for t in j["textures"]])
        write((out/f"{folder.name}.glb") if out else folder/"model.glb", *pack(j, d))
    print(len(found), "machines", "to do" if check else "changed"); return 1 if check and found else 0

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--check"]
    if len(args) not in (2, 3): sys.exit(__doc__)
    if len(args) == 3: Path(args[2]).mkdir(parents=True, exist_ok=True)
    sys.exit(main(args[0], Path(args[1]), "--check" in sys.argv, Path(args[2]) if len(args) == 3 else None))
