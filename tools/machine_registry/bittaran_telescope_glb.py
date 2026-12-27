#!/usr/bin/env python3
"""ビットタランのGLBに、脚の伸縮（筒の部品と、本編で記録した技の動き）を入れる。
usage: bittaran_telescope_glb.py 元.glb 記録.json 出力.glb [名前の後ろに付ける字]
記録.json は record_bittaran_telescope.gd。後ろに付ける字がなければ同じ名前の動作を置き換え、"_v2" などを付ければ元の動作を残して足す。
モーションスタジオでは、config.json の hide に "^Telescope_" を入れて、筒を関節の一覧から外す。
骨組み・ほかの形・ほかの動作は変えない。頭と背中の動きは元の動作のまま使う。"""
import json, struct, sys
import numpy as np

src, record, out = sys.argv[1:4]; tail = sys.argv[4] if len(sys.argv) > 4 else ""
b = open(src, "rb").read(); n = struct.unpack("<I", b[12:16])[0]; j = json.loads(b[20:20+n]); d = bytearray(b[28+n:]); rec = json.load(open(record, encoding="utf-8")); N = j["nodes"]

def put(a, target=None):
    a = np.asarray(a); kind = {"f": 5126, "i": 5123}[a.dtype.kind]; a = a.astype("<f4" if kind == 5126 else "<u2")
    while len(d) % 4: d.append(0)
    j["bufferViews"].append(dict(buffer=0, byteOffset=len(d), byteLength=a.nbytes, **(dict(target=target) if target else {}))); d.extend(a.tobytes())
    acc = dict(bufferView=len(j["bufferViews"])-1, componentType=kind, count=len(a), type="SCALAR" if a.ndim == 1 else f"VEC{a.shape[1]}")
    if kind == 5126 and (a.ndim == 1 or a.shape[1] == 3): acc.update(min=np.atleast_1d(a.min(0)).tolist(), max=np.atleast_1d(a.max(0)).tolist())
    j["accessors"].append(acc); return len(j["accessors"])-1

moved = {c["target"]["node"] for a in j["animations"] for c in a["channels"]}
name = {}                                                # 関節の名前は、動作が動かす節から引く（部品の名前と重ならない）
for i in moved: name[N[i]["name"]] = i
paint = {m["name"]: i for i, m in enumerate(j["materials"])}; made = {}; links = {}
for tube in rec["tubes"]:
    key = json.dumps(tube["faces"])
    if key not in made:
        prims = []
        for f in tube["faces"]:
            tri = np.array(f["i"], int).reshape(-1, 3)[:, ::-1]   # Godotは時計回りが表、glTFは反時計回りが表
            prims.append(dict(attributes=dict(POSITION=put(np.array(f["v"], float).reshape(-1, 3), 34962), NORMAL=put(np.array(f["n"], float).reshape(-1, 3), 34962),
                **(dict(TEXCOORD_0=put(np.array(f["uv"], float).reshape(-1, 2), 34962)) if f["uv"] else {})), indices=put(tri.reshape(-1), 34963), material=paint[f["material"]]))
        j["meshes"].append(dict(name="Telescope", primitives=prims)); made[key] = len(j["meshes"])-1
    joint, link = name[tube["joint"]], links.get(tube["joint"])
    if link is None:
        rest = np.array(N[name[tube["next"]]]["translation"], float); word = "HockSocket" if "LowerLeg" in tube["joint"] else "AnkleSocket"
        sockets = [k for k in N[joint]["children"] if "mesh" in N[k] and any(word in str(v) for v in [N[k].get("name", ""), json.dumps(N[k].get("extras", {}))])]
        assert len(sockets) == 1, (tube["joint"], sockets)
        N[sockets[0]].setdefault("name", "Telescope_"+tube["joint"]+"_Socket")   # 動く節には、重ならない名前が要る
        N.append(dict(name="Telescope_"+tube["joint"], rotation=tube["rotation"], scale=[0.001]*3, children=[])); N[joint]["children"].append(len(N)-1)   # 縮んでいる間は見えない大きさ
        link = links[tube["joint"]] = dict(holder=len(N)-1, next=tube["next"], rest=rest, axis=rest/np.linalg.norm(rest), socket=sockets[0])
    N.append(dict(name=f"Telescope_{tube['joint']}_{tube['stage']}", mesh=made[key])); N[link["holder"]]["children"].append(len(N)-1); link[tube["stage"]] = len(N)-1

