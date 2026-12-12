#!/usr/bin/env python3
"""Build and stage one native SERA weapon preview; no model generation or approval."""
import argparse
import base64
import copy
import datetime
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import signal
import shutil
import struct
import subprocess
import sys
from types import SimpleNamespace
import urllib.request
import zipfile

sys.dont_write_bytecode = True
REPOSITORY = "shejklgaia-png/Create_Tool"
GAME_SHA = "748a347239e50183e93779045753f9242745e610"
BRANCH_RE = r"sera-weapons-r3-native/[a-z0-9][a-z0-9-]*"
DESTINATION = "docs/previews/modeling/sera-weapons/r3-native"
KEYS = [f"{kind}_{budget}" for kind in ("Sword", "Shield") for budget in (5000, 2500, 1000)]
PROFILE_NAMES = ("desktop", "mobile_touch_emulation")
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

def export_viewer(payload, repo, sera, work):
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
    assert_game(sera)
    validate_site(work, request)
    checked = load_checker(payload).preflight(SimpleNamespace(site=work / "native-site", stage=work / "native-stage", models=work / "models.json", sera=sera, viewer_source=payload / "viewer"))
    save(work / "evidence/export_preflight.json", checked)
    files = {directory + "/" + name: sha(path) for directory in ("native-site", "native-stage", "models") for name, path in regular_files(work / directory).items()}
    for name in ("models.json", "runtime_receipt.json", "evidence/input_verification.json", "evidence/runtime_verification.json", "evidence/export_preflight.json"):
        files[name] = sha(work / name)
    save(work / "export_bundle.json", {"format": "SERA_WEAPONS_NATIVE_EXPORT_BUNDLE_V1", "completed_at_utc": utc(),
         "request_sha256": sha(payload / "request.json"), "source_commit": os.environ["PR_HEAD_SHA"], "base_commit": os.environ["PR_BASE_SHA"],
         "game_sha": GAME_SHA, "code_sha256": request["code_sha256"], "source_glb_sha256_by_key": {key: request["assets"][key]["sha256"] for key in KEYS}, "files": files})

def validate_site(work, request):
    site = work / "native-site"
    receipt = load(site / "preview_receipt.json")
    require(set(receipt["web_files"]) == WEB_FILES and set(regular_files(site)) == WEB_FILES | {"preview_receipt.json"}, "Unexpected public export file set")
    for name, digest in receipt["web_files"].items():
        require(sha(site / name) == digest, "Exported file changed: " + name)
    for key in KEYS:
        require(receipt["weapon_catalog"][key]["sha256"] == request["assets"][key]["sha256"], "Export catalog differs from public input")
    return receipt

def preflight_identity(preflight):
    result = copy.deepcopy(preflight)
    # Runner absolute paths are not portable identity. Do not strip resource
    # paths, hashes, mesh counts or any other observed preflight field.
    for item in result["catalog"].values():
        item.pop("original_path", None)
    return result

def verify_export_bundle(payload, repo, sera, work):
    request = inspect_request(payload, repo)
    assert_game(sera)
    bundle = load(work / "export_bundle.json")
    require(bundle["format"] == "SERA_WEAPONS_NATIVE_EXPORT_BUNDLE_V1", "Unexpected export bundle")
    require(bundle["request_sha256"] == sha(payload / "request.json") and bundle["code_sha256"] == request["code_sha256"], "Export/source request changed")
    require(bundle["source_commit"] == os.environ["PR_HEAD_SHA"] and bundle["base_commit"] == os.environ["PR_BASE_SHA"] and bundle["game_sha"] == GAME_SHA, "Export belongs to a different revision")
    require(bundle["source_glb_sha256_by_key"] == {key: request["assets"][key]["sha256"] for key in KEYS}, "Export model identities changed")
    for name, digest in bundle["files"].items():
        relative = Path(name)
        require(not relative.is_absolute() and ".." not in relative.parts and digest_value(digest), "Unsafe export member")
        path = work / relative
        require(path.is_file() and not path.is_symlink() and sha(path) == digest, "Export member changed: " + name)
    for directory in ("native-site", "native-stage", "models"):
        expected = {name.removeprefix(directory + "/") for name in bundle["files"] if name.startswith(directory + "/")}
        require(set(regular_files(work / directory)) == expected, "Export member inventory changed: " + directory)
    runtime = load(work / "runtime_receipt.json")
    require(runtime["engine_archive_sha256"] == GODOT_SHA and runtime["template_archive_sha256"] == TEMPLATE_SHA and runtime["engine_version"] == "4.7.2.stable.official.ed1daf0bf", "Export runtime identity changed")
    validate_site(work, request)
    # Leave the immutable build-host models.json untouched; only this new map
    # points the same verified bytes at the current runner's paths.
    models = {key: str((work / "models" / (key + ".glb")).resolve()) for key in KEYS}
    for key, path in models.items():
        require(sha(path) == request["assets"][key]["sha256"], "Transferred model changed: " + key)
    save(work / "browser_models.json", models)
    checker = load_checker(payload)
    preflight = checker.preflight(SimpleNamespace(site=work / "native-site", stage=work / "native-stage", models=work / "browser_models.json", sera=sera, viewer_source=payload / "viewer"))
    require(preflight_identity(preflight) == preflight_identity(load(work / "evidence/export_preflight.json")), "Portable export preflight changed")
    return request, bundle, preflight, checker

