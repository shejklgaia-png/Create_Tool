#!/usr/bin/env python3
"""Write the trial's page and its files into the portal.
usage: page.py OUT PICTURES VERSION [DOCS]
OUT is what build.py wrote. PICTURES holds stand/<ID>-{now,new}.png and clash/<NO>-{now,new}.png (stills.py). VERSION is a new folder name such as r1:
a published version is never overwritten. DOCS is a copy of docs/ to try the page in."""
import datetime, hashlib, json, re, shutil, subprocess, sys
from pathlib import Path
from PIL import Image
here = Path(__file__).resolve().parent; docs = Path(sys.argv[4]) if len(sys.argv) > 4 else here.parents[1]/"docs"; sys.path.insert(0, str(here.parent)); import shared_engine
out, pics, version = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
site = docs/"previews/modeling/body-balance"/version; engine = shared_engine.engine(docs); sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
assert not site.exists(), f"{site} は公開済み。新しい版にする"
(site/"sets").mkdir(parents=True); (site/"img").mkdir()
receipt = json.loads((out/"receipt.json").read_text()); facts = json.loads((here/"facts.json").read_text())
for name, now in receipt["viewer_sha256"].items(): assert sha(here/name) == now, f"{name} が pack を作った後に変わっている"
shutil.copy2(out/"base.pck", site/"base.pck"); shutil.copy2(out/"receipt.json", site/"receipt.json")
for f in (out/"sets").glob("*.pck"): shutil.copy2(f, site/"sets"/f.name)
for name in ("index.js", "index.audio.worklet.js", "index.audio.position.worklet.js", "index.icon.png", "index.apple-touch-icon.png"): shutil.copy2(engine/name, site/name)
examples = json.loads((here/"examples.json").read_text())
for folder, names in (("stand", facts["order"]), ("clash", [e["id"] for e in examples])):
    for n in names:
        for when in ("now", "new"): Image.open(pics/folder/f"{n}-{when}.png").convert("RGB").save(site/"img"/f"{n}-{when}.webp", quality=82, method=6)
data = {**facts, "examples": examples, "sets": {k: [v["bytes"], v["sha256"][:8]] for k, v in receipt["sets"].items()}, "game": receipt["game_version"].split()[-1]}
html = (engine/"index.html").read_text(encoding="utf-8")
def swap(pattern, new):
    global html
    html, n = re.subn(pattern, lambda _: new, html, flags=re.S); assert n == 1, (pattern, n)
a = html.index("<style>", html.index("</noscript>")); b = html.index('<script src="index.js"></script>')
html = html[:a]+(here/"controls.html").read_text(encoding="utf-8").replace("/*DATA*/", json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"))+html[b:]
swap(r"<title>.*?</title>", "<title>頭身をそろえる試作 | SERA</title>")
swap(r"user-scalable=no, initial-scale=1\.0", "initial-scale=1.0, viewport-fit=cover")
html = html.replace('src="index.png"', 'src="index.icon.png"')
swap(r'"index\.pck":\d+', f'"base.pck":{receipt["base"]["bytes"]}'); html = re.sub(r'"mainPack":"[^"]*",?', "", html)
swap(r'(?<=const GODOT_CONFIG = \{)', '"mainPack":"base.pck",')
swap(r"const engine = new Engine\(GODOT_CONFIG\);", "const engine = window.balanceEngine = new Engine(GODOT_CONFIG);")
(site/"index.html").write_text(html, encoding="utf-8"); shared_engine.point(site/"index.html", engine)
book = docs/"previews.json"; data = json.loads(book.read_text(encoding="utf-8")); now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
mine = next((p for p in data["projects"] if p["id"] == "body-balance"), None)
if mine is None:
    mine = dict(id="body-balance", tool="modeling", title="頭身をそろえる試作", latest="", updated_at="", updated_for="", versions=[]); data["projects"].append(mine)
files = {str(f.relative_to(site)): sha(f) for f in sorted(site.rglob("*")) if f.is_file()}; wasm = shared_engine.rel(engine/"index.wasm", site)
files[wasm] = sha(engine/"index.wasm"); note = json.loads((here/"note.json").read_text())
mine["versions"].insert(0, dict(version=version, path=f"previews/modeling/body-balance/{version}/index.html", status=note["status"], description=note["description"],
    git_blob_sha=subprocess.run(["git", "hash-object", site/"index.html"], capture_output=True, text=True, check=True).stdout.strip(), game_commit=receipt["game_commit"], delivery_files_sha256=dict(sorted(files.items()))))
mine.update(latest=version, updated_at=now, updated_for=f"{version}:{len(mine['versions'])}")
book.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
size = sum(f.stat().st_size for f in docs.rglob("*") if f.is_file()); print("page", len(html), "files", len(files), "site", round(sum(f.stat().st_size for f in site.rglob("*") if f.is_file())/1e6, 1), "MB; docs", round(size/1e9, 3), "GB of 1 GB")
