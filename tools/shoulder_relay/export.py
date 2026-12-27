"""Quads -> what the viewer reads. usage: export.py OUT.json"""
import json, sys, zlib, numpy as np, design
B = dict(TAR='curved', WHT='angular', BLD='edged', MAK='machine')
# 色: (胴のどの部品の材質か, 絵の中の場所 [左, 上, 右, 下], 1mあたりの絵の細かさ)
P = dict(TAR=dict(armor=('Armor', (.72, .175, .90, .235), .42), sub=('FrameSub', (.72, .175, .90, .235), .42), frame=('Frame', (.72, .175, .90, .235), .42), glow=('Glow', (.80, .949, .97, .955), .02)),
    WHT=dict(white=('Ceramic_and_Frame', (.06, .10, .20, .11), .01), light=('Ceramic_and_Frame', (.265, .27, .285, .32), .01), mid=('Ceramic_and_Frame', (.92, .34, .97, .39), .01), dark=('Ceramic_and_Frame', (.055, .445, .10, .47), .01), amber=('Amber_Core', (.79, .624, .83, .630), .01)),
    BLD=dict(armor=('Armor', (.12, .03, .50, .19), .567), frame=('Frame', (.39, .55, .62, .625), .273), metal=('Metal', (.10, .82, .24, .845), .3), gold=('Metal', (.555, .722, .61, .733), .1)),
    MAK=dict(rust=('Armor', (.555, .245, .615, .300), .19), steel=('Armor', (.020, .335, .075, .365), .19), iron=('Armor', (.175, .045, .240, .090), .19), dark=('Armor', (.02, .145, .36, .215), .213)))
def uv(p, rect, dens, seed):
    p = np.asarray(p); e = p[1]-p[0]; n = np.cross(p[1]-p[0], p[2]-p[0]); n = n if np.linalg.norm(n) > 1e-12 else np.cross(p[2]-p[0], p[3]-p[0]); e = e/max(np.linalg.norm(e), 1e-9); n = n/max(np.linalg.norm(n), 1e-9); f = np.cross(n, e)
    q = np.stack([(p-p[0])@e, (p-p[0])@f], 1)*dens; q -= q.min(0); w, h = rect[2]-rect[0], rect[3]-rect[1]; s = q.max(0)
    if (s[0] > w or s[1] > h) and s[1] <= w and s[0] <= h: q = q[:, ::-1]; s = s[::-1]
    g = min(1, w/max(s[0], 1e-9), h/max(s[1], 1e-9)); q, s = q*g, s*g; r = np.random.RandomState(seed).rand(2); return q+[rect[0], rect[1]]+r*[w-s[0], h-s[1]]
def make():
    out = {}; info = {}
    for t, fn in B.items():
        k = getattr(design, fn)(); g = {}; quads = 0
        for q in k.parts:
            rows = g.setdefault(q['paint'], []); mat, rect, dens = P[t][q['paint']]
            for i, f in enumerate(q['f']):
                p = q['v'][f]; quads += 1; c = uv(p, rect, dens, zlib.crc32(f"{t}{q['name']}{i}".encode()))
                for a, b, d in ((0, 1, 2), (0, 2, 3)):
                    if np.linalg.norm(np.cross(p[b]-p[a], p[d]-p[a])) < 1e-9: continue
                    for z in (a, b, d): rows.append([*(p[z]*10000).round().astype(int).tolist(), int(round(q['w'][f[z]]*1000)), *(c[z]*100000).round().astype(int).tolist()])
        out[t] = [dict(paint=n, mesh=P[t][n][0], v=[x for r in rows for x in r]) for n, rows in g.items()]; info[t] = dict(parts=len(k.parts), quads=quads, tris=sum(len(r) for r in g.values())//3)
    return out, info
if __name__ == '__main__':
    o, i = make()
    with open(sys.argv[1], 'w') as f: json.dump(o, f, separators=(',', ':'))
    print(i)
