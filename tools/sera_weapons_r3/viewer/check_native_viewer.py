#!/usr/bin/env python3
"""Inspect a real six-entry Godot Web viewer in Chrome; never approve artwork.

Run on the dedicated execution host after exporting the viewer. --preflight-only
checks files and hashes without claiming that a browser was launched.
Optional --model and --profile select browser cases only. Every invocation still
preflights all six GLBs and canonical sources; a subset pass is not a full pass.
"""
import argparse
from collections import defaultdict
import datetime
import functools
import hashlib
import http.server
import io
import json
import math
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import threading
import time
import traceback

KEYS = [f"{kind}_{budget}" for kind in ("Sword", "Shield") for budget in (5000, 2500, 1000)]
PROFILES = [
    {"name": "desktop", "width": 1280, "height": 900, "touch": False},
    {"name": "mobile_touch_emulation", "width": 375, "height": 812, "touch": True},
]
RENDERER_REQUIRED = {
    "scripts/sera_view_edges.gd", "scripts/sera_scene_id_outlines.gd",
    "scripts/sera_outline_standard.gd", "scripts/sera_part_preview_lighting.gd",
    "shaders/sera_visible_mesh_id_outline_core.gdshaderinc",
}
CAPTURE_MODE = "actual_page_screenshot_with_exact_canvas_crop"
INPUT_TIMEOUT_MS = 30000
SLOW_INPUT_SECONDS = 10.0
CAPTURE_GEOMETRY_JS = """() => {
  const c=document.querySelector('#canvas'),r=c.getBoundingClientRect();
  return {device_pixel_ratio:devicePixelRatio,scroll_x:scrollX,scroll_y:scrollY,
    viewport:{width:innerWidth,height:innerHeight},
    drawing_buffer:{width:c.width,height:c.height},
    runtime_viewport:window.seraState ? window.seraState.viewport_size : null,
    canvas:{x:r.x,y:r.y,width:r.width,height:r.height,right:r.right,bottom:r.bottom}};
}"""

def require(condition, message):
    if not condition:
        raise ValueError(message)

def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()

def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def member(root, relative):
    relative = Path(relative)
    require(not relative.is_absolute() and ".." not in relative.parts, "Unsafe manifest member")
    result = (root / relative).resolve(strict=True)
    require(result.is_file() and result.is_relative_to(root.resolve()), "Manifest member leaves its directory")
    return result

def glb_metrics(path):
    """Count actual mesh instances in the active glTF scene, not mesh definitions."""
    data = Path(path).read_bytes()
    require(len(data) >= 20 and data[:4] == b"glTF", "Expected a binary glTF")
    version, length = struct.unpack_from("<II", data, 4)
    require(version == 2 and length == len(data), "Invalid GLB header/length")
    json_length, chunk_type = struct.unpack_from("<II", data, 12)
    require(chunk_type == 0x4E4F534A and 20 + json_length <= len(data), "Invalid GLB JSON chunk")
    document = json.loads(data[20:20 + json_length])
    mesh_counts = []
    for mesh in document.get("meshes", []):
        count = 0
        for primitive in mesh["primitives"]:
            require(primitive.get("mode", 4) == 4, "Only triangle primitives are expected")
            accessor = primitive["indices"] if "indices" in primitive else primitive["attributes"]["POSITION"]
            vertices = document["accessors"][accessor]["count"]
            require(type(vertices) is int and vertices > 0 and vertices % 3 == 0, "Invalid triangle accessor count")
            count += vertices // 3
        mesh_counts.append(count)
    scenes = document.get("scenes", [])
    scene_index = document.get("scene", 0)
    require(scenes and 0 <= scene_index < len(scenes), "No active GLB scene")
    pending = list(scenes[scene_index].get("nodes", []))
    visited = set()
    triangles = 0
    instances = 0
    while pending:
        index = pending.pop()
        require(index not in visited, "Repeated/cyclic active glTF node")
        visited.add(index)
        node = document["nodes"][index]
        if "mesh" in node:
            triangles += mesh_counts[node["mesh"]]
            instances += 1
        pending.extend(node.get("children", []))
    require(instances > 0 and triangles > 0, "No rendered meshes in active scene")
    return {"triangles": triangles, "mesh_instances": instances, "mesh_definitions": len(mesh_counts)}

