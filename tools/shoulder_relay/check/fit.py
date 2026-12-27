"""胴の外形をまとめて fit.json に書く。中継ぎの板を、胴の曲がりに沿わせるために使う。
使い方: fit.py 胴を書き出したフォルダ(dump.gd の 胴.json) 腕の始まり.json 組の表.json
fit.json = {胴: {hub: 肩の軸, face: 外の面のx, side: 胴の横の面のx, zc: 角度を測る軸のz, y0: 表の始めの高さ, R: 高さ2cmごと×角度7.5度ごとの半径}}"""
import base64, json, sys, numpy as np
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
# 胴から細く張り出す物(耳、砲、軸受けなど)は、外形に入れない: 胴 -> 残す点の決まり
CUT = dict(FUJ=lambda x, y, z: (y < .115) | (x < .05), RAI=lambda x, y, z: (y < .125) | (x < .05), S04=lambda x, y, z: (y < .285) & (x < .345) & ~((z < -.03) & (x > .27)), NEON=lambda x, y, z: (y < .215) | (x < .06),
    SND=lambda x, y, z: y < .25, RBG=lambda x, y, z: x < .222, MNO=lambda x, y, z: (z > -.13) | (x < .06), WHL=lambda x, y, z: x < .142, RBD=lambda x, y, z: y < .46, DOM=lambda x, y, z: y < .215, VAL=lambda x, y, z: y < .215,
    SWF=lambda x, y, z: x < .135, RIN=lambda x, y, z: y < .235, KAM=lambda x, y, z: x < .425, DME=lambda x, y, z: (y < .27) & (x < .205), SOH=lambda x, y, z: (x < .236) & (y < .30), TIN=lambda x, y, z: x < .205, D02=lambda x, y, z: x < .193, WHT=lambda x, y, z: x < .193,
    R07=lambda x, y, z: (x < .30) & (y < .45), S13=lambda x, y, z: (x < .318) & (y < .36), FIN=lambda x, y, z: (x < .205) & (y < .24), PAK=lambda x, y, z: (x < .182) & (y < .25), MAR=lambda x, y, z: (x < .212) & (y < .34), TWN=lambda x, y, z: (x < .262) & (y < .36), ORG=lambda x, y, z: (x < .135) & (y < .24),
    TAL=lambda x, y, z: (x < .13) & (y < .28), HKG=lambda x, y, z: (x < .165) & (y < .23), SPK=lambda x, y, z: x < .158, LPS=lambda x, y, z: (x < .20) & (y < .17), S01=lambda x, y, z: (x < .185) & (y < .20), KRG=lambda x, y, z: (x < .205) & (y < .29), AST=lambda x, y, z: (x < .118) & (y < .16),
    SUI=lambda x, y, z: x < .195, ARIA=lambda x, y, z: (x < .185) & (y < .23), IVR=lambda x, y, z: (x < .19) & (y < .25), VSP=lambda x, y, z: x < .185, OBS=lambda x, y, z: y < .20, MAK=lambda x, y, z: x < .26, BAN=lambda x, y, z: x < .152, BEN=lambda x, y, z: x < .225, GAI=lambda x, y, z: x < .172)
# 測った値では狭すぎる・外れる胴の、横の面と外の面(実物を見て決めた)
SET = dict(D02=(.193, .259), S04=(.300, .378), KAM=(.375, .422), SOH=(.205, .262), BEN=(.195, .248), PAK=(.182, .232), ORG=(.134, .222), S13=(.310, .435), R07=(.285, .345), HKG=(.150, .205), GAI=(.160, .204))
def points(path, step=.006):
    out = []; rng = np.random.RandomState(0)
    for p in json.loads(Path(path).read_text())['parts']:
        if p['slot'] != 'torso': continue
        v = np.frombuffer(base64.b64decode(p['data']), '<f4').reshape(-1, 3, 8)[:, :, :3].astype(float); A = np.linalg.norm(np.cross(v[:, 1]-v[:, 0], v[:, 2]-v[:, 0]), axis=1)/2
        i = np.repeat(np.arange(len(v)), np.maximum(1, (A/step**2*2).astype(int))); u = rng.rand(len(i), 2); u = np.where(u.sum(1, keepdims=True) > 1, 1-u, u); out += [v[i, 0]+(v[i, 1]-v[i, 0])*u[:, :1]+(v[i, 2]-v[i, 0])*u[:, 1:], v.reshape(-1, 3)]
    return np.concatenate(out)
