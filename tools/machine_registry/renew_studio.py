#!/usr/bin/env python3
"""Make a Motion Studio machine again in a new shape, whatever changed in its parts, and keep the user's own motions.
usage: renew_studio.py NEW.glb STUDIO_ROOT/machines/<id>/model.glb OUT.glb
NEW.glb is make_studio_glb.py data of the machine recorded in the game with the new shape; its joints need the names model.glb has.
The shape and the game's ten clips come from NEW.glb. Every other clip of model.glb that is no attack is the user's: it is copied as it is,
together with the weapon joint it holds, so that studio_attacks.py keeps that weapon where it sat.
The attacks are left out: record them again for the new shape and run studio_attacks.py add on OUT.glb (in machines/<id>/model.glb)."""
import copy, json, sys
from pathlib import Path
import numpy as np
from make_studio_glb import write
from refresh_tuned import hands, load, pack
import tuning_stamp as T

def main(new, model, out):
    a, ad = load(new); b, bd = load(model); joints = lambda j: {n["name"]: i for i, n in enumerate(j["nodes"]) if n.get("name") and not n.get("extras", {}).get("weapon")}
    here, old = joints(a), joints(b); assert list(here) == list(old), "the joints changed"
    game = {x["name"] for x in a["animations"]}; mine = [x for x in b["animations"] if x["name"] not in game and not x.get("extras", {}).get("attack")]; copied = {}
    def take(rows, i, change):
        if (rows, i) not in copied: o = copy.deepcopy(b[rows][i]); change(o); a.setdefault(rows, []).append(o); copied[rows, i] = len(a[rows])-1
        return copied[rows, i]
    def view(i):
        def change(v):
            start = v.get("byteOffset", 0)
            while len(ad) % 4: ad.append(0)
            v["byteOffset"] = len(ad); ad.extend(bd[start:start+v["byteLength"]])
        return take("bufferViews", i, change)
    accessor = lambda i: take("accessors", i, lambda o: o.update(bufferView=view(o["bufferView"])))
    image = lambda i: take("images", i, lambda o: o.update(bufferView=view(o["bufferView"])))
    def sampler(o): a.setdefault("samplers", copy.deepcopy(b["samplers"])); o.update(source=image(o["source"]), sampler=0)
    def paint(o):
        for k, v in o.items():
            if k.endswith("Texture"): v["index"] = take("textures", v["index"], sampler)
            elif isinstance(v, dict): paint(v)
    def mesh(o):
        for p in o["primitives"]:
            p["attributes"] = {k: accessor(v) for k, v in p["attributes"].items()}; p["indices"] = accessor(p["indices"])
            if "material" in p: p["material"] = take("materials", p["material"], paint)
    held = {i for x in mine for c in x["channels"] for i in [c["target"]["node"]] if b["nodes"][i].get("extras", {}).get("weapon")}; at = {old[n]: here[n] for n in old}
    for i in sorted(held):
        up = next(k for k, n in enumerate(b["nodes"]) if i in n.get("children", [])); node = copy.deepcopy(b["nodes"][i]); at[i] = len(a["nodes"]); a["nodes"][at[up]].setdefault("children", []).append(at[i])
        a["nodes"].append(node); kids = node.pop("children", []); node["children"] = []
        for c in kids: node["children"].append(len(a["nodes"])); a["nodes"].append(dict(copy.deepcopy(b["nodes"][c]), mesh=take("meshes", b["nodes"][c]["mesh"], mesh)))
    a["extensionsUsed"] = sorted({*a.get("extensionsUsed", []), *b.get("extensionsUsed", [])}) or a.pop("extensionsUsed", None)
    for x in mine:
        for c in x["channels"]:
            for i in [c["target"]["node"]]:
                rest = [np.array(j["nodes"][k].get("rotation", [0, 0, 0, 1]), float) for j, k in ((b, i), (a, at[i]))]; far = [np.array(j["nodes"][k].get("translation", [0, 0, 0]), float) for j, k in ((b, i), (a, at[i]))]
                assert np.abs(rest[0]-rest[1]).max() < 1e-3 and np.linalg.norm(far[0]-far[1]) < 5e-3, f"{b['nodes'][i]['name']}: the joint itself moved"
        a["animations"].append(dict(copy.deepcopy(x), samplers=[dict(s, input=accessor(s["input"]), output=accessor(s["output"])) for s in x["samplers"]], channels=[dict(c, target=dict(c["target"], node=at[c["target"]["node"]])) for c in x["channels"]]))
    a["asset"].setdefault("extras", {})["order"] = [x["name"] for x in b["animations"]]      # studio_attacks.py add puts everything back in this order
    folder = Path(model).resolve().parent; studio = folder.parents[1]; body = json.loads((folder/"config.json").read_text(encoding="utf-8"))["parts"]["set"]; rows = T.entries(studio/T.DATA)
    for x in a["animations"]:      # the same marks refresh_tuned.py leaves: the values of the studio this clip was recorded with
        mark = T.stamp(rows, body, T.STUDIO[x["name"]], *hands(studio, folder.name)) if x["name"] in game and x["name"] in T.STUDIO else ""
        if mark: x.setdefault("extras", {})["tuning"] = mark
    write(Path(out), *pack(a, ad)); print(Path(out).name, len(a["animations"]), "clips, the user's own:", *([x["name"] for x in mine] or ["none"]))

if __name__ == "__main__":
    if len(sys.argv) != 4: sys.exit(__doc__)
    main(*sys.argv[1:])