def preflight(args):
    receipt_path = args.site / "preview_receipt.json"
    receipt = load(receipt_path)
    require(receipt.get("format") == "SERA_NATIVE_PREVIEW_V2", "Unexpected preview receipt format")
    require(receipt.get("render_policy") == "SERA_GAME_NATIVE_RENDER_REQUIRED_V1", "Canonical native renderer policy missing")
    require(receipt.get("exported") is True, "Viewer is not exported")
    require(str(receipt.get("engine_version", "")).startswith("4.7.2.stable"), "Godot 4.7.2 export required")
    require(receipt.get("canvas_sizing", {}).get("canvas_resize_policy") == 0, "Export must size the drawing buffer from the actual CSS canvas")
    configurations = re.findall(r'(?m)^const GODOT_CONFIG = (\{[^\n]+\});[ \t]*$', (args.site / "index.html").read_text())
    require(len(configurations) == 1 and json.loads(configurations[0]).get("canvasResizePolicy") == 0, "Actual exported HTML still uses window-sized canvas resizing")
    require(receipt.get("weapon_builder_sha256") == sha(args.viewer_source / "build_weapon_viewer.py"), "Weapon builder differs from the actual exported receipt")
    catalog = receipt.get("weapon_catalog", {})
    originals = load(args.models)
    require(set(catalog) == set(KEYS) == set(originals), "Exactly the six weapon/LOD catalog entries are required")
    catalog_path = args.stage / "weapon_catalog.json"
    require(load(catalog_path) == catalog, "Stage catalog differs from site receipt")
    if "weapon_catalog_sha256" in receipt:
        require(sha(catalog_path) == receipt["weapon_catalog_sha256"], "Catalog file SHA mismatch")
    checked = {}
    duplicate_groups = defaultdict(list)
    for key in KEYS:
        original = Path(originals[key]).resolve(strict=True)
        entry = catalog[key]
        digest = sha(original)
        require(digest == entry["sha256"], key + ": original GLB differs from catalog SHA")
        require(sha(args.stage / "assets" / (key + ".glb")) == digest, key + ": staged asset differs from original")
        metrics = glb_metrics(original)
        require(metrics["triangles"] == entry["triangles"] and 0 < metrics["triangles"] <= int(key.split("_")[1]), key + ": triangle count or budget mismatch")
        require(metrics["triangles"] % 2 == 0 and entry["quads"] == metrics["triangles"] // 2, key + ": catalog quad conversion mismatch")
        item = {**entry, **metrics, "original_path": str(original), "original_sha256": digest, "original_quad_proof": "not supplied; triangle/2 alone is not proof of an all-quad master"}
        evidence_file = original.parent / "quad_evidence.json"
        geometry_file = original.parent / "quad_geometry.json"
        if evidence_file.exists() or geometry_file.exists():
            require(evidence_file.is_file() and geometry_file.is_file(), key + ": source quad evidence is incomplete")
            evidence = load(evidence_file)
            geometry = load(geometry_file)
            require(evidence.get("files", {}).get("model.glb") == digest, key + ": source quad evidence does not bind this actual GLB SHA")
            require(evidence.get("files", {}).get("quad_geometry.json") == sha(geometry_file), key + ": source quad geometry SHA differs from evidence")
            rows = geometry.get("parts", [])
            require(geometry.get("passed") is True and rows and all(row.get("passed") is True and row.get("non_quads") == 0 for row in rows), key + ": supplied source quad proof failed")
            count = sum(row["faces"] for row in rows)
            require(count == entry["quads"], key + ": original quad count disagrees with catalog")
            item["original_quad_proof"] = {"evidence_sha256": sha(evidence_file), "geometry_sha256": sha(geometry_file), "quads": count}
        checked[key] = item
        duplicate_groups[digest].append(key)
    require(sha(args.stage / "model.glb") == catalog["Sword_5000"]["sha256"] == receipt["model_sha256"], "Canonical initial GLB is not Sword_5000")
    renderer = receipt.get("renderer_sources", {})
    require(RENDERER_REQUIRED <= set(renderer), "Required real game renderer sources are missing")
    for name, digest in renderer.items():
        require(sha(member(args.stage, name)) == digest == sha(member(args.sera, name)), "Canonical renderer modified: " + name)
    canonical_preview = args.sera / "tools/modeling_studio/native_preview/preview.gd"
    require(sha(args.stage / "preview.gd") == receipt["preview_script_sha256"] == sha(canonical_preview), "Canonical preview script was modified")
    canonical_builder = args.sera / "tools/modeling_studio/native_preview/build.py"
    require(sha(canonical_builder) == receipt["canonical_builder_sha256"], "Wrong canonical builder")
    require(sha(args.stage / "weapons_preview.gd") == receipt["weapon_extension_sha256"] == sha(args.viewer_source / "weapons_preview.gd"), "Weapon extension differs from exported receipt/source")
    require(sha(args.viewer_source / "weapon_controls.html") == receipt["weapon_controls_sha256"], "Controls differ from exported receipt/source")
    web_files = receipt.get("web_files", {})
    require({"index.html", "index.js", "index.wasm", "index.pck"} <= set(web_files), "Incomplete Web export manifest")
    for name, digest in web_files.items():
        require(sha(member(args.site, name)) == digest, "Exported Web file changed: " + name)
    return {
        "passed": True, "receipt_sha256": sha(receipt_path), "catalog_file_sha256": sha(catalog_path),
        "catalog": checked, "renderer_sources": renderer, "canonical_preview_sha256": sha(canonical_preview),
        "weapon_extension_sha256": receipt["weapon_extension_sha256"], "weapon_controls_sha256": receipt["weapon_controls_sha256"],
        "web_files": web_files, "catalog_entry_count": 6, "unique_glb_sha256_count": len(duplicate_groups),
        "identical_source_groups": [keys for keys in duplicate_groups.values() if len(keys) > 1],
        "identity_limit": "Original/staged/export hashes plus runtime resource path and actual mesh counts bind selection; screenshots still require visual review. Repeated calibration geometry is not six distinct weapons.",
    }

def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)

