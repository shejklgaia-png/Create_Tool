#!/usr/bin/env python3
"""Write the job lists for the page's still pictures: <TORSO>-off, <TORSO>-on (torso and relay only) and <TORSO>-<ARMS> (every arm that needs the relay).
usage: stills.py FOLDER [LANES]   then, for each lane: godot --fixed-fps 60 --main-pack OUT/base.pck -- FOLDER FOLDER/jobs-<lane>.json SETS"""
import json, sys
from pathlib import Path
here = Path(__file__).resolve().parent; to = Path(sys.argv[1]); lanes = int(sys.argv[2]) if len(sys.argv) > 2 else 4; to.mkdir(parents=True, exist_ok=True)
reach = json.loads((here/"reach.json").read_text()); booster = json.loads((here.parent/"body_balance/facts.json").read_text())["booster"]; facts = json.loads((here/"facts.json").read_text()); work = []; lone = lambda s, t, o: t if t in facts["options"][s] else o
for t, b in reach.items():
    ids = lambda a: [lone("head", t, "WHT"), t, a, lone("legs", t, "WHT"), booster.get(t, "NONE"), "AMB", "AMB"]; base = dict(clip="nexus", mix=1.0, bare=True); near = min(max(1.05, b["tall"]*1.25), 1.6)
    for n, r in (("off", [0, 0]), ("on", [.08, 0])): work.append(dict(base, file=f"{t}-{n}", size=[420, 420], ids=ids(facts["pick"][t]), yaw=34, pitch=9, tall=b["tall"]*.9, rise=b["rise"]-b["tall"]*.03, relay=r, only=["torso", "relay"]))
    for a, (_, o, d, *_) in b["arms"].items():
        if o: work.append(dict(base, file=f"{t}-{a}", size=[300, 300], ids=ids(a), yaw=26, pitch=7, tall=near, rise=.12+(b["rise"]-.05)*.4, relay=[o, d]))
for k in range(lanes): (to/f"jobs-{k}.json").write_text(json.dumps(work[k*len(work)//lanes:(k+1)*len(work)//lanes]))
print(len(work), "pictures")
