#!/usr/bin/env python3
"""Put every attack of the game into the player machines of Motion Studio (user request, 2026-12-27).
usage: studio_attacks.py ask STUDIO_ROOT WORK                    write WORK/joints.json for studio_attacks.gd
       studio_attacks.py add STUDIO_ROOT WORK [ID ...]           add (or renew) the recorded attacks in machines/<id>/model.glb
       studio_attacks.py swap STUDIO_ROOT WORK WORD [ID ...]     only the attacks with WORD in the game's name (GHEAVY): the old ones go, the ones in WORK come;
                                                                 every other clip and weapon stays as it is. Record them with KITS=BODY,GREAT CLIPS=GHEAVY
       studio_attacks.py stale STUDIO_ROOT                       list the machines whose attacks were recorded with other tuning values
Between the two, in a copy of the game that carries the studio's values (refresh_tuned.py shows how it is made):
       [KITS=GREAT,LONG] godot --headless --path COPY -s res://machine_registry/studio_attacks.gd -- WORK ID,ID
What an attack added here looks like in the GLB: animation extras {"attack": {"weapon", "set", "game"}}. The motions that were there,
the user's own ones too, are not touched. The weapons are joints named Weapon_…, shrunk to nothing; a clip gives the ones it uses
their size back, and shrinks whatever it does not carry (plain sword, shield, the hands under a claw)."""
import base64, io, json, re, shutil, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image
from make_studio_glb import rot
from refresh_tuned import load, mats, pack, world
from make_studio_glb import write
import tuning_stamp as stamp_
TINY = 0.001; FPS = 60.0; SPIN = np.sin(np.radians(0.5)/2); MOVE = 0.0015      # half a degree, 1.5 mm
KITS = "BODY SWORD LANCE RAPIER GREAT LONG KATANA CLAW TWIN FIST POLE HAMMER PILE OWN VESPA HURT".split()

def table():
    text = (Path(__file__).parent/"studio_attack_table.gd").read_text(encoding="utf-8")
    return json.loads(re.search(r"const SETS := (\{.*\})", text)[1])

def machines(studio):
    for p in sorted(studio.glob("machines/*/config.json")):
        c = json.loads(p.read_text(encoding="utf-8"))
        if c.get("kind") == "player": yield c["parts"], p.parent

def quat(R):
    """rotation matrices -> x y z w, without jumps from frame to frame"""
    m = R.reshape(-1, 3, 3); K = np.empty((len(m), 4, 4))
    K[:, 0] = np.stack([m[:, 0, 0]-m[:, 1, 1]-m[:, 2, 2], m[:, 1, 0]+m[:, 0, 1], m[:, 2, 0]+m[:, 0, 2], m[:, 2, 1]-m[:, 1, 2]], 1)
    K[:, 1] = np.stack([m[:, 1, 0]+m[:, 0, 1], m[:, 1, 1]-m[:, 0, 0]-m[:, 2, 2], m[:, 2, 1]+m[:, 1, 2], m[:, 0, 2]-m[:, 2, 0]], 1)
    K[:, 2] = np.stack([m[:, 2, 0]+m[:, 0, 2], m[:, 2, 1]+m[:, 1, 2], m[:, 2, 2]-m[:, 0, 0]-m[:, 1, 1], m[:, 1, 0]-m[:, 0, 1]], 1)
    K[:, 3] = np.stack([m[:, 2, 1]-m[:, 1, 2], m[:, 0, 2]-m[:, 2, 0], m[:, 1, 0]-m[:, 0, 1], m[:, 0, 0]+m[:, 1, 1]+m[:, 2, 2]], 1)
    q = np.linalg.eigh(K/3)[1][:, :, 3]
    for i in range(len(q)):
        if (q[i]@q[i-1] if i else q[0, 3]) < 0: q[i] *= -1
    return q
inv = np.linalg.inv
def turn(a, b): return np.degrees(np.arccos(np.clip((np.einsum("...ij,...ij->...", a, b)-1)/2, -1, 1)))
def quats(q0, q1, u):
    q = q0+(q1-q0)*u[:, None, None]; return q/np.linalg.norm(q, axis=-1, keepdims=True)