have = {a["name"]: a for a in j["animations"]}; worst = 0.0
for clip, rows in rec["clips"].items():
    base = have[clip]; joints = [k for k in rows[0] if k != "t"]; full = np.array([[r["t"]]+sum((r[k] for k in joints), []) for r in rows], float)
    for k in range(len(joints)):                         # 四元数の符号をそろえる
        q = full[:, 4+7*k:8+7*k]
        for i in range(1, len(q)):
            if q[i]@q[i-1] < 0: q[i] *= -1
    keep = set(range(0, len(full), 2)) | {len(full)-1}   # 毎秒30コマ。速い所だけ60コマを残す
    keep |= {i for i in range(1, len(full)-1, 2) if np.abs((full[i-1]+full[i+1])/2-full[i])[1:].max() > 0.004}
    less = full[sorted(keep)]; back = np.stack([np.interp(full[:, 0], less[:, 0], less[:, c]) for c in range(1, full.shape[1])], 1); worst = max(worst, np.abs(back-full[:, 1:]).max())
    length = max(j["accessors"][s["input"]]["max"][0] for s in base["samplers"])
    time = less[:, 0].copy(); time[0] = 0.0; time[-1] = length; clock = put(time); at = {k: less[:, 1+7*i:8+7*i] for i, k in enumerate(joints)}
    new = dict(name=clip+tail, samplers=[], channels=[], **({"extras": dict(base["extras"])} if "extras" in base else {}))
    def track(node, path, values, step=False):
        new["samplers"].append(dict(input=clock, output=put(values), interpolation="STEP" if step else "LINEAR")); new["channels"].append(dict(sampler=len(new["samplers"])-1, target=dict(node=node, path=path)))
    for c in base["channels"]:                           # 記録していない頭と背中
        if N[c["target"]["node"]]["name"] not in at: new["samplers"].append(base["samplers"][c["sampler"]]); new["channels"].append(dict(sampler=len(new["samplers"])-1, target=c["target"]))
    for k, v in at.items():
        track(name[k], "rotation", v[:, 3:]/np.linalg.norm(v[:, 3:], axis=1)[:, None])
        if k == "Body" or np.ptp(v[:, :3], axis=0).max() > 1e-4: track(name[k], "translation", v[:, :3])
    for k, link in links.items():
        reach = np.clip((at[link["next"]][:, :3]-link["rest"])@link["axis"], 0, None); reach[reach < 1e-3] = 0
        if reach.max() == 0: continue
        up = np.outer(reach, [0, 1, 0]); near = (reach > 0) | (np.append(reach[1:], 0) > 0)
        track(link["socket"], "translation", np.array(N[link["socket"]].get("translation", [0, 0, 0]))+np.outer(reach, link["axis"]))
        track(link["holder"], "scale", np.where(near[:, None], 1.0, 0.001)*np.ones(3), True); track(link["StageA"], "translation", up*0.5); track(link["StageB"], "translation", up)
    if tail: j["animations"].insert(j["animations"].index(base)+1, new)
    else: j["animations"][j["animations"].index(base)] = new
while len(d) % 4: d.append(0)
j["buffers"] = [dict(byteLength=len(d))]; t = json.dumps(j, ensure_ascii=False, separators=(",", ":")).encode(); t += b" "*(-len(t) % 4)
open(out, "wb").write(struct.pack("<4sIIII", b"glTF", 2, 28+len(t)+len(d), len(t), 0x4E4F534A)+t+struct.pack("<II", len(d), 0x4E4942)+bytes(d))
print(rec["game"], "伸び", rec["stretch"], "m / 筒", len(rec["tubes"]), "本（形", len(made), "種）/ 動作", len(j["animations"]), "個 / 間引いた差の最大 %.4f" % worst, "/", (28+len(t)+len(d))//1024, "KB")
