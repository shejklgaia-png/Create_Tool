"""胴の絵の中から、中継ぎに使う色の場所を選んで paints.json に書く。 paints.py 胴を書き出したフォルダ
paints.json = {胴: {色の名前: [胴のどの部品の材質か, [左, 上, 右, 下], 1mあたりの絵の細かさ]}}
PICK: 胴 -> 色の名前 -> (部品, 色の見本 '#rrggbb'(絵そのままの色。None なら1色の材質), 模様を残すか)"""
import base64, json, sys, zlib, numpy as np
from pathlib import Path
from PIL import Image, ImageDraw
ROOT = Path(__file__).resolve().parents[1]
def load(path):
    d = json.loads(Path(path).read_text())
    for p in d['parts']: a = np.frombuffer(base64.b64decode(p['data']), '<f4').reshape(-1, 3, 8).astype(float); p['v'], p['uv'] = a[:, :, :3], a[:, :, 3:5]
    return d
_IM = {}
def picture(d, p):
    m = d['materials'].get(p['material'], {}); f = m.get('texture') or m.get('source_texture'); f = f if isinstance(f, str) and f.endswith('.png') else None
    if f and f not in _IM: _IM[f] = np.asarray(Image.open(f).convert('RGB'), float)/255
    return _IM.get(f)
def flat(im, uv, want):
    """want に近く、むらの少ない所"""
    H, W = im.shape[:2]; best = None
    for u in uv:
        e = [np.linalg.norm(u[(i+1) % 3]-u[(i+2) % 3]) for i in range(3)]; s = sum(e)
        if s < 1e-7: c, r = u[0], 0.
        else: c = (e[0]*u[0]+e[1]*u[1]+e[2]*u[2])/s; a, b = u[1]-u[0], u[2]-u[0]; r = abs(a[0]*b[1]-a[1]*b[0])/s*.60
        c = c % 1.0000001; r = min(r, .02); q = (c[0]-r, c[1]-r, c[0]+r, c[1]+r); g = im[max(int(q[1]*H), 0):max(int(np.ceil(q[3]*H)), int(q[1]*H)+1), max(int(q[0]*W), 0):max(int(np.ceil(q[2]*W)), int(q[0]*W)+1)].reshape(-1, 3)
        if len(g) == 0: continue
        z = np.abs(g.mean(0)-want).max()*3+g.std(0).mean()*4+.02/(1+600*r)
        if best is None or z < best[0]: best = (z, q, g.mean(0))
    return best
def field(im, uv, v, want, tol=.16):
    """want に近い三角が続く、いちばん大きな四角と、本物の細かさ"""
    N = 512; H, W = im.shape[:2]; m = Image.new('1', (N, N)); dr = ImageDraw.Draw(m); dens = []
    for u, p in zip(uv, v):
        c = u.mean(0) % 1; g = im[int(c[1]*(H-1)), int(c[0]*(W-1))]
        if np.abs(g-want).max() > tol: continue
        dr.polygon([tuple(x*N) for x in u], fill=1); a = np.linalg.norm(np.cross(p[1]-p[0], p[2]-p[0])); b = abs((u[1]-u[0])[0]*(u[2]-u[0])[1]-(u[1]-u[0])[1]*(u[2]-u[0])[0])
        if a > 1e-7: dens.append((np.sqrt(b/a), a))
    near = np.asarray(Image.fromarray((im*255).astype('uint8')).resize((N, N), Image.BILINEAR), float)/255; m = (np.asarray(m) & (np.abs(near-want).max(2) < .36)).astype(int); S = np.zeros((N+1, N+1), int)
    for y in range(N):
        for x in np.nonzero(m[y])[0]: S[y+1, x+1] = min(S[y, x], S[y, x+1], S[y+1, x])+1
    y, x = np.unravel_index(S.argmax(), S.shape); k = S[y, x]; dens.sort(); w = np.cumsum([b for _, b in dens]); return (((x-k)+1)/N, ((y-k)+1)/N, (x-1)/N, (y-1)/N), dens[int(np.searchsorted(w, w[-1]/2))][0]
if __name__ == '__main__':
    from picks import PICK
    out = {}
    for t, roles in PICK.items():
        d = load(Path(sys.argv[1])/f'{t}.json'); own = {}
        for p in d['parts']:
            if p['slot'] == 'torso': own.setdefault(p['name'].split('_torso__')[-1].split('__', 1)[-1], p)
        for name, (mesh, want, keep) in roles.items():
            p = own.get(mesh)
            if p is None: print('無い', t, name, mesh, list(own)[:20]); continue
            im = picture(d, p)
            if im is None or want is None:
                q = p['uv'][int(np.argmax([np.ptp(u, 0).min() for u in p['uv']]))] if im is not None else None; c = q.mean(0) if q is not None else None
                out.setdefault(t, {})[name] = [mesh, [.2, .2, .8, .8] if q is None else [round(float(x), 5) for x in (*(c-.0005), *(c+.0005))], .01]; continue
            c = np.array([int(want[i:i+2], 16)/255 for i in (1, 3, 5)])
            if keep == 'dot': # 小さな印の色。絵の画素から探す
                H, W = im.shape[:2]; n = 5; e = np.abs(im-c).max(2); I = np.cumsum(np.cumsum(np.pad(e, ((1, 0), (1, 0))), 0), 1); z = I[n:, n:]-I[:-n, n:]-I[n:, :-n]+I[:-n, :-n]; y, x = np.unravel_index(z.argmin(), z.shape); out.setdefault(t, {})[name] = [mesh, [round(float(q), 5) for q in ((x+1)/W, (y+1)/H, (x+n-1)/W, (y+n-1)/H)], .01]; print('点の色', t, name, (im[y:y+n, x:x+n].mean((0, 1))*255).astype(int)); continue
            if keep: r, q = field(im, p['uv'], p['v'], c); out.setdefault(t, {})[name] = [mesh, [round(float(x), 4) for x in r], round(float(q), 3)]
            else:
                z, r, g = flat(im, p['uv'], c); out.setdefault(t, {})[name] = [mesh, [round(float(x), 5) for x in r], .01]
                if np.abs(g-c).max() > .09: print('色が離れる', t, name, want, (g*255).astype(int))
    (ROOT/'paints.json').write_text(json.dumps(out, separators=(',', ':'))); print(len(out), '胴', sum(map(len, out.values())), '色')