def thin(v, spin, tol):
    """The frames one joint needs so that straight lines between them stay within tol (sine of half the angle, or metres)."""
    n = len(v); keep = {0, n-1}; todo = [(0, n-1)]
    if np.linalg.norm(v-v[0], axis=1).max() < tol/2: return np.array([0])
    while todo:
        a, b = todo.pop()
        if b-a < 2: continue
        f = np.arange(a+1, b); q = v[a]+(v[b]-v[a])*((f-a)/(b-a))[:, None]
        if spin: q /= np.maximum(np.linalg.norm(q, axis=1, keepdims=True), 1e-9); far = np.sqrt(1-np.clip(np.abs((q*v[f]).sum(1)), 0, 1)**2)
        else: far = np.linalg.norm(q-v[f], axis=1)
        if far.max() > tol: k = int(f[far.argmax()]); keep.add(k); todo += [(a, k), (k, b)]
    return np.array(sorted(keep))

class Glb:
    def __init__(s, path): s.path = path; s.j, s.d = load(path); s.N = s.j["nodes"]; s.run = None
    def view(s, raw, target=None):
        while len(s.d) % 4: s.d.append(0)
        s.j["bufferViews"].append(dict(buffer=0, byteOffset=len(s.d), byteLength=len(raw), **(dict(target=target) if target else {}))); s.d.extend(raw); return len(s.j["bufferViews"])-1
    def acc(s, a, target=None, short=False, unsigned=False):
        a = np.asarray(a); kind = {1: "SCALAR"}.get(a.ndim, f"VEC{a.shape[-1]}")
        if short: raw = np.round(np.clip(a, -1, 1)*32767).astype("<i2").tobytes(); extra = dict(componentType=5122, normalized=True)
        elif unsigned: small = a.max() < 65535; raw = a.astype("<u2" if small else "<u4").tobytes(); extra = dict(componentType=5123 if small else 5125)
        else: a = a.astype("<f4"); raw = a.tobytes(); extra = dict(componentType=5126)
        if s.run is not None and target is None:      # the numbers of one clip share one view
            while len(s.d) % 4: s.d.append(0)
            out = dict(bufferView=s.run[0], byteOffset=len(s.d)-s.run[1], count=len(a), type=kind, **extra); s.d.extend(raw)
        else: out = dict(bufferView=s.view(raw, target), count=len(a), type=kind, **extra)
        if not short and not unsigned: out.update(**({} if target is None and a.ndim > 1 else dict(min=np.atleast_1d(a.min(0)).tolist(), max=np.atleast_1d(a.max(0)).tolist())))
        s.j["accessors"].append(out); return len(s.j["accessors"])-1
    def open(s):
        while len(s.d) % 4: s.d.append(0)
        s.j["bufferViews"].append(dict(buffer=0, byteOffset=len(s.d), byteLength=0)); s.run = (len(s.j["bufferViews"])-1, len(s.d)); s.times = {}
    def close(s): s.j["bufferViews"][s.run[0]]["byteLength"] = len(s.d)-s.run[1]; s.run = None
    def when(s, keep):
        if tuple(keep) not in s.times: s.times[tuple(keep)] = s.acc(np.asarray(keep)/FPS)
        return s.times[tuple(keep)]
    def values(s, k):
        a = s.j["accessors"][k]; v = s.j["bufferViews"][a["bufferView"]]; w = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
        kind = {5126: "<f4", 5122: "<i2"}[a["componentType"]]; x = np.frombuffer(bytes(s.d), kind, a["count"]*w, v.get("byteOffset", 0)+a.get("byteOffset", 0)).reshape(-1, w).astype(float)
        return x/32767 if kind == "<i2" else x

def forget(g):
    """Take out what an earlier run added: clips, weapon joints and their meshes. Everything else keeps its place."""
    j = g.j; name = lambda i: g.N[i].get("name"); g.loose = [(c["target"], name(c["target"]["node"])) for a in j["animations"] if not a.get("extras", {}).get("attack") for c in a["channels"] if g.N[c["target"]["node"]].get("extras", {}).get("weapon")]
    j["animations"] = [a for a in j["animations"] if not a.get("extras", {}).get("attack")]
    gone = {i for i, n in enumerate(g.N) if n.get("extras", {}).get("weapon")}
    if not gone: return
    gone |= {c for i in gone for c in g.N[i].get("children", [])}; first = min(gone); assert gone == set(range(first, len(g.N))), "the weapons are not the last joints"
    meshes = min(g.N[i]["mesh"] for i in gone if "mesh" in g.N[i]); used = lambda ms: {p["material"] for m in ms for p in m["primitives"]}
    fresh = used(j["meshes"][meshes:])-used(j["meshes"][:meshes]); j["meshes"] = j["meshes"][:meshes]; del g.N[first:]
    if fresh:
        cut = min(fresh); j["materials"] = j["materials"][:cut]; tex = {m[k]["index"] for m in j["materials"] for m in [m.get("pbrMetallicRoughness", {})] for k in ["baseColorTexture"] if k in m}
        if "textures" in j: j["textures"] = j["textures"][:max(tex, default=-1)+1]; j["images"] = j["images"][:max((t["source"] for t in j["textures"]), default=-1)+1]
        for k in ("textures", "images"):
            if not j.get(k): j.pop(k, None)
    for n in g.N:
        if "children" in n: n["children"] = [c for c in n["children"] if c < first]; n["children"] or n.pop("children")

