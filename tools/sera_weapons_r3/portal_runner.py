#!/usr/bin/env python3
"""Build and stage one native SERA weapon preview; no model generation or approval."""
import argparse
import base64
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import urllib.request
import zipfile

sys.dont_write_bytecode = True
REPOSITORY = "shejklgaia-png/Create_Tool"
GAME_SHA = "748a347239e50183e93779045753f9242745e610"
BRANCH_RE = r"sera-weapons-r3-native/[a-z0-9][a-z0-9-]*"
DESTINATION = "docs/previews/modeling/sera-weapons/r3-native"
KEYS = [f"{kind}_{budget}" for kind in ("Sword", "Shield") for budget in (5000, 2500, 1000)]
VIEWER_FILES = ("build_weapon_viewer.py", "check_native_viewer.py", "weapons_preview.gd", "weapon_controls.html")
CODE_FILES = {"portal_runner.py", *("viewer/" + name for name in VIEWER_FILES)}
WEB_FILES = {"index.html", "index.js", "index.wasm", "index.pck", "index.png", "index.icon.png",
             "index.apple-touch-icon.png", "index.audio.worklet.js", "index.audio.position.worklet.js"}
PUBLIC_FILES = WEB_FILES | {"preview_receipt.json", "browser_check_summary.json", "publication_manifest.json"}
GODOT_ARCHIVE = "Godot_v4.7.2-stable_linux.x86_64.zip"
GODOT_SHA = "cadd3204e728a35d3f13adb7fd0d7902636b79f6b95c40c265eb73b6c35329e4"
TEMPLATE_ARCHIVE = "Godot_v4.7.2-stable_export_templates.tpz"
TEMPLATE_SHA = "f298490b8d44d934be425a5a65a51bf15f422428b229a06a6e11d9ffea248011"
OFFICIAL_RELEASE = "https://github.com/godotengine/godot-builds/releases/download/4.7.2-stable/"

def require(condition, message):
    if not condition:
        raise ValueError(message)