def hull(q):
    q = sorted(map(tuple, np.round(q, 5))); 
    def half(a):
        s = []
        for p in a:
            while len(s) > 1 and (s[-1][0]-s[-2][0])*(p[1]-s[-2][1])-(s[-1][1]-s[-2][1])*(p[0]-s[-2][0]) <= 0: s.pop()
            s.append(p)
        return s
    a, b = half(q), half(q[::-1]); return np.array(a[:-1]+b[:-1])
TH = np.radians(np.arange(0, 181, 7.5)); D = np.stack([np.sin(TH), -np.cos(TH)], 1)
def table(P, cut, hub):
    x = np.abs(P[:, 0]); P = np.stack([x, P[:, 1], P[:, 2]], 1); P = P[cut(*P.T)] if cut else P; near = P[np.abs(P[:, 1]-hub[1]) < .08]; zc = float((np.percentile(near[:, 2], 2)+np.percentile(near[:, 2], 98))/2)
    ys = hub[1]+np.arange(-.26, .141, .02); R = np.full((len(ys), len(TH)), np.nan)
    for j, y in enumerate(ys):
        q = P[np.abs(P[:, 1]-y) < .014][:, [0, 2]]
        if len(q) < 12: continue
        h = hull(np.concatenate([q, q*[-1, 1]]))-[0, zc]; e = np.roll(h, -1, 0)-h; n = np.stack([e[:, 1], -e[:, 0]], 1); c = (n*h).sum(1); n, c = (n, c) if c.mean() > 0 else (-n, -c)
        with np.errstate(divide='ignore', invalid='ignore'): r = c[None]/(D@n.T); R[j] = np.where(r > 1e-6, r, 9).min(1)
    for i in range(R.shape[1]): m = ~np.isnan(R[:, i]); R[:, i] = np.interp(ys, ys[m], R[m, i])
    for _ in range(2): R = np.concatenate([R[:1], (R[:-2]+2*R[1:-1]+R[2:])/4, R[-1:]])
    return zc, ys, R
if __name__ == '__main__':
    src, arms, pairs = Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()), json.loads(Path(sys.argv[3]).read_text()); out = {}
    for t in sorted({k.split('/')[1] for k in arms}):
        own = {k.split('/')[0]: v for k, v in arms.items() if k.endswith('/'+t)}; hub = np.median([v[3:] for v in own.values()], 0); zc, ys, R = table(points(src/f'{t}.json'), CUT.get(t), hub)
        want = [own[a][0]+pairs[f'{a}/{t}'][0]-.004 for a in own if pairs.get(f'{a}/{t}', [0]*4)[2] > 50 and pairs[f'{a}/{t}'][0] and pairs[f'{a}/{t}'][2]-pairs[f'{a}/{t}'][3] > 5]
        r = np.array([np.interp(hub[1]-.02, ys, R[:, i]) for i in range(len(TH))]); xy = r[:, None]*D+[0, zc]; side = float(np.interp(hub[2], xy[:, 1], xy[:, 0])); face = max(float(np.percentile(want, 75)), side+.042)
        side, face = SET.get(t, (side, face)); out[t] = dict(hub=hub.round(4).tolist(), face=round(face, 3), side=round(side, 3), zc=round(zc, 4), y0=round(float(ys[0]), 4), R=(R*1000).round().astype(int).tolist()); print(t, out[t]['hub'], 'side', out[t]['side'], 'face', out[t]['face'], 'want', np.round(np.percentile(want, [0, 50, 75, 100]), 3))
    (ROOT/'fit.json').write_text(json.dumps(out, separators=(',', ':')))