def identity_errors(state, key, entry):
    if not isinstance(state, dict):
        return ["Runtime state is absent"]
    kind, budget = key.split("_")
    expected = {"kind": kind, "budget": int(budget), "sha256": entry["sha256"],
                "triangles": entry["triangles"], "quads": entry["quads"],
                "loaded_resource_path": "res://assets/" + key + ".glb",
                "loaded_triangles": entry["triangles"], "loaded_meshes": entry["mesh_instances"]}
    errors = [f"{name}: expected {value!r}, observed {state.get(name)!r}" for name, value in expected.items() if state.get(name) != value]
    errors.extend("Nonfinite state: " + name for name in ("yaw", "pitch", "zoom") if not finite_number(state.get(name)))
    if not (isinstance(state.get("pan"), list) and len(state["pan"]) == 2 and all(finite_number(value) for value in state["pan"])):
        errors.append("Invalid pan state")
    if type(state.get("outline")) is not bool or type(state.get("shade")) is not bool:
        errors.append("Invalid rendering-toggle state")
    viewport = state.get("viewport_size")
    if not (isinstance(viewport, list) and len(viewport) == 2 and all(finite_number(value) and value > 0 for value in viewport)):
        errors.append("Missing or invalid actual Godot viewport size")
    return errors

def image_difference(before, after):
    from PIL import Image, ImageChops
    a = Image.open(io.BytesIO(before)).convert("RGB")
    b = Image.open(io.BytesIO(after)).convert("RGB")
    require(a.size == b.size, "Canvas dimensions changed during a fixed-view comparison")
    delta = ImageChops.difference(a, b)
    return {"changed": delta.getbbox() is not None, "difference_bbox": delta.getbbox(), "before_sha256": hashlib.sha256(before).hexdigest(), "after_sha256": hashlib.sha256(after).hexdigest()}

def exact_canvas_crop(page_png, geometry):
    """Extract unchanged integer-aligned pixels from one actual page capture."""
    from PIL import Image
    require(geometry["device_pixel_ratio"] == 1, "Exact canvas crop requires DPR=1")
    require(geometry["scroll_x"] == 0 and geometry["scroll_y"] == 0, "Exact canvas crop requires an unscrolled viewport")
    def aligned(value, name):
        require(finite_number(value) and abs(value - round(value)) <= 1e-6, "Non-integer/nonfinite capture geometry: " + name)
        return int(round(value))
    width = aligned(geometry["viewport"]["width"], "viewport width")
    height = aligned(geometry["viewport"]["height"], "viewport height")
    box = geometry["canvas"]
    left, top, right, bottom = [aligned(box[name], name) for name in ("x", "y", "right", "bottom")]
    require(aligned(box["width"], "canvas width") == right - left and aligned(box["height"], "canvas height") == bottom - top, "Inconsistent canvas rectangle")
    require(0 <= left < right <= width and 0 <= top < bottom <= height, "Canvas crop is outside the actual viewport")
    require(right - left >= 200 and bottom - top >= 200, "Canvas crop is too small")
    require(geometry["drawing_buffer"] == {"width": right - left, "height": bottom - top}, "Actual drawing buffer differs from the DPR=1 CSS canvas; refusing a stretched render")
    runtime = geometry["runtime_viewport"]
    require(isinstance(runtime, list) and len(runtime) == 2 and all(finite_number(value) and value >= 200 for value in runtime), "Missing or degenerate actual Godot viewport for aspect verification")
    css_aspect = (right - left) / (bottom - top)
    pixel_tolerance = max(1 / (right - left), 1 / (bottom - top), 1 / runtime[0], 1 / runtime[1])
    require(abs((runtime[0] / runtime[1]) / css_aspect - 1) <= pixel_tolerance, "Actual Godot viewport aspect differs from the CSS canvas and drawing buffer")
    with Image.open(io.BytesIO(page_png)) as page_image:
        require(page_image.format == "PNG" and page_image.size == (width, height), "Page PNG size differs from the DPR=1 viewport; refusing crop")
        page_image.load()
        canvas_image = page_image.crop((left, top, right, bottom))
        output = io.BytesIO()
        canvas_image.save(output, format="PNG")
    return output.getvalue(), [left, top, right, bottom]

