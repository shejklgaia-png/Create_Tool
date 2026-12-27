"""胴の外形に沿って置く部品。Fit が胴の外形と肩の位置を持つ。
場所の書き方: th = 胴の正面(0)から横(90)、背中(180)へ回る角度。dy = 肩の高さからの差。w = 0(胴に残る)〜1(肩と動く)。s = 横の面(0)から外の面(1)まで"""
import json, numpy as np
from pathlib import Path
from kit import *
from kit import normals
R = np.radians
FIT = json.loads((Path(__file__).parent/'fit.json').read_text())
class Fit:
    def __init__(s, t):
        d = FIT[t]; s.t, s.h, s.face, s.side, s.zc, s.y0 = t, V3(*d['hub']), d['face'], d['side'], d['zc'], d['y0']; s.R = np.array(d['R'])/1000; s.gap = s.face-s.side
    def rad(s, th, dy):
        a = np.clip(abs(th)/7.5, 0, 23.999); b = np.clip((s.h[1]+dy-s.y0)/.02, 0, len(s.R)-1.001); i, j = int(a), int(b); a, b = a-i, b-j
        return (s.R[j, i]*(1-a)+s.R[j, i+1]*a)*(1-b)+(s.R[j+1, i]*(1-a)+s.R[j+1, i+1]*a)*b
    def skin(s, th, dy): r = s.rad(th, dy); return V3(r*np.sin(R(th)), s.h[1]+dy, s.zc-r*np.cos(R(th)))
    def basis(s, th, dy):
        """[肩へ向かう横の向き, 上の向き, 外向き]"""
        a = unit(s.skin(th+7, dy)-s.skin(th-7, dy)); b = unit(s.skin(th, dy+.02)-s.skin(th, dy-.02)); n = np.cross(a, b); n = unit(n if np.dot(n, V3(np.sin(R(th)), 0, -np.cos(R(th)))) > 0 else -n); b = unit(b-n*np.dot(b, n)); return np.array([np.cross(b, n)*(-1 if th <= 90 else 1), b, n])
    def at(s, th, dy, w=0., d=0.): return s.skin(th, dy)+s.basis(th, dy)[2]*d+V3(w*s.gap, 0, 0)
    def X(s, f): return s.side+f*s.gap
    def P(s, f, dy, dz): return V3(s.X(f), s.h[1]+dy, s.h[2]+dz)
    def w(s, p): return float(np.clip((p[0]-s.side)/s.gap, 0, 1))