def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def save(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def utc():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")

def git(repo, *arguments, check=True, env=None):
    result = subprocess.run(["git", "-C", str(repo), *arguments], check=check, capture_output=True, text=True, env=env)
    return result.stdout.strip() if check else result

def digest_value(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None

def regular_files(root):
    require(root.is_dir() and not root.is_symlink(), "Expected a real directory")
    files = {}
    for path in root.rglob("*"):
        require(not path.is_symlink(), "Symlinks are not allowed in the payload")
        if path.is_file():
            files[path.relative_to(root).as_posix()] = path
    return files

def inspect_request(payload, repo):
    request = load(payload / "request.json")
    require(set(request) == {"format", "project", "preview_version", "source_stage", "scope", "approval_state", "game_sha", "portal_manifest_before_sha256", "assets", "code_sha256"}, "Unapproved request metadata")
    require(request.get("format") == "SERA_WEAPONS_PORTAL_REQUEST_V1", "Wrong request format")
    require(request.get("project") == "sera-weapons" and request.get("preview_version") == "R3-NATIVE", "This workflow is restricted to the new R3 native version")
    require(request.get("game_sha") == GAME_SHA, "Canonical game revision mismatch")
    require(request.get("approval_state") == "unapproved_review_candidate", "This path does not grant artwork or game approval")
    require(request.get("source_stage") in ("silhouette", "volume", "planes", "frame", "armor", "detail"), "Unknown source stage")
    require(isinstance(request.get("scope"), str) and 1 <= len(request["scope"]) <= 400, "Actual scope is required")
    require(set(request.get("assets", {})) == set(KEYS), "Exactly six weapon/LOD inputs are required")
    require(set(request.get("code_sha256", {})) == CODE_FILES, "Unexpected viewer/runner code set")
    require(digest_value(request.get("portal_manifest_before_sha256")), "Portal baseline hash missing")
    require(sha(repo / "docs/previews.json") == request["portal_manifest_before_sha256"], "Portal manifest changed since payload preparation")
    expected = {"request.json"} | CODE_FILES | {"inputs/" + key + ".glb.b64" for key in KEYS}
    require(set(regular_files(payload)) == expected, "Payload contains missing or unapproved files; only code, request and six GLBs are permitted")
    for name, expected_sha in request["code_sha256"].items():
        require(digest_value(expected_sha) and sha(payload / name) == expected_sha, "Reviewed code hash mismatch: " + name)
    for key, asset in request["assets"].items():
        require(set(asset) == {"data_file", "triangle_budget", "sha256", "byte_length", "base64_sha256", "triangles"}, "Unexpected per-model metadata")
        require(asset.get("data_file") == "inputs/" + key + ".glb.b64", "Unexpected encoded file path")
        require(type(asset.get("triangle_budget")) is int and asset["triangle_budget"] == int(key.split("_")[1]), "Weapon budget does not match its key")
        require(digest_value(asset.get("sha256")) and digest_value(asset.get("base64_sha256")), "Source GLB hashes missing")
        require(type(asset.get("byte_length")) is int and 20 <= asset["byte_length"] <= 32 * 1024 * 1024, "Invalid source GLB size")
        require(type(asset.get("triangles")) is int and 0 < asset["triangles"] <= asset["triangle_budget"] and asset["triangles"] % 2 == 0, "Invalid explicit triangle count")
        require(sha(payload / asset["data_file"]) == asset["base64_sha256"], "Encoded bytes changed: " + key)
    return request

def glb_document(raw):
    require(len(raw) >= 20 and raw[:4] == b"glTF", "Encoded input is not a GLB")
    require(struct.unpack_from("<II", raw, 4) == (2, len(raw)), "GLB version/length mismatch")
    cursor, chunks = 12, []
    while cursor < len(raw):
        require(cursor + 8 <= len(raw), "Truncated GLB chunk")
        size, kind = struct.unpack_from("<II", raw, cursor)
        require(size % 4 == 0 and cursor + 8 + size <= len(raw), "Invalid GLB chunk size")
        chunks.append((kind, raw[cursor + 8:cursor + 8 + size]))
        cursor += 8 + size
    require([kind for kind, _ in chunks] == [0x4E4F534A, 0x004E4942], "Self-contained JSON+BIN GLB required")
    document = json.loads(chunks[0][1])
    require(document.get("asset", {}).get("version") == "2.0", "Wrong glTF asset version")
    for entry in document.get("buffers", []) + document.get("images", []):
        require("uri" not in entry, "External/data URI assets are not accepted; use embedded GLB bufferViews")
    require(len(document.get("buffers", [])) == 1 and document["buffers"][0]["byteLength"] <= len(chunks[1][1]), "Embedded GLB buffer is missing or truncated")
    return document

def load_checker(payload):
    specification = importlib.util.spec_from_file_location("reviewed_viewer_checker", payload / "viewer/check_native_viewer.py")
    module = importlib.util.module_from_spec(specification)
    specification.loader.exec_module(module)
    return module

def verify_inputs(payload, repo, work):
    request = inspect_request(payload, repo)
    target = work / "models"
    require(not target.exists(), "Use a fresh model staging directory")
    target.mkdir(parents=True)
    checker = load_checker(payload)
    mapping, checked = {}, {}
    for key in KEYS:
        asset = request["assets"][key]
        encoded = (payload / asset["data_file"]).read_bytes()
        require(len(encoded) <= 45 * 1024 * 1024, "Encoded model exceeds the input size limit")
        raw = base64.b64decode(b"".join(encoded.split()), validate=True)
        require(len(raw) == asset["byte_length"] and hashlib.sha256(raw).hexdigest() == asset["sha256"], "Decoded GLB differs from original: " + key)
        glb_document(raw)
        path = target / (key + ".glb")
        path.write_bytes(raw)
        metrics = checker.glb_metrics(path)
        require(metrics["triangles"] == asset["triangles"] <= asset["triangle_budget"], "Actual GLB scene count/budget mismatch: " + key)
        mapping[key] = str(path.resolve())
        checked[key] = {"sha256": asset["sha256"], "byte_length": len(raw), "triangle_budget": asset["triangle_budget"], **metrics}
    save(work / "models.json", mapping)
    save(work / "evidence/input_verification.json", {"format": "SERA_WEAPONS_PUBLIC_INPUT_CHECK_V1", "verified_at_utc": utc(), "request_sha256": sha(payload / "request.json"), "models": checked, "unique_glb_sha256_count": len({row["sha256"] for row in checked.values()}), "source_quad_proof": "Private sealed master review is separate; GLB triangle/2 does not prove original Quad topology", "public_release_approval": False})
    return checked

def fetch_verified(filename, expected_sha, directory):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / filename
    if not path.exists():
        temporary = path.with_suffix(path.suffix + ".part")
        try:
            with urllib.request.urlopen(OFFICIAL_RELEASE + filename, timeout=60) as source, temporary.open("wb") as output:
                shutil.copyfileobj(source, output, 1024 * 1024)
            require(sha(temporary) == expected_sha, "Official download checksum mismatch: " + filename)
            temporary.replace(path)
        finally:
            temporary.unlink(missing_ok=True)
    require(path.is_file() and not path.is_symlink() and sha(path) == expected_sha, "Cached official archive checksum mismatch: " + filename)
    return path

def install_runtime(work):
    archive = fetch_verified(GODOT_ARCHIVE, GODOT_SHA, work / "downloads")
    templates = fetch_verified(TEMPLATE_ARCHIVE, TEMPLATE_SHA, work / "downloads")
    root = work / "runtime"
    require(not root.exists(), "Runtime extraction requires a fresh directory")
    root.mkdir()
    executable = root / "Godot_v4.7.2-stable_linux.x86_64"
    with zipfile.ZipFile(archive) as package:
        with package.open(executable.name) as source, executable.open("wb") as output:
            shutil.copyfileobj(source, output)
    executable.chmod(0o755)
    data = root / "xdg-data"
    template_dir = data / "godot/export_templates/4.7.2.stable"
    template_dir.mkdir(parents=True)
    extracted = []
    with zipfile.ZipFile(templates) as package:
        for name in package.namelist():
            leaf = Path(name).name
            if name.startswith("templates/") and (leaf == "version.txt" or (leaf.startswith("web_") and leaf.endswith(".zip"))):
                require(Path(name).parts == ("templates", leaf), "Unexpected official template structure")
                with package.open(name) as source, (template_dir / leaf).open("wb") as output:
                    shutil.copyfileobj(source, output)
                extracted.append(leaf)
    require("web_release.zip" in extracted and "web_debug.zip" in extracted and "version.txt" in extracted, "Required Web templates were not extracted")
    version = subprocess.check_output([str(executable), "--version"], text=True).strip()
    require(version == "4.7.2.stable.official.ed1daf0bf", "Godot runtime identity mismatch")
    receipt = {"game_sha": GAME_SHA, "engine_archive_sha256": GODOT_SHA, "template_archive_sha256": TEMPLATE_SHA, "engine_version": version,
               "godot": str(executable.resolve()), "godot_binary_sha256": sha(executable), "xdg_data_home": str(data.resolve()), "web_templates": {name: sha(template_dir / name) for name in sorted(extracted)}}
    save(work / "runtime_receipt.json", receipt)
    save(work / "evidence/runtime_verification.json", {key: value for key, value in receipt.items() if key not in ("godot", "xdg_data_home")})

def command_log(arguments, path, env=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as output:
        result = subprocess.run(arguments, stdout=output, stderr=subprocess.STDOUT, env=env)
    require(result.returncode == 0, "Command failed; observed output is in " + str(path))
    return path.read_text(encoding="utf-8")

def assert_game(sera):
    require(git(sera, "rev-parse", "HEAD") == GAME_SHA, "Game checkout does not match the pinned canonical revision")
    require(not git(sera, "status", "--porcelain"), "Canonical game checkout was modified")

def build(payload, repo, sera, work):
    request = inspect_request(payload, repo)
    assert_game(sera)
    verification = load(work / "evidence/input_verification.json")
    require(verification["request_sha256"] == sha(payload / "request.json"), "Input request changed after verification")
    models = load(work / "models.json")
    require(set(models) == set(KEYS), "Staged model map changed")
    for key, path in models.items():
        require(Path(path).resolve() == (work / "models" / (key + ".glb")).resolve(), "Staged model path changed")
        require(sha(path) == request["assets"][key]["sha256"], "Staged GLB changed")
    runtime = load(work / "runtime_receipt.json")
    require(runtime["engine_archive_sha256"] == GODOT_SHA and runtime["template_archive_sha256"] == TEMPLATE_SHA, "Runtime receipt changed")
    require(sha(runtime["godot"]) == runtime["godot_binary_sha256"], "Runtime executable changed")
    for name, digest in runtime["web_templates"].items():
        require(sha(Path(runtime["xdg_data_home"]) / "godot/export_templates/4.7.2.stable" / name) == digest, "Web template changed")
    env = os.environ.copy()
    env.update({"XDG_DATA_HOME": runtime["xdg_data_home"], "XDG_CONFIG_HOME": str(work / "runtime/xdg-config"), "XDG_CACHE_HOME": str(work / "runtime/xdg-cache"), "PYTHONDONTWRITEBYTECODE": "1"})
    output = command_log([sys.executable, str(payload / "viewer/build_weapon_viewer.py"), "--sera", str(sera), "--models", str(work / "models.json"), "--stage", str(work / "native-stage"), "--site", str(work / "native-site"), "--godot", runtime["godot"], "--export"], work / "logs/native_export.log", env)
    require(not re.search(r"(?m)^\s*(ERROR|SCRIPT ERROR):", output), "Godot emitted an ERROR despite a successful process exit")
    command_log([sys.executable, str(payload / "viewer/check_native_viewer.py"), "--site", str(work / "native-site"), "--stage", str(work / "native-stage"), "--models", str(work / "models.json"), "--sera", str(sera), "--out", str(work / "browser-check"), "--scope", request["scope"]], work / "logs/browser_check.log", env)
    report = load(work / "browser-check/browser_check.json")
    require(report.get("browser_executed") is True and report.get("functional_checks_passed") is True, "Actual Chrome interaction checks are required")
    require(report["checker_sha256"] == request["code_sha256"]["viewer/check_native_viewer.py"], "Browser result belongs to a different checker")
    require(len(report["profiles"]) == 2 and all(row["passed"] is True and len(row["models"]) == 6 for row in report["profiles"]), "Incomplete Chrome profile/model coverage")
    assert_game(sera)
    site = work / "native-site"
    receipt = load(site / "preview_receipt.json")
    require(set(receipt["web_files"]) == WEB_FILES and set(regular_files(site)) == WEB_FILES | {"preview_receipt.json"}, "Unexpected public export file set")
    for name, digest in receipt["web_files"].items():
        require(sha(site / name) == digest, "Exported file changed after browser checks")
    require(report["preflight"]["receipt_sha256"] == sha(site / "preview_receipt.json"), "Receipt changed after browser checks")
    for key in KEYS:
        require(receipt["weapon_catalog"][key]["sha256"] == request["assets"][key]["sha256"], "Export catalog differs from public input")
    candidate = work / "candidate"
    require(not candidate.exists(), "Candidate output must be new")
    shutil.copytree(site, candidate / "site")
    summary = {"format": "SERA_WEAPONS_CHROME_SUMMARY_V1", "scope": request["scope"], "completed_at_utc": report["completed_at_utc"],
               "browser_version": report["browser_version"], "browser_executed": True, "functional_checks_passed": True,
               "sandbox_enabled": report["sandbox_enabled"], "software_graphics_requested": report["software_graphics_requested"],
               "checker_sha256": report["checker_sha256"], "observed_report_sha256": sha(work / "browser-check/browser_check.json"),
               "receipt_sha256": report["preflight"]["receipt_sha256"], "unique_glb_sha256_count": report["preflight"]["unique_glb_sha256_count"],
               "profiles": [{"name": row["profile"]["name"], "width": row["profile"]["width"], "height": row["profile"]["height"], "passed": row["passed"], "models": [model["key"] for model in row["models"]]} for row in report["profiles"]],
               "actual_android_verified": False, "public_https_verified": False, "aesthetic_review": "pending actual reviewer inspection", "game_adoption_approved": False}
    save(candidate / "site/browser_check_summary.json", summary)
    head = os.environ.get("PR_HEAD_SHA", "")
    base = os.environ.get("PR_BASE_SHA", "")
    require(re.fullmatch("[0-9a-f]{40}", head or "") and re.fullmatch("[0-9a-f]{40}", base or ""), "Actual PR commit identities are required")
    public = {"format": "SERA_WEAPONS_PORTAL_CANDIDATE_V1", "project": "sera-weapons", "preview_version": "R3-NATIVE", "scope": request["scope"],
              "source_stage": request["source_stage"], "approval_state": request["approval_state"], "source_request_sha256": sha(payload / "request.json"),
              "source_commit": head, "game_sha": GAME_SHA, "engine_version": runtime["engine_version"], "engine_archive_sha256": GODOT_SHA, "template_archive_sha256": TEMPLATE_SHA,
              "source_glb_sha256_by_key": {key: request["assets"][key]["sha256"] for key in KEYS}, "source_code_sha256": request["code_sha256"],
              "web_files": receipt["web_files"], "native_receipt_sha256": sha(candidate / "site/preview_receipt.json"), "browser_summary_sha256": sha(candidate / "site/browser_check_summary.json"),
              "actual_android_verified": False, "public_https_verified": False, "game_pixel_parity_verified": False, "aesthetic_review": "pending actual reviewer inspection"}
    save(candidate / "site/publication_manifest.json", public)
    save(candidate / "candidate_manifest.json", {"format": "SERA_WEAPONS_PORTAL_TRANSFER_V1", "source_commit": head, "base_commit": base, "request_sha256": sha(payload / "request.json"), "portal_manifest_before_sha256": request["portal_manifest_before_sha256"], "destination": DESTINATION, "site_files": {name: sha(path) for name, path in sorted(regular_files(candidate / "site").items())}})

def pr_context():
    require(os.environ.get("GITHUB_EVENT_NAME") == "pull_request", "Only an ordinary pull_request event is accepted")
    event = load(os.environ["GITHUB_EVENT_PATH"])
    pr = event["pull_request"]
    require(os.environ.get("GITHUB_REPOSITORY") == REPOSITORY and event["repository"]["full_name"] == REPOSITORY, "Unexpected target repository")
    require(pr["head"]["repo"]["full_name"] == REPOSITORY and pr["base"]["repo"]["full_name"] == REPOSITORY and pr["base"]["ref"] == "main", "Fork/base repository mismatch")
    require(re.fullmatch(BRANCH_RE, pr["head"]["ref"]), "Branch does not match the dedicated authoring prefix")
    require(re.fullmatch("[0-9a-f]{40}", pr["head"]["sha"]) and re.fullmatch("[0-9a-f]{40}", pr["base"]["sha"]), "Invalid event commit IDs")
    return pr

def allowed_generated(name):
    return name == "docs/previews.json" or name.startswith(DESTINATION + "/")

def stage_candidate(payload, repo, candidate):
    pr = pr_context()
    require(git(repo, "rev-parse", "HEAD") == pr["head"]["sha"] and not git(repo, "status", "--porcelain"), "PR checkout moved or is dirty")
    request = inspect_request(payload, repo)
    manifest = load(candidate / "candidate_manifest.json")
    require(manifest.get("format") == "SERA_WEAPONS_PORTAL_TRANSFER_V1" and manifest.get("destination") == DESTINATION, "Unexpected candidate format/path")
    require(manifest.get("source_commit") == pr["head"]["sha"] and manifest.get("base_commit") == pr["base"]["sha"], "Candidate was built from a different PR revision")
    require(manifest.get("request_sha256") == sha(payload / "request.json") and manifest.get("portal_manifest_before_sha256") == sha(repo / "docs/previews.json"), "Candidate/request/catalog binding mismatch")
    site = candidate / "site"
    require(set(regular_files(candidate)) == {"candidate_manifest.json"} | {"site/" + name for name in PUBLIC_FILES}, "Unapproved file in candidate artifact")
    require(set(manifest.get("site_files", {})) == PUBLIC_FILES, "Candidate public file manifest mismatch")
    for name, digest in manifest["site_files"].items():
        require(digest_value(digest) and sha(site / name) == digest, "Candidate SHA mismatch: " + name)
    public = load(site / "publication_manifest.json")
    summary = load(site / "browser_check_summary.json")
    receipt = load(site / "preview_receipt.json")
    require(public["source_request_sha256"] == sha(payload / "request.json") and public["source_commit"] == pr["head"]["sha"] and public["game_sha"] == GAME_SHA, "Published provenance mismatch")
    require(public["native_receipt_sha256"] == sha(site / "preview_receipt.json") and public["browser_summary_sha256"] == sha(site / "browser_check_summary.json"), "Published proof hash mismatch")
    require(summary["browser_executed"] is True and summary["functional_checks_passed"] is True and summary["receipt_sha256"] == sha(site / "preview_receipt.json"), "Real Chrome success proof is missing")
    for key in KEYS:
        require(public["source_glb_sha256_by_key"][key] == receipt["weapon_catalog"][key]["sha256"] == request["assets"][key]["sha256"], "Public model identity mismatch")
        require(receipt["weapon_catalog"][key]["triangles"] == request["assets"][key]["triangles"] <= int(key.split("_")[1]), "Public triangle budget mismatch")
    require(git(repo, "cat-file", "-e", pr["base"]["sha"] + ":" + DESTINATION, check=False).returncode != 0, "R3 version already exists in the PR base; keep it and prepare a new version")
    destination = repo / DESTINATION
    require(not destination.exists(), "Do not overwrite an existing version, including a prior successful candidate")
    catalog_path = repo / "docs/previews.json"
    catalog = load(catalog_path)
    require(catalog.get("schema") == "sera.preview.portal.v1" and isinstance(catalog.get("projects"), list), "Unexpected portal schema")
    matching = [item for item in catalog["projects"] if item["id"] == "sera-weapons"]
    require(len(matching) <= 1, "Duplicate project IDs")
    if matching:
        project = matching[0]
        require(project["tool"] == "modeling" and all(row["version"] != "R3-NATIVE" for row in project["versions"]), "Existing version must remain unchanged")
    else:
        project = {"id": "sera-weapons", "tool": "modeling", "title": "SERA 剣と盾 / 3段階LOD", "latest": None, "versions": []}
        catalog["projects"].append(project)
    shutil.copytree(site, destination)
    html = (destination / "index.html").read_bytes()
    version = {"version": "R3-NATIVE", "path": "previews/modeling/sera-weapons/r3-native/index.html",
               "status": "未承認試作・Godotネイティブ／Chrome操作確認済・HTTPSと実Android未確認",
               "description": "剣と盾の5000/2500/1000三角形予算。正規描画ソースを直接使用。6モデル入替・全視点・枠線/陰影・拡縮・マウス・タッチエミュレーションを実Chromeで確認。美観・実Android・公開HTTPS・ゲーム内同等性は別途審査。",
               "source_stage": request["source_stage"], "git_blob_sha": hashlib.sha1(f"blob {len(html)}\0".encode() + html).hexdigest(),
               "source_glb_sha256": request["assets"]["Sword_5000"]["sha256"], "source_glb_sha256_by_key": public["source_glb_sha256_by_key"],
               "native_export_commit": pr["head"]["sha"], "native_receipt_sha256": sha(destination / "preview_receipt.json"),
               "browser_check_summary_sha256": sha(destination / "browser_check_summary.json"), "publication_manifest_sha256": sha(destination / "publication_manifest.json"),
               "delivery_files_sha256": manifest["site_files"]}
    project["versions"].insert(0, version)
    project["latest"] = "R3-NATIVE"
    project["updated_at"] = utc()
    project["updated_for"] = "R3-NATIVE:" + str(len(project["versions"]))
    save(catalog_path, catalog)
    git(repo, "add", "--", "docs/previews.json", DESTINATION)
    changed = git(repo, "diff", "--cached", "--name-only").splitlines()
    require(changed and all(allowed_generated(name) for name in changed), "Refusing to commit unrelated paths")
    git(repo, "-c", "user.name=SERA native preview authoring", "-c", "user.email=41898282+github-actions[bot]@users.noreply.github.com", "commit", "-m", "Add verified R3 weapon native viewer candidate and portal history")
    print(json.dumps({"generated_commit": git(repo, "rev-parse", "HEAD"), "branch": pr["head"]["ref"], "committed_files": len(changed), "merged": False, "https_verified": False}))

def push_candidate(repo):
    pr = pr_context()
    require(git(repo, "rev-parse", "HEAD^") == pr["head"]["sha"] and not git(repo, "status", "--porcelain"), "Exactly one clean generated commit over the reviewed PR head is required")
    changed = git(repo, "diff", "--name-only", "HEAD^", "HEAD").splitlines()
    require(changed and all(allowed_generated(name) for name in changed), "Unrelated changes cannot be pushed")
    require(git(repo, "remote", "get-url", "origin").removesuffix(".git") == "https://github.com/" + REPOSITORY, "Unexpected push remote")
    require(os.environ.get("GH_TOKEN"), "A same-repository contents token is required for the final push")
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_TRACE") and key != "GIT_CURL_VERBOSE"}
    authorization = base64.b64encode(("x-access-token:" + env["GH_TOKEN"]).encode()).decode()
    env.update({"GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "http.https://github.com/.extraheader", "GIT_CONFIG_VALUE_0": "AUTHORIZATION: basic " + authorization})
    remote = git(repo, "ls-remote", "origin", "refs/heads/" + pr["head"]["ref"], env=env)
    require(remote.split()[0] == pr["head"]["sha"], "PR branch moved; rebuild from its new head instead of force-pushing")
    git(repo, "push", "origin", "HEAD:refs/heads/" + pr["head"]["ref"], env=env)
    print(json.dumps({"pushed_commit": git(repo, "rev-parse", "HEAD"), "branch": pr["head"]["ref"], "merged": False, "deployed": False}))

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("verify", "runtime", "build", "stage", "push"))
    parser.add_argument("--payload", type=Path)
    parser.add_argument("--repo", type=Path)
    parser.add_argument("--work", type=Path)
    parser.add_argument("--sera", type=Path)
    parser.add_argument("--candidate", type=Path)
    args = parser.parse_args()
    for name in ("payload", "repo", "work", "sera", "candidate"):
        if getattr(args, name) is not None:
            setattr(args, name, getattr(args, name).resolve())
    if args.command == "verify":
        verify_inputs(args.payload, args.repo, args.work)
    elif args.command == "runtime":
        install_runtime(args.work)
    elif args.command == "build":
        build(args.payload, args.repo, args.sera, args.work)
    elif args.command == "stage":
        stage_candidate(args.payload, args.repo, args.candidate)
    else:
        push_candidate(args.repo)

if __name__ == "__main__":
    main()