class ViewCheck:
    def __init__(self, page, context, output, entry, key, touch):
        self.page, self.context, self.output = page, context, output
        self.entry, self.key, self.touch = entry, key, touch
        self.output.mkdir(parents=True)
        self.record = {"key": key, "expected": entry, "operations": [], "input_timings": [], "capture_attempts": {}, "screenshots": {}, "passed": False}

    def state(self):
        return self.page.evaluate("() => window.seraState ? JSON.parse(JSON.stringify(window.seraState)) : null")

    def settle(self):
        self.page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")

    def wait(self, expected):
        self.page.wait_for_function("expected => window.seraState && Object.entries(expected).every(([key,value]) => typeof value === 'number' ? Math.abs(Number(window.seraState[key])-value)<0.0001 : window.seraState[key]===value)", arg=expected, timeout=15000)
        self.settle()
        state = self.state()
        require(not identity_errors(state, self.key, self.entry), "Wrong model/state: " + "; ".join(identity_errors(state, self.key, self.entry)))
        return state

    def click(self, selector, timeout_ms=INPUT_TIMEOUT_MS):
        locator = self.page.locator(selector)
        observed = {"selector": selector, "input": "tap" if self.touch else "click", "timeout_ms": timeout_ms, "navigation_expected": False, "started_at_utc": now(), "completed": False}
        started = time.monotonic()
        try:
            locator.tap(timeout=timeout_ms) if self.touch else locator.click(timeout=timeout_ms, no_wait_after=True)
            observed["completed"] = True
        except Exception as exc:
            observed["failure"] = type(exc).__name__ + ": " + str(exc)
            raise
        finally:
            observed["elapsed_seconds"] = time.monotonic() - started
            observed["over_10_seconds"] = observed["elapsed_seconds"] > SLOW_INPUT_SECONDS
            self.record["input_timings"].append(observed)

    def capture(self, name):
        self.settle()
        full = self.output / (name + ".png")
        canvas = self.output / (name + "_canvas.png")
        geometry_before = self.page.evaluate(CAPTURE_GEOMETRY_JS)
        attempt = {"page": full.name, "geometry_before": geometry_before, "completed": False}
        self.record["capture_attempts"][name] = attempt
        page_pixels = self.page.screenshot(path=str(full), full_page=True)
        geometry_after = self.page.evaluate(CAPTURE_GEOMETRY_JS)
        attempt.update({"page_sha256": sha(full), "geometry_after": geometry_after})
        require(geometry_before == geometry_after, "Canvas geometry changed during the page screenshot")
        pixels, crop_box = exact_canvas_crop(page_pixels, geometry_before)
        canvas.write_bytes(pixels)
        page_sha256 = sha(full)
        self.record["screenshots"][name] = {"captured_at_utc": now(), "page": full.name, "page_sha256": page_sha256, "canvas": canvas.name, "canvas_sha256": sha(canvas), "state": self.state(),
                                            "capture_mode": CAPTURE_MODE, "canvas_bbox": geometry_before["canvas"], "crop_box_pixels": crop_box, "source_page_sha256": page_sha256, "capture_geometry": geometry_before, "geometry_stable_across_capture": True}
        self.record["capture_attempts"][name]["completed"] = True
        return pixels

    def reset(self):
        self.click("#reset-view")
        state = self.wait({"yaw": 25.0, "pitch": -12.0, "zoom": 1.0})
        require(all(abs(value) < 1e-6 for value in state["pan"]), "Reset did not clear pan")
        return state

    def toggles(self):
        self.reset()
        for selector, name in (("#outline-toggle", "outline"), ("#shade-toggle", "shade")):
            if not self.state()[name]:
                self.click(selector)
                self.wait({name: True})
        baseline = self.capture("toggle_baseline")
        for selector, name in (("#outline-toggle", "outline"), ("#shade-toggle", "shade")):
            self.click(selector)
            observed = self.wait({name: False})
            require(self.page.locator(selector).get_attribute("aria-pressed") == "false", name + " UI state is stale")
            after = self.capture(name + "_off")
            difference = image_difference(baseline, after)
            self.record["operations"].append({"action": name + " off", "observed": observed, "canvas_difference": difference})
            require(difference["changed"], name + " changed state but not the visible canvas")
            self.click(selector)
            self.wait({name: True})
            require(self.page.locator(selector).get_attribute("aria-pressed") == "true", name + " UI did not restore")

    def zoom_buttons(self):
        self.reset()
        before = self.capture("zoom_baseline")
        self.click("#zoom-in")
        state = self.wait({"zoom": 1.2})
        after = self.capture("zoom_in")
        difference = image_difference(before, after)
        require(difference["changed"], "Zoom button changed state without a visible size change")
        self.record["operations"].append({"action": "zoom in", "observed": state, "canvas_difference": difference})
        self.click("#zoom-out")
        self.wait({"zoom": 1.0})

    def canvas_center(self):
        box = self.page.locator("#canvas").bounding_box()
        require(box and box["width"] >= 200 and box["height"] >= 200, "Canvas is missing or too small")
        return box, box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

    def mouse_gesture(self):
        before = self.reset()
        box, x, y = self.canvas_center()
        self.page.mouse.move(x - min(50, box["width"] * .15), y)
        self.page.mouse.down()
        try:
            self.page.mouse.move(x + min(50, box["width"] * .15), y + min(30, box["height"] * .1), steps=12)
        finally:
            self.page.mouse.up()
        self.page.wait_for_function("old => window.seraState && (Math.abs(window.seraState.yaw-old.yaw)>.1 || Math.abs(window.seraState.pitch-old.pitch)>.1)", arg=before, timeout=10000)
        self.wait({})
        self.capture("mouse_orbit")
        self.record["operations"].append({"action": "mouse drag", "before": before, "after": self.state()})
        before = self.reset()
        self.page.mouse.move(x, y)
        self.page.mouse.wheel(0, -180)
        self.page.wait_for_function("() => window.seraState && window.seraState.zoom>1.01", timeout=10000)
        self.wait({})
        self.capture("mouse_wheel_zoom")
        self.record["operations"].append({"action": "mouse wheel", "before": before, "after": self.state()})
        self.reset()

    def touch_gestures(self):
        session = self.context.new_cdp_session(self.page)
        box, x, y = self.canvas_center()
        span = min(40, box["width"] * .12)
        active_touch = False
        def points(values):
            return [{"id": index, "x": a, "y": b, "radiusX": 6, "radiusY": 6, "force": 1} for index, a, b in values]
        def dispatch(kind, values):
            nonlocal active_touch
            session.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": points(values)})
            active_touch = bool(values)
        try:
            before = self.reset()
            dispatch("touchStart", [(0, x - span, y)])
            for i in range(1, 9):
                dispatch("touchMove", [(0, x - span + i * span / 4, y + i * 2)])
            dispatch("touchEnd", [])
            self.page.wait_for_function("old => window.seraState && (Math.abs(window.seraState.yaw-old.yaw)>.1 || Math.abs(window.seraState.pitch-old.pitch)>.1)", arg=before, timeout=10000)
            self.wait({})
            self.capture("touch_orbit")
            self.record["operations"].append({"action": "emulated one-finger drag", "before": before, "after": self.state(), "actual_android": False})
            before = self.reset()
            dispatch("touchStart", [(0, x - span, y), (1, x + span, y)])
            for i in range(1, 9):
                d = span * (1 + i / 16)
                dispatch("touchMove", [(0, x - d, y), (1, x + d, y)])
            dispatch("touchEnd", [])
            self.page.wait_for_function("() => window.seraState && window.seraState.zoom>1.05", timeout=10000)
            self.wait({})
            self.capture("touch_pinch")
            self.record["operations"].append({"action": "emulated two-finger pinch", "before": before, "after": self.state(), "actual_android": False})
            before = self.reset()
            dispatch("touchStart", [(0, x - span, y), (1, x + span, y)])
            for i in range(1, 9):
                dispatch("touchMove", [(0, x - span + i * 3, y + i * 2), (1, x + span + i * 3, y + i * 2)])
            dispatch("touchEnd", [])
            self.page.wait_for_function("() => window.seraState && Math.hypot(...window.seraState.pan)>0.0001", timeout=10000)
            self.wait({})
            self.capture("touch_pan")
            self.record["operations"].append({"action": "emulated two-finger pan", "before": before, "after": self.state(), "actual_android": False})
            self.reset()
        finally:
            try:
                self.record["touch_cleanup"] = {"active_touch_at_cleanup": active_touch, "extra_touch_end_sent": False}
                if active_touch:
                    dispatch("touchEnd", [])
                    self.record["touch_cleanup"]["extra_touch_end_sent"] = True
            finally:
                session.detach()

    def run(self):
        try:
            kind, budget = self.key.split("_")
            self.click(f'[data-kind="{kind}"]')
            self.page.wait_for_function("kind => window.seraState && window.seraState.kind===kind", arg=kind, timeout=15000)
            self.click(f'[data-budget="{budget}"]')
            self.wait({"kind": kind, "budget": int(budget), "sha256": self.entry["sha256"]})
            require(self.page.locator(f'[data-kind="{kind}"]').get_attribute("aria-pressed") == "true", "Wrong selected-kind control")
            require(self.page.locator(f'[data-budget="{budget}"]').get_attribute("aria-pressed") == "true", "Wrong selected-budget control")
            require(self.page.locator('[data-kind][aria-pressed="true"]').count() == 1 and self.page.locator('[data-budget][aria-pressed="true"]').count() == 1, "Multiple model selection controls are marked active")
            for selector, name in (("#outline-toggle", "outline"), ("#shade-toggle", "shade")):
                if not self.state()[name]:
                    self.click(selector)
                    self.wait({name: True})
            self.record["selected"] = self.state()
            require(self.record["selected"]["zoom"] == 1 and self.record["selected"]["pan"] == [0, 0], "Asset switch did not reset framing")
            views = self.page.locator("#weapon-ui [data-view]")
            require(views.count() >= 6, "Expected all available front/side/back/oblique/top/bottom views")
            for index in range(views.count()):
                locator = views.nth(index)
                coordinates = locator.get_attribute("data-view")
                yaw, pitch = [float(value) for value in coordinates.split(",")]
                label = locator.inner_text()
                self.click(f'[data-view="{coordinates}"]', timeout_ms=30000)
                observed = self.wait({"yaw": yaw, "pitch": pitch})
                self.capture(f"view_{index:02d}")
                self.record["operations"].append({"action": "view", "label": label, "requested": [yaw, pitch], "observed": observed})
            self.toggles()
            self.zoom_buttons()
            self.touch_gestures() if self.touch else self.mouse_gesture()
            self.record["passed"] = True
        except Exception as exc:
            self.record["failure"] = type(exc).__name__ + ": " + str(exc)
            try:
                self.record["observed_at_failure"] = self.state()
                self.record["identity_errors_at_failure"] = identity_errors(self.state(), self.key, self.entry)
                self.capture("failure")
            except Exception as capture_error:
                self.record["failure_capture_error"] = str(capture_error)
        finally:
            save(self.output / "model_check.json", self.record)
        return self.record

