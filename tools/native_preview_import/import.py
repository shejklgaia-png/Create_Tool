#!/usr/bin/env python3
"""Copy a verified native Godot export into the portal. No model reconstruction."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

def sha256(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def git_blob(p):
    data = p.read_bytes()
    return hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", type=Path, required=True)
    ap.add_argument("--portal", type=Path, required=True)
    ap.add_argument("--request", type=Path, required=True)
    args = ap.parse_args()
    req = json.loads(args.request.read_text())
    src = args.source
    receipt = json.loads((src/"preview_receipt.json").read_text())
    origin = json.loads((src/"request.json").read_text())
    source_commit = subprocess.check_output(["git","-C",str(src),"rev-parse","HEAD"],text=True).strip()
    if receipt.get("format") != "SERA_NATIVE_PREVIEW_V2" or receipt.get("exported") is not True:
        raise SystemExit("Not a completed native export")
    if receipt.get("model_sha256") != req["model_sha256"] or origin.get("source_model_sha256") != req["model_sha256"]:
        raise SystemExit("Original model identity mismatch")
    for key in ("project","model_version","preview_version","artifact_id","source_run_id"):
        if origin.get(key) != req[key]:
            raise SystemExit("Export request mismatch: "+key)
    if origin.get("output_branch") != req["source_branch"]:
        raise SystemExit("Output branch mismatch")
    renderer = receipt.get("renderer_sources",{})
    for key in ("scripts/sera_view_edges.gd","scripts/sera_scene_id_outlines.gd","scripts/sera_icon_background.gd"):
        if not re.fullmatch("[0-9a-f]{64}",renderer.get(key,"")):
            raise SystemExit("Canonical renderer receipt missing: "+key)
    files = receipt.get("web_files",{})
    for name in ("index.html","index.js","index.wasm","index.pck"):
        if name not in files:
            raise SystemExit("Missing Godot export asset: "+name)
    for name,digest in files.items():
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+",name) or name in (".","..","request.json","preview_receipt.json"):
            raise SystemExit("Unsafe export filename")
        p=src/name
        if not p.is_file() or p.is_symlink() or not p.stat().st_size or sha256(p)!=digest:
            raise SystemExit("Web file SHA mismatch: "+name)
    if not (src/"index.wasm").read_bytes().startswith(b"\x00asm"):
        raise SystemExit("Godot WASM magic mismatch")
    project=req["project"]
    version=req["preview_version"]
    if not re.fullmatch("[a-z0-9_-]+",project) or not re.fullmatch("[A-Z0-9-]+",version):
        raise SystemExit("Invalid project/version")
    leaf=version.lower()
    portal=args.portal
    manifest_path=portal/"docs/previews.json"
    manifest=json.loads(manifest_path.read_text())
    item=next(p for p in manifest["projects"] if p["id"]==project and p["tool"]=="modeling")
    if item["latest"]!=req["model_version"] or any(v["version"]==version for v in item["versions"]):
        raise SystemExit("Portal version moved; do not overwrite or regress latest")
    old=next(v for v in item["versions"] if v["version"]==req["model_version"])
    if old.get("source_glb_sha256") != req["model_sha256"]:
        raise SystemExit("Portal baseline model mismatch")
    parent=portal/"docs/previews/modeling"/project
    dest=parent/leaf
    wrapper=parent/(leaf+".html")
    if dest.exists() or wrapper.exists():
        raise SystemExit("Existing version assets must be retained")
    dest.mkdir()
    for name in sorted(files):
        shutil.copy2(src/name,dest/name)
    for name in ("preview_receipt.json","request.json"):
        shutil.copy2(src/name,dest/name)
    wrapper.write_text('<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="0; url='+leaf+'/index.html"><title>SERA Native Model Preview</title><p><a href="'+leaf+'/index.html">Godot 3Dプレビューを開く</a></p></html>\n',encoding="utf-8")
    item["versions"].insert(0,{"version":version,"path":f"previews/modeling/{project}/{leaf}.html","status":"GodotネイティブWeb出力・HTTPS／Android比較未確認","description":"R04実GLBを変更せず正規Godot描画で出力。回転・ピンチ・視点・枠線／照明切替。R04の造形評価は修正待ち。","git_blob_sha":git_blob(wrapper),"source_glb_sha256":req["model_sha256"],"native_export_commit":source_commit,"native_receipt_sha256":sha256(dest/"preview_receipt.json")})
    item["latest"]=version
    manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    print(f"Imported {version} from {source_commit}; {len(files)} SHA256-checked export files. Browser parity not verified.")

if __name__=="__main__":
    main()
