"""Shapes for the shoulder relays. Everything is a closed solid made of quads, flat shaded, with a weight per point:
0 = stays on the torso, 1 = travels with the shoulder. Drawn for the right side (+x), at the longest reach.
Chest space, metres: +x right, +y up, -z front."""
import numpy as np
V3 = lambda *a: np.array(a, float)
unit = lambda v: v/np.linalg.norm(v)
def frame(z, up=(0, 1, 0)):
    """axes with z as third; x and y across it"""
    z = unit(np.array(z, float)); x = np.cross(up, z); x = x if np.linalg.norm(x) > 1e-6 else np.cross((0, 0, 1), z); x = unit(x); return np.array([x, np.cross(z, x), z])
class Kit:
    def __init__(s): s.parts = []
    def add(s, name, paint, pts, w, faces):
        pts = np.array(pts, float); w = np.array([w(p) for p in pts] if callable(w) else np.broadcast_to(w, len(pts)), float)
        vol = 0
        for f in faces:
            for i in range(1, len(f)-1): vol += np.dot(pts[f[0]], np.cross(pts[f[i]], pts[f[i+1]]))
        if vol < 0: faces = [f[::-1] for f in faces]
        s.parts.append(dict(name=name, paint=paint, v=pts, w=w, f=[list(f) for f in faces])); return s.parts[-1]
    def loft(s, name, paint, rings, w=0.0, closed=False):
        """rings of the same even count, joined by quads, ends closed by strips of quads. w: number, one per ring, or a rule of the point"""
        n = len(rings[0]); m = len(rings); pts = np.concatenate(rings); f = []
        for r in range(m if closed else m-1):
            a, b = r*n, (r+1) % m*n
            f += [(a+i, a+(i+1) % n, b+(i+1) % n, b+i) for i in range(n)]
        if not closed:
            for a, flip in ((0, 1), ((m-1)*n, 0)):
                for i in range(n//2-1):
                    q = (a+i, a+i+1, a+n-2-i, a+n-1-i); f.append(q[::-1] if flip else q)
        if not callable(w) and np.ndim(w): w = np.repeat(w, n)
        return s.add(name, paint, pts, w, f)
    def lathe(s, name, paint, at, axis, prof, w=0.0, n=10, turn=None, closed=False, up=(0, 1, 0)):
        """prof = [(radius, height along axis)]; closed = a ring whose profile meets itself"""
        X = frame(axis, up); turn = np.pi/n if turn is None else turn; a = np.arange(n)*2*np.pi/n+turn
        return s.loft(name, paint, [np.array(at)+r*(np.cos(a)[:, None]*X[0]+np.sin(a)[:, None]*X[1])+h*X[2] for r, h in prof], w, closed)
    def block(s, name, paint, at, size, bevel, w=0.0, X=None, taper=(1, 1), corner=None, shift=(0, 0)):
        """box with every edge cut. size along the axes X (rows); taper = the +axis1 end scaled along axes 0 and 2, moved by shift"""
        X = np.eye(3) if X is None else np.array(X, float); hx, hy, hz = np.array(size)/2; c = corner or bevel; rings = []
        for y, e in ((-hy, bevel), (-hy+bevel, 0), (hy-bevel, 0), (hy, bevel)):
            t = (y+hy)/(2*hy); kx, kz = 1+(taper[0]-1)*t, 1+(taper[1]-1)*t; a, b = hx*kx-e, hz*kz-e; q = max(c-e*.4, .0004)
            ring = [(a, -b+q), (a, b-q), (a-q, b), (-a+q, b), (-a, b-q), (-a, -b+q), (-a+q, -b), (a-q, -b)]
            rings.append(np.array([np.array(at)+(p[0]+shift[0]*t)*X[0]+y*X[1]+(p[1]+shift[1]*t)*X[2] for p in ring]))
        return s.loft(name, paint, rings, w)
    def plate(s, name, paint, at, X, poly, thick, bevel, w=0.0, back=0.0):
        """flat piece: an even polygon in the plane X[0], X[1], standing thick along X[2], its outer rim cut"""
        poly = np.array(poly, float); n = len(poly); assert n % 2 == 0, name; X = np.array(X, float)
        a = np.sum(poly[:, 0]*np.roll(poly[:, 1], -1)-poly[:, 1]*np.roll(poly[:, 0], -1)); poly = poly if a > 0 else poly[::-1]
        put = lambda p, h: np.array(at)+p[:, :1]*X[0]+p[:, 1:]*X[1]+h*X[2]
        return s.loft(name, paint, [put(inset(poly, back), 0)] + ([put(poly, back)] if back else []) + [put(poly, thick-bevel), put(inset(poly, bevel), thick)], w)
    def shell(s, name, paint, grid, thick, bevel, w=0.0, lip=1.0):
        """curved plate: grid[j][i] on its outside face, thick inwards, rim cut. w: number, grid of numbers, or rule"""
        g = np.array(grid, float); J, I = g.shape[:2]; N = normals(g)
        W = np.broadcast_to(w, (J, I)) if not callable(w) else np.array([[w(p) for p in r] for r in g]); W = np.array(W, float)
        hole = rim(J, I); out = g.copy(); mid = []
        for k, (j, i) in enumerate(hole): # pull the outside rim in, leave the cut
            a, b = np.clip(j, 1, J-2) if J > 2 else j, np.clip(i, 1, I-2) if I > 2 else i
            inn = g[a, b]-g[j, i]; inn -= N[j, i]*np.dot(inn, N[j, i]); L = np.linalg.norm(inn)
            mid.append(g[j, i]-N[j, i]*bevel*lip); out[j, i] = g[j, i]+(inn/L*min(bevel, L*.4) if L > 1e-9 else 0)
        inner = g-N*thick; pts = np.concatenate([out.reshape(-1, 3), inner.reshape(-1, 3), np.array(mid)]); q = J*I; R = len(hole); ww = np.concatenate([W.ravel(), W.ravel(), [W[j, i] for j, i in hole]])
        f = [(j*I+i, j*I+i+1, (j+1)*I+i+1, (j+1)*I+i) for j in range(J-1) for i in range(I-1)]; f += [tuple(q+x for x in t[::-1]) for t in f]
        ix = [j*I+i for j, i in hole]
        for k in range(R):
            k2 = (k+1) % R; f += [(ix[k2], ix[k], 2*q+k, 2*q+k2), (2*q+k2, 2*q+k, q+ix[k], q+ix[k2])]
        return s.add(name, paint, pts, ww, f)
    def tube(s, name, paint, path, r, w=0.0, n=6):
        """round bar or hose along the points; w: number or one per point"""
        P = np.array(path, float); r = np.broadcast_to(r, len(P)); T = np.gradient(P, axis=0); a = np.arange(n)*2*np.pi/n+np.pi/n; rings = []; t = unit(T[0]); x = unit(np.cross((0, 0, 1) if abs(t[2]) < .9 else (0, 1, 0), t))
        for p, t, q in zip(P, T, r): # the frame is carried along, so that it never spins
            t = unit(t); x = unit(x-t*np.dot(x, t)); y = np.cross(t, x); rings.append(p+q*(np.cos(a)[:, None]*x+np.sin(a)[:, None]*y))
        return s.loft(name, paint, rings, w)
    def slab(s, name, paint, poly, lo, hi, bevel, w=0.0, along=0):
        """a flat outline pushed along one axis. along 0: outline in (z, y); 2: outline in (x, y); 1: outline in (x, z). Both rims cut"""
        E = np.eye(3); X = {0: (E[2], E[1], E[0]), 2: (E[0], E[1], E[2]), 1: (E[0], E[2], E[1])}[along]
        return s.plate(name, paint, X[2]*lo, np.array(X), poly, hi-lo, bevel, w, bevel)
    def strip(s, name, paint, grid, W, lines, thick, up=.0012):
        """a band lying on a shell: lines = for each row of the grid, its (from, to) across, 0..1"""
        g = np.array(grid, float); N = normals(g); J, I = g.shape[:2]; out, ww = [], []
        for j, l in enumerate(lines):
            if l is None: continue
            row, wr = [], []
            for u in l:
                i = min(int(u*(I-1)), I-2); f = u*(I-1)-i; n = unit(N[j, i]*(1-f)+N[j, i+1]*f); row.append(g[j, i]*(1-f)+g[j, i+1]*f+n*up); wr.append(W[j][i]*(1-f)+W[j][i+1]*f)
            out.append(row); ww.append(wr)
        return s.shell(name, paint, out, thick, .0004, np.array(ww))
    def bolt(s, name, paint, at, axis, r, h, w=0.0, n=6): return s.lathe(name, paint, at, axis, [(r, -h*.6), (r, h*.6), (r*.7, h)], w, n)
def inset(poly, d):
    if d == 0: return poly
    n = len(poly); out = []
    for i in range(n):
        a, b, c = poly[i-1], poly[i], poly[(i+1) % n]; e, f = unit(b-a), unit(c-b); m = np.array([-e[1]-f[1], e[0]+f[0]]); L = np.linalg.norm(m)
        m = m/L if L > 1e-6 else np.array([-e[1], e[0]]); out.append(b+m*d/max(np.dot(m, [-e[1], e[0]]), .45))
    return np.array(out)
def normals(g):
    J, I = g.shape[:2]; N = np.zeros_like(g)
    for j in range(J-1):
        for i in range(I-1):
            n = np.cross(g[j, i+1]-g[j+1, i], g[j+1, i+1]-g[j, i]); L = np.linalg.norm(n); n = n/L if L > 1e-12 else n
            for a, b in ((j, i), (j, i+1), (j+1, i), (j+1, i+1)): N[a, b] += n
    L = np.linalg.norm(N, axis=2, keepdims=True); return N/np.maximum(L, 1e-9)
def rim(J, I): return [(0, i) for i in range(I)]+[(j, I-1) for j in range(1, J)]+[(J-1, i) for i in range(I-2, -1, -1)]+[(j, 0) for j in range(J-2, 0, -1)]