def check_selection_sequence(page, catalog, touch, record, phase):
    """Check ordered UI transitions only; do not claim full-case coverage."""
    record["input_timings"] = []
    def click(selector):
        locator = page.locator(selector)
        timing = {"selector": selector, "input": "tap" if touch else "click", "timeout_ms": INPUT_TIMEOUT_MS, "navigation_expected": False, "started_at_utc": now(), "completed": False}
        started = time.monotonic()
        try:
            locator.tap(timeout=INPUT_TIMEOUT_MS) if touch else locator.click(timeout=INPUT_TIMEOUT_MS, no_wait_after=True)
            timing["completed"] = True
        except Exception as exc:
            timing["failure"] = type(exc).__name__ + ": " + str(exc)
            raise
        finally:
            timing["elapsed_seconds"] = time.monotonic() - started
            timing["over_10_seconds"] = timing["elapsed_seconds"] > SLOW_INPUT_SECONDS
            record["input_timings"].append(timing)
    record["started_at_utc"] = now()
    try:
        for key in KEYS:
            phase["value"] = "selection_sequence:" + key
            kind, budget = key.split("_")
            step = {"key": key, "observed": None, "identity_errors": [], "selection_ui": {}, "framing_reset": False, "passed": False}
            record["steps"].append(step)
            click(f'[data-kind="{kind}"]')
            page.wait_for_function("kind => window.seraState && window.seraState.kind===kind", arg=kind, timeout=15000)
            click(f'[data-budget="{budget}"]')
            page.wait_for_function("expected => window.seraState && Object.entries(expected).every(([key,value]) => window.seraState[key]===value)", arg={"kind": kind, "budget": int(budget), "sha256": catalog[key]["sha256"]}, timeout=15000)
            page.evaluate("() => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))")
            state = page.evaluate("() => window.seraState ? JSON.parse(JSON.stringify(window.seraState)) : null")
            step["observed"] = state
            step["identity_errors"] = identity_errors(state, key, catalog[key])
            require(not step["identity_errors"], "Selection sequence identity mismatch for " + key + ": " + "; ".join(step["identity_errors"]))
            ui = {"kind_pressed": page.locator(f'[data-kind="{kind}"]').get_attribute("aria-pressed"),
                  "budget_pressed": page.locator(f'[data-budget="{budget}"]').get_attribute("aria-pressed"),
                  "active_kind_count": page.locator('[data-kind][aria-pressed="true"]').count(),
                  "active_budget_count": page.locator('[data-budget][aria-pressed="true"]').count()}
            step["selection_ui"] = ui
            require(ui["kind_pressed"] == "true" and ui["budget_pressed"] == "true" and ui["active_kind_count"] == 1 and ui["active_budget_count"] == 1, "Selection sequence UI mismatch for " + key)
            step["framing_reset"] = state["zoom"] == 1 and state["pan"] == [0, 0]
            require(step["framing_reset"], "Selection sequence did not reset framing for " + key)
            step["passed"] = True
        record["passed"] = [step["key"] for step in record["steps"]] == KEYS and all(step["passed"] for step in record["steps"])
    except Exception as exc:
        record["failure"] = type(exc).__name__ + ": " + str(exc)
        raise
    finally:
        record["completed_at_utc"] = now()

