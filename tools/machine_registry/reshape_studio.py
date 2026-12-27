#!/usr/bin/env python3
"""Give a Motion Studio model the new body shape of the game; its clips, joints and the user's own motions stay.
usage: reshape_studio.py BEFORE AFTER MODEL.glb OUT.glb
BEFORE and AFTER are studio_player.gd folders of the same machine, recorded in the game before and after the change.
The parts are taken from AFTER. In every clip a joint is moved by as much as it moved at
the start of that clip in the game; a clip the game does not have follows the waiting one."""
import base64, json, sys
from pathlib import Path
import numpy as np
from make_studio_glb import write
from refresh_tuned import load, pack

def main(before, after, model, out):
    a, b = (json.loads((Path(p)/"raw.json").read_text()) for p in (before, after)); j, d = load(model); N = j["nodes"]
    names = [x["name"] for x in a["joints"]]; assert names == [x["name"] for x in b["joints"]], "the joints changed"
    index = {n["name"]: i for i, n in enumerate(N) if n.get("name") and not n.get("extras", {}).get("weapon")}; assert set(index) == set(names), "the model has other joints"
    def read(k):
        c = j["accessors"][k]; v = j["bufferViews"][c["bufferView"]]; w = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[c["type"]]
        return np.frombuffer(bytes(d), {5126: "<f4", 5125: "<u4"}[c["componentType"]], c["count"]*w, v.get("byteOffset", 0)+c.get("byteOffset", 0)).reshape(-1, w)
    def put(v, like):
        v = np.asarray(v, "<u4" if like["componentType"] == 5125 else "<f4")
        while len(d) % 4: d.append(0)
        view = dict(buffer=0, byteOffset=len(d), byteLength=v.nbytes); old = j["bufferViews"][like["bufferView"]]
        if "target" in old: view["target"] = old["target"]
        j["bufferViews"].append(view); d.extend(v.tobytes()); acc = dict(bufferView=len(j["bufferViews"])-1, componentType=like["componentType"], count=len(v), type=like["type"])
        if "min" in like: acc.update(min=v.min(0).tolist(), max=v.max(0).tolist())
        j["accessors"].append(acc); return len(j["accessors"])-1
    f = lambda s, w: np.frombuffer(base64.b64decode(s), "<f4").reshape(-1, w); idle = lambda s: np.frombuffer(base64.b64decode(s["index"]), "<i4").reshape(-1, 3)[:, [0, 2, 1]].reshape(-1)
    pieces = {names.index(N[i]["name"]): [c for c in N[i].get("children", []) if "mesh" in N[c]] for i in index.values()}; seen = {k: 0 for k in pieces}; changed = 0
    assert len(a["parts"]) == len(b["parts"]) == sum(map(len, pieces.values())), "the model has other parts"
    for x, y in zip(a["parts"], b["parts"]):
        assert x["node"] == y["node"]; k = x["node"]; node = N[pieces[k][seen[k]]]; seen[k] += 1; prims = j["meshes"][node["mesh"]]["primitives"]
        assert len(prims) == len(x["surfaces"]) == len(y["surfaces"])
        for p, s, t in zip(prims, x["surfaces"], y["surfaces"]):
            have = read(p["attributes"]["POSITION"]); assert have.shape == f(s["position"], 3).shape and np.abs(have-f(s["position"], 3)).max() < 1e-4 and np.array_equal(read(p["indices"]).reshape(-1), idle(s)), f"{names[k]}: the model does not hold the shape before"
            if all(s[key] == t[key] for key in ("position", "normal", "uv", "index")): continue
            changed += 1
            if s["index"] != t["index"]: p["indices"] = put(idle(t), j["accessors"][p["indices"]]); print(f"  {names[k]} has other triangles:", len(idle(s))//3, "->", len(idle(t))//3)
            if "TEXCOORD_0" in p["attributes"]: p["attributes"]["TEXCOORD_0"] = put(f(t["uv"], 2), j["accessors"][p["attributes"]["TEXCOORD_0"]])
            for key, name in (("POSITION", "position"), ("NORMAL", "normal")): p["attributes"][key] = put(f(t[name], 3), j["accessors"][p["attributes"][key]])
        node["translation"] = (np.array(node.get("translation", [0, 0, 0]))+np.array(y["at"][:3])-x["at"][:3]).tolist(); node["scale"] = y["scale"]
    first = lambda raw, clip: np.array(raw["clips"][clip]["rows"][0], float)[:, :3]; done = {}
    step = {clip: first(b, clip)-first(a, clip) for clip in a["clips"]}; by = lambda name: step.get(name.replace("突き", "斬撃"), step["待機-loop"])
    for k, name in enumerate(names):
        rest = step["ネクサス"][k]; i = index[name]
        if max(np.linalg.norm(step[c][k]) for c in ("ネクサス", "待機-loop")) < 5e-4: continue      # legs in a stride differ by themselves
        N[i]["translation"] = (np.array(N[i].get("translation", [0, 0, 0]))+rest).tolist(); print(f"  {name} moved", np.round(rest*1000, 1).tolist(), "mm in the stand,", np.round(step["待機-loop"][k]*1000, 1).tolist(), "waiting")
        for clip in j["animations"]:
            if clip.get("extras", {}).get("attack"): continue      # studio_attacks.py records those again for the new shape
            move = by(clip["name"])[k]; tracks = [c for c in clip["channels"] if c["target"] == dict(node=i, path="translation")]
            assert tracks or np.linalg.norm(move-rest) < 1e-3, f"{clip['name']}: {name} needs a track of its own"
            for c in tracks:
                s = clip["samplers"][c["sampler"]]; key = s["output"], k, tuple(move)
                if key not in done: done[key] = put(read(s["output"])+move, j["accessors"][s["output"]])
                s["output"] = done[key]
    write(out, *pack(j, d)); print(Path(out).name, len(b["parts"]), "parts,", changed, "surfaces reshaped,", len(j["animations"]), "clips kept", "(now add the attacks again: studio_attacks.py)" if any(c.get("extras", {}).get("attack") for c in j["animations"]) else "")

if __name__ == "__main__":
    if len(sys.argv) != 5: sys.exit(__doc__)
    main(*sys.argv[1:])
