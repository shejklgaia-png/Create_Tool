#!/usr/bin/env python3
"""Bring the recordings of the machine lists up to the tuning that arrived in Motion Studio (user rule, 2026-12-26).
usage: refresh_tuned.py GAME_ROOT STUDIO_ROOT GODOT WORK [ID ...]     no ID: every machine and weapon that is out of date
       refresh_tuned.py --since GAME_COMMIT GAME_ROOT STUDIO_ROOT GODOT WORK
                                                                     the game's own scripts changed the moves: compare every machine and weapon with the game at that commit
       refresh_tuned.py --check STUDIO_ROOT                          only list what is out of date; exit 1 if anything is
A recording is out of date when its values changed, or when the calculation behind them did (sera_part_tuning.gd, patch.py).
In that second case every machine is played with the old and the new calculation, and only the clips that move differently
are recorded again. The old one comes from the history of STUDIO_ROOT.
Rewrites in place, nothing is committed:
  Motion Studio  machines/<id>/model.glb   only the stale clips; model, joints, other clips and the user's own motions stay
                 machines/<id>/config.json the distance those clips travel
  portal         packs/<ID>-rN.pck, docs/machines.json, docs/index.html
WORK must not exist. The game folder is only read: the recording runs in a copy that carries the studio's values."""
import json, os, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
import tuning_stamp as T
from make_studio_glb import rot, write
here = Path(__file__).resolve().parent; docs = here.parents[1]/"docs"

def load(path):
    b = Path(path).read_bytes(); n = int.from_bytes(b[12:16], "little"); return json.loads(b[20:20+n]), bytearray(b[28+n:])

def hands(studio, folder):
    worn = json.loads((studio/"machines"/folder/"config.json").read_text(encoding="utf-8")).get("parts", {})
    return worn.get("weapon_r", "AMB"), worn.get("weapon_l", "AMB")

def stale(studio):
    """-> ({ID: [studio clips]}, {ID: [portal clips]}), {ID: studio folder}"""
    rows = T.entries(studio/T.DATA); book = json.loads((docs/"machines.json").read_text(encoding="utf-8")); old, packs, folders = {}, {}, {}
    for m in book["machines"]:
        if m["kind"] != "player" or m["state"] != "done": continue
        want = T.stamps(rows, m["id"], T.player(m["id"]))
        changed = set(differs(want, m.get("pack", {}).get("tuning", {})))
        if m.get("high"):
            changed.update(differs(want, m["high"].get("pack", {}).get("tuning", {})))
        packs[m["id"]] = sorted(changed)
        folder = (m.get("studio") or {}).get("machine")
        if not folder or not (studio/"machines"/folder/"model.glb").is_file(): continue
        folders[m["id"]] = folder; hand = hands(studio, folder)
        have = {a["name"]: a.get("extras", {}).get("tuning", "") for a in load(studio/"machines"/folder/"model.glb")[0]["animations"] if a["name"] in T.STUDIO}
        old[m["id"]] = differs({n: T.stamp(rows, m["id"], T.STUDIO[n], *hand) for n in have}, have)
    return {k: v for k, v in old.items() if v}, {k: v for k, v in packs.items() if v}, folders

def stale_weapons(studio, game):
    rows = T.entries(studio/T.DATA); catalog = (game/"scripts/sera_prototype_catalog.gd").read_text(encoding="utf-8"); out = {}
    for m in json.loads((docs/"machines.json").read_text(encoding="utf-8"))["weapons"]:
        item = re.search(rf'"{m["id"]}": \{{.*?"rig_set": "(\w+)"', catalog, re.S)
        if item and m.get("pack"): out[m["id"]] = differs(T.stamps(rows, "WHT", T.weapon_clips(m["kind"], item[1]), *((item[1], "AMB") if m["kind"] == "weapon_r" else ("AMB", item[1]))), m["pack"].get("tuning", {}))
    return {k: v for k, v in out.items() if v}

def calc_changed(studio): return json.loads((docs/"machines.json").read_text(encoding="utf-8")).get("tuning_calc") != T.calc_now(studio)