def browser_command(payload, sera, work, out, scope, selected=None):
    arguments = [sys.executable, str(payload / "viewer/check_native_viewer.py"), "--site", str(work / "native-site"), "--stage", str(work / "native-stage"), "--models", str(work / "browser_models.json"), "--sera", str(sera), "--out", str(out), "--scope", scope]
    if selected:
        arguments += ["--model", selected[0], "--profile", selected[1]]
    return arguments

def timed_browser(arguments, folder, timeout):
    require(60 <= timeout <= 1200, "Browser timeout must leave time for artifact upload within the 30-minute job")
    started = utc()
    timed_out = False
    log = folder / "browser_check.log"
    with log.open("w", encoding="utf-8") as output:
        process = subprocess.Popen(arguments, stdout=output, stderr=subprocess.STDOUT, start_new_session=True)
        try:
            returncode = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait(timeout=10)
            returncode = 124
    execution = {"command": arguments, "started_at_utc": started, "completed_at_utc": utc(), "timeout_seconds": timeout,
                 "timed_out": timed_out, "exit_code": returncode, "process_returncode": process.returncode, "log_sha256": sha(log)}
    save(folder / "browser_execution.json", execution)
    require(returncode == 0, "Browser checker timed out or failed; partial evidence and execution record are retained")
    return execution

def browser_case(payload, repo, sera, work, key, profile, timeout):
    folder = work / "browser-case"
    folder.mkdir(parents=True, exist_ok=True)
    require(not (folder / "case_binding.json").exists() and not (folder / "browser-check").exists(), "Use a fresh browser case output")
    binding = {"format": "SERA_WEAPONS_BROWSER_CASE_BINDING_V1", "model": key, "profile": profile, "started_at_utc": utc(), "status": "verifying_inputs"}
    try:
        request, bundle, preflight, checker = verify_export_bundle(payload, repo, sera, work)
        require(key in KEYS and profile in PROFILE_NAMES, "Unknown selected browser case")
        binding.update({"export_bundle_sha256": sha(work / "export_bundle.json"), "request_sha256": bundle["request_sha256"],
                        "source_commit": bundle["source_commit"], "base_commit": bundle["base_commit"], "game_sha": GAME_SHA,
                        "code_sha256": bundle["code_sha256"], "source_glb_sha256_by_key": bundle["source_glb_sha256_by_key"],
                        "receipt_sha256": preflight["receipt_sha256"], "status": "browser_running"})
        save(folder / "case_binding.json", binding)
        execution = timed_browser(browser_command(payload, sera, work, folder / "browser-check", request["scope"], (key, profile)), folder, timeout)
        report = load(folder / "browser-check/browser_check.json")
        require(report.get("browser_executed") is True and report.get("functional_checks_passed") is True, "Selected case was not completed")
        require(report["selected_models"] == [key] and report["selected_profiles"] == [profile], "Checker selected a different case")
        require(preflight_identity(report["preflight"]) == preflight_identity(preflight), "Browser case preflight changed")
        assert_game(sera)
        binding["status"] = "completed"
    except Exception as exc:
        binding["status"] = "failed"
        binding["failure"] = type(exc).__name__ + ": " + str(exc)
        raise
    finally:
        binding["completed_at_utc"] = utc()
        for name, field in (("browser-check/browser_check.json", "report_sha256"), ("browser_execution.json", "execution_sha256")):
            if (folder / name).is_file():
                binding[field] = sha(folder / name)
        save(folder / "case_binding.json", binding)

