#!/usr/bin/env python3
"""Take the see-through picture of a list card with the viewer itself.
usage: card_image.py STAGE_FOLDER GODOT OUT.webp SHOT [keep]
STAGE_FOLDER is the work folder build_pack.py left behind. SHOT is clip number@seconds@yaw (0@0@30) or part_head@30, as in machine_viewer.gd.
option: keep    an opaque picture with its own background (a stage)
The viewer cannot draw a transparent background, so the same frame is taken twice, on black and on white: what differs is the background showing through."""
import shutil, subprocess, sys, tempfile
from pathlib import Path
import numpy as np
from PIL import Image
stage, godot, out, shot = sys.argv[1:5]; keep = "keep" in sys.argv[5:]; W, H = (1200, 900) if keep else (1200, 1200)
def patched(text, old, new):
    assert text.count(old) == 1, old
    return text.replace(old, new)
def start(folder, color):
    if color:
        view = folder/"machine_viewer.gd"; view.write_text(patched(view.read_text(encoding="utf-8"), 'sky.background_color = Color(entry.sky) if entry.has("sky") else plain', f"sky.background_color = {color}"), encoding="utf-8")
    return subprocess.Popen(["xvfb-run", "-a", "-s", f"-screen 0 {W}x{H}x24", godot, "--path", str(folder), "--rendering-driver", "opengl3", "--audio-driver", "Dummy", "--",
        str(folder/"shot_%d.png"), str(W), str(H), shot], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
with tempfile.TemporaryDirectory() as tmp:
    runs = []
    for i, color in enumerate([None] if keep else ["Color.BLACK", "Color.WHITE"]):
        folder = Path(tmp)/str(i); shutil.copytree(stage, folder); runs.append((folder, start(folder, color)))
    took = []
    for folder, run in runs:
        run.wait(timeout=100); shots = sorted(folder.glob("shot_*.png")); assert shots, (folder, "no picture"); took.append(np.asarray(Image.open(shots[-1]).convert("RGB")).astype(float))
if keep: picture = Image.fromarray(took[0].astype("u1"))
else:
    black, white = took; alpha = np.clip(255-(white-black).mean(2), 0, 255); color = np.clip(black*255/np.maximum(alpha, 1)[..., None], 0, 255)
    alpha[alpha < 3] = 0; assert (alpha == 0).mean() > .1, "the two pictures do not match"
    picture = Image.fromarray(np.dstack([color, alpha]).round().astype("u1"), "RGBA"); picture = picture.crop(picture.getchannel("A").point(lambda v: 255*(v > 40)).getbbox())
picture.thumbnail((400, 400), Image.LANCZOS); Path(out).parent.mkdir(parents=True, exist_ok=True); picture.save(out, quality=90, method=6)
print(out, picture.size, Path(out).stat().st_size)