def check_layout(page):
    layout = page.evaluate("""() => {
      const rect=e=>{const r=e.getBoundingClientRect();return {x:r.x,y:r.y,width:r.width,height:r.height,right:r.right,bottom:r.bottom}};
      return {width:innerWidth,height:innerHeight,devicePixelRatio,canvas:rect(document.querySelector('#canvas')),controls:rect(document.querySelector('#weapon-ui')),
        scrollWidth:document.documentElement.scrollWidth,buttons:[...document.querySelectorAll('#weapon-ui button')].map(e=>({text:e.textContent,...rect(e),disabled:e.disabled}))};
    }""")
    require(layout["canvas"]["width"] >= 200 and layout["canvas"]["height"] >= 200, "Unusable canvas size")
    require(layout["scrollWidth"] <= layout["width"] + 1, "Horizontal page overflow")
    for button in layout["buttons"]:
        require(not button["disabled"] and button["x"] >= -1 and button["y"] >= -1 and button["right"] <= layout["width"] + 1 and button["bottom"] <= layout["height"] + 1, "Control is disabled or outside viewport: " + button["text"])
    canvas, controls = layout["canvas"], layout["controls"]
    require(canvas["y"] >= controls["bottom"] - 1 or canvas["x"] >= controls["right"] - 1, "Controls overlap the model viewport")
    return layout