def dress(g, folder, known, raw):
    """The meshes of one weapon -> {item: mesh index}"""
    def picture(raw):
        if raw not in known:
            im = Image.open(io.BytesIO(raw)).convert("RGBA"); k = min(1, 512/max(im.size)); im = im.resize([max(1, round(v*k)) for v in im.size], Image.BOX) if k < 1 else im
            o = io.BytesIO(); (im if im.getextrema()[3][0] < 255 else im.convert("RGB").quantize(128, dither=Image.Dither.NONE)).save(o, "PNG", optimize=True); j = g.j; j.setdefault("images", []).append(dict(mimeType="image/png", bufferView=g.view(o.getvalue())))
            j.setdefault("samplers", [dict(magFilter=9728, minFilter=9728, wrapS=33071, wrapT=33071)]); j.setdefault("textures", []).append(dict(sampler=0, source=len(j["images"])-1)); known[raw] = len(j["textures"])-1
        return known[raw]
    def material(m):
        key = json.dumps({**m, "texture": base64.b64encode((folder/m["texture"]).read_bytes()).decode() if m["texture"] else ""}, sort_keys=True)
        if key in known: return known[key]
        pbr = dict(baseColorFactor=m["tint"], metallicFactor=0.0, roughnessFactor=0.8); one = dict(pbrMetallicRoughness=pbr, doubleSided=m["both_sides"])
        if m["texture"]:
            pbr["baseColorTexture"] = dict(index=picture((folder/m["texture"]).read_bytes()))
        top = max(m["glow"])
        if top > 0: one["emissiveFactor"] = [v/max(top, 1) for v in m["glow"]]
        if top > 1: one["extensions"] = dict(KHR_materials_emissive_strength=dict(emissiveStrength=top)); g.j["extensionsUsed"] = sorted({*g.j.get("extensionsUsed", []), "KHR_materials_emissive_strength"})
        if m["tint"][3] < 1: one["alphaMode"] = "BLEND"
        g.j["materials"].append(one); known[key] = len(g.j["materials"])-1; return known[key]
    f = lambda s, w: np.frombuffer(base64.b64decode(s), "<f4").reshape(-1, w); out = {}
    for part in raw["parts"]:
        prims = []
        for s in part["surfaces"]:
            idx = np.frombuffer(base64.b64decode(s["index"]), "<i4").reshape(-1, 3)[:, [0, 2, 1]].reshape(-1); m = raw["materials"][s["material"]]
            cols = [f(s["position"], 3), f(s["normal"], 3)]+([f(s["uv"], 2)] if s["uv"] and m["texture"] else [])      # the same corner is stored once
            _, first, where = np.unique(np.round(np.concatenate(cols, 1), 6), axis=0, return_index=True, return_inverse=True); where = where.reshape(-1); cols = [c[first] for c in cols]
            at = dict(POSITION=g.acc(cols[0], 34962), NORMAL=g.acc(cols[1], 34962))
            if len(cols) > 2: at["TEXCOORD_0"] = g.acc(cols[2], 34962)
            prims.append(dict(attributes=at, indices=g.acc(where[idx], 34963, unsigned=True), material=material(m)))
        g.j["meshes"].append(dict(primitives=prims)); out[part["node"]] = len(g.j["meshes"])-1
    return out

def stamped(rows, parts, game, item):
    s = stamp_.stamp(rows, parts["set"], game, item or parts.get("weapon_r", "AMB"), parts.get("weapon_l", "AMB")); return dict(item=item, **(dict(tuning=s) if s else {}))