def calc_before(studio):
    """The calculation the recordings were made with -> [sera_part_tuning.gd, patch.py]"""
    want = json.loads((docs/"machines.json").read_text(encoding="utf-8")).get("tuning_calc"); git = lambda *a: subprocess.run(["git", "-C", str(studio), *a], stdout=subprocess.PIPE, check=True).stdout
    for commit in git("log", "--format=%H", "HEAD", "--", T.CODE, T.PATCH).decode().split()+git("rev-list", "--max-parents=0", "HEAD").decode().split():
        found = [git("show", f"{commit}:{p}") for p in (T.CODE, T.PATCH)]
        if T.calc(*found) == want: return found
    sys.exit(f"記録した時の計算({want})がモーションスタジオの履歴にない。git fetch --unshallow をしてから、やり直す")

def moved_clips(before, after):
    """Clips that visibly move differently: 1 mm or half a degree anywhere. The same calculation never repeats a WAIT loop to the last digit,
    and may cut it at another period, so a standing loop is compared over the frames both have."""
    (a, b), out = (json.loads(p.read_text()) for p in (before, after)), []
    if a["nodes"] != b["nodes"] or a["clips"].keys() != b["clips"].keys(): return sorted(b["clips"])
    for name, x in a["clips"].items():
        y = b["clips"][name]; p, q = (np.array(c["rows"], float) for c in (x, y)); n = min(len(p), len(q)); p, q = (r[:n].reshape(n, -1, 7) for r in (p, q))
        far = np.linalg.norm(p[..., :3]-q[..., :3], axis=-1).max(); turn = 2*np.minimum(np.linalg.norm(p[..., 3:]-q[..., 3:], axis=-1), np.linalg.norm(p[..., 3:]+q[..., 3:], axis=-1)).max()
        if far > .001 or np.degrees(turn) > .5 or (name not in ("wait", "nexus") and abs(x["length"]-y["length"]) > .02): out.append(name)
    return sorted(out)

def differs(want, have): return sorted(k for k in {*want, *have} if want.get(k, "") != have.get(k, ""))

def mats(rows):
    m = np.zeros(rows.shape[:-1]+(4, 4)); m[..., 3, 3] = 1; m[..., :3, :3] = rot(rows[..., 3:]); m[..., :3, 3] = rows[..., :3]; return m
def world(local, parents):
    out = []
    for k, p in enumerate(parents): out.append(local[:, k] if p < 0 else out[p]@local[:, k])
    return np.stack(out, 1)