FORM = dict(petal=lambda v: np.sin(np.pi*(.07+.87*v))**.75, leaf=lambda v: np.sin(np.pi*(.13+.74*v))**.7, blunt=lambda v: min(1, .72+1.6*min(v, 1-v)), band=lambda v: 1., drop=lambda v: np.sin(np.pi*(.06+.62*v))**.8, bud=lambda v: np.sin(np.pi*(.32+.60*v))**.8, feather=lambda v: min(1, .55+.9*v)*min(1, .06+2.6*(1-v))**.75, fang=lambda v: (1-v)**.75*.94+.06, horn=lambda v: v**.75*.94+.06, cut=lambda v: min(1, .5+1.4*v), dome=lambda v: np.sqrt(max(1-(2*v-1)**2*.93, 0)))
def leaf(k, T, name, paint, a, dy, w=(0, 1), d=(.007, .009), form='leaf', lean=0., rows=8, cols=4, thick=.010, bevel=.0035, hug=.054, bulge=0., tip=0.):
    """胴に沿う曲面の板。a = (胸か背の真ん中に近い縁, 肩に近い縁) の角度。lean = 下へ行くほど肩の方へ寄る角度。hug = 肩の軸からこれだけ離す。bulge = 真ん中のふくらみ。tip = 下の端を胴から離す"""
    g, W = [], []; back = a[0] > a[1]; f = FORM[form]
    for v in np.linspace(0, 1, rows):
        y = dy[0]+(dy[1]-dy[0])*v; m, h = (a[0]+a[1])/2+(-lean if back else lean)*(v-.5), (a[1]-a[0])/2*f(v); p, q = m-h, m+h
        if hug:
            while abs(q-p) > 5 and np.hypot(*(T.at(q, y, w[1], d[1])-T.h)[1:]) < hug: q += .25 if back else -.25
        U = np.linspace(0, 1, cols); wr = [w[0]+(w[1]-w[0])*u for u in U]
        row = [T.at(p+(q-p)*u, y, x, d[0]+(d[1]-d[0])*u+bulge*np.sin(np.pi*v)*np.sin(np.pi*(.12+.76*u))+tip*max(0, v-.5)**2*4) for u, x in zip(U, wr)]
        g.append(row[::-1] if back else row); W.append(wr[::-1] if back else wr)
    g, W = np.array(g), np.array(W); c = V3(0, 0, T.zc)*[0, 0, 1]
    if np.mean(np.einsum('jik,jik->ji', normals(g), (g-c)*[1, 0, 1])) < 0: g, W = g[:, ::-1], W[:, ::-1]
    k.shell(name, paint, g, thick, bevel, W); return g, W, (g[len(g)//2, 0][0] > g[len(g)//2, -1][0])
def edge(k, name, paint, G, u, thick=.003, skip=1, up=.0012):
    """leaf の上に乗せる帯。u = 胴の側の縁(0)から肩の側の縁(1)までの、始めと終わり"""
    g, W, flip = G; n = len(g); u = sorted((1-x if flip else x) for x in u); k.strip(name, paint, g, W, [None if j < skip or j >= n-skip else u for j in range(n)], thick, up)
def cross(k, name, paint, G, v, u=(.06, .94), wide=.10, thick=.005, up=.0026):
    """leaf の上に乗せる横の帯。v = 上(0)から下(1)のどこか。u で斜めにもできる"""
    g, W, flip = G; J, I = g.shape[:2]; N = normals(g); rows, ww = [], []; v = (v, v) if np.ndim(v) == 0 else v
    def pick(a, b):
        j = min(int(a*(J-1)), J-2); i = min(int(b*(I-1)), I-2); p, q = a*(J-1)-j, b*(I-1)-i; mix = lambda A: (A[j, i]*(1-q)+A[j, i+1]*q)*(1-p)+(A[j+1, i]*(1-q)+A[j+1, i+1]*q)*p; return mix(g)+unit(mix(N))*up, mix(W)
    for e in (-.5, .5):
        r = [pick(np.clip(v[0]+(v[1]-v[0])*t+e*wide, .001, .999), (1-x if flip else x)) for t, x in zip(np.linspace(0, 1, 5), np.linspace(u[0], u[1], 5))]; r = r[::-1] if flip else r; rows.append([p for p, _ in r]); ww.append([x for _, x in r])
    k.shell(name, paint, rows, thick, .0004, np.array(ww))
def rib(k, T, name, paint, a=(66, 118), dy=(-.09, -.108), w=.7, d=.004, thick=.008, bevel=.003, cols=6, sag=0.):
    """わきの下を前から後ろへ回る帯"""
    U = np.linspace(0, 1, cols); g = [[T.at(a[0]+(a[1]-a[0])*u, dy[0]+(dy[1]-dy[0])*v-sag*np.sin(np.pi*u), w, d) for u in U] for v in (0, .5, 1)]; g = np.array(g); g = g if np.mean(normals(g)[..., 0]) > 0 else g[:, ::-1]; k.shell(name, paint, g, thick, bevel, w)
def sleeve(k, T, paint, r=(.082, .050), steps=4, dy=-.018, dz=-.010, n=10, name='core', s=(-.35, .84), turn=None):
    """奥を埋める芯。段をつけて細くなり、肩の軸へ届く"""
    prof = []; S = np.linspace(s[0], s[1], steps+1); Q = np.linspace(r[0], r[1], steps)
    for i in range(steps): prof += [(Q[i], T.X(S[i])+(.004 if i else 0)), (Q[i], T.X(S[i+1])-(0 if i == steps-1 else .002))]
    k.lathe(name, paint, (0, T.h[1]+dy, T.h[2]+dz), (1, 0, 0), prof, T.w, n, turn)
def ring(k, T, name, paint, r, x, bevel=.004, n=10, w=1., turn=None, dy=0., dz=0.):
    """肩の軸のまわりの輪。r = (内, 外)、x = 外の面からの奥行き(始め, 終わり)"""
    a, b = T.face+x[0], T.face+x[1]; e = min(bevel, (r[1]-r[0])*.4, (b-a)*.4)
    k.lathe(name, paint, T.h*[0, 1, 1]+V3(0, dy, dz), (1, 0, 0), [(r[0], a), (r[1]-e, a), (r[1], a+e), (r[1], b-e), (r[1]-e, b), (r[0]+e*.6, b), (r[0], b-e*.6)], w, n, turn, True)
def studs(k, T, name, paint, r, n, x=0., size=.0048, h=.005, turn=0., w=1., only=None):
    for i in range(n) if only is None else only: q = R(360*i/n+turn); k.bolt(f'{name}{i}', paint, V3(T.face+x, T.h[1]+r*np.sin(q), T.h[2]-r*np.cos(q)), (1, 0, 0), size, h, w)
def hood(k, T, name, paint, q, s, w, a=(38, 142), thick=.007, bevel=.0025, n=7):
    """肩口の庇。q = 肩の軸からの高さ、s = 始めと終わり、a = 前(0)から上(90)を通って後ろ(180)"""
    g = np.array([[V3(T.X(x), T.h[1]+q*np.sin(R(t)), T.h[2]-q*np.cos(R(t))) for t in np.linspace(a[0], a[1], n)] for x in (s[1], sum(s)/2, s[0])]); c = V3(0, T.h[1], T.h[2])
    g = g if np.mean(np.einsum('jik,jik->ji', normals(g), (g-c)*[0, 1, 1])) > 0 else g[:, ::-1]; k.shell(name, paint, g, thick, bevel, w)
def tile(k, T, name, paint, th, dy, poly, thick, w=.5, d=.010, bevel=.002, turn=0., tilt=(0, 0)):
    """胴の面に沿って置く平らな板。poly は (肩の方, 上) の外形。tilt = (横, 縦) に傾ける度"""
    X = T.basis(th, dy); c, s_ = np.cos(R(turn)), np.sin(R(turn)); X = np.array([X[0]*c+X[1]*s_, X[1]*c-X[0]*s_, X[2]])
    for ax, t in ((1, tilt[0]), (0, tilt[1])):
        i, j = [q for q in range(3) if q != ax]; a, b = X[i]*np.cos(R(t))+X[j]*np.sin(R(t)), X[j]*np.cos(R(t))-X[i]*np.sin(R(t)); X[i], X[j] = a, b
    k.plate(name, paint, T.at(th, dy, w if not callable(w) else .5, d), X, poly, thick, bevel, w, bevel*.6)
def facet(k, T, name, paint, th, dy, poly, h, top=.5, move=(0, 0), w=.5, d=.004, turn=0., root=.012, tilt=(0, 0)):
    """面で構成した装甲。外形 poly から、top 倍に縮めて move だけずらした小さな面へ、斜めの面でつなぐ"""
    X = T.basis(th, dy); c, s_ = np.cos(R(turn)), np.sin(R(turn)); X = np.array([X[0]*c+X[1]*s_, X[1]*c-X[0]*s_, X[2]]); X[2] = unit(X[2]+X[0]*np.tan(R(tilt[0]))+X[1]*np.tan(R(tilt[1]))); poly = np.array(poly, float); m = poly.mean(0); q = m+(poly-m)*top+np.array(move); at = T.at(th, dy, w if not callable(w) else .5, d)
    put = lambda a, z: at+a[:, :1]*X[0]+a[:, 1:]*X[1]+z*X[2]; return k.loft(name, paint, [put(m+(poly-m)*.92, -root), put(poly, 0), put(poly*.985+m*.015, h*.18), put(q, h)], w)
def base(k, T, paint, a=(30, 94), dy=(.060, -.130), w=(0, .12), d=(-.004, -.002), hug=.060, name='wall', back=(158, 104)):
    """箱と箱の間からのぞく、奥の暗い壁"""
    leaf(k, T, name, paint, a, dy, w, d, 'blunt', 0, 8, 5, .014, .003, hug)
    if back: leaf(k, T, name+'back', paint, back, (dy[0]-.004, dy[1]+.006), w, d, 'blunt', 0, 8, 5, .014, .003, hug)
def brick(k, T, name, paint, th, dy, size, w=.5, d=.010, bevel=.002, turn=0.):
    """胴の面に沿って置く箱。size = (横, 縦, 厚み)"""
    X = T.basis(th, dy); c, s_ = np.cos(R(turn)), np.sin(R(turn)); k.block(name, paint, T.at(th, dy, w if not callable(w) else .5, d), size, bevel, w, np.array([X[0]*c+X[1]*s_, X[1]*c-X[0]*s_, X[2]]))
def pod(k, T, name, paint, poly, s, bevel=.004, w=None):
    """横から見た外形 (肩の軸からの 後ろ, 上) を、横へ押し出した箱"""
    k.slab(name, paint, [(z+T.h[2], y+T.h[1]) for z, y in poly], T.X(s[0]), T.X(s[1]), bevel, T.w if w is None else w)
def deck(k, T, name, paint, poly, z, bevel=.004, w=None):
    """正面から見た外形 (s, 肩からの上) を、前後へ押し出した板"""
    k.slab(name, paint, [(T.X(a), y+T.h[1]) for a, y in poly], T.h[2]+z[0], T.h[2]+z[1], bevel, T.w if w is None else w, along=2)
def box(k, T, name, paint, s, dy, dz, size, bevel=.002, w=None, X=None): k.block(name, paint, T.P(s, dy, dz), size, bevel, T.w if w is None else w, X)
def blade(k, name, paint, root, tip, out, width, thick, w, bow=0., rows=7, peak=.42, skew=.12):
    w = (w, w) if np.ndim(w) == 0 else w; root, tip, out = V3(*root), V3(*tip), unit(V3(*out)); L = tip-root; d = unit(L); side = unit(np.cross(out, d)); n = np.cross(d, side); rings = []; W = []
    for t in np.linspace(0, 1, rows):
        s = max((t/peak)**.8 if t < peak else ((1-t)/(1-peak))**.85, .07); c = root+L*t+n*bow*4*t*(1-t); h = width*s/2; q = thick*(.35+.65*s)
        rings.append(np.array([c-side*h, c-side*h*(.42-skew)+n*q*.75, c+side*h*skew+n*q, c+side*h, c+side*h*.45-n*q*.35, c-side*h*.45-n*q*.35])); W.append(w[0]+(w[1]-w[0])*t)
    return k.loft(name, paint, rings, W)
def cut(k, T, name, paint, a, b, width=.06, thick=.013, w=(0, 1), d=(.004, .010), bow=.012, peak=.38, rows=7, skew=.12, turn=0.):
    """胴の面から肩へ開く刃。a, b = (th, dy) の根元と先"""
    p, q = T.at(*a, w[0], d[0]), T.at(*b, w[1], d[1]); m = ((a[0]+b[0])/2, (a[1]+b[1])/2); X = T.basis(*m); n = X[2]*np.cos(R(turn))+X[1]*np.sin(R(turn)); return blade(k, name, paint, p, q, n, width, thick, w, bow, rows, peak, skew)
def oncut(T, a, b, t, thick=.013, w=(0, 1), d=(.004, .010), bow=.012, peak=.38):
    """cut で置いた刃の、背の上の点と外向き。t = 根元 0 から先 1"""
    p, q = T.at(*a, w[0], d[0]), T.at(*b, w[1], d[1]); out = T.basis((a[0]+b[0])/2, (a[1]+b[1])/2)[2]; L = q-p; e = unit(L); n = unit(np.cross(e, np.cross(out, e))); s = max((t/peak)**.8 if t < peak else ((1-t)/(1-peak))**.85, .07); return p+L*t+n*(bow*4*t*(1-t)+thick*(.35+.65*s)), n
def bend(a, m, b, n=6): a, m, b = V3(*a), V3(*m), V3(*b); return [(1-t)**2*a+2*t*(1-t)*m+t*t*b for t in np.linspace(0, 1, n)]
def hose(k, T, name, paint, a, m, b, r=.0075, w=(0, 1), n=6, seg=6):
    """a, m, b = 始め、曲がり、終わり の場所"""
    k.tube(name, paint, bend(a, m, b, seg), r, list(np.linspace(w[0], w[1], seg)), n)
def ribbed(k, name, paint, a, m, b, r, w=(0, 1), rings=9, n=8, wave=.18):
    """蛇腹の管"""
    P = bend(a, m, b, rings*2+1); q = [r*(1+(wave if i % 2 else -wave*.4)) for i in range(len(P))]; k.tube(name, paint, P, q, list(np.linspace(w[0], w[1], len(P))), n)
def ram(k, name, tube, rod, cap, a, b, r=.014, w=(.1, .95), n=8, share=.56):
    """油圧の筒と棒"""
    a, b = V3(*a), V3(*b); m = a+(b-a)*share; k.tube(name+'tube', tube, [a, m], r, w[0], n); k.tube(name+'rod', rod, [a+(b-a)*share*.6, b], r*.54, w[1], n); k.lathe(name+'cap', cap, m, b-a, [(r*1.2, -.008), (r*1.2, .005), (r*.95, .008)], w[0], n)
def spring(k, name, paint, a, b, r=.014, wire=.0036, turns=7, w=(.1, .9), n=4):
    a, b = V3(*a), V3(*b); X = frame(b-a); L = np.linalg.norm(b-a); t = np.linspace(0, 1, turns*8+1); k.tube(name, paint, [a+X[2]*L*q+r*(np.cos(2*np.pi*turns*q)*X[0]+np.sin(2*np.pi*turns*q)*X[1]) for q in t], wire, list(w[0]+(w[1]-w[0])*t), n)
def spike(k, name, paint, at, axis, r, h, w, n=6, base=.010): k.lathe(name, paint, at, axis, [(r*.8, -base), (r, 0), (r*.55, h*.5), (.0012, h)], w, n)
def disc(k, name, paint, at, axis, r, h, w, n=10, lip=.003, bore=0., deep=.004):
    """丸い座。bore = 真ん中のくぼみの半径"""
    prof = [(r, -.004), (r, h-lip), (r-lip, h)]+([(bore+.0015, h), (bore, h-deep)] if bore else []); k.lathe(name, paint, at, axis, prof, w, n)
def gear(k, name, paint, at, r, depth, teeth, thick, w, turn=0., X=((0, 1, 0), (0, 0, 1), (1, 0, 0))):
    a = []
    for i in range(teeth):
        for q, h in ((-.27, 0), (-.14, 1), (.14, 1), (.27, 0)): t = 2*np.pi*(i+q)/teeth+turn; a.append(((r-depth*(1-h))*np.cos(t), (r-depth*(1-h))*np.sin(t)))
    k.plate(name, paint, at, np.array(X, float), a, thick, .0025, w)
def oct(w, h, c=.3):
    """角を落とした四角の外形"""
    a, b, c = w/2, h/2, min(w, h)*c; return [(a, -b+c), (a, b-c), (a-c, b), (-a+c, b), (-a, b-c), (-a, -b+c), (-a+c, -b), (a-c, -b)]
