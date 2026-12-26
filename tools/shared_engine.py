#!/usr/bin/env python3
"""Let every Godot viewer in the portal use one copy of the web engine.
usage: shared_engine.py            convert every viewer that carries its own copy of the shared engine
       shared_engine.py FOLDER ... convert only these viewer folders
       shared_engine.py --check    change nothing; exit 1 if a copy is left or a page points at a missing file
The engine lives in docs/previews/modeling/sera-weapons/r3-native, which the NEXUS pose editor and the native run
viewers were already borrowing. Never delete that folder. GitHub Pages allows 1 GB per site; the engine is 39.5 MB,
so 121 viewers with a copy each came to 4.8 GB. A viewer keeps its own pack, page and index.js: only GODOT_CONFIG
in its page changes. preview_receipt.json stays as exported, because it records what Godot wrote, not what is served."""
import hashlib, json, os, re, sys
from pathlib import Path
DOCS = Path(__file__).resolve().parents[1]/"docs"; HOME = "previews/modeling/sera-weapons/r3-native"
PARTS = ("index.wasm", "index.audio.worklet.js", "index.audio.position.worklet.js")
CONFIG = re.compile(r"^(const GODOT_CONFIG = )(\{.*\})(;)$", re.M)
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
rel = lambda target, folder: os.path.relpath(target, folder).replace(os.sep, "/")

def engine(docs=DOCS):
    """The shared folder, after checking its files against the manifest they were published with."""
    home = (Path(docs)/HOME).resolve(); files = json.loads((home/"publication_manifest.json").read_text())["web_files"]
    for name in (*PARTS, "index.js"): assert sha(home/name) == files[name], f"{home/name} is not the published file"
    return home

def point(page, home):
    """Make one page load the engine from HOME and its own pack from beside the page. True if the page changed."""
    page = Path(page); exe = rel(home/"index", page.parent.resolve())
    def swap(m):
        c = json.loads(m[2])
        if c["executable"] == exe: return m[0]
        assert c["executable"] == "index" and not c.get("gdextensionLibs"), page
        c["executable"] = exe; c.setdefault("mainPack", "index.pck")
        c["fileSizes"] = {(exe+".wasm" if k == "index.wasm" else k): v for k, v in c["fileSizes"].items()}
        return m[1]+json.dumps(c, ensure_ascii=False, separators=(",", ":"))+m[3]
    old = page.read_bytes().decode("utf-8"); new, n = CONFIG.subn(swap, old); assert n == 1, (page, n)
    if new != old: page.write_bytes(new.encode("utf-8"))
    return new != old

def convert(folder, home):
    """Drop a viewer's own engine. Returns {page: (old sha256, new sha256)}; empty when there is nothing to do."""
    folder = Path(folder).resolve(); own = folder/"index.wasm"
    if folder == home or not own.is_file() or sha(own) != sha(home/"index.wasm"): return {}
    for name in (*PARTS, "index.js"): assert sha(folder/name) == sha(home/name), f"{folder/name} differs from the shared copy"
    pages = [p for p in sorted(folder.glob("*.html")) if CONFIG.search(p.read_text(encoding="utf-8"))]
    assert folder/"index.html" in pages, folder
    done = {}
    for page in pages: before = sha(page); point(page, home); done[page.name] = (before, sha(page))
    own.unlink()
    return done

def served(version, docs):
    """The folder a version in docs/previews.json is served from: x/r01.html redirects to x/r01/, x/r01/index.html is in it."""
    path = Path(docs)/version["path"]
    return (path.parent if path.name == "index.html" else path.with_suffix("")).resolve()

def record(changes, home, docs=DOCS):
    """Keep the served-file hashes in docs/previews.json true for the viewers that changed."""
    book = Path(docs)/"previews.json"; data = json.loads(book.read_text(encoding="utf-8")); touched = 0
    for project in data["projects"]:
        for version in project["versions"]:
            files = version.get("delivery_files_sha256") or {}; folder = served(version, docs)
            if "index.wasm" not in files or folder not in changes: continue
            assert files.pop("index.wasm") == sha(home/"index.wasm"), folder
            for page, (old, new) in changes[folder].items():
                if page in files: assert files[page] == old, (folder, page); files[page] = new
            files[rel(home/"index.wasm", folder)] = sha(home/"index.wasm")
            version["delivery_files_sha256"] = dict(sorted(files.items())); touched += 1
    if touched: book.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    return touched

def share(folders=None, docs=DOCS):
    home = engine(docs); folders = folders or sorted(p.parent for p in (Path(docs)/"previews").rglob("index.wasm"))
    changes = {Path(f).resolve(): c for f in folders if (c := convert(f, home))}
    return changes, record(changes, home, docs)

def problems(docs=DOCS):
    home = engine(docs); bad = []; seen = {sha(home/"index.wasm"): home}
    for own in sorted((Path(docs)/"previews").rglob("*.wasm")):
        if own.parent.resolve() != home and (first := seen.setdefault(sha(own), own.parent)) != own.parent: bad.append(f"{own}: {first} と同じエンジンの複製")
    for page in sorted((Path(docs)/"previews").rglob("*.html")):
        m = CONFIG.search(page.read_text(encoding="utf-8", errors="replace"))
        if not m: continue
        c = json.loads(m[2]); wasm = c["executable"]+".wasm"
        if not (page.parent/wasm).is_file(): bad.append(f"{page}: エンジンがない（{wasm}）")
        if c["fileSizes"].get(wasm) != ((page.parent/wasm).stat().st_size if (page.parent/wasm).is_file() else None): bad.append(f"{page}: エンジンの大きさの記録が違う")
        if "machineBoot" not in m.string and not (page.parent/c.get("mainPack", c["executable"]+".pck")).is_file(): bad.append(f"{page}: パックがない")
    for project in json.loads((Path(docs)/"previews.json").read_text(encoding="utf-8"))["projects"]:
        for version in project["versions"]:
            for name in version.get("delivery_files_sha256") or {}:
                if name.endswith(".wasm") and not (served(version, docs)/name).is_file(): bad.append(f"previews.json {project['id']} {version['version']}: {name} がない")
    return bad

if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        bad = problems(); print(*bad, sep="\n"); print("要対応", len(bad), "件"); sys.exit(bool(bad))
    changes, touched = share(sys.argv[1:]); print("converted", len(changes), "viewers;", touched, "hash lists updated")