def stale(studio):
    """-> {ID: weapons whose attacks need a new recording}"""
    rows = stamp_.entries(studio/stamp_.DATA); out = {}
    for p, folder in machines(studio):
        j = load(folder/"model.glb")[0]; all_ = [a["extras"]["attack"] for a in j["animations"] if a.get("extras", {}).get("attack")]; calc = j["asset"].get("extras", {}).get("attacks")
        old = sorted({a["weapon"] for a in all_ if calc != stamp_.calc_now(studio) or stamped(rows, p, a["game"], a["item"]).get("tuning") != a.get("tuning")})
        if old or not all_: out[p["set"]] = old or ["まだ入っていない"]
    return out

def add(studio, work, parts, folder, sets, quiet=False):
    set_id = parts["set"]
    tuned = stamp_.entries(studio/stamp_.DATA)
    path = folder/"model.glb"; g = Glb(path); seat = lambda n: mats(np.array([[*n.get("translation", [0, 0, 0]), *n.get("rotation", [0, 0, 0, 1])]], float))[0]
    listed = {n: i for i, n in enumerate(g.j["asset"].get("extras", {}).pop("order", None) or [a["name"] for a in g.j["animations"]])}; seats = {n["name"]: [seat(g.N[c]) for c in n.get("children", [])] for n in g.N if n.get("extras", {}).get("weapon")}
    forget(g); N = g.N; worn_by_own = {name for _, name in g.loose}
    index = {n["name"]: i for i, n in enumerate(N) if n.get("name")}; above = {c: i for i, n in enumerate(N) for c in n.get("children", [])}
    found = [k for k in KITS if (work/f"{set_id}_{k}/clips.json").is_file()]; info = {k: json.loads((work/f"{set_id}_{k}/clips.json").read_text()) for k in found}
    names = info["BODY"]["joints"]; assert names == [n["name"] for n in N if n.get("name")], f"{path}: the joints changed since the recording"
    at = [index[n] for n in names]; up = [names.index(N[above[i]]["name"]) if i in above and "name" in N[above[i]] else -1 for i in at]
    def rows(kit, clip):
        w = len(names)*7+len(info[kit]["items"])*11
        x = np.fromfile(work/f"{set_id}_{kit}/rows.bin", "<f4", clip["frames"]*w, offset=clip["start"]).reshape(clip["frames"], w).astype(float); k = len(names)*7
        return mats(x[:, :k].reshape(len(x), -1, 7)), x[:, k:].reshape(len(x), -1, 11)
    # How far each joint was moved onto its real hinge when the model was made: the still stand tells.
    still = next(a for a in g.j["animations"] if a["name"] == "ネクサス"); got = {(c["target"]["node"], c["target"]["path"]): g.values(still["samplers"][c["sampler"]]["output"])[0] for c in still["channels"]}
    now = np.array([[np.concatenate([got.get((i, "translation"), N[i].get("translation", [0, 0, 0])), got.get((i, "rotation"), N[i].get("rotation", [0, 0, 0, 1]))]) for i in at]], float)
    order = sorted(range(len(at)), key=lambda k: at[k]); mine = [None]*len(at); local = mats(now)[0]
    def stand(k): mine[k] = local[k] if up[k] < 0 else (mine[up[k]] if mine[up[k]] is not None else stand(up[k]))@local[k]; return mine[k]
    for k in order: stand(k)
    mine = np.array(mine); game = rows("BODY", next(c for c in info["BODY"]["clips"] if c["game"] == "nexus"))[0][0]
    missing = {n for v in info.values() for n in v["missing"]}; off = turn(mine[:, :3, :3], game[:, :3, :3]); off[[names.index(n) for n in missing]] = 0
    assert off.max() < 0.3, f"{path}: the still stand differs by {off.max():.2f} degrees at {names[int(off.argmax())]}"
    root = mine[0, :3, 3]-game[0, :3, 3]; shift = np.einsum("kji,kj->ki", game[:, :3, :3], mine[:, :3, 3]-root-game[:, :3, 3]); shift[np.linalg.norm(shift, axis=1) < 5e-4] = 0
    S = np.tile(np.eye(4), (len(names), 1, 1)); S[:, :3, 3] = shift
    known = {}; made = 0; used = set(); rest_t = np.array([N[i].get("translation", [0, 0, 0]) for i in at], float); notes = []
    base = {}; [base.setdefault(o[1], set()).add(o[0]) for o in info["BODY"]["own"]]; bare = lambda s: re.sub(rf"^(SPLIT_{set_id}_|{set_id}_)", "", s)
    held = {"Sword": "R", "Shield": "L"}
    for kit in found:
        one = info[kit]; clips = [c for c in one["clips"] if c["game"] != "nexus"]; data = [rows(kit, c) for c in clips]; items = len(one["items"])
        W = [d[0]@S for d in data]; joints_of = np.concatenate(W); groups = []
        if items:
            I = np.concatenate([d[1] for d in data]); seen = I[..., 10] > .5; T = mats(I[..., :7]); size = I[..., 7:10]
            hands = [k for k, n in enumerate(names) if re.fullmatch(r"(Hand|Forearm)_[LR]|Waist", n)]; raw = json.loads((work/f"{set_id}_{kit}/raw.json").read_text()); meshes = dress(g, work/f"{set_id}_{kit}", known, {**raw, "parts": [p for p in raw["parts"] if seen[:, p["node"]].any()]})
            for k in range(items):
                if not seen[:, k].any() or k not in meshes: continue
                on = seen[:, k]; best = None
                for h in hands:
                    rel = inv(joints_of[:, h])@T[:, k]; mid = np.median(rel[on][:, :3, 3], 0); ref = int(np.flatnonzero(on)[np.linalg.norm(rel[on][:, :3, 3]-mid, axis=1).argmin()])
                    slip = np.linalg.norm(rel[on][:, :3, 3]-mid, axis=1).mean()+np.radians(turn(rel[on][:, :3, :3], np.broadcast_to(rel[ref, :3, :3], rel[on][:, :3, :3].shape))).mean()*.3
                    if best is None or slip < best[0]-1e-4: best = (slip, h, rel, ref)
                _, h, rel, ref = best; step = rel@inv(rel[ref]); grown = size[:, k]/size[ref, k]
                same = next((q for q in groups if q["h"] == h and (q["on"] == on).all() and np.abs(q["step"][on]-step[on]).max() < 1e-3), None)
                if same is None: same = dict(h=h, on=on, step=step, grown=grown, parts=[]); groups.append(same)
                same["parts"].append((meshes[k], rel[ref], size[ref, k]))
            per = {}
            for q in groups:
                side = names[q["h"]][-2:] if kit in ("CLAW", "TWIN", "FIST") else ""; per[side] = per.get(side, 0)+1; many = sum(names[x["h"]][-2:] == side for x in groups) if side else len(groups)
                nth = f"_{per[side]}" if many > 1 else ""; q["node"] = len(N); sat = seats.get(f"Weapon_{kit}{nth}{side}", []) if f"Weapon_{kit}{nth}{side}" in worn_by_own else []
                if sat and len(sat) == len(q["parts"]):      # a motion the user finished moves this joint: the weapon stays where it sat in it
                    turned = q["parts"][0][1]@inv(sat[0]); q["step"] = q["step"]@turned; q["parts"] = [(m, inv(turned)@p, z) for m, p, z in q["parts"]]
                label = one["title"]+(f" {per[side]}" if many > 1 else "")
                N.append(dict(name=f"Weapon_{kit}{nth}{side}", scale=[TINY]*3, children=[], extras=dict(weapon=kit, label_ja=label))); N[at[q["h"]]].setdefault("children", []).append(q["node"])
                for mesh, place, scale in q["parts"]:
                    r = quat(place[None, :3, :3])[0]; N[q["node"]]["children"].append(len(N)); N.append(dict(mesh=mesh, translation=place[:3, 3].tolist(), rotation=r.tolist(), scale=scale.tolist()))
        # What this weapon puts away: every mesh of a joint that is not worn with it.
        worn = {}; [worn.setdefault(o[1], set()).add(o[0]) for o in one["own"]]; away = []
        if one["item"]:
            for where, what in base.items():
                if bare(where) in index and bare(where) not in held and what-worn.get(where, set()):
                    if worn.get(where): notes.append(f"{kit}: {where} loses {what-worn[where]}"); continue
                    away += [c for c in N[index[bare(where)]].get("children", []) if "mesh" in N[c] and not N[c].get("name")]
            fresh = {(a, b) for a, s in worn.items() for b in s}-{(a, b) for a, s in base.items() for b in s}
            if fresh: notes.append(f"{kit}: also wears {sorted(fresh)}")
            if "Shield" in index and "Shield" not in {bare(w) for w in worn}: away.append(index["Shield"])
            if "Sword" in index and kit not in ("OWN", "HURT"): away.append(index["Sword"])
        start = 0
        for c, w in zip(clips, W):
            n = len(w); word = sets.get(c["set"], c["set"]); label = " ".join([one["title"], *([word] if word and word not in c["name"] and word != one["title"] and c["game"] not in ("Guard", "Bash") else []), c["name"]]); span = slice(start, start+n); start += n
            if kit in ("SWORD", "LANCE", "RAPIER") and any(a["name"] == c["name"] for a in g.j["animations"]) and one["item"] == json.loads((work/"joints.json").read_text())[set_id]["r"]: continue      # its own three strikes are there already
            L = np.stack([w[:, k] if p < 0 else inv(w[:, p])@w[:, k] for k, p in enumerate(up)], 1); nodes = list(at); L = [L[:, k] for k in range(len(at)) ]
            for q in groups: nodes.append(q["node"]); L.append(q["step"][span])
            rest = np.concatenate([rest_t, np.zeros((len(groups), 3))]); P = np.stack([x[:, :3, 3] for x in L], 1); Q = np.stack([quat(x[:, :3, :3]) for x in L], 1); rest_q = np.array([N[i].get("rotation", [0, 0, 0, 1]) for i in nodes], float)
            for gi, q in enumerate(groups):      # a hidden weapon does not matter: it stays where it was last seen
                on = q["on"][span]; k = len(at)+gi
                if not on.all() and on.any():
                    pick = np.array([f if on[f] else np.flatnonzero(on)[np.abs(np.flatnonzero(on)-f).argmin()] for f in range(n)]); P[:, k] = P[pick, k]; Q[:, k] = Q[pick, k]
                elif not on.any(): P[:, k] = 0; Q[:, k] = [0, 0, 0, 1]
            absent = [names.index(m) for m in one["missing"]]
            put_away = {names.index(n) for n in ("Sword", "Shield") if n in index and index[n] in away}; g.open()
            a = dict(name=label, samplers=[], channels=[], extras=dict(attack=dict(weapon=one["title"], set=word, game=c["game"], **stamped(tuned, parts, c["game"], one["item"]))))
            def track(node, path_, inp, out, how="LINEAR"): a["samplers"].append(dict(input=inp, output=out, interpolation=how)); a["channels"].append(dict(sampler=len(a["samplers"])-1, target=dict(node=node, path=path_)))
            for k in range(len(nodes)):
                if k in absent or k in put_away or k >= len(at) and not groups[k-len(at)]["on"][span].any(): continue
                if np.sqrt(1-np.clip(np.abs((Q[:, k]*rest_q[k]).sum(1)), 0, 1)**2).max() > SPIN/4: keep = thin(Q[:, k], True, SPIN); track(nodes[k], "rotation", g.when(keep), g.acc(Q[keep, k], short=True))
                if k == 0 or np.linalg.norm(P[:, k]-rest[k], axis=1).max() > MOVE: keep = thin(P[:, k], False, MOVE/2 if k == 0 else MOVE); track(nodes[k], "translation", g.when(keep), g.acc(P[keep, k]))
            zero = g.when([0, n-1]); flat = {}
            def size_(v):
                if v not in flat: flat[v] = g.acc(np.full((2, 3), v))
                return flat[v]
            for q in groups:
                on = q["on"][span]; edge = np.flatnonzero(np.diff(on.astype(int)))+1
                if not on.any(): continue
                if not len(edge): track(q["node"], "scale", zero, size_(1.0))
                else: f = np.array([0, *edge]); track(q["node"], "scale", g.when(f), g.acc(np.where(on[f], 1., TINY)[:, None].repeat(3, 1)), "STEP")
            for node in sorted(set(away)):
                s = np.array(N[node].get("scale", [1, 1, 1]), float); track(node, "scale", zero, size_(TINY) if (s == 1).all() else g.acc(np.stack([s*TINY]*2)))
            g.close(); assert label not in used and not any(x["name"] == label for x in g.j["animations"]), label
            g.j["animations"].append(a); used.add(label); made += 1
    where = {n["name"]: i for i, n in enumerate(N) if n.get("name")}
    for target, name in g.loose: assert name in where, f"{path}: a finished motion of the user holds {name}, which is gone"; target["node"] = where[name]
    spot, last = {}, len(listed)      # the list of the app keeps its order; a weapon that is new goes behind the one before it in KITS
    for k, a in enumerate(g.j["animations"]):
        spot[a["name"]] = (listed.get(a["name"], last), k); last = spot[a["name"]][0] if a.get("extras", {}).get("attack") else last
    g.j["animations"].sort(key=lambda a: spot[a["name"]])
    g.j["asset"].setdefault("extras", {})["attacks"] = stamp_.calc_now(studio)      # how the values became these poses
    for n in N:
        if n.get("children") == []: del n["children"]
    if not quiet: carried(work, parts, folder)
    before = path.stat().st_size; write(path, *pack(g.j, g.d)); quiet or print(f"{set_id} {folder.name}: {made} attacks, {before//1024} -> {path.stat().st_size//1024} KB, missing {sorted(missing)}", *notes, sep="\n  " if notes else " ")