def splice(path, raw, clips, stamps, prefix):
    """Replace the named clips. The joints of the studio model were moved onto their real hinges when it was made;
    the still NEXUS stand, which no tuning touches, tells by how much."""
    j, d = load(path); N = j["nodes"]; joints = raw["joints"]; parents = [x["parent"] for x in joints]
    index = {n["name"]: i for i, n in enumerate(N) if n.get("name") and not n.get("extras", {}).get("weapon")}; above = {c: i for i, n in enumerate(N) for c in n.get("children", [])}
    at = [index.get(x["name"], index.get(prefix+x["name"])) for x in joints]
    assert None not in at and len(at) == len(index), f"{path}: the joints changed, make the whole model again"
    assert all(above.get(i) == (at[p] if p >= 0 else None) for i, p in zip(at, parents)), f"{path}: the joint tree changed"
    def read(k):
        a = j["accessors"][k]; v = j["bufferViews"][a["bufferView"]]; w = {"SCALAR": 1, "VEC3": 3, "VEC4": 4}[a["type"]]
        return np.frombuffer(bytes(d), "<f4", a["count"]*w, v.get("byteOffset", 0)+a.get("byteOffset", 0)).reshape(-1, w).astype(float)
    def now(name):
        a = next(x for x in j["animations"] if x["name"] == name); got = {(c["target"]["node"], c["target"]["path"]): read(a["samplers"][c["sampler"]]["output"]) for c in a["channels"]}
        n = max(len(v) for v in got.values()); full = lambda v: v if len(v) == n else np.tile(v[:1], (n, 1))
        return np.stack([np.concatenate([full(got.get((i, "translation"), np.array([N[i].get("translation", [0, 0, 0])], float))), full(got.get((i, "rotation"), np.array([N[i].get("rotation", [0, 0, 0, 1])], float)))], 1) for i in at], 1)
    game = lambda name: np.array(raw["clips"][name]["rows"], float)
    a, b = world(mats(now("ネクサス")[:1]), parents)[0], world(mats(game("ネクサス")[:1]), parents)[0]
    turned = np.degrees(np.arccos(np.clip((np.einsum("kij,kij->k", a[:, :3, :3], b[:, :3, :3])-1)/2, -1, 1))).max()
    assert turned < 0.1, f"{path}: the still stand differs by {turned:.2f} degrees, make the whole model again"
    a[:, :3, 3] -= a[0, :3, 3]; b[:, :3, 3] -= b[0, :3, 3]      # where the hips stood does not matter
    shift = np.einsum("kji,kj->ki", b[:, :3, :3], a[:, :3, 3]-b[:, :3, 3]); shift[np.linalg.norm(shift, axis=1) < 5e-4] = 0
    slides = {c["target"]["node"] for x in j["animations"] if x["name"] in T.STUDIO for c in x["channels"] if c["target"]["path"] == "translation"}
    def put(v):
        v = np.asarray(v, "<f4")
        while len(d) % 4: d.append(0)
        j["bufferViews"].append(dict(buffer=0, byteOffset=len(d), byteLength=v.nbytes)); d.extend(v.tobytes())
        acc = dict(bufferView=len(j["bufferViews"])-1, componentType=5126, count=len(v), type="SCALAR" if v.ndim == 1 else f"VEC{v.shape[1]}")
        if v.ndim == 1 or v.shape[1] == 3: acc.update(min=np.atleast_1d(v.min(0)).tolist(), max=np.atleast_1d(v.max(0)).tolist())
        j["accessors"].append(acc); return len(j["accessors"])-1
    for name in clips:
        rows = game(name.replace("突き", "斬撃")).copy(); length = raw["clips"][name.replace("突き", "斬撃")]["length"]
        rows[..., :3] += np.einsum("fkij,kj->fki", rot(rows[..., 3:]), shift)
        for k, p in enumerate(parents):
            if p >= 0: rows[:, k, :3] -= shift[p]
        ts = put(np.linspace(0, length, len(rows))); old = next(x for x in j["animations"] if x["name"] == name); channels, samplers = [], []
        def track(i, path_, v): samplers.append(dict(input=ts, output=put(v), interpolation="LINEAR")); channels.append(dict(sampler=len(samplers)-1, target=dict(node=i, path=path_)))
        for k, i in enumerate(at):
            q = rows[:, k, 3:].copy()
            for f in range(1, len(q)):
                if q[f]@q[f-1] < 0: q[f] *= -1
            if np.abs(q-np.array(N[i].get("rotation", [0, 0, 0, 1]))).max() > 1e-5: track(i, "rotation", q)
            if i in slides or np.linalg.norm(rows[:, k, :3]-np.array(N[i].get("translation", [0, 0, 0])), axis=1).max() > 5e-4: track(i, "translation", rows[:, k, :3])
        extras = {k: v for k, v in old.get("extras", {}).items() if k != "tuning"}
        if stamps.get(name): extras["tuning"] = stamps[name]
        old.update(samplers=samplers, channels=channels, extras=extras)
        if not extras: del old["extras"]
        print(f"  {name} {length:.3f}s")
    write(path, *pack(j, d))

def pack(j, d):
    """Drop the numbers no clip or mesh uses any more, so the file does not grow with every refresh."""
    spots = [(p["attributes"], k) for m in j.get("meshes", []) for p in m["primitives"] for k in p["attributes"]]+[(p, "indices") for m in j.get("meshes", []) for p in m["primitives"] if "indices" in p]
    assert not any("targets" in p for m in j.get("meshes", []) for p in m["primitives"]), "morph targets are not handled"
    spots += [(s, k) for a in j["animations"] for s in a["samplers"] for k in ("input", "output")]+[(s, "inverseBindMatrices") for s in j.get("skins", []) if "inverseBindMatrices" in s]
    kept = sorted({o[k] for o, k in spots}); new = {a: i for i, a in enumerate(kept)}
    for o, k in spots: o[k] = new[o[k]]
    j["accessors"] = [j["accessors"][a] for a in kept]; spots = [(a, "bufferView") for a in j["accessors"]]+[(i, "bufferView") for i in j.get("images", []) if "bufferView" in i]
    kept = sorted({o[k] for o, k in spots}); new = {v: i for i, v in enumerate(kept)}; out = bytearray(); views = []
    for o, k in spots: o[k] = new[o[k]]
    for v in kept:
        one = dict(j["bufferViews"][v]); a = one.get("byteOffset", 0)
        while len(out) % 4: out.append(0)
        one["byteOffset"] = len(out); out += d[a:a+one["byteLength"]]; views.append(one)
    j["bufferViews"] = views; return j, out

