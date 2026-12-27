"""形の検査: 開いた辺、裏返り、つぶれた面、数でない値、四角以外の面。伸び縮みの4つの端でも見る。check/shape.py [胴...]"""
import json, sys, numpy as np
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT)); import export
from collections import Counter
bad = 0; RE = json.loads((ROOT/'reach.json').read_text())
for t in sys.argv[1:] or [*export.B, *export.MORE]:
    k = export.shape(t); lo, hi = RE[t]['least'], RE[t]['most']
    for q in k.parts:
        E = Counter((f[i], f[(i+1) % len(f)]) for f in q['f'] for i in range(len(f))); opened = sum(1 for a, b in E if E[(b, a)] != 1) + sum(c > 1 for c in E.values()); four = sum(len(f) != 4 for f in q['f'])
        if opened or four or not np.isfinite(q['v']).all() or not (0 <= q['w'].min() and q['w'].max() <= 1): print(t, q['name'], 'open', opened, 'notquad', four); bad += 1
        for sx in (lo, 0, hi):
            for d in (0, .03):
                p = q['v']+q['w'][:, None]*np.array([sx, -d, 0]); vol = sum(np.dot(p[f[0]], np.cross(p[f[i]], p[f[i+1]])) for f in q['f'] for i in (1, 2))/6
                base = sum(np.dot(q['v'][f[0]], np.cross(q['v'][f[i]], q['v'][f[i+1]])) for f in q['f'] for i in (1, 2))/6
                if vol <= base*.15: print(t, q['name'], 'folded at', sx, d, round(vol/base, 3)); bad += 1
    print(t, len(k.parts), 'parts', 'x', round(min(q['v'][:, 0].min() for q in k.parts), 3), round(max(q['v'][:, 0].max() for q in k.parts), 3))
print('bad', bad)
