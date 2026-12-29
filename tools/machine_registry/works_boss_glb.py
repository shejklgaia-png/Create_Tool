#!/usr/bin/env python3
"""「ビットタラン 白色工廠」のGLBを作る。骨組みと動作はビットタランのまま、形だけを本編の works_gate の物に替える。
usage: works_boss_glb.py bittaran_r6_telescope.glb 形.json 出力.glb
bittaran_r6_telescope.glb は bittaran_telescope_glb.py（筒の入ったビットタラン）、形.json は dump_works_boss.gd。
本編では、平らな面の色と光を三角形の最後の頂点だけで決めている。GLBでは面ごとに頂点を分けて、同じ見え方にする。
塗りの色と、計算済みの陰は頂点の色に入れる。灯りは色ごとの発光材。
目の絞りと動く映り込みは材質の計算なので、GLBには入らない（本編とポータルだけ）。目は、代わりに同心の3段に塗る。"""
import base64, json, struct, sys
import numpy as np
src, shapes, out = sys.argv[1:4]
b = open(src, "rb").read(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20+n]); old = b[28+n:]; N = j["nodes"]; rows = json.load(open(shapes))
moved = {c["target"]["node"] for a in j["animations"] for c in a["channels"]}; joint = {N[i]["name"]: i for i in moved}
for i, node in enumerate(N):
    if node.get("name") == "R5_Cover": joint["R5_Cover"] = i
d = bytearray(); views = []; accs = []; meshes = []; mats = [dict(name="Paint", pbrMetallicRoughness=dict(metallicFactor=0.0, roughnessFactor=0.8))]; lamp = {}
def blob(raw, target=None):
    while len(d) % 4: d.append(0)
    views.append(dict(buffer=0, byteOffset=len(d), byteLength=len(raw), **(dict(target=target) if target else {}))); d.extend(raw); return len(views)-1
def put(a, kind, target, **more):
    accs.append(dict(bufferView=blob(a.tobytes(), target), componentType=kind, count=len(a), type="SCALAR" if a.ndim == 1 else f"VEC{a.shape[1]}", **more)); return len(accs)-1
kept = {}
def keep(k):                                             # 動作の数値だけを、元のGLBから写す
    if k not in kept:
        a = dict(j["accessors"][k]); v = j["bufferViews"][a["bufferView"]]; size = dict(SCALAR=1, VEC3=3, VEC4=4)[a["type"]]*{5126: 4, 5123: 2, 5125: 4}[a["componentType"]]*a["count"]
        assert "byteStride" not in v; at = v.get("byteOffset", 0)+a.pop("byteOffset", 0); a["bufferView"] = blob(old[at:at+size]); accs.append(a); kept[k] = len(accs)-1
    return kept[k]
for a in j["animations"]:
    for s in a["samplers"]: s["input"] = keep(s["input"]); s["output"] = keep(s["output"])
def turn(q):
    x, y, z, w = q; return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
raw = lambda r, k, t, w: np.frombuffer(base64.b64decode(r[k]), t).reshape(-1, w) if w > 1 else np.frombuffer(base64.b64decode(r[k]), t)
total = 0; used = set()
for i, node in enumerate(N):                              # 元の形を外す。動く節（関節、受け口、筒）は残す
    if "mesh" in node and not node.get("children"): node.pop("mesh")
