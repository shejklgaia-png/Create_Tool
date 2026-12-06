"""Optional, offline-first production adapters; never mutates game assets."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

# id: (upstream, area, execution route, module or executable)
CATALOG = {
    "blender": ("https://docs.blender.org/api/current/", "all", "external", "blender"),
    "libigl": ("https://github.com/libigl/libigl", "mesh/uv", "python", "igl"),
    "instant-meshes": ("https://github.com/wjakob/instant-meshes", "mesh", "external", ""),
    "curiomesh": ("https://github.com/yukyan1229/curiomesh", "mesh", "external", ""),
    "meshify": ("https://github.com/naltinbas/Meshify", "mesh", "external", ""),
    "mesh-optimizer": ("https://github.com/3DOM-FBK/mesh-optimizer", "mesh", "external", ""),
    "xatlas": ("https://github.com/jpcy/xatlas", "uv", "external", ""),
    "xatlas-python": ("https://github.com/mworchel/xatlas-python", "uv", "python", "xatlas"),
    "watlas": ("https://github.com/toji/watlas", "uv", "external", ""),
    "uv-toolkit": ("https://github.com/pedcorr/uv-toolkit", "uv", "external", ""),
    "partuv": ("https://github.com/DigitalPotter/PartUV-Win", "uv", "external", ""),
    "material-maker": ("https://github.com/RodZill4/material-maker", "texture", "external", ""),
    "open-painter": ("https://github.com/caspianmoon/open_painter", "texture", "external", ""),
    "pillow": ("https://github.com/python-pillow/Pillow", "texture", "python", "PIL"),
    "opencv": ("https://github.com/opencv/opencv", "texture", "python", "cv2"),
    "mat-baker": ("https://github.com/SANJAYA3D/Mat-Baker", "texture", "external", ""),
    "material-painter": ("https://github.com/alla2001/material-painter", "texture", "external", ""),
    "ikpy": ("https://github.com/Phylliade/ikpy", "motion", "python", "ikpy"),
    "motion-matching": ("https://github.com/orangeduck/Motion-Matching", "motion", "external", ""),
    "scipy": ("https://github.com/scipy/scipy", "motion", "python", "scipy"),
    "mediapipe": ("https://github.com/google-ai-edge/mediapipe", "motion", "python", "mediapipe"),
    "freemocap": ("https://github.com/freemocap/freemocap", "motion", "external", ""),
    "mdm": ("https://github.com/GuyTevet/motion-diffusion-model", "motion", "gpu", ""),
    "godot-motion-matching": ("https://github.com/GuilhermeGSousa/godot-motion-matching", "motion", "external", ""),
    "triposr": ("https://github.com/VAST-AI-Research/TripoSR", "mesh", "gpu", ""),
    "trellis2": ("https://github.com/microsoft/TRELLIS.2", "mesh/texture", "gpu", ""),
    "hunyuan3d": ("https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1", "mesh/texture", "gpu", ""),
    "hy-motion": ("https://github.com/Tencent-Hunyuan/HY-Motion-1.0", "motion", "gpu", ""),
    "blender-mcp": ("https://github.com/ahujasid/mcp-for-blender", "all", "external", ""),
    "meshoptimizer": ("https://github.com/zeux/meshoptimizer", "mesh", "external", ""),
    "gltf-transform": ("https://github.com/donmccurdy/glTF-Transform", "mesh/texture", "external", "gltf-transform"),
    "gltf-validator": ("https://github.com/KhronosGroup/glTF-Validator", "quality", "external", ""),
}
BUILTIN = {"xatlas-python", "libigl", "pillow", "opencv", "scipy", "ikpy"}

# Current SERA policy: no GPU environment is available. These are deliberately
# not generic external launch targets. Use dedicated, reviewed CPU adapters.
CPU_BLOCKED_GENERIC = {
    "triposr": "Use tools/oss_v8/triposr_cpu.py in the reviewed CPU environment",
    "mdm": "CPU model and dependency licensing review not complete; use Motion Studio",
    "trellis2": "GPU-dependent; use Modesta CPU reference production",
    "hunyuan3d": "GPU and license constraints; use Modesta and Texsta",
    "hy-motion": "GPU and license constraints; use Motion Studio",
    "partuv": "CUDA/PartField constraints; use authored-part xatlas and UV Toolkit",
    "material-maker": "CPU Vulkan export unresolved; use Cycles CPU and Texsta",
    "material-painter": "Use tools/oss_v7/material_painter_local.py with reviewed software Vulkan",
    "blender-mcp": "Use tools/oss_v7/blender_mcp_inspect.py without an MCP server",
}


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def new_output(path, *inputs):
    p = Path(path).resolve()
    if p.exists() or any(p == Path(i).resolve() for i in inputs):
        raise ValueError("Output must be a new file, not the source")
    if not p.parent.is_dir():
        raise ValueError("Create a separate output directory first")
    return p

def catalog():
    for key, (url, area, route, probe) in CATALOG.items():
        if route == "python":
            available = importlib.util.find_spec(probe) is not None
        else:
            available = bool(probe and shutil.which(probe))
        yield dict(id=key, upstream=url, area=area, route=route,
                   discoverable=available, builtin_adapter=key in BUILTIN,
                   license_review="required before installation/distribution",
                   validated=False, cpu_only_policy=True,
                   generic_external_allowed=key not in CPU_BLOCKED_GENERIC,
                   cpu_route_note=CPU_BLOCKED_GENERIC.get(key, "Review CPU execution and actual adapter evidence"))

def uv(source, out, resolution, padding):
    import numpy as np
    import xatlas
    with np.load(source, allow_pickle=False) as data:
        v = np.asarray(data["vertices"], dtype=np.float32)
        f = np.asarray(data["faces"], dtype=np.int64)
    if v.ndim != 2 or v.shape[1] != 3 or f.ndim != 2 or f.shape[1] != 3:
        raise ValueError("Expected Nx3 vertices and triangulated Mx3 faces")
    if not len(v) or not len(f) or not np.isfinite(v).all() or f.min() < 0 or f.max() >= len(v):
        raise ValueError("Invalid mesh")
    atlas = xatlas.Atlas()
    atlas.add_mesh(v, f.astype(np.uint32))
    pack = xatlas.PackOptions()
    pack.resolution = resolution
    pack.padding = padding
    atlas.generate(pack_options=pack)
    mapping, indices, coords = atlas[0]
    # Mapping is required to copy all other attributes when integrating into GLB.
    with out.open("xb") as stream:
        np.savez_compressed(stream, vertices=v[mapping], faces=indices, uv=coords,
                            vertex_mapping=mapping)

def mesh_normals(source, out):
    import numpy as np
    import igl
    with np.load(source, allow_pickle=False) as data:
        v = np.asarray(data["vertices"], dtype=np.float64)
        f = np.asarray(data["faces"], dtype=np.int64)
    if v.ndim != 2 or v.shape[1] != 3 or f.ndim != 2 or f.shape[1] != 3 or not len(v) or not len(f):
        raise ValueError("Expected nonempty triangle mesh")
    if not np.isfinite(v).all() or f.min() < 0 or f.max() >= len(v):
        raise ValueError("Invalid mesh")
    normals = igl.per_face_normals(v, f, np.array([0., 0., 0.]))
    with out.open("xb") as stream:
        np.savez_compressed(stream, normals=normals)

def paint(source, mask, out, color):
    from PIL import Image, ImageColor
    with Image.open(source) as s, Image.open(mask) as m:
        base, alpha = s.convert("RGBA"), m.convert("L")
        if base.size != alpha.size:
            raise ValueError("Mask and source dimensions differ")
        layer = Image.new("RGBA", base.size, ImageColor.getrgb(color))
        result = Image.composite(layer, base, alpha)
        result.putalpha(base.getchannel("A"))
        with out.open("xb") as stream:
            result.save(stream, format="PNG")

def edges(source, out, low, high):
    import cv2
    image = cv2.imread(str(source), cv2.IMREAD_GRAYSCALE)
    if image is None:
        raise ValueError("Cannot read image")
    ok, encoded = cv2.imencode(".png", cv2.Canny(image, low, high))
    if not ok:
        raise ValueError("PNG encoding failed")
    with out.open("xb") as stream:
        stream.write(encoded.tobytes())

def resample(source, out, fps):
    import numpy as np
    from scipy.spatial.transform import Rotation, Slerp
    data = json.loads(Path(source).read_text(encoding="utf-8"))
    t = np.asarray(data["times"], dtype=float)
    q = np.asarray(data["quaternions_xyzw"], dtype=float)
    if len(t) < 2 or not np.isfinite(t).all() or not np.all(np.diff(t) > 0) or q.shape != (len(t), 4) or not np.isfinite(q).all():
        raise ValueError("Expected strictly increasing times and Nx4 XYZW quaternions")
    if fps <= 0 or fps > 240:
        raise ValueError("FPS outside 1..240")
    count = int(np.ceil((t[-1]-t[0])*fps))
    if count > 100000:
        raise ValueError("Too many samples")
    ts = np.linspace(t[0], t[-1], count+1)
    result = Slerp(t, Rotation.from_quat(q))(ts).as_quat()
    with out.open("x", encoding="utf-8") as f:
        json.dump({"times": ts.tolist(), "quaternions_xyzw": result.tolist(),
                   "warning": "Candidate only; hinge, twist, contact and transitions require separate review"}, f)

def ik(source, out, target):
    from ikpy.chain import Chain
    import numpy as np
    chain = Chain.from_urdf_file(str(source))
    angles = chain.inverse_kinematics(target_position=target)
    actual = chain.forward_kinematics(angles)[:3, 3]
    with out.open("x", encoding="utf-8") as f:
        json.dump({"angles_rad": angles.tolist(), "end_position": actual.tolist(),
                   "target_error": float(np.linalg.norm(actual-np.asarray(target))),
                   "warning": "Review URDF axes, active links, joint limits and SERA constraints"}, f)

def external(engine, config, source, out, timeout):
    if engine in CPU_BLOCKED_GENERIC:
        raise ValueError(CPU_BLOCKED_GENERIC[engine])
    # Config is a locally trusted, operator-reviewed launcher; never downloaded or inferred.
    spec = json.loads(Path(config).read_text(encoding="utf-8"))[engine]
    if spec.get("device") != "cpu":
        raise ValueError("Explicit reviewed CPU-only launcher required")
    for field in ("revision", "license_review", "argv"):
        if not spec.get(field):
            raise ValueError("Missing reviewed launcher field: " + field)
    if spec["license_review"] != "approved_for_this_use":
        raise ValueError("License approval required")
    argv = spec["argv"]
    if not isinstance(argv, list) or not argv or not all(isinstance(x, str) for x in argv):
        raise ValueError("argv must be a nonempty string array")
    if not any("{input}" in x for x in argv) or not any("{output}" in x for x in argv):
        raise ValueError("Launcher must declare source and output placeholders")
    # No shell, no automatic installation, no remote execution. Local executable still
    # has operator privileges; run untrusted dependencies in an isolated environment.
    argv = [x.replace("{input}", str(Path(source).resolve())).replace("{output}", str(out)) for x in argv]
    env = os.environ.copy()
    env["CUDA_VISIBLE_DEVICES"] = ""
    env["HIP_VISIBLE_DEVICES"] = ""
    env["ROCR_VISIBLE_DEVICES"] = ""
    # Device visibility is advisory, not an isolation/security boundary.
    subprocess.run(argv, check=True, timeout=timeout, env=env)
    if not out.is_file():
        raise ValueError("Launcher produced no declared output file")

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="op", required=True)
    sub.add_parser("catalog")
    for op in ("uv", "normals", "paint", "edges", "resample", "ik", "external"):
        q = sub.add_parser(op)
        q.add_argument("source")
        q.add_argument("output")
        if op == "uv":
            q.add_argument("--resolution", type=int, default=1024)
            q.add_argument("--padding", type=int, default=4)
        elif op == "paint":
            q.add_argument("--mask", required=True)
            q.add_argument("--color", required=True)
        elif op == "edges":
            q.add_argument("--low", type=int, default=50)
            q.add_argument("--high", type=int, default=150)
        elif op == "resample":
            q.add_argument("--fps", type=int, default=60)
        elif op == "ik":
            q.add_argument("--target", nargs=3, type=float, required=True)
        elif op == "external":
            q.add_argument("--engine", choices=sorted(CATALOG), required=True)
            q.add_argument("--config", required=True)
            q.add_argument("--timeout", type=int, default=600)
    a = p.parse_args()
    if a.op == "catalog":
        print(json.dumps(list(catalog()), indent=2))
        return
    source = Path(a.source).resolve(strict=True)
    inputs = [source] + ([Path(a.mask).resolve(strict=True)] if a.op == "paint" else [])
    out = new_output(a.output, *inputs)
    before = {str(i): digest(i) for i in inputs}
    if a.op == "uv":
        if not 1 <= a.resolution <= 8192 or not 0 <= a.padding < a.resolution // 2:
            raise ValueError("Invalid atlas settings")
        uv(source, out, a.resolution, a.padding)
    elif a.op == "normals":
        mesh_normals(source, out)
    elif a.op == "paint":
        paint(source, inputs[1], out, a.color)
    elif a.op == "edges":
        edges(source, out, a.low, a.high)
    elif a.op == "resample":
        resample(source, out, a.fps)
    elif a.op == "ik":
        ik(source, out, a.target)
    elif a.op == "external":
        external(a.engine, a.config, source, out, a.timeout)
    if any(digest(i) != h for i, h in [(Path(k), v) for k, v in before.items()]):
        raise RuntimeError("Input changed; quarantine output")
    print(json.dumps({"operation": a.op, "engine": getattr(a, "engine", None),
                      "inputs_sha256": before, "output": str(out),
                      "output_sha256": digest(out), "quality_approved": False}))

if __name__ == "__main__":
    main()