def travel(path, machine, clips):
    # Use the displacement measured with the actual loadout, including weight and directional effects.
    tracks = {c["id"]: c["travel"] for c in machine["clips"] if c.get("travel")}
    t = path.read_text(encoding="utf-8"); start = t.index('"travel"')
    for name in clips:
        if T.STUDIO[name] not in tracks: continue
        s, left, _, ahead, _ = tracks[T.STUDIO[name]][-1]; num = r"-?[\d.]+"; row = r"\[\s*"+r"\s*,\s*".join([num]*5)+r"\s*\]"
        found = re.compile(rf'"{re.escape(name)}"\s*:\s*\[\s*{row}\s*,\s*({row})\s*\]').search(t, start); assert found, f"{path}: travel of {name}"
        values = iter([f"{round(s, 4):g}", str(round(left, 3)), "0", str(round(ahead, 3)), "0"])
        t = t[:found.start(1)]+re.sub(num, lambda _: next(values), found[1])+t[found.end(1):]
    json.loads(t); path.write_text(t, encoding="utf-8")

def main(game, studio, godot, work, only, since=None):
    old, packs, folders = stale(studio); arms = stale_weapons(studio, game); packs.update(arms); moved = bool(since) or calc_changed(studio)
    if moved and only: sys.exit("動きの計算が変わっている。ID を付けずに、全部を比べる")
    if not moved and not [i for i in {**old, **packs} if not only or i in only]: print("記録はどれも最新"); return
    work.mkdir(parents=True); copy = work/"game"; log = work/"log"; log.mkdir(); (work/"packs").mkdir()
    def run(name, *args, **env):
        with open(log/f"{name}.log", "w") as f: done = subprocess.run([str(a) for a in args], stdout=f, stderr=subprocess.STDOUT, env={**os.environ, **env})
        text = (log/f"{name}.log").read_text(errors="replace"); assert done.returncode == 0 and not re.search(r"SCRIPT ERROR|Parse Error", text), f"{log/name}.log"
        return text
    def prepare(to, code, patch, commit="HEAD"):
        to.mkdir(); subprocess.run(["bash", "-c", 'set -o pipefail; git -C "$1" archive "$3" | tar -x -C "$2"', "_", str(game), str(to), commit], check=True)
        (to/"assets/sera_part_tuning_data.gd").write_bytes((studio/T.DATA).read_bytes()); (to/"scripts/sera_part_tuning.gd").write_bytes(code)
        (work/f"patch-{to.name}.py").write_bytes(patch); run(f"patch-{to.name}", sys.executable, work/f"patch-{to.name}.py", to); (to/"machine_registry").mkdir()
        for f in here.glob("*.gd"): (to/"machine_registry"/f.name).write_bytes(f.read_bytes())
        load_all = [godot, "--headless", "--editor", "--path", to, "--import", "--quit"]
        try: run(f"import-{to.name}", *load_all)
        except AssertionError: run(f"import-{to.name}", *load_all)      # the editor sometimes fails while closing, after everything is imported
    ready = [(copy, (studio/T.CODE).read_bytes(), (studio/T.PATCH).read_bytes())]+([(work/"before", *calc_before(studio), since or "HEAD")] if moved else [])
    with ThreadPoolExecutor(2) as pool: list(pool.map(lambda job: prepare(*job), ready))
    if moved:
        book = json.loads((docs/"machines.json").read_text(encoding="utf-8")); weapons = [m["id"] for m in book["weapons"] if m.get("pack", {}).get("tuning") or since and m.get("pack")]      # the values only shape some weapons, the game's own scripts all of them
        def play(job): i, to = job; run(f"moves-{to.name}-{i}", godot, "--headless", "--fixed-fps", "60", "--path", to, "-s", f"res://machine_registry/bake_{'weapon' if i in weapons else 'player'}.gd", "--", work/f"moves-{to.name}", i, MOVES_ONLY="1")
        ids = [m["id"] for m in book["machines"] if m["kind"] == "player" and m["state"] == "done" and m.get("pack")]+weapons; print("動きの計算が変わったので、前と後を比べる", len(ids), "件")
        with ThreadPoolExecutor(4) as pool: list(pool.map(play, [(i, to) for i in ids for to in (work/"before", copy)]))
        for i in ids:
            clips = moved_clips(work/"moves-before"/i/"moves.json", work/"moves-game"/i/"moves.json")
            if clips: print(" ", i, *clips); packs[i] = sorted({*packs.get(i, []), *clips})
            if clips and i in weapons: arms[i] = packs[i]
            if clips and i in folders:
                have = {n["name"] for n in load(studio/"machines"/folders[i]/"model.glb")[0]["animations"]}
                old[i] = sorted({*old.get(i, []), *(n for n, c in T.STUDIO.items() if c in clips and n in have)})
        old = {k: v for k, v in old.items() if v}
    chosen = [i for i in {**old, **packs} if not only or i in only]; print("記録するのは", *(chosen or ["なし"]))
    high = {m["id"] for m in json.loads((docs/"machines.json").read_text(encoding="utf-8"))["machines"] if m.get("high") and m["kind"] == "player"}
    def one(i):
        if i in old: run(f"studio-{i}", godot, "--headless", "--fixed-fps", "60", "--path", copy, "-s", "res://machine_registry/studio_player.gd", "--", work/"raw", i, ",".join(hands(studio, folders[i])))
        if i in packs:
            for variant in (["", "_HI"] if i in high else [""]):
                name = i + variant
                tool = "record_hi" if variant else "bake_weapon" if i in arms else "bake_player"
                output = work/("baked" + variant)
                run(f"portal-{name}", godot, "--headless", "--fixed-fps", "60", "--path", copy, "-s", f"res://machine_registry/{tool}.gd", "--", output, i)
                (work/"packs"/f"{name}.json").write_text(run(f"pack-{name}", sys.executable, here/"build_pack.py", copy, output/i, work/"stage"/name, godot, work/"packs"/f"{name}.pck").splitlines()[-1])
    with ThreadPoolExecutor(4) as pool: list(pool.map(one, chosen))
    rows = T.entries(copy/"assets/sera_part_tuning_data.gd")
    for i in chosen:
        if i not in old: continue
        folder = studio/"machines"/folders[i]; raw = json.loads((work/"raw"/i/"raw.json").read_text()); hand = hands(studio, folders[i]); print("モーションスタジオ", folders[i])
        splice(folder/"model.glb", raw, old[i], {n: T.stamp(rows, i, T.STUDIO[n], *hand) for n in old[i]}, i+"_"); travel(folder/"config.json", json.loads((work/"raw"/i/"machine.json").read_text()), old[i])
        fixed = [n for n in old[i] if n in json.loads((folder/"config.json").read_text(encoding="utf-8")).get("thumbs", {})]
        if fixed: print("  一覧の一枚(thumbs)の秒を見直す:", *fixed)
    made = [i for i in chosen if i in packs]
    made += [i + "_HI" for i in made if i in high]
    if made: print(run("site", sys.executable, here/"build_site.py", work/"packs", *made).strip()); print(run("portal", sys.executable, here/"build_portal.py").strip())
    if moved:
        book = json.loads((docs/"machines.json").read_text(encoding="utf-8")); book = {"schema": book["schema"], "tuning_calc": T.calc_now(studio), **{k: v for k, v in book.items() if k not in ("schema", "tuning_calc")}}
        (docs/"machines.json").write_text(json.dumps(book, ensure_ascii=False, indent=1)+"\n", encoding="utf-8")
    old, packs, _ = stale(studio); print("残り", old, packs, stale_weapons(studio, game), "計算" if calc_changed(studio) else "")

if __name__ == "__main__":
    if sys.argv[1:2] == ["--check"] and len(sys.argv) == 3:
        a, b, _ = stale(Path(sys.argv[2]))
        for i, c in a.items(): print("モーションスタジオの記録が古い:", i, *c)
        for i, c in b.items(): print("ポータルの記録が古い:", i, *c)
        if calc_changed(Path(sys.argv[2])): print("動きの計算が、記録した時と違う(ID を付けずに実行すると、動きが変わった機体だけを録り直す)")
        import studio_attacks      # the attacks added by studio_attacks.py are recorded with that tool, not here
        c = studio_attacks.stale(Path(sys.argv[2]))
        for i, w in c.items(): print("攻撃の記録が古い(studio_attacks.py で録り直す):", i, *w)
        sys.exit(bool(a or b or c or calc_changed(Path(sys.argv[2]))))
    args = sys.argv[1:]; since = args[1] if args[:1] == ["--since"] else None; args = args[2:] if since else args
    if len(args) < 4: sys.exit(__doc__)
    main(*[Path(a).resolve() for a in args[:4]], args[4:], since)
