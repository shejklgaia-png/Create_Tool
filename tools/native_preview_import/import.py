#!/usr/bin/env python3
"""Copy a verified native Godot export into the portal. No model reconstruction."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import shared_engine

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
    if "flat_series" in req:
        import_flat_series(args, req)
        return
    if "polygon_series" in req:
        import_series(args, req)
        return
    src = args.source
    receipt = json.loads((src/"preview_receipt.json").read_text())
    origin = json.loads((src/"request.json").read_text())
    source_commit = subprocess.check_output(["git","-C",str(src),"rev-parse","HEAD"],text=True).strip()
    if receipt.get("format") != "SERA_NATIVE_PREVIEW_V2" or receipt.get("exported") is not True:
        raise SystemExit("Not a completed native export")
    if req.get("candidate_review_only") is True:
        if origin.get("source_kind") != "local_candidate_glb" or origin.get("approval_state") != "pending" or origin.get("candidate_status") != "UNAPPROVED-REVIEW-ONLY":
            raise SystemExit("Candidate provenance mismatch")
    model_sha=receipt.get("model_sha256","")
    if not re.fullmatch("[0-9a-f]{64}",model_sha) or origin.get("source_model_sha256") != model_sha:
        raise SystemExit("Original model identity mismatch")
    if req.get("model_sha256") and req["model_sha256"]!=model_sha:
        raise SystemExit("Pinned model SHA mismatch")
    for key in ("project","model_version","preview_version","artifact_id","source_run_id","source_commit"):
        if key in req and origin.get(key) != req[key]:
            raise SystemExit("Export request mismatch: "+key)
    if req.get("polygon_level"):
        for key in ("polygon_level","comparison_sha256","triangles"):
            if origin.get(key) != req[key]:
                raise SystemExit("Polygon variant mismatch: "+key)
        shields={f"Back_Gap_Shield_{part}_{side}" for part in ("Thorax","Middle","Lower","Pelvis") for side in ("L","R")}
        if set(origin.get("rear_gap_shield_nodes", [])) != shields:
            raise SystemExit("Missing rear shields")
    if req.get("require_articulation"):
        needed={"Frame_Pelvis","Frame_Lower","Frame_Middle","Frame_Thorax"}
        for i in range(3):
            needed.update(p+str(i) for p in ("Spine_Anchor_Lower_","Spine_Anchor_Upper_","Spine_Guide_","Spine_Slide_"))
        if not needed.issubset(set(origin.get("articulation_nodes",[]))):
            raise SystemExit("Missing articulated GLB nodes")
    if req.get("require_inner_closure"):
        needed={f"Core_Collar_{kind}_{i}" for kind in ("Outer","Inner") for i in range(3)}
        if not needed.issubset(set(origin.get("inner_closure_nodes",[]))):
            raise SystemExit("Missing inner closure meshes")
    if req.get("require_floating_collars"):
        needed={f"Collar_Float_{i}" for i in range(3)} | {f"Core_Collar_Middle_{i}" for i in range(3)}
        if not needed.issubset(set(origin.get("floating_collar_nodes",[]))):
            raise SystemExit("Missing floating collar nodes")
    if req.get("require_shoulders"):
        needed={f"Shoulder_{kind}_{side}" for kind in ("Girdle","Chest") for side in ("R","L")}
        if not needed.issubset(set(origin.get("shoulder_nodes",[]))):
            raise SystemExit("Missing shoulder articulation nodes")
    if req.get("require_linked_core"):
        needed={"Core_Pelvis","Core_Lower","Core_Middle","Core_Thorax"} | {f"Core_Shoulder_{kind}_{side}" for kind in ("Arm","Rib") for side in ("R","L")}
        if not needed.issubset(set(origin.get("linked_core_nodes",[]))):
            raise SystemExit("Missing linked core nodes")
    if req.get("require_oblique_armor"):
        needed={f"Oblique_{i}_{kind}_{side}" for i in range(3) for kind in ("Upper","Main","Lower") for side in ("R","L")} | {f"Abdominal_{i}_Keel" for i in range(3)} | {f"Abdominal_{i}_Side_{side}" for i in range(3) for side in ("R","L")}
        if not needed.issubset(set(origin.get("oblique_armor_nodes",[]))):
            raise SystemExit("Missing oblique armor nodes")
    if req.get("require_underlap"):
        needed={f"Core_Liner_Oblique_Underlap_{i}_{side}" for i in range(3) for side in ("R","L")} | {f"Rear_Lateral_Lap_{i}_{side}" for i in (range(1,4) if req.get("require_rear_return_removed") else range(4)) for side in ("R","L")}
        if not needed.issubset(set(origin.get("underlap_nodes",[]))):
            raise SystemExit("Missing underlap armor nodes")
    if req.get("require_upper_split"):
        needed={f"Oblique_Upper_{kind}_{side}" for kind in ("Front","Middle","Rear") for side in ("R","L")} | {f"{prefix}_{kind}_{side}" for prefix in ("Flank_Upper","Oblique_0_Upper","Core_Liner_Oblique_Underlap_0") for kind in ("Middle","Rear") for side in ("R","L")}
        if not needed.issubset(set(origin.get("upper_split_nodes",[]))):
            raise SystemExit("Missing upper split nodes")
    if req.get("require_pectoral_split"):
        needed={f"{prefix}_{side}" for prefix in ("Chest_Inner_Pivot","Chest_Outer_Slide","Chest_Main_Inner","Chest_Main_Outer","Core_Liner_Chest_Lap","Core_Liner_Chest_Inner","Core_Liner_Chest_Outer") for side in ("R","L")} | {"Sternum","Core_Liner_Sternum"}
        if not needed.issubset(set(origin.get("pectoral_split_nodes",[]))):
            raise SystemExit("Missing R15 split pectoral nodes")
    if req.get("require_rear_return_removed"):
        removed={f"Rear_Lateral_Lap_0_{side}" for side in ("R","L")}
        if not req.get("require_underlap") or set(origin.get("removed_rear_return_nodes",[])) != removed or removed.intersection(origin.get("underlap_nodes",[])):
            raise SystemExit("Rear return removal not confirmed")
    if req.get("require_pectoral_differential"):
        if not req.get("require_pectoral_split") or "Chest_Differential_Follow" not in origin.get("pectoral_differential_nodes",[]):
            raise SystemExit("Missing differential chest marker")
    if origin.get("output_branch") != req["source_branch"]:
        raise SystemExit("Output branch mismatch")
    renderer = receipt.get("renderer_sources",{})
    for key in ("scripts/sera_view_edges.gd","scripts/sera_scene_id_outlines.gd","scripts/sera_icon_background.gd"):
        if not re.fullmatch("[0-9a-f]{64}",renderer.get(key,"")):
            raise SystemExit("Canonical renderer receipt missing: "+key)
    if req.get("require_web_controls") and not re.fullmatch("[0-9a-f]{64}",receipt.get("web_controls_sha256","")):
        raise SystemExit("Missing Web control receipt")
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
    item=next((p for p in manifest["projects"] if p["id"]==project and p["tool"]=="modeling"),None)
    if item is None:
        if req.get("create_project") is not True or req.get("keep_latest"):
            raise SystemExit("Missing project: explicit first native preview required")
        if any(p["id"]==project for p in manifest["projects"]):
            raise SystemExit("Project identifier already in use")
        item={"id":project,"tool":"modeling","title":req["project_title"],"latest":None,"versions":[]}
        manifest["projects"].append(item)
    else:
        if req.get("create_project"):
            raise SystemExit("New-project request cannot replace existing project")
        baseline=req.get("baseline_preview",req["model_version"])
        if item["latest"]!=baseline or any(v["version"]==version for v in item["versions"]):
            raise SystemExit("Portal version moved; do not overwrite or regress latest")
        old=next(v for v in item["versions"] if v["version"]==baseline)
        if old.get("source_glb_sha256") != req.get("baseline_model_sha256",model_sha):
            raise SystemExit("Portal baseline model mismatch")
    parent=portal/"docs/previews/modeling"/project
    dest=parent/leaf
    wrapper=parent/(leaf+".html")
    if dest.exists() or wrapper.exists():
        raise SystemExit("Existing version assets must be retained")
    dest.mkdir(parents=True)
    for name in sorted(files):
        shutil.copy2(src/name,dest/name)
    for name in ("preview_receipt.json","request.json"):
        shutil.copy2(src/name,dest/name)
    wrapper.write_text('<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="refresh" content="0; url='+leaf+'/index.html"><title>SERA Native Model Preview</title><p><a href="'+leaf+'/index.html">Godot 3Dプレビューを開く</a></p></html>\n',encoding="utf-8")
    description="4節フレーム・背骨3組スライド機構。前後左右屈曲、個別関節、内部表示、重なり量表示。実描画・干渉・可動域は未確認。" if req.get("require_articulation") else "実GLBのGodotネイティブプレビュー。回転・ピンチ・視点・枠線／照明切替。"
    if req.get("require_inner_closure"):
        description="内部支持板・可動節二重カバー追加。屈曲・内部表示・カバー表示切替。実描画・可動干渉未確認。"
    if req.get("require_web_controls"):
        description="R06実GLB維持。ブラウザ標準日本語UI、屈曲ボタン/スライダー、自動屈曲、接続・角度表示。実機操作未確認。"
    if req.get("require_floating_collars"):
        description="三層可動内装・中間半角追従・胸郭下裏当て。日本語UI・自動屈曲維持。実描画と可動干渉未確認。"
    if version == "R08-N1":
        description="隣接装甲の対応辺を整合・腹部/腰部の共有境界から再構築。三層内装・日本語屈曲UI維持。可動干渉未確認。"
    if req.get("require_shoulders"):
        description="左右肩帯の上下前後・胸装甲追従・肩自動動作、胴体屈曲と併用可能。実機操作・可動干渉未承認。"
    if req.get("require_linked_core"):
        description="球面内装を廃止、装甲連動の支持板・角形骨格・平板重ね構造へ。肩と胴体屈曲UI維持。実機操作・連続干渉未承認。"
    if req.get("require_oblique_armor"):
        description="胸下・脇の共通境界、腹斜筋3段と上下の装甲、腹筋左右分割と中央連結板。R10可動内装維持。実機操作・連続干渉未承認。"
    if req.get("require_underlap"):
        description="腹斜筋内側の重ね装甲6枚・後外側下の分割装甲8枚。R11外装と可動機構維持。実機操作・連続干渉未承認。"
    if req.get("require_upper_split"):
        description="最上段腹斜筋・脇の前中後三分割肩連動、内側ラップ、側腹と背面下の開口縮小。可動干渉未承認。"
    if req.get("require_pectoral_split"):
        description="左右胸部主装甲を内外に分割・肩連動伸縮・左右重ね内装。胸骨固定。実機操作と可動干渉未承認。"
    if req.get("require_rear_return_removed") and version == "R19-N1":
        description="胸部内部フレーム最小化、背面上部返し板削除・肩甲骨下装甲再設計。833離散姿勢検査済み。胸主装甲対内部フレーム交差0、背骨側4姿勢残存。連続可動・実機未承認。"
    if version == "R20-N1":
        description="背面中央の分節見切り板8枚・肩甲骨下装甲と背ラップの内縁調整。胸部差動と上部返し板削除を維持。連続干渉・実機未確認。"
    if req.get("polygon_level"):
        description=f'R20比較候補：{req["triangles"]:,}三角形、{req["reduction_percent"]:.2f}%削減。静止時新規交差候補{req["new_rest_candidates"]}件。全可動域・実機未確認。'
    if req.get("flat_preview"):
        if not req.get("polygon_level"):
            description="R20原本の形状・可動機構を保持。"
        description+=" フラット面法線シェーダー版。"
    if version == "R24-M2":
        description="R24-M1に胴体サイズ100〜200%（1%刻み）を追加。現行仮装着サイズ基準、腕と首の接続位置も追従。実描画・装着干渉未確認。"
    if version == "R24-M1":
        description="元Standardモーションの腹部・胸部・肩の相対角度をR24へ紐付けた全身試作。元モデル切替・13モーション・速度変更。軸ねじり・ゲーム内補間/照準/判定・連続干渉未確認。"
    if version == "R24-F":
        description="P5基準・原本2786四角面のみ・首/腰/左右肩の接続リングすべて10角形・実8620三角形。839離散姿勢でR23比新規干渉候補0件。フラット版。連続干渉・実機未確認。"
    if version == "R23-F":
        description="P5基準・原本2898四角面のみ・10角肩リング・実出力9228三角形。静止干渉候補192件、新規0件（R21-P5比）。フラット面法線版。連続干渉・実機未確認。"
    if req.get("create_project") and project == "type-s":
        description="R01実BLEND/GLB、61部品・3644三角形。8方向目視で腰・膝・バイザーの面品質に修正必要。初期比較用、採用前。"
    if req.get("candidate_review_only") is True:
        description=req.get("candidate_description","未承認の外観確認用実GLB。正規造形・可動・実機審査未完了。")
    item["versions"].insert(0,{"version":version,"path":f"previews/modeling/{project}/{leaf}.html","status":("未承認・Godot外観確認用／HTTPS・Android未確認" if req.get("candidate_review_only") is True else "GodotネイティブWeb出力・HTTPS／Android比較未確認"),"description":description,"git_blob_sha":git_blob(wrapper),"source_glb_sha256":model_sha,"native_export_commit":source_commit,"native_receipt_sha256":sha256(dest/"preview_receipt.json")})
    if not req.get("keep_latest"):
        item["latest"]=version
    item["updated_at"]=datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
    item["updated_for"]=f'{item["latest"]}:{len(item["versions"])}'
    manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    # The verified export is in place; now serve the engine from the one shared copy (GitHub Pages allows 1 GB per site).
    shared_engine.share([dest],portal/"docs")
    print(f"Imported {version} from {source_commit}; {len(files)} SHA256-checked export files. Browser parity not verified.")

def import_series(args, req):
    variants=req["polygon_series"]
    assert len(variants)==5
    assert [r["preview_version"] for r in variants]==[f"R20-P{i}" for i in range(1,6)]
    assert all(r["source_repository"]=="https://github.com/shejklgaia-png/-.git"
               and r["source_branch"]==f"native-preview-output/torso-r20-p{i}"
               and r["keep_latest"] for i,r in enumerate(variants,1))
    with tempfile.TemporaryDirectory(prefix="polygon-portal-") as tmp:
        root=Path(tmp)
        deadline=time.monotonic()+540
        pending={r["source_branch"]:r for r in variants[1:]}
        paths={variants[0]["source_branch"]:args.source}
        while pending and time.monotonic()<deadline:
            for branch,r in list(pending.items()):
                if subprocess.run(["git","ls-remote","--exit-code","--heads",r["source_repository"],"refs/heads/"+branch],stdout=subprocess.DEVNULL).returncode==0:
                    dest=root/r["polygon_level"]
                    subprocess.run(["git","clone","--depth","1","--no-tags","--single-branch","--branch",branch,r["source_repository"],str(dest)],check=True)
                    paths[branch]=dest
                    del pending[branch]
            if pending: time.sleep(5)
        if pending:
            raise SystemExit("Missing completed export branches: "+str(list(pending)))
        for r in reversed(variants):
            sub=root/(r["polygon_level"]+".json")
            sub.write_text(json.dumps(r))
            subprocess.run(["python3",__file__,"--source",str(paths[r["source_branch"]]),"--portal",str(args.portal),"--request",str(sub)],check=True)
        # Keep the original as default and sort comparison variants directly after it.
        manifest_path=args.portal/"docs/previews.json"
        manifest=json.loads(manifest_path.read_text())
        item=next(p for p in manifest["projects"] if p["id"]=="torso" and p["tool"]=="modeling")
        original=next(v for v in item["versions"] if v["version"]=="R20-N1")
        item["versions"].remove(original)
        item["versions"].insert(0,original)
        manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        paths=["docs/previews.json"]
        for r in variants:
            leaf=r["preview_version"].lower()
            paths.extend([f"docs/previews/modeling/torso/{leaf}.html",f"docs/previews/modeling/torso/{leaf}"])
        subprocess.run(["git","-C",str(args.portal),"add","--",*paths],check=True)

def import_flat_series(args, req):
    variants=req["flat_series"]
    assert [r["preview_version"] for r in variants]==["R20-N1-F"]+[f"R20-P{i}-F" for i in range(1,6)]
    assert all(r["source_repository"]=="https://github.com/shejklgaia-png/-.git" and r["source_branch"]=="native-preview-output/torso-"+r["preview_version"].lower() and r["keep_latest"] and r["flat_preview"] for r in variants)
    with tempfile.TemporaryDirectory(prefix="flat-portal-") as tmp:
        root=Path(tmp)
        deadline=time.monotonic()+540
        pending={r["source_branch"]:r for r in variants[1:]}
        sources={variants[0]["source_branch"]:args.source}
        while pending and time.monotonic()<deadline:
            for branch,r in list(pending.items()):
                if subprocess.run(["git","ls-remote","--exit-code","--heads",r["source_repository"],"refs/heads/"+branch],stdout=subprocess.DEVNULL).returncode==0:
                    dest=root/r["preview_version"].lower()
                    subprocess.run(["git","clone","--depth","1","--no-tags","--single-branch","--branch",branch,r["source_repository"],str(dest)],check=True)
                    sources[branch]=dest
                    del pending[branch]
            if pending: time.sleep(5)
        if pending:
            raise SystemExit("Incomplete flat export series: "+str(list(pending)))
        script_hashes={json.loads((p/"preview_receipt.json").read_text()).get("preview_script_sha256","") for p in sources.values()}
        if len(script_hashes)!=1 or not re.fullmatch("[0-9a-f]{64}",next(iter(script_hashes))):
            raise SystemExit("Inconsistent preview renderer")
        for r in reversed(variants):
            sub=root/(r["preview_version"].lower()+".json")
            sub.write_text(json.dumps(r))
            subprocess.run(["python3",__file__,"--source",str(sources[r["source_branch"]]),"--portal",str(args.portal),"--request",str(sub)],check=True)
        manifest_path=args.portal/"docs/previews.json"
        manifest=json.loads(manifest_path.read_text())
        item=next(p for p in manifest["projects"] if p["id"]=="torso" and p["tool"]=="modeling")
        item["latest"]="R20-N1-F"
        item["updated_for"]=f'{item["latest"]}:{len(item["versions"])}'
        manifest_path.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        paths=["docs/previews.json"]
        for r in variants:
            leaf=r["preview_version"].lower()
            paths.extend([f"docs/previews/modeling/torso/{leaf}.html",f"docs/previews/modeling/torso/{leaf}"])
        subprocess.run(["git","-C",str(args.portal),"add","--",*paths],check=True)

if __name__=="__main__":
    main()