def pose(g, name, times):
    """-> function: joint number -> its place in the machine at every one of the times, and the tracks of that clip"""
    a = next(x for x in g.j["animations"] if x["name"] == name); got = {}; up = {c: i for i, n in enumerate(g.N) for c in n.get("children", [])}; W = {}
    for c in a["channels"]:
        s = a["samplers"][c["sampler"]]; t = g.values(s["input"])[:, 0]; v = g.values(s["output"]); k = np.clip(np.searchsorted(t, times, "right")-1, 0, len(t)-1); n = np.minimum(k+1, len(t)-1)
        u = np.where(n > k, (times-t[k])/np.maximum(t[n]-t[k], 1e-9), 0).clip(0, 1)[:, None]*(s.get("interpolation") != "STEP"); x, y = v[k], v[n]
        if c["target"]["path"] == "rotation": y = np.where((x*y).sum(1, keepdims=True) < 0, -y, y)
        x = x+(y-x)*u; got[c["target"]["node"], c["target"]["path"]] = x/np.linalg.norm(x, axis=1, keepdims=True) if c["target"]["path"] == "rotation" else x
    def at(i):
        if i not in W:
            m = mats(np.concatenate([got[i, p] if (i, p) in got else np.tile(np.array(g.N[i].get(p, rest), float), (len(times), 1)) for p, rest in (("translation", [0, 0, 0]), ("rotation", [0, 0, 0, 1]))], 1))
            W[i] = at(up[i])@m if i in up else m
        return W[i]
    return at, got, a