def create_candidate(payload, repo, sera, work, report):
    request = inspect_request(payload, repo)
    runtime = load(work / "runtime_receipt.json")
    require(report.get("browser_executed") is True and report.get("functional_checks_passed") is True, "Actual Chrome interaction checks are required")
    require(report["checker_sha256"] == request["code_sha256"]["viewer/check_native_viewer.py"], "Browser result belongs to a different checker")
    require(len(report["profiles"]) == 2 and {row["profile"]["name"] for row in report["profiles"]} == set(PROFILE_NAMES)
            and all(row["passed"] is True and len(row["models"]) == 6 and {model["key"] for model in row["models"]} == set(KEYS) for row in report["profiles"]), "Incomplete Chrome profile/model coverage")
    assert_game(sera)
    site = work / "native-site"
    receipt = validate_site(work, request)
    require(report["preflight"]["receipt_sha256"] == sha(site / "preview_receipt.json"), "Receipt changed after browser checks")
    candidate = work / "candidate"
    require(not candidate.exists(), "Candidate output must be new")
    shutil.copytree(site, candidate / "site")
    summary = {"format": "SERA_WEAPONS_CHROME_SUMMARY_V1", "scope": request["scope"], "completed_at_utc": report["completed_at_utc"],
               "browser_version": report["browser_version"], "browser_executed": True, "functional_checks_passed": True,
               "sandbox_enabled": report["sandbox_enabled"], "software_graphics_requested": report["software_graphics_requested"],
               "input_wait_policy": copy.deepcopy(report["input_wait_policy"]),
               "input_timing_observations": {"recorded_input_count": sum(len(model["input_timings"]) for row in report["profiles"] for model in row["models"]) + sum(len(row.get("selection_sequence", {}).get("input_timings", [])) for row in report["profiles"]),
                                             "over_10_seconds_count": sum(item["over_10_seconds"] for row in report["profiles"] for model in row["models"] for item in model["input_timings"]) + sum(item["over_10_seconds"] for row in report["profiles"] for item in row.get("selection_sequence", {}).get("input_timings", [])),
                                             "performance_gate_pass": False},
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

def validate_browser_case(folder, request, bundle, bundle_sha, preflight, checker):
    # Inspect actual reports without replacing a failed/partial observation.
    regular_files(folder)
    binding = load(folder / "case_binding.json")
    require(binding.get("format") == "SERA_WEAPONS_BROWSER_CASE_BINDING_V1" and binding.get("status") == "completed", "Missing or failed browser case binding")
    key, profile = binding["model"], binding["profile"]
    require(key in KEYS and profile in PROFILE_NAMES, "Unexpected matrix case")
    for field in ("request_sha256", "source_commit", "base_commit", "game_sha", "code_sha256", "source_glb_sha256_by_key"):
        require(binding[field] == bundle[field], "Case input identity differs: " + field)
    require(binding["export_bundle_sha256"] == bundle_sha and binding["receipt_sha256"] == preflight["receipt_sha256"], "Case export/receipt binding mismatch")
    execution = load(folder / "browser_execution.json")
    require(sha(folder / "browser_execution.json") == binding["execution_sha256"] and execution["exit_code"] == 0 and execution["timed_out"] is False, "Case did not finish successfully")
    require(sha(folder / "browser_check.log") == execution["log_sha256"], "Case log changed")
    source = folder / "browser-check"
    report = load(source / "browser_check.json")
    require(sha(source / "browser_check.json") == binding["report_sha256"], "Actual case report changed")
    require(report.get("format") == "SERA_WEAPONS_VIEWER_BROWSER_CHECK_V1" and report["scope"] == request["scope"], "Wrong case report/scope")
    require(report.get("status") == "functional_checks_completed" and report["browser_executed"] is True and report["functional_checks_passed"] is True, "Actual browser case is not a pass")
    require(report["actual_android_verified"] is False and report["public_https_verified"] is False and report["release_approval"] is False, "Case claims an unperformed approval")
    require(report["checker_sha256"] == request["code_sha256"]["viewer/check_native_viewer.py"] and report["capture_mode"] == checker.CAPTURE_MODE, "Case used a different checker/capture method")
    require(report["sandbox_enabled"] is True and report["software_graphics_requested"] == "ANGLE SwiftShader", "Browser sandbox/rendering conditions changed")
    require(report["input_wait_policy"]["functional_wait_timeout_ms"] == checker.INPUT_TIMEOUT_MS
            and report["input_wait_policy"]["slow_input_record_threshold_seconds"] == checker.SLOW_INPUT_SECONDS
            and report["input_wait_policy"]["performance_gate_pass"] is False, "Functional wait policy or performance scope changed")
    require(report["selected_models"] == [key] and report["selected_profiles"] == [profile], "Case selection differs from the matrix")
    require(preflight_identity(report["preflight"]) == preflight_identity(preflight), "Case preflight differs beyond runner-local paths")
    scope = report["test_scope"]
    require(scope["mode"] == "selected_cases" and scope["preflight_models"] == KEYS and scope["requested_cases"] == [{"model": key, "profile": profile}], "Case coverage request changed")
    require(scope["requested_case_count"] == scope["observed_case_count"] == scope["passed_case_count"] == 1
            and scope["full_matrix_case_count"] == 12 and scope["full_matrix_requested"] is False
            and scope["full_matrix_functional_checks_passed"] is False
            and scope["observed_cases"] == [{"model": key, "profile": profile, "passed": True}], "Subset report incorrectly claims full coverage")
    require(len(report["profiles"]) == 1, "Case contains an unexpected profile")
    row = report["profiles"][0]
    expected_profile = next(item for item in checker.PROFILES if item["name"] == profile)
    require(row["profile"] == expected_profile and row["passed"] is True and row["actual_android"] is False, "Wrong or failed profile")
    require(all(row.get(field) == [] for field in ("page_errors", "request_errors", "http_errors", "application_errors"))
            and not any(item["type"] == "error" for item in row["console"]), "Observed browser errors remain")
    catalog = report["preflight"]["catalog"]
    require(not checker.identity_errors(row["initial_state"], "Sword_5000", catalog["Sword_5000"]), "Wrong initial model")
    require(len(row["models"]) == 1 and row["models"][0]["key"] == key, "Missing or duplicate selected model")
    model = row["models"][0]
    require(model["passed"] is True and model["expected"] == catalog[key] and not checker.identity_errors(model["selected"], key, catalog[key]), "Selected GLB state differs from its actual source")
    model_dir = source / profile / key
    require(load(model_dir / "model_check.json") == model and load(source / profile / "profile_check.json") == row, "Original case/profile records disagree")
    # Preserve every existing view/toggle/zoom/mouse-or-touch action. Additional
    # sequential switching is checked separately, without inventing case passes.
    expected_views = [[float(value) for value in item.split(",")] for item in re.findall(r'data-view="([^"]+)"', (Path(checker.__file__).parent / "weapon_controls.html").read_text())]
    gestures = ["emulated one-finger drag", "emulated two-finger pinch", "emulated two-finger pan"] if expected_profile["touch"] else ["mouse drag", "mouse wheel"]
    require([item["action"] for item in model["operations"]] == ["view"] * len(expected_views) + ["outline off", "shade off", "zoom in"] + gestures, "Browser actions were omitted or changed")
    require([item["requested"] for item in model["operations"] if item["action"] == "view"] == expected_views and len(expected_views) >= 6, "View coverage changed")
    for operation in model["operations"]:
        for field in ("observed", "before", "after"):
            if field in operation:
                require(not checker.identity_errors(operation[field], key, catalog[key]), "Operation selected a different GLB")
        if operation["action"] in ("outline off", "shade off", "zoom in"):
            require(operation["canvas_difference"]["changed"] is True, "A visual interaction had no observed pixel change")
    captures = {f"view_{i:02d}" for i in range(len(expected_views))} | {"toggle_baseline", "outline_off", "shade_off", "zoom_baseline", "zoom_in"}
    captures |= {"touch_orbit", "touch_pinch", "touch_pan"} if expected_profile["touch"] else {"mouse_orbit", "mouse_wheel_zoom"}
    require(set(model["screenshots"]) == captures, "Browser screenshot coverage changed")
    image_files = {"model_check.json"}
    for capture in model["screenshots"].values():
        require(not checker.identity_errors(capture["state"], key, catalog[key]), "Screenshot state belongs to a different GLB")
        require(capture["capture_mode"] == checker.CAPTURE_MODE and capture["source_page_sha256"] == capture["page_sha256"]
                and capture["geometry_stable_across_capture"] is True, "Canvas pixels do not bind to the actual page frame")
        for field in ("page", "canvas"):
            name = capture[field]
            require(Path(name).name == name and name.endswith(".png"), "Unsafe screenshot member")
            require(sha(model_dir / name) == capture[field + "_sha256"], "Actual screenshot bytes changed")
            image_files.add(name)
    require(set(regular_files(model_dir)) == image_files, "Unexpected/missing model evidence files")
    if key == "Sword_5000":
        sequence = row["selection_sequence"]
        require(sequence["format"] == "SERA_WEAPONS_SELECTION_SEQUENCE_V1" and sequence["passed"] is True
                and sequence["requested_keys"] == KEYS and sequence["full_case_coverage"] is False
                and sequence["additional_screenshots"] is False, "Full sequential model switching is missing")
        require([step["key"] for step in sequence["steps"]] == KEYS, "Sequential switching order/coverage changed")
        for step in sequence["steps"]:
            ui = step["selection_ui"]
            require(step["passed"] is True and step["framing_reset"] is True and step["identity_errors"] == []
                    and not checker.identity_errors(step["observed"], step["key"], catalog[step["key"]]), "Sequential model identity failed")
            require(step["observed"]["zoom"] == 1 and step["observed"]["pan"] == [0, 0]
                    and ui == {"kind_pressed": "true", "budget_pressed": "true", "active_kind_count": 1, "active_budget_count": 1}, "Sequential selection controls/framing did not reset")
    return (key, profile), report, row, model_dir

def aggregate_browser_cases(payload, repo, sera, work, cases):
    attempt = {"format": "SERA_WEAPONS_BROWSER_AGGREGATION_ATTEMPT_V1", "started_at_utc": utc(), "completed": False}
    try:
        request, bundle, preflight, checker = verify_export_bundle(payload, repo, sera, work)
        require(cases.is_dir(), "Case artifacts were not downloaded")
        folders = sorted(path for path in cases.iterdir() if path.is_dir())
        require(len(folders) == 12, "Exactly twelve observed matrix artifacts are required")
        observed = {}
        for folder in folders:
            pair, report, profile, model_dir = validate_browser_case(folder, request, bundle, sha(work / "export_bundle.json"), preflight, checker)
            require(pair not in observed, "Duplicate model/profile case")
            observed[pair] = (folder, report, profile, model_dir)
        require(set(observed) == {(key, profile) for key in KEYS for profile in PROFILE_NAMES}, "Matrix case coverage is incomplete")
        # Version, capture, sandbox and software-rendering conditions must agree.
        first = observed[(KEYS[0], PROFILE_NAMES[0])][1]
        for _, report, _, _ in observed.values():
            for field in ("browser_version", "installed_version", "capture_mode", "checker_sha256", "sandbox_enabled", "software_graphics_requested", "input_wait_policy"):
                require(report[field] == first[field], "Browser case environment differs: " + field)
        output = work / "browser-check"
        require(not output.exists(), "Aggregation output must be new; keep older partial evidence")
        output.mkdir()
        merged = {field: copy.deepcopy(first[field]) for field in ("format", "scope", "browser_version", "installed_version", "capture_mode", "checker_sha256", "sandbox_enabled", "software_graphics_requested", "input_wait_policy")}
        merged.update({"started_at_utc": min(item[1]["started_at_utc"] for item in observed.values()),
                       "completed_at_utc": max(item[1]["completed_at_utc"] for item in observed.values()), "aggregated_at_utc": utc(),
                       "browser_executed": True, "functional_checks_passed": True, "status": "functional_checks_completed",
                       "selected_models": KEYS, "selected_profiles": list(PROFILE_NAMES), "preflight": first["preflight"], "profiles": [],
                       "actual_android_verified": False, "public_https_verified": False, "release_approval": False,
                       "aesthetic_review": "pending actual reviewer inspection", "case_evidence": [],
                       "aggregation_scope": "Twelve real isolated full cases; each profile also preserves one actual six-model sequential-selection check. Original reports are retained, not rewritten."})
        requested = [{"model": key, "profile": profile} for profile in PROFILE_NAMES for key in KEYS]
        merged["test_scope"] = {"mode": "full_matrix", "preflight_models": KEYS, "requested_cases": requested,
                                "requested_case_count": 12, "full_matrix_case_count": 12, "full_matrix_requested": True,
                                "observed_cases": [{**item, "passed": True} for item in requested], "observed_case_count": 12,
                                "passed_case_count": 12, "full_matrix_functional_checks_passed": True,
                                "functional_checks_passed_means": "All twelve independently observed requested cases passed and their exact input bytes, actions, images, identities and sequential-selection checks were validated."}
        for profile in PROFILE_NAMES:
            _, _, base_profile, _ = observed[("Sword_5000", profile)]
            combined = copy.deepcopy(base_profile)
            combined["models"], combined["console"], combined["case_sessions"] = [], [], []
            for key in KEYS:
                folder, report, row, model_dir = observed[(key, profile)]
                combined["models"].append(copy.deepcopy(row["models"][0]))
                combined["console"].extend(copy.deepcopy(row["console"]))
                combined["case_sessions"].append({"key": key, "target_url": report["target_url"], "layout": row["layout"], "initial_state": row["initial_state"]})
                shutil.copytree(model_dir, output / profile / key)
                for name, original in regular_files(model_dir).items():
                    require(sha(original) == sha(output / profile / key / name), "Copied image/model evidence changed bytes")
                saved = output / "case_reports" / profile / key
                saved.mkdir(parents=True)
                for source, destination in ((folder / "case_binding.json", "case_binding.json"), (folder / "browser_execution.json", "browser_execution.json"),
                                            (folder / "browser_check.log", "browser_check.log"), (folder / "browser-check/browser_check.json", "browser_check.json"),
                                            (folder / "browser-check" / profile / "profile_check.json", "profile_check.json")):
                    shutil.copy2(source, saved / destination)
                    require(sha(source) == sha(saved / destination), "Evidence copy changed bytes")
                merged["case_evidence"].append({"model": key, "profile": profile, "report": (saved / "browser_check.json").relative_to(output).as_posix(),
                                               "report_sha256": sha(saved / "browser_check.json"), "binding_sha256": sha(saved / "case_binding.json"),
                                               "source_request_sha256": bundle["request_sha256"], "source_commit": bundle["source_commit"],
                                               "export_bundle_sha256": sha(work / "export_bundle.json")})
            save(output / profile / "profile_check.json", combined)
            merged["profiles"].append(combined)
        merged["limits"] = "Observed desktop Chrome and touch emulation, not real Android/HTTPS/artwork/game adoption. Each raw case report is preserved. Runner-local original paths may differ; exact source/export/model hashes and all six canonical preflights must agree."
        save(output / "browser_check.json", merged)
        assert_game(sera)
        create_candidate(payload, repo, sera, work, merged)
        attempt.update({"completed": True, "case_count": 12, "browser_report_sha256": sha(output / "browser_check.json"), "candidate_created": True})
    except Exception as exc:
        attempt["failure"] = type(exc).__name__ + ": " + str(exc)
        raise
    finally:
        attempt["completed_at_utc"] = utc()
        save(work / "evidence/aggregation_attempt.json", attempt)

def build(payload, repo, sera, work):
    """Retain the original single-host entry; CI uses export/case/aggregate."""
    export_viewer(payload, repo, sera, work)
    request, _, _, _ = verify_export_bundle(payload, repo, sera, work)
    command_log(browser_command(payload, sera, work, work / "browser-check", request["scope"]), work / "logs/browser_check.log")
    create_candidate(payload, repo, sera, work, load(work / "browser-check/browser_check.json"))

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
    parser.add_argument("command", choices=("verify", "runtime", "build", "export", "browser-case", "aggregate", "stage", "push"))
    parser.add_argument("--payload", type=Path)
    parser.add_argument("--repo", type=Path)
    parser.add_argument("--work", type=Path)
    parser.add_argument("--sera", type=Path)
    parser.add_argument("--candidate", type=Path)
    parser.add_argument("--cases", type=Path)
    parser.add_argument("--model", choices=KEYS)
    parser.add_argument("--profile", choices=PROFILE_NAMES)
    parser.add_argument("--timeout-seconds", type=int, default=1200)
    args = parser.parse_args()
    for name in ("payload", "repo", "work", "sera", "candidate", "cases"):
        if getattr(args, name) is not None:
            setattr(args, name, getattr(args, name).resolve())
    if args.command == "verify":
        verify_inputs(args.payload, args.repo, args.work)
    elif args.command == "runtime":
        install_runtime(args.work)
    elif args.command == "build":
        build(args.payload, args.repo, args.sera, args.work)
    elif args.command == "export":
        export_viewer(args.payload, args.repo, args.sera, args.work)
    elif args.command == "browser-case":
        browser_case(args.payload, args.repo, args.sera, args.work, args.model, args.profile, args.timeout_seconds)
    elif args.command == "aggregate":
        aggregate_browser_cases(args.payload, args.repo, args.sera, args.work, args.cases)
    elif args.command == "stage":
        stage_candidate(args.payload, args.repo, args.candidate)
    else:
        push_candidate(args.repo)

if __name__ == "__main__":
    main()