for r in rows:
    v, nor, col, kind, tri = raw(r, "v", "<f4", 3), raw(r, "n", "<f4", 3), raw(r, "c", "<f4", 4), raw(r, "k", "<f4", 1), raw(r, "i", "<i4", 1).reshape(-1, 3); total += len(tri)
    last = tri[:, 2]; code = np.floor(kind[last]).astype(int); bent = code >= 1024; code = np.where(bent, code-1024, code); code = np.where(code >= 512, code-512, code); lit = code >= 256
    P = v[tri]; F = np.where(bent[:, None, None], nor[tri], nor[last][:, None]); tone = np.where(bent[:, None, None], col[tri][..., :3], col[last][:, None, :3])
    sky = 1-0.62*(1-col[tri][..., 3:]); shadow = np.array([.13, .15, .20]); C = tone*np.where(lit[:, None, None], 1.0, (shadow+(1-shadow)*sky)*(1-sky)+sky)
    host, part = r["joint"].split("__"); tube = part.startswith("Telescope"); name = f"Telescope_{host}_{part[9:]}" if tube else r["joint"]
    at = next((i for i, q in enumerate(N) if q.get("name") == name and (tube or i in moved)), None)
    if at is None:
        N.append(dict(name=name)); at = len(N)-1; N[joint[host]].setdefault("children", []).append(at)
    elif not tube:                                         # 受け口は、脚が伸びると動く。置き場所の分を引いておく
        P = (P-np.array(N[at].get("translation", [0, 0, 0])))@turn(N[at].get("rotation", [0, 0, 0, 1])); F = F@turn(N[at].get("rotation", [0, 0, 0, 1]))
    if part == "Eye":                                      # 目の灯り：細かく割り、中心からの遠さで3段に塗る
        eye = lit; PF, FF, CF = P[eye], F[eye], C[eye]
        for _ in range(3):
            halves = lambda x: np.concatenate([np.stack([x[:, a], (x[:, a]+x[:, (a+1) % 3])/2, (x[:, a]+x[:, (a+2) % 3])/2], 1) for a in range(3)]+[(x+x[:, [1, 2, 0]])/2])
            PF, FF, CF = halves(PF), halves(FF), halves(CF)
        far = np.linalg.norm(PF.mean(1)[:, :2]-(PF[..., :2].reshape(-1, 2).min(0)+PF[..., :2].reshape(-1, 2).max(0))/2, axis=1); far /= np.linalg.norm(PF[..., :2].reshape(-1, 2)-(PF[..., :2].reshape(-1, 2).min(0)+PF[..., :2].reshape(-1, 2).max(0))/2, axis=1).max()
        band = np.array([[.80, .97, 1.0], [.14, .62, 1.0], [.03, .17, .60]])[np.digitize(far, [.34, .66])]
        P, F, C = np.concatenate([P[~eye], PF]), np.concatenate([F[~eye], FF]), np.concatenate([C[~eye], CF]); tone = np.concatenate([tone[~eye], np.repeat(band[:, None], 3, 1)]); lit = np.concatenate([lit[~eye], np.ones(len(PF), bool)])
        print("目の灯り", int(eye.sum()), "->", len(PF), "三角形（表示用に割った分）")
    prims = []; shade = np.round(tone[:, 0], 3)
    for paint in [None]+[tuple(c) for c in np.unique(shade[lit], axis=0)]:
        pick = ~lit if paint is None else lit & (shade == np.array(paint)).all(1)
        if not pick.any(): continue
        if paint is None: m = 0
        else:
            if paint not in lamp: mats.append(dict(name=f"Lamp{len(lamp)}", pbrMetallicRoughness=dict(baseColorFactor=[0, 0, 0, 1], metallicFactor=0.0, roughnessFactor=0.6), emissiveFactor=[float(x) for x in np.clip(paint, 0, 1)])); lamp[paint] = len(mats)-1
            m = lamp[paint]
        f = np.concatenate([P[pick], F[pick], C[pick]], -1)[:, ::-1].reshape(-1, 9)   # Godotは時計回りが表、glTFは反時計回りが表
        q = np.concatenate([np.round(f[:, :3], 5), np.round(f[:, 3:6], 3), np.round(f[:, 6:], 3)], 1); _, first, index = np.unique(q, axis=0, return_index=True, return_inverse=True); u = f[first]
        p = u[:, :3].astype("<f4"); g = (u[:, 3:6]/np.maximum(np.linalg.norm(u[:, 3:6], axis=1), 1e-9)[:, None]).astype("<f4")
        attr = dict(POSITION=put(p, 5126, 34962, min=p.min(0).tolist(), max=p.max(0).tolist()), NORMAL=put(g, 5126, 34962))
        if paint is None: attr["COLOR_0"] = put(np.concatenate([np.round(np.clip(u[:, 6:], 0, 1)*65535), np.full((len(u), 1), 65535)], 1).astype("<u2"), 5123, 34962, normalized=True)
        index = index.reshape(-1); prims.append(dict(attributes=attr, indices=put(index.astype("<u2" if len(u) < 65535 else "<u4"), 5123 if len(u) < 65535 else 5125, 34963), material=m))
    meshes.append(dict(name=r["joint"], primitives=prims)); N[at]["mesh"] = len(meshes)-1; used.add(at)
empty = {i for i, q in enumerate(N) if "mesh" not in q and not q.get("children") and i not in moved and "__" in q.get("name", "")}   # 元の部品だけが付いていた節を外す
order = [i for i in range(len(N)) if i not in empty]; new = {i: k for k, i in enumerate(order)}
for q in N:
    if "children" in q: q["children"] = [new[c] for c in q["children"] if c in new]
    if not q.get("children", 1): del q["children"]
for a in j["animations"]:
    for c in a["channels"]: c["target"]["node"] = new[c["target"]["node"]]
for s in j["scenes"]: s["nodes"] = [new[i] for i in s["nodes"]]
while len(d) % 4: d.append(0)
j.update(nodes=[N[i] for i in order], meshes=meshes, materials=mats, accessors=accs, bufferViews=views, buffers=[dict(byteLength=len(d))])
for k in ("images", "textures", "samplers", "skins", "extensionsUsed", "extensionsRequired", "extensions"): j.pop(k, None)
t = json.dumps(j, ensure_ascii=False, separators=(",", ":")).encode(); t += b" "*(-len(t) % 4)
open(out, "wb").write(struct.pack("<4sIIII", b"glTF", 2, 28+len(t)+len(d), len(t), 0x4E4F534A)+t+struct.pack("<II", len(d), 0x4E4942)+bytes(d))
print("三角形", total, "/ 形", len(meshes), "/ 灯りの色", len(lamp), "/ 節", len(order), "/ 動作", len(j["animations"]), "/", (28+len(t)+len(d))//1024, "KB")