def chrome_path(explicit):
    candidates = [explicit] if explicit else [shutil.which(name) for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser")]
    for candidate in candidates:
        if not candidate:
            continue
        result = subprocess.run([str(candidate), "--version"], capture_output=True, text=True, timeout=20)
        if result.returncode == 0:
            return str(candidate), result.stdout.strip()
    raise RuntimeError("No working Chrome executable found; install it on the dedicated host before this check")

def browser_checks(args, report):
    from playwright.sync_api import sync_playwright
    requests = []
    class Handler(http.server.SimpleHTTPRequestHandler):
        def log_message(self, format, *values):
            requests.append({"time_utc": now(), "message": format % values})
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=str(args.site)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_address[1]}/index.html"
    report["target_url"] = url
    try:
        executable, installed_version = chrome_path(args.chrome)
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=executable, headless=True, chromium_sandbox=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
            report.update({"browser_executed": True, "browser_version": browser.version, "browser_executable": executable, "installed_version": installed_version, "sandbox_enabled": True, "software_graphics_requested": "ANGLE SwiftShader"})
            for profile in (item for item in PROFILES if item["name"] in report["selected_profiles"]):
                result = {"profile": profile, "models": [], "console": [], "page_errors": [], "request_errors": [], "http_errors": [], "passed": False, "actual_android": False}
                report["profiles"].append(result)
                context = browser.new_context(viewport={"width": profile["width"], "height": profile["height"]}, device_scale_factor=1, is_mobile=profile["touch"], has_touch=profile["touch"])
                page = context.new_page()
                phase = {"value": "startup"}
                page.on("console", lambda message, result=result, phase=phase: result["console"].append({"time_utc": now(), "phase": phase["value"], "type": message.type, "text": message.text}))
                page.on("pageerror", lambda error, result=result, phase=phase: result["page_errors"].append({"time_utc": now(), "phase": phase["value"], "message": str(error)}))
                page.on("requestfailed", lambda request, result=result: result["request_errors"].append({"url": request.url, "failure": request.failure, "time_utc": now()}))
                page.on("response", lambda response, result=result: result["http_errors"].append({"url": response.url, "status": response.status, "time_utc": now()}) if response.status >= 400 else None)
                folder = args.out / profile["name"]
                folder.mkdir()
                try:
                    page.goto(url, wait_until="load", timeout=60000)
                    page.wait_for_function("() => window.seraState && window.seraState.loaded_meshes>0 && !document.querySelector('[data-kind=\"Sword\"]').disabled", timeout=60000)
                    require(not page.locator("#boot-message").is_visible(), "Boot failure/progress overlay remains visible")
                    result["layout"] = check_layout(page)
                    result["initial_state"] = page.evaluate("() => window.seraState")
                    require(not identity_errors(result["initial_state"], "Sword_5000", report["preflight"]["catalog"]["Sword_5000"]), "Initial model differs from catalog")
                    if report["selected_models"] == ["Sword_5000"]:
                        result["selection_sequence"] = {
                            "format": "SERA_WEAPONS_SELECTION_SEQUENCE_V1",
                            "scope": "Supplementary sequential selection identity/UI/framing check only; not full case coverage for the other five models.",
                            "requested_keys": list(KEYS), "steps": [], "passed": False,
                            "full_case_coverage": False, "additional_screenshots": False,
                        }
                        check_selection_sequence(page, report["preflight"]["catalog"], profile["touch"], result["selection_sequence"], phase)
                        require(result["selection_sequence"]["passed"], "Supplementary model selection sequence failed")
                    for key in report["selected_models"]:
                        phase["value"] = key
                        check = ViewCheck(page, context, folder / key, report["preflight"]["catalog"][key], key, profile["touch"])
                        result["models"].append(check.run())
                    result["application_errors"] = page.evaluate("() => Array.isArray(window.seraErrors) ? [...window.seraErrors] : ['Missing seraErrors array']")
                    console_errors = [item for item in result["console"] if item["type"] == "error"]
                    result["passed"] = [item["key"] for item in result["models"]] == report["selected_models"] and all(item["passed"] for item in result["models"]) and not console_errors and not result["page_errors"] and not result["request_errors"] and not result["http_errors"] and not result["application_errors"]
                except Exception as exc:
                    result["failure"] = type(exc).__name__ + ": " + str(exc)
                    try:
                        page.screenshot(path=str(folder / "startup_failure.png"), full_page=True)
                        result["failure_dom"] = page.locator("body").inner_text()
                        result["failure_state"] = page.evaluate("() => window.seraState || null")
                    except Exception:
                        pass
                finally:
                    save(folder / "profile_check.json", result)
                    context.close()
            browser.close()
    finally:
        server.shutdown()
        report["http_server_log"] = requests

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, required=True)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--sera", type=Path, required=True)
    parser.add_argument("--viewer-source", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--chrome", type=Path)
    parser.add_argument("--scope", required=True, help="Honest scope, e.g. calibration coupon selectors or real silhouette weapons")
    parser.add_argument("--model", choices=KEYS, help="Run browser checks for one model; default: all six. Preflight always checks all six.")
    parser.add_argument("--profile", choices=[item["name"] for item in PROFILES], help="Run browser checks for one profile; default: both profiles.")
    parser.add_argument("--preflight-only", action="store_true")
    args = parser.parse_args()
    selected_models = [args.model] if args.model else list(KEYS)
    selected_profiles = [args.profile] if args.profile else [item["name"] for item in PROFILES]
    full_matrix_requested = selected_models == KEYS and selected_profiles == [item["name"] for item in PROFILES]
    for field in ("site", "stage", "models", "sera", "viewer_source"):
        setattr(args, field, getattr(args, field).resolve(strict=True))
    args.out = args.out.resolve()
    require(not args.out.exists(), "Use a fresh result directory")
    args.out.mkdir(parents=True)
    report = {"format": "SERA_WEAPONS_VIEWER_BROWSER_CHECK_V1", "scope": args.scope, "started_at_utc": now(), "checker_sha256": sha(__file__), "browser_executed": False, "functional_checks_passed": False, "profiles": [], "actual_android_verified": False, "public_https_verified": False, "aesthetic_review": "pending actual reviewer inspection", "release_approval": False, "capture_mode": CAPTURE_MODE,
              "selected_models": selected_models, "selected_profiles": selected_profiles,
              "input_wait_policy": {"functional_wait_timeout_ms": INPUT_TIMEOUT_MS, "slow_input_record_threshold_seconds": SLOW_INPUT_SECONDS, "performance_gate_pass": False,
                                    "basis": "The software-rendered run observed input effects after the earlier 10-second action timeout. The normal Playwright 30-second functional wait is used; actual elapsed time and values above 10 seconds remain recorded. No actual-device latency approval."},
              "test_scope": {
                  "mode": "full_matrix" if full_matrix_requested else "selected_cases",
                  "preflight_models": list(KEYS),
                  "requested_cases": [{"model": key, "profile": name} for name in selected_profiles for key in selected_models],
                  "requested_case_count": len(selected_models) * len(selected_profiles),
                  "full_matrix_case_count": len(KEYS) * len(PROFILES),
                  "full_matrix_requested": full_matrix_requested,
                  "observed_cases": [], "observed_case_count": 0, "passed_case_count": 0,
                  "full_matrix_functional_checks_passed": False,
                  "functional_checks_passed_means": "All requested selected browser cases passed; no claim about unselected cases. Every invocation preflights all six models and canonical source hashes.",
              }}
    exit_code = 1
    try:
        report["preflight"] = preflight(args)
        if args.preflight_only:
            report["status"] = "file_contract_verified_browser_not_run"
            exit_code = 0
        else:
            browser_checks(args, report)
            report["functional_checks_passed"] = report["browser_executed"] and [profile["profile"]["name"] for profile in report["profiles"]] == selected_profiles and all(profile["passed"] for profile in report["profiles"])
            report["status"] = "functional_checks_completed" if report["functional_checks_passed"] else "browser_checks_failed"
            exit_code = 0 if report["functional_checks_passed"] else 1
    except Exception as exc:
        report["status"] = "input_contract_failed" if "preflight" not in report else ("browser_unavailable" if not report["browser_executed"] else "browser_checks_failed")
        report["failure"] = type(exc).__name__ + ": " + str(exc)
        report["traceback"] = traceback.format_exc()
    finally:
        report["completed_at_utc"] = now()
        observed_cases = [{"model": model["key"], "profile": profile["profile"]["name"], "passed": model["passed"] is True} for profile in report["profiles"] for model in profile["models"]]
        report["test_scope"].update({"observed_cases": observed_cases, "observed_case_count": len(observed_cases), "passed_case_count": sum(case["passed"] for case in observed_cases), "full_matrix_functional_checks_passed": full_matrix_requested and report["functional_checks_passed"]})
        report["limits"] = "functional_checks_passed covers selected_models x selected_profiles only; a subset pass is not a full six-model/two-profile pass. Real desktop Chrome and mobile touch emulation only. Source hashes and runtime identity are checked; screenshots require visual interpretation. No real Android, public HTTPS, aesthetic approval, or game integration claim."
        save(args.out / "browser_check.json", report)
    print(json.dumps({"status": report["status"], "browser_executed": report["browser_executed"], "functional_checks_passed": report["functional_checks_passed"], "selected_models": selected_models, "selected_profiles": selected_profiles, "test_scope": report["test_scope"], "report": str(args.out / "browser_check.json")}, ensure_ascii=False))
    raise SystemExit(exit_code)

if __name__ == "__main__":
    main()
