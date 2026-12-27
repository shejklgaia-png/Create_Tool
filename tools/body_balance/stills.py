#!/usr/bin/env python3
"""Write the job lists for the page's still pictures: stand/ (15 machines) and clash/ (the examples), now and trial.
usage: stills.py FOLDER [LANES]   then, for each lane: godot --fixed-fps 60 --main-pack OUT/base.pck -- FOLDER FOLDER/jobs-<lane>.json OUT/sets"""
import json, sys
from pathlib import Path
here = Path(__file__).resolve().parent; to = Path(sys.argv[1]); lanes = int(sys.argv[2]) if len(sys.argv) > 2 else 4
facts, examples = (json.loads((here/n).read_text()) for n in ("facts.json", "examples.json")); work = []
for i in facts["order"]: work.append(dict(name=f"stand/{i}", size=[340, 500], ids=[i, i, i, i, facts["booster"][i], "AMB", "AMB"], clip="nexus", yaw=0, pitch=0, tall=2.72, centre=1.27, bare=True, lines=True))
for e in examples: work.append(dict({k: e[k] for k in ("ids", "clip", "step", "yaw", "pitch", "tall", "bone", "at", "slot")}, name="clash/"+e["id"], size=[440, 440]))
for d in ("stand", "clash"): (to/d).mkdir(parents=True, exist_ok=True)
for k in range(lanes):
    jobs = []
    for w in work[k::lanes]:
        n = w.pop("name"); jobs += [dict(w, file=n+"-new", mix=1.0), dict(w, file=n+"-now", mix=0.0, clip="same", step=0)]
    (to/f"jobs-{k}.json").write_text(json.dumps(jobs))
