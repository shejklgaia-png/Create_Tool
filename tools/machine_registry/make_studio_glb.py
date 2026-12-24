#!/usr/bin/env python3
"""Build the Motion Studio model.glb of one machine.
usage: make_studio_glb.py data DUMP_FOLDER OUT.glb MOVE_JOINT     from studio_player.gd / studio_model.gd
       make_studio_glb.py game GAME.glb OUT.glb [CLIP,CLIP...]    from the game's own GLB (all or the named clips)
Only joints keep a node name, so Motion Studio lists joints and not mesh pieces. Geometry, pose and timing are the game's."""
import base64, json, struct, sys
from pathlib import Path
import numpy as np

def rot(q):
    x, y, z, w = np.moveaxis(np.asarray(q, float), -1, 0)
    return np.stack([np.stack([1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], -1), np.stack([2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], -1), np.stack([2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)], -1)], -2)

class Out:
    def __init__(s): s.j = dict(asset=dict(version="2.0", generator="SERA make_studio_glb"), scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[], materials=[], accessors=[], bufferViews=[], animations=[]); s.d = bytearray()
    def blob(s, raw, target=None):
        while len(s.d) % 4: s.d.append(0)
        s.j["bufferViews"].append(dict(buffer=0, byteOffset=len(s.d), byteLength=len(raw), **(dict(target=target) if target else {}))); s.d += raw
        return len(s.j["bufferViews"])-1
    def put(s, a, target=None):
        a = np.asarray(a); kind = {"f": 5126, "u": 5125}[a.dtype.kind]; a = a.astype("<f4" if kind == 5126 else "<u4")
        acc = dict(bufferView=s.blob(a.tobytes(), target), componentType=kind, count=len(a), type="SCALAR" if a.ndim == 1 else f"VEC{a.shape[1]}")
        if kind == 5126 and (a.ndim == 1 or a.shape[1] == 3): acc.update(min=np.atleast_1d(a.min(0)).tolist(), max=np.atleast_1d(a.max(0)).tolist())
        s.j["accessors"].append(acc); return len(s.j["accessors"])-1
    def save(s, path): write(path, s.j, s.d)

def write(path, j, d):
    while len(d) % 4: d.append(0)
    j["buffers"] = [dict(byteLength=len(d))]; j = {k: v for k, v in j.items() if v != []}
    t = json.dumps(j, ensure_ascii=False, separators=(",", ":")).encode(); t += b" "*(-len(t) % 4)
    Path(path).write_bytes(struct.pack("<4sIIII", b"glTF", 2, 28+len(t)+len(d), len(t), 0x4E4F534A)+t+struct.pack("<II", len(d), 0x4E4942)+bytes(d))

def hinge(joints, clips):
    """A joint whose origin slides while it turns has its real hinge elsewhere. Move the origin onto that hinge."""
    shift = [np.zeros(3) for _ in joints]
    for k, one in enumerate(joints):
        if one["parent"] < 0: continue
        R = np.concatenate([rot(c[:, k, 3:]) for c in clips.values()]); t = np.concatenate([c[:, k, :3] for c in clips.values()])
        before = np.linalg.norm(t-np.median(t, 0), axis=1).max()
        if before < 0.002: continue
        # R c + t = p for every frame; a weak pull keeps c small along the hinge axis.
        n = len(R); A = np.zeros((3*n+3, 6)); A[:3*n, :3] = R.reshape(-1, 3); A[:3*n, 3:] = np.tile(-np.eye(3), (n, 1)); A[3*n:, :3] = np.eye(3)*0.02*np.sqrt(n)
        c = np.linalg.lstsq(A, np.concatenate([-t.reshape(-1), np.zeros(3)]), rcond=None)[0][:3]
        moved = t+R@c; after = np.linalg.norm(moved-np.median(moved, 0), axis=1).max()
        if after > before*0.6: print(f'  {one["name"]} slides {before*1000:.1f} mm by itself'); continue
        shift[k] = c; print(f'  {one["name"]} hinge moved {np.linalg.norm(c)*1000:.0f} mm, slide {before*1000:.1f} -> {after*1000:.1f} mm')
        for c0 in clips.values(): c0[:, k, :3] += rot(c0[:, k, 3:])@c
        one["t"] = np.median(np.concatenate([x[:, k, :3] for x in clips.values()]), 0).tolist()
        for i, kid in enumerate(joints):
            if kid["parent"] == k:
                kid["t"] = (np.array(kid["t"])-c).tolist()
                for c0 in clips.values(): c0[:, i, :3] -= c
    return shift