def carried(work, parts, folder):
    """How far the game carries the machine meanwhile goes to config.json, next to the other clips."""
    p = folder/"config.json"; t = p.read_text(encoding="utf-8"); told = [(f'{json.loads((d/"clips.json").read_text())["title"]} {c["name"]}', c["travel"]) for d in work.glob(f'{parts["set"]}_*') for c in json.loads((d/"clips.json").read_text())["clips"] if c.get("travel")]
    for name, rows in told:
        row = f'  "{name}": '+json.dumps([[round(v, 4)+0 for v in r] for r in rows], separators=(",", ":")); t, n = re.subn(rf'  "{re.escape(name)}": \[\[.*?\]\]', lambda _: row, t)
        if not n: a = t.index('"travel"'); e = t.index("\n }", a); t = t[:e]+",\n"+row+t[e:]
    if told: json.loads(t); p.write_text(t, encoding="utf-8")

def swap(studio, work, parts, folder, word, sets):
    """Take the clips from a copy to which add() gave nothing but the new recording."""
    path = folder/"model.glb"; g = Glb(path)
    with tempfile.TemporaryDirectory() as tmp:
        bare = Glb(path); bare.j["animations"] = [a for a in bare.j["animations"] if a.get("extras", {}).get("attack") or not any(bare.N[c["target"]["node"]].get("extras", {}).get("weapon") for c in a["channels"])]      # a motion the user finished holds a weapon this copy may not have
        write(Path(tmp)/"model.glb", *pack(bare.j, bare.d)); add(studio, work, parts, Path(tmp), sets, quiet=True); f = Glb(Path(tmp)/"model.glb")
    mine = lambda a: bool(re.search(word, a.get("extras", {}).get("attack", {}).get("game", ""))); index = {n["name"]: i for i, n in enumerate(g.N) if n.get("name")}; seat = lambda G, i: mats(np.array([[*G.N[c].get("translation", [0, 0, 0]), *G.N[c].get("rotation", [0, 0, 0, 1])] for c in G.N[i]["children"][:1]], float))[0]
    clips = g.j["animations"]; first = next((k for k, a in enumerate(clips) if mine(a)), max((k+1 for k, a in enumerate(clips) if a.get("extras", {}).get("attack")), default=len(clips))); gone = [a["name"] for a in clips if mine(a)]; fresh = []
    listed = [c["game"] for p in work.glob(f'{parts["set"]}_*/clips.json') for c in json.loads(p.read_text())["clips"]]
    for a in sorted((a for a in f.j["animations"] if mine(a)), key=lambda a: listed.index(a["extras"]["attack"]["game"])):
        b = dict(name=a["name"], samplers=[], channels=[], extras=a["extras"]); g.open(); last = max(f.values(s["input"])[-1, 0] for s in a["samplers"]); times = np.arange(round(last*FPS)+1)/FPS; at, got, _ = pose(f, a["name"], times)
        def track(node, path_, inp, out, how="LINEAR"): b["samplers"].append(dict(input=inp, output=out, interpolation=how)); b["channels"].append(dict(sampler=len(b["samplers"])-1, target=dict(node=node, path=path_)))
        for c in a["channels"]:
            i = c["target"]["node"]; what = c["target"]["path"]; s = a["samplers"][c["sampler"]]; name = f.N[i]["name"]; assert name in index, f"{path}: no joint {name}"
            if f.N[i].get("extras", {}).get("weapon") and what != "scale": continue
            track(index[name], what, g.when(np.round(f.values(s["input"])[:, 0]*FPS, 3)), g.acc(f.values(s["output"]), short=what == "rotation"), s.get("interpolation", "LINEAR"))
        for i in {c["target"]["node"] for c in a["channels"] if f.N[c["target"]["node"]].get("extras", {}).get("weapon")}:      # the weapon may sit in its joint a little differently, or in the other hand
            k = index[f.N[i]["name"]]; up = next(n for n in range(len(g.N)) if k in g.N[n].get("children", [])); over = next(n for n in range(len(f.N)) if f.N[n].get("name") == g.N[up]["name"])
            J = inv(at(over))@at(i)@seat(f, i)@inv(seat(g, k)); Q = quat(J[:, :3, :3]); P = J[:, :3, 3]; keep = thin(Q, True, SPIN); track(k, "rotation", g.when(keep), g.acc(Q[keep], short=True)); keep = thin(P, False, MOVE); track(k, "translation", g.when(keep), g.acc(P[keep]))
        g.close(); fresh.append(b)
    keep = [a for a in clips if not mine(a)]; at_ = sum(1 for a in clips[:first] if not mine(a)); g.j["animations"] = keep[:at_]+fresh+keep[at_:]
    carried(work, parts, folder)
    before = path.stat().st_size; write(path, *pack(g.j, g.d)); print(f"{parts['set']} {folder.name}: {len(gone)} -> {len(fresh)} attacks, {before//1024} -> {path.stat().st_size//1024} KB")

