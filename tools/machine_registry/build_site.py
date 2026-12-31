#!/usr/bin/env python3
"""Put viewer packs and the shared page into the portal.
usage: build_site.py PACKS_FOLDER [ID ...]
Copies PACKS_FOLDER/<ID>.pck (made by build_pack.py) to the shared viewer, records its size and hash in
docs/machines.json, notes the files and the time in docs/previews.json, and rewrites the page from controls.html. A published pack is never overwritten: a
machine that changed gets the next file name (S13-r2.pck), and the pack it replaces is removed from the site, which may be 1 GB at most
(user rule, 2026-12-26). Old packs stay in the git history: git show COMMIT:docs/previews/modeling/machine-viewer/r01/packs/S13-r1.pck > S13-r1.pck The Godot web engine is shared by all machines
and, through tools/shared_engine.py, by every other viewer: the page loads it from sera-weapons/r3-native, so no index.wasm is copied here."""
import datetime, hashlib, json, re, shutil, sys
from pathlib import Path
here = Path(__file__).resolve().parent; docs = here.parents[1]/"docs"; sys.path.insert(0, str(here.parent)); import shared_engine
site = docs/"previews/modeling/machine-viewer/r01"; engine = docs/"previews/modeling/sera-weapons/r3-native"
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
(site/"packs").mkdir(parents=True, exist_ok=True)
theirs = json.loads((engine/"publication_manifest.json").read_text())["web_files"]
for name in ("index.js", "index.wasm", "index.audio.worklet.js", "index.audio.position.worklet.js", "index.icon.png", "index.apple-touch-icon.png"):
    assert sha(engine/name) == theirs[name], name
    if name != "index.wasm" and not (site/name).is_file(): shutil.copy2(engine/name, site/name)
html = (engine/"index.html").read_text(encoding="utf-8")
def swap(pattern, new):
    global html
    html, n = re.subn(pattern, lambda _: new, html, flags=re.S); assert n == 1, (pattern, n)
a = html.index("<style>", html.index("</noscript>")); b = html.index('<script src="index.js"></script>')
html = html[:a]+(here/"controls.html").read_text(encoding="utf-8")+html[b:]
swap(r"<title>.*?</title>", "<title>機体・武装ビューワー | SERA</title>")
swap(r"user-scalable=no, initial-scale=1\.0", "initial-scale=1.0, viewport-fit=cover")
html = html.replace('src="index.png"', 'src="index.icon.png"')
# The engine starts only after the page knows which machine to load.
swap(r'"index\.pck":\d+,', "")
swap(r"const engine = new Engine\(GODOT_CONFIG\);\n\n\(function \(\) \{", "window.machineBoot(GODOT_CONFIG).then((chosen) => {\n\tif (!chosen) return;\n\tconst engine = new Engine(chosen);")
swap(r"\}\(\)\);\n\t\t</script>\n\t</body>", "});\n\t\t</script>\n\t</body>")
(site/"index.html").write_text(html, encoding="utf-8"); shared_engine.point(site/"index.html", engine.resolve())
book = docs/"machines.json"; data = json.loads(book.read_text(encoding="utf-8")); by = {m["id"]: m for m in data["machines"]+data["weapons"]+data.get("models", [])}
# The alternate model shares the machine ID, parts, registration and all deep links.
for m in data["machines"]:
    if m.get("high"):
        by[m["id"] + "_HI"] = m["high"]
packs = Path(sys.argv[1])
for name in sys.argv[2:] or sorted(p.stem for p in packs.glob("*.pck")):
    src = packs/(name+".pck"); made = json.loads((packs/(name+".json")).read_text()); old = by[name].get("pack")
    assert made["pack_sha256"] == sha(src), name
    if old and old["sha256"] == made["pack_sha256"]: continue
    k = 1+int(re.search(r"-r(\d+)\.pck$", old["file"])[1]) if old else 1
    target = site/"packs"/f"{name}-r{k}.pck"; assert not target.exists(), target
    shutil.copy2(src, target)
    by[name]["pack"] = dict(file=target.name, bytes=made["bytes"], sha256=made["pack_sha256"], model_sha256=made["model_sha256"], built_from=made["game_version"], **({"tuning": made["tuning"]} if made.get("tuning") else {}))
book.write_text(json.dumps(data, ensure_ascii=False, indent=1)+"\n", encoding="utf-8")
# Only packs that a newer pack of the same machine has replaced. A file the book does not know is somebody's work: leave it.
number = lambda f: re.fullmatch(r"(\w+)-r(\d+)\.pck", f); replaced = []
for f in sorted((site/"packs").glob("*.pck")):
    m = number(f.name); used = m and by.get(m[1], {}).get("pack")
    if used and (site/"packs"/used["file"]).is_file() and int(m[2]) < int(number(used["file"])[2]): replaced.append(f.name); f.unlink()
book = docs/"previews.json"; data = json.loads(book.read_text(encoding="utf-8")); mine = next(p for p in data["projects"] if p["id"] == "machine-viewer")
files = mine["versions"][0]["delivery_files_sha256"]; now = {**{k: v for k, v in files.items() if (site/k).is_file()}, "index.html": sha(site/"index.html"), **{"packs/"+f.name: sha(f) for f in (site/"packs").glob("*.pck")}}
if now != files:
    mine["versions"][0]["delivery_files_sha256"] = dict(sorted(now.items())); mine["updated_at"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    book.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
size = sum(f.stat().st_size for f in docs.rglob("*") if f.is_file())
print("page", len(html), "packs", sum(1 for m in by.values() if m.get("pack")), "removed", len(replaced), *replaced)
print(f"site {size/1e9:.3f} GB of 1 GB"+("  上限が近い。新しく足す前に減らす" if size > .9e9 else ""))