def from_data(folder, out, move):
    folder = Path(folder); raw = json.loads((folder/"raw.json").read_text()); o = Out(); joints = raw["joints"]
    clips = {n: np.array(c["rows"], float) for n, c in raw["clips"].items()}; shift = hinge(joints, clips)
    for one in joints:
        extras = dict(extras=dict(game_name=one["game_name"])) if one.get("game_name") and one["game_name"] != one["name"] else {}
        o.j["nodes"].append(dict(name=one["name"], translation=one["t"], rotation=one["r"], children=[], **extras))
    for k, one in enumerate(joints): (o.j["scenes"][0]["nodes"] if one["parent"] < 0 else o.j["nodes"][one["parent"]]["children"]).append(k)
    pictures = {}
    for m in raw["materials"]:
        pbr = dict(baseColorFactor=m["tint"], metallicFactor=0.0, roughnessFactor=0.8); g = dict(pbrMetallicRoughness=pbr, doubleSided=m["both_sides"])
        if m["texture"]:
            if m["texture"] not in pictures:
                o.j.setdefault("images", []).append(dict(mimeType="image/png", bufferView=o.blob((folder/m["texture"]).read_bytes()))); o.j.setdefault("samplers", [dict(magFilter=9728, minFilter=9728, wrapS=33071, wrapT=33071)])
                pictures[m["texture"]] = len(o.j["images"])-1; o.j.setdefault("textures", []).append(dict(sampler=0, source=pictures[m["texture"]]))
            pbr["baseColorTexture"] = dict(index=pictures[m["texture"]])
        top = max(m["glow"])
        if top > 0: g["emissiveFactor"] = [v/max(top, 1) for v in m["glow"]]
        if top > 1: g["extensions"] = dict(KHR_materials_emissive_strength=dict(emissiveStrength=top)); o.j["extensionsUsed"] = ["KHR_materials_emissive_strength"]
        if m["tint"][3] < 1: g["alphaMode"] = "BLEND"
        o.j["materials"].append(g)
    f = lambda s, w: np.frombuffer(base64.b64decode(s), "<f4").reshape(-1, w); tris = 0
    for part in raw["parts"]:
        prims = []
        for s in part["surfaces"]:
            idx = np.frombuffer(base64.b64decode(s["index"]), "<i4").reshape(-1, 3)[:, [0, 2, 1]].astype("u4"); tris += len(idx)   # Godot winds the other way round
            at = dict(POSITION=o.put(f(s["position"], 3), 34962), NORMAL=o.put(f(s["normal"], 3), 34962))
            if s["uv"] and raw["materials"][s["material"]]["texture"]: at["TEXCOORD_0"] = o.put(f(s["uv"], 2), 34962)
            prims.append(dict(attributes=at, indices=o.put(idx.reshape(-1), 34963), material=s["material"]))
        o.j["meshes"].append(dict(primitives=prims)); at = np.array(part["at"])
        node = dict(mesh=len(o.j["meshes"])-1, translation=(at[:3]-shift[part["node"]]).tolist(), rotation=at[3:].tolist(), scale=part["scale"])
        o.j["nodes"][part["node"]]["children"].append(len(o.j["nodes"])); o.j["nodes"].append(node)
    # A Godot AnimationPlayer puts a joint at 0 in any clip that lacks the position track another clip has: all clips or none.
    # When such a GLB goes into the game, also turn "Remove Immutable Tracks" off in its import settings.
    slides = {k for k, one in enumerate(joints) if one["name"] == move or any(np.linalg.norm(c[:, k, :3]-one["t"], axis=1).max() > 5e-4 for c in clips.values())}
    for name, rows in clips.items():
        ts = o.put(np.linspace(0, raw["clips"][name]["length"], len(rows)).astype("f4")); a = dict(name=name, samplers=[], channels=[])
        def track(k, path, v): a["samplers"].append(dict(input=ts, output=o.put(v.astype("f4")), interpolation="LINEAR")); a["channels"].append(dict(sampler=len(a["samplers"])-1, target=dict(node=k, path=path)))
        for k, one in enumerate(joints):
            q = rows[:, k, 3:].copy()
            for i in range(1, len(q)):
                if q[i]@q[i-1] < 0: q[i] *= -1
            if np.abs(q-np.array(one["r"])).max() > 1e-5: track(k, "rotation", q)
            if k in slides: track(k, "translation", rows[:, k, :3])
        o.j["animations"].append(a)
    for n in o.j["nodes"]:
        if not n.get("children", 1): del n["children"]
    o.save(out); print(Path(out).name, len(joints), "joints", tris, "triangles", len(clips), "clips", Path(out).stat().st_size//1024, "KB")

def from_game(src, out, wanted=None):
    b = Path(src).read_bytes(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20+n]); d = bytearray(b[28+n:]); N = j["nodes"]
    moved = {c["target"]["node"] for a in j["animations"] for c in a["channels"]}; bones = {i for s in j.get("skins", []) for i in s["joints"]}; dropped = 0
    for i, node in enumerate(N):
        if "mesh" in node and not node.get("children") and i not in moved and i not in bones: node.pop("name", None); dropped += 1
    if wanted:
        have = {a["name"]: a for a in j["animations"]}; j["animations"] = [have[w] for w in wanted.split(",")]
    write(out, j, d); print(Path(out).name, len(N)-dropped, "named nodes", len(j["animations"]), "clips", Path(out).stat().st_size//1024, "KB")

if __name__ == "__main__":
    if sys.argv[1:2] == ["data"] and len(sys.argv) == 5: from_data(*sys.argv[2:])
    elif sys.argv[1:2] == ["game"] and len(sys.argv) in (4, 5): from_game(*sys.argv[2:])
    else: sys.exit(__doc__)