def main(mode, studio, work=None, *only):
    studio = Path(studio)
    if mode == "stale":
        old = stale(studio); [print("攻撃の記録が古い:", i, *w) for i, w in old.items()]; sys.exit(bool(old))
    work = Path(work); work.mkdir(parents=True, exist_ok=True); all_ = list(machines(studio))
    if mode == "ask":
        ask = {p["set"]: dict(joints=[n["name"] for n in load(f/"model.glb")[0]["nodes"] if n.get("name") and not n.get("extras", {}).get("weapon")], r=p.get("weapon_r", "AMB"), l=p.get("weapon_l", "AMB")) for p, f in all_}
        (work/"joints.json").write_text(json.dumps(ask, ensure_ascii=False), encoding="utf-8"); print(len(ask), "machines"); return
    if mode == "swap":
        for p, f in all_:
            if (not only[1:] or p["set"] in only[1:]) and (work/f'{p["set"]}_BODY').is_dir(): swap(studio, work, p, f, only[0], table())
        return
    for p, f in all_:
        if (only and p["set"] in only) or (not only and (work/f'{p["set"]}_BODY').is_dir()): add(studio, work, p, f, table())

if __name__ == "__main__":
    if len(sys.argv) < 3 or sys.argv[1] not in ("ask", "add", "swap", "stale") or sys.argv[1] != "stale" and len(sys.argv) < 4: sys.exit(__doc__)
    main(*sys.argv[1:])
