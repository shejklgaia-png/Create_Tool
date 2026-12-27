#!/usr/bin/env python3
"""Write the job lists for the page's still pictures: <TORSO>-off, <TORSO>-on (torso and relay only) and <TORSO>-<ARMS> (every arm that needs the relay).
usage: stills.py FOLDER [LANES]   then, for each lane: godot --fixed-fps 60 --main-pack OUT/base.pck -- FOLDER FOLDER/jobs-<lane>.json SETS"""
import json, sys
from pathlib import Path
here = Path(__file__).resolve().parent; to = Path(sys.argv[1]); lanes = int(sys.argv[2]) if len(sys.argv) > 2 else 4; to.mkdir(parents=True, exist_ok=True)
reach = json.loads((here/"reach.json").read_text()); booster = json.loads((here.parent/"body_balance/facts.json").read_text())["booster"]; TALL = dict(MAK=1.5, WHT=1.12); work = []
for t, b in reach.items():
    ids = lambda a: [t, t, a, t, booster.get(t, "NONE"), "AMB", "AMB"]; tall = TALL.get(t, .98); base = dict(clip="nexus", mix=1.0, bare=True)
    for n, r in (("off", [0, 0]), ("on", [.08, 0])): work.append([t+n, dict(base, file=f"{t}-{n}", size=[420, 420], ids=ids(t), yaw=34, pitch=9, tall=tall*(.62 if tall < 1 else .74), centre=1.44+(.03 if t == "MAK" else 0), relay=r, only=["torso", "relay"])])
    for a, (_, o, d, *_) in b["arms"].items():
        if o: work.append([t+a, dict(base, file=f"{t}-{a}", size=[300, 300], ids=ids(a), yaw=26, pitch=7, tall=tall*1.08, centre=1.50+(.02 if t == "MAK" else 0), relay=[o, d])])
for k in range(lanes): (to/f"jobs-{k}.json").write_text(json.dumps([j for _, j in work[k*len(work)//lanes:(k+1)*len(work)//lanes]]))
print(len(work), "pictures")
