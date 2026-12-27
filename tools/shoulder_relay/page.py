#!/usr/bin/env python3
"""Write the relay trial's page into the portal.
usage: page.py OUT PICTURES VERSION [SETS]
OUT is what ../body_balance/build.py wrote with this folder as EXTRA. PICTURES is what stills.py's jobs drew. VERSION is a new folder name such as r1.
SETS is the published version of body-balance whose per-type packs are used again (r1): they are not stored twice, so OUT must come from the same game commit."""
import datetime, hashlib, json, re, shutil, subprocess, sys
from pathlib import Path
from PIL import Image
here = Path(__file__).resolve().parent; docs = here.parents[1]/"docs"; sys.path[:0] = [str(here.parent), str(here)]; import shared_engine
out, pics, version = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]; base = docs/"previews/modeling/body-balance"/(sys.argv[4] if len(sys.argv) > 4 else "r1")
site = docs/"previews/modeling/shoulder-relay"/version; engine = shared_engine.engine(docs); sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert not site.exists(), f"{site} は公開済み。新しい版にする"
receipt = json.loads((out/"receipt.json").read_text()); shared = json.loads((base/"receipt.json").read_text()); facts = json.loads((here/"facts.json").read_text()); reach = json.loads((here/"reach.json").read_text())
assert receipt["game_commit"] == shared["game_commit"] and receipt["sets"].keys() == shared["sets"].keys(), "型ごとの pack と本編の版が違う"
mine = json.loads((here/"viewer.json").read_text())["files"]
for name, now in receipt["viewer_sha256"].items(): assert sha((here if name in mine else here.parent/"body_balance")/name) == now, f"{name} が pack を作った後に変わっている"
(site/"img").mkdir(parents=True); shutil.copy2(out/"base.pck", site/"base.pck"); receipt["sets"] = f"../../body-balance/{base.name}/sets"
(site/"receipt.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=1)+"\n")
for name in ("index.js", "index.audio.worklet.js", "index.audio.position.worklet.js", "index.icon.png", "index.apple-touch-icon.png"): shutil.copy2(engine/name, site/name)
for f in sorted(pics.glob("*-*.png")): Image.open(f).convert("RGB").save(site/"img"/(f.stem+".webp"), quality=82, method=6)
rows = [v for b in reach.values() for v in b["arms"].values() if v[1]]
data = {**facts, "reach": {t: {a: v[1:] for a, v in b["arms"].items()} for t, b in reach.items()}, "sets": {k: [v["bytes"], v["sha256"][:8]] for k, v in shared["sets"].items()}, "from": receipt["sets"]+"/", "game": receipt["game_version"].split()[-1], "count": dict(need=len(rows), over=sum(v[4] > 50 for v in rows), same=sum(v[3] > 50 and not v[1] for b in reach.values() for v in b["arms"].values())),
    "headnote": "頭は、49種を49種の胴と全部の動きで調べました。中継ぎに食い込む深さが、もとの胴に食い込む深さより1cm以上大きくなる頭はありません。"}
for t, arms in data["reach"].items():
    assert all((site/"img"/f"{t}-{n}.webp").exists() for n in ("on", "off")) and t in facts["note"] and t in facts["pick"], t
    for a, v in arms.items(): assert not v[0] or (site/"img"/f"{t}-{a}.webp").exists(), (t, a)
html = (engine/"index.html").read_text(encoding="utf-8")
def swap(pattern, new):
    global html
    html, n = re.subn(pattern, lambda _: new, html, flags=re.S); assert n == 1, (pattern, n)
a = html.index("<style>", html.index("</noscript>")); b = html.index('<script src="index.js"></script>')
html = html[:a]+(here/"controls.html").read_text(encoding="utf-8").replace("/*DATA*/", json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))+html[b:]
swap(r"<title>.*?</title>", "<title>中継ぎの試作 | SERA</title>")
swap(r"user-scalable=no, initial-scale=1\.0", "initial-scale=1.0, viewport-fit=cover")
html = html.replace('src="index.png"', 'src="index.icon.png"')
swap(r'"index\.pck":\d+', f'"base.pck":{receipt["base"]["bytes"]}'); html = re.sub(r'"mainPack":"[^"]*",?', "", html)
swap(r'(?<=const GODOT_CONFIG = \{)', '"mainPack":"base.pck",')
swap(r"const engine = new Engine\(GODOT_CONFIG\);", "const engine = window.balanceEngine = new Engine(GODOT_CONFIG);")
(site/"index.html").write_text(html, encoding="utf-8"); shared_engine.point(site/"index.html", engine)
book = docs/"previews.json"; data = json.loads(book.read_text(encoding="utf-8")); now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
mine = next((p for p in data["projects"] if p["id"] == "shoulder-relay"), None)
if mine is None:
    mine = dict(id="shoulder-relay", tool="modeling", title="中継ぎの試作", latest="", updated_at="", updated_for="", versions=[]); data["projects"].append(mine)
files = {str(f.relative_to(site)): sha(f) for f in sorted(site.rglob("*")) if f.is_file()}; files[shared_engine.rel(engine/"index.wasm", site)] = sha(engine/"index.wasm")
files.update({f'{receipt["sets"]}/{k}.pck': v["sha256"] for k, v in shared["sets"].items()}); note = json.loads((here/"note.json").read_text())
mine["versions"].insert(0, dict(version=version, path=f"previews/modeling/shoulder-relay/{version}/index.html", status=note["status"], description=note["description"],
    git_blob_sha=subprocess.run(["git", "hash-object", site/"index.html"], capture_output=True, text=True, check=True).stdout.strip(), game_commit=receipt["game_commit"], delivery_files_sha256=dict(sorted(files.items()))))
mine.update(latest=version, updated_at=now, updated_for=f"{version}:{len(mine['versions'])}")
book.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
size = sum(f.stat().st_size for f in docs.rglob("*") if f.is_file()); print("page", len(html), "files", len(files), "site", round(sum(f.stat().st_size for f in site.rglob("*") if f.is_file())/1e6, 1), "MB; docs", round(size/1e9, 3), "GB of 1 GB")
