"""The four trial relays. Drawn at the longest reach (8 cm out, no drop); the weights fold them for shorter ones."""
import numpy as np
from kit import *
R = np.radians
def oval(C, r, th, ph): # th from the front (-z) towards +x, ph up
    return V3(C[0]+r[0]*np.sin(R(th))*np.cos(R(ph)), C[1]+r[1]*np.sin(R(ph)), C[2]-r[2]*np.cos(R(th))*np.cos(R(ph)))
def petal(k, name, paint, C, r, inner, outer, top, low, w, rows=8, cols=4, thick=.010, bevel=.0035, hug=None):
    """a curved plate on an oval, from its top tip to its low tip. inner, outer: its rims in degrees round the body at mid height.
    hug = (y, z, radius): the outer rim keeps clear of the shoulder's round hub, so it bends round it"""
    g, W = [], []; back = inner > outer
    for v in np.linspace(0, 1, rows):
        s = np.sin(np.pi*(.13+.74*v))**.7; ph = top+(low-top)*v; m = (inner+outer)/2; a, b = m+(inner-m)*s, m+(outer-m)*s
        if hug: # walk the rim back until it is outside the hub
            while np.hypot(*(oval(C, r, b, ph)[1:]-np.array(hug[:2]))) < hug[2] and abs(b-a) > 6: b += 1 if back else -1
        row = [oval(C, r, a+(b-a)*u, ph) for u in np.linspace(0, 1, cols)]; wr = [w[0]+(w[1]-w[0])*u for u in np.linspace(0, 1, cols)]
        g.append(row[::-1] if back else row); W.append(wr[::-1] if back else wr)
    g, W = np.array(g), np.array(W)
    if np.mean(np.einsum('jik,jik->ji', normals(g), g-np.array(C))) < 0: g, W = g[:, ::-1], W[:, ::-1]
    k.shell(name, paint, g, thick, bevel, W); return g, W
def curved():
    """タルトバニー: 丸い胴を、花びらのように重なる曲面の板で包む"""
    k = Kit(); H = V3(0, .053, .032); hug = (H[1], H[2], .054)
    # 外の板ほど大きく、内の板の上にかぶさる。隣り合う板の縁は同じ割合で動くので、伸ばしてもすき間が開かない
    petal(k, 'front1', 'armor', (.008, .046, .002), (.121, .102, .139), 28, 70, 34, -74, (0, .2), hug=hug)
    petal(k, 'front2', 'sub', (.018, .044, .004), (.125, .104, .139), 43, 80, 34, -73, (.2, .5), hug=hug)
    g, W = petal(k, 'front3', 'armor', (.030, .041, .006), (.127, .108, .141), 54, 92, 33, -72, (.5, 1.), 9, 5, .012, .004, hug=hug)
    flip = g[4, 0][0] > g[4, -1][0]; a = lambda u: (1-u) if flip else u # 桃色の帯: 外の板の前の縁に沿う
    k.strip('line', 'glow', g, W, [None if j in (0, 8) else sorted((a(.13), a(.25))) for j in range(9)], .003)
    petal(k, 'back1', 'armor', (.008, .046, .0), (.121, .102, .154), 152, 108, 34, -68, (0, .2), hug=hug)
    petal(k, 'back2', 'sub', (.018, .044, .0), (.125, .104, .152), 138, 100, 33, -68, (.2, .5), hug=hug)
    petal(k, 'back3', 'armor', (.030, .041, .002), (.127, .108, .150), 127, 92, 31, -68, (.5, 1.), 8, 4, .012, .004, hug=hug)
    for i, (a, b, s, w) in enumerate(((-24, -37, 0, .85), (-40, -52, .003, .7), (-55, -68, .006, .6))): # 脇の下の肋
        g = [[oval((.028, .041, .004), (.121-s, .101-s, .132-s), t, p) for t in np.linspace(64, 118, 6)] for p in (a, (a+b)/2, b)]
        k.shell(f'rib{i}', 'frame' if i % 2 else 'sub', g, .008, .003, w)
    k.lathe('core', 'frame', (0, .030, .018), (1, 0, 0), [(.082, .050), (.084, .078), (.074, .082), (.074, .094), (.063, .098), (.063, .110), (.050, .115), (.049, .130)], lambda p: np.clip((p[0]-.05)/.08, 0, 1))
    k.lathe('hub', 'sub', H, (1, 0, 0), [(.043, .118), (.047, .124), (.047, .141), (.042, .149), (.037, .149), (.035, .145), (.035, .118)], 1.0, closed=True)
    k.lathe('halo', 'glow', H, (1, 0, 0), [(.0345, .1425), (.0345, .1465), (.028, .1465), (.028, .1425)], 1.0, closed=True)
    # 肩口の庇: 軸受けと同じ中心の、短い曲面の板を2枚
    for i, (q, x0, x1, w) in enumerate(((.0530, .104, .134, .85), (.0610, .086, .116, .6), (.0690, .066, .098, .3))):
        g = [[V3(x, H[1]+q*np.sin(R(t)), H[2]-q*np.cos(R(t))) for t in np.linspace(38, 142, 7)] for x in (x1, (x0+x1)/2, x0)]
        g = np.array(g); g = g if np.mean(np.einsum('jik,jik->ji', normals(g), g-H*[0, 1, 1]-np.array([1, 0, 0])*g[..., :1])) > 0 else g[:, ::-1]
        k.shell(f'hood{i}', 'sub' if i == 1 else 'armor', g, .007, .0025, w)
    P = V3(.064, -.054, .000); D = unit(V3(.80, -.55, -.12)) # 板の付け根をまとめる軸
    k.lathe('pin', 'frame', P, D, [(.021, -.016), (.021, .010), (.017, .014)], .35); k.lathe('pinlight', 'glow', P, D, [(.0115, .012), (.0115, .0155), (.008, .0165)], .35)
    for i, a in enumerate((104, 111, 118)): # 背の板の放熱口
        C, r = V3(.030, .041, .002), (.127, .108, .150); p = oval(C, r, a, -30); n = unit((p-C)/np.array(r)**2); k.block(f'vent{i}', 'frame', p-n*.0025, (.007, .030, .005), .0014, .5+.5*(127-a)/35, X=[np.cross((0, 1, 0), n), (0, 1, 0), n])
    return k
def angular():
    """セラホワイト: 角ばった胴の横に、縦長の箱を前後に立て、間を軸受けと段の板で埋める"""
    k = Kit(); H = V3(0, .154, .078); st = lambda p: np.clip((p[0]-.19)/.055, 0, 1)
    k.slab('case', 'dark', [(-.010, .228), (.140, .228), (.140, .060), (.120, .040), (.010, .040), (-.010, .060)], .180, .240, .005, st)
    # 前の縦長の箱: 内側は高く、外側は低い。上下に割り、間は暗い芯
    k.slab('podA_core', 'dark', [(-.020, .222), (-.066, .222), (-.104, .188), (-.104, .000), (-.020, .000), (-.020, .1)], .186, .217, .003, .2)
    k.slab('podA_up', 'white', [(-.012, .236), (-.066, .236), (-.114, .194), (-.114, .150), (-.100, .138), (-.012, .138)], .182, .221, .0045, .2)
    k.slab('podA_low', 'white', [(-.012, .130), (-.094, .130), (-.114, .112), (-.114, .022), (-.088, -.020), (-.012, -.020)], .182, .221, .0045, .2)
    k.slab('podB_core', 'dark', [(-.018, .190), (-.060, .190), (-.088, .166), (-.088, .024), (-.018, .024), (-.018, .1)], .216, .247, .003, .8)
    k.slab('podB_up', 'mid', [(-.012, .204), (-.058, .204), (-.098, .170), (-.098, .124), (-.086, .112), (-.012, .112)], .223, .251, .004, .8)
    k.slab('podB_low', 'white', [(-.012, .104), (-.080, .104), (-.098, .088), (-.098, .040), (-.074, .006), (-.012, .006)], .223, .251, .004, .8)
    k.block('lampframe', 'dark', (.2015, .070, -.1145), (.020, .066, .006), .0015, .2); k.block('lamp', 'amber', (.2015, .070, -.1178), (.009, .050, .003), .001, .2)
    for i in range(3): k.block(f'slot{i}', 'dark', (.237, .052+.016*i, -.0985), (.017, .006, .004), .001, .8)
    k.slab('foot', 'mid', [(-.024, -.018), (-.082, -.018), (-.070, -.042), (-.032, -.042)], .186, .214, .004, .2)
    # 後ろ: 胴の側と外の板の間に、薄い放熱板を並べる
    k.block('backpost', 'dark', (.216, .118, .166), (.056, .170, .034), .004, lambda p: np.clip((p[0]-.19)/.055, 0, 1)*.8)
    for i in range(7): k.block(f'fin{i}', 'mid', (.216, .046+.022*i, .172), (.056, .006, .056), .0015, lambda p: np.clip((p[0]-.19)/.055, 0, 1)*.8)
    k.slab('backside', 'white', [(.142, .206), (.186, .206), (.206, .184), (.206, .046), (.190, .020), (.142, .020)], .236, .252, .004, .8)
    k.slab('backtop', 'white', [(.182, .222), (.214, .222), (.236, .204), (.236, .194), (.182, .194), (.182, .208)], .138, .206, .004, .4, along=2)
    # 上: 胴の肩から外へ下る段の板
    k.slab('step1', 'white', [(.176, .252), (.206, .252), (.226, .238), (.226, .228), (.176, .228), (.176, .24)], -.006, .132, .004, .2, along=2)
    k.slab('step2', 'light', [(.208, .240), (.232, .240), (.254, .222), (.254, .212), (.208, .212), (.208, .226)], .002, .126, .0035, .8, along=2)
    k.lathe('hub', 'mid', H, (1, 0, 0), [(.062, .230), (.062, .248), (.057, .254), (.047, .254), (.045, .249), (.045, .230)], 1.0, closed=True)
    k.lathe('hubring', 'white', H, (1, 0, 0), [(.0445, .236), (.0445, .256), (.041, .259), (.035, .259), (.035, .236)], 1.0, closed=True)
    for a in range(5): q = R(72*a+18); k.bolt(f'bolt{a}', 'dark', H+V3(.252, .0535*np.sin(q), .0535*np.cos(q)), (1, 0, 0), .0045, .004, 1.0)
    # 下: 胸の下から軸受けを支える三角の板と、伸び縮みする棒
    for i, z in enumerate((.022, .116)): k.slab(f'gusset{i}', 'white' if i == 0 else 'light', [(.146, -.036), (.182, -.036), (.244, .058), (.244, .094), (.200, .094), (.146, .004)], z-.009, z+.009, .003, lambda p: np.clip((p[0]-.16)/.085, 0, 1), along=2)
    a, b = V3(.158, -.040, .069), V3(.240, .088, .069); m = a+(b-a)*.56
    k.tube('cyl', 'mid', [a, m], .017, .10, 8); k.tube('rod', 'light', [a+(b-a)*.35, b], .009, .95, 8); k.lathe('cylcap', 'dark', m, b-a, [(.020, -.010), (.020, .006), (.016, .009)], .10, 8)
    return k
def blade(k, name, paint, root, tip, out, width, thick, w, bow=.0, rows=7, peak=.42):
    """a knife: pointed at both ends, a ridge along its outer face. out = the way the face looks"""
    root, tip, out = V3(*root), V3(*tip), unit(V3(*out)); L = tip-root; d = unit(L); side = unit(np.cross(out, d)); n = np.cross(d, side); rings = []; W = []
    for t in np.linspace(0, 1, rows):
        s = max((t/peak)**.8 if t < peak else ((1-t)/(1-peak))**.85, .07); c = root+L*t+n*bow*4*t*(1-t); h = width*s/2; q = thick*(.35+.65*s)
        rings.append(np.array([c-side*h, c-side*h*.30+n*q*.75, c+side*h*.12+n*q, c+side*h, c+side*h*.45-n*q*.35, c-side*h*.45-n*q*.35])); W.append(w[0]+(w[1]-w[0])*t)
    return k.loft(name, paint, rings, W)
def edged():
    """サーベル: 胸のとがった面の続きとして、刃の形の板を扇に開いて重ねる"""
    k = Kit(); H = V3(0, .146, .056)
    F = [((.050, .022, -.122), (.140, .222, -.006), (.55, .12, -.82), .074, (0, .40)), ((.060, .004, -.104), (.166, .172, .000), (.64, -.04, -.76), .070, (.05, .68)),
         ((.066, -.014, -.084), (.182, .112, .006), (.70, -.20, -.69), .064, (.12, .9)), ((.064, -.032, -.062), (.186, .046, .014), (.68, -.42, -.60), .054, (.2, 1.))]
    for i, (a, b, o, wd, w) in enumerate(F): blade(k, f'front{i}', 'armor', a, b, o, wd, .014, w, .014, 7, .36)
    for i, (a, b, o, wd, w) in enumerate((((.044, .044, .156), (.146, .206, .094), (.55, .15, .8), .070, (0, .5)), ((.056, .020, .138), (.172, .140, .104), (.62, 0, .78), .066, (.1, .8)), ((.060, -.006, .112), (.182, .072, .100), (.66, -.25, .72), .056, (.2, 1.)))):
        blade(k, f'back{i}', 'armor', a, b, o, wd, .014, w, .014, 7, .36)
    for i, (a, b, o, wd, w) in enumerate((F[0], F[2])): # 刃の間からのぞく、暗い下の刃
        a, b = np.array(a)+(F[1+i*2][0]-np.array(a))/2, np.array(b)+(np.array(F[1+i*2][1])-np.array(b))/2; o = unit(np.array(o)); blade(k, f'under{i}', 'metal', a-o*.010, b-o*.012+V3(.004, 0, 0), o, .040, .010, w, .010)
    k.lathe('core', 'frame', (0, .108, .030), (1, 0, 0), [(.088, .070), (.086, .100), (.074, .104), (.074, .116), (.064, .120), (.064, .132), (.054, .137), (.052, .150)], lambda p: np.clip((p[0]-.07)/.08, 0, 1))
    k.lathe('hub', 'metal', H, (1, 0, 0), [(.054, .146), (.056, .152), (.056, .166), (.050, .172), (.040, .172), (.038, .166), (.038, .146)], 1.0, closed=True)
    k.lathe('hubin', 'frame', H, (1, 0, 0), [(.0375, .150), (.0375, .176), (.026, .180), (.024, .150)], 1.0, closed=True)
    for i, (y, z) in enumerate(((.060, -.040), (.040, .000), (.036, .045), (.052, .090))): # 腱
        a = V3(.070, y-.060, z*.8); b = V3(.152, y+.050, z*.7+.018); m = (a+b)/2+V3(.030, -.026, 0); P = [(1-t)**2*a+2*t*(1-t)*m+t*t*b for t in np.linspace(0, 1, 6)]
        k.tube(f'cable{i}', 'gold' if i % 2 else 'metal', P, .0075, list(np.linspace(0, 1, 6)), 6)
    for i in range(3): # 脇の下の骨
        y = .046-.026*i; P = [V3(.058+.0*i, y-.004, -.066+.012*i), V3(.128-.012*i, y+.004, -.030+.008*i), V3(.142-.014*i, y+.006, .030), V3(.128-.012*i, y+.004, .084-.008*i), V3(.058, y-.004, .110-.012*i)]
        k.tube(f'rib{i}', 'frame', P, [.006, .010, .011, .010, .006], [.1, .5, .6, .5, .1], 6)
    return k
def gear(k, name, paint, at, r, depth, teeth, thick, w, turn=0.):
    a = []; 
    for i in range(teeth):
        for q, h in ((-.27, 0), (-.14, 1), (.14, 1), (.27, 0)): t = 2*np.pi*(i+q)/teeth+turn; a.append(((r-depth*(1-h))*np.cos(t), (r-depth*(1-h))*np.sin(t)))
    k.plate(name, paint, at, np.array([(0, 1, 0), (0, 0, 1), (1, 0, 0)]), a, thick, .003, w)
def machine():
    """ウインチ: 鉄骨の枠に、歯車、軸受け、ばね、管を詰める"""
    k = Kit(); H = V3(0, .200, .035); st = lambda p: np.clip((p[0]-.27)/.08, 0, 1)
    k.block('base', 'dark', (.268, .165, .030), (.030, .300, .300), .006, 0)
    def post(n, z, d): # 溝形の鉄骨。溝の口は外(前か後ろ)を向く
        k.block('web'+n, 'dark', (.311, .165, z), (.078, .306, .010), .002, st); k.block('in'+n, 'rust', (.276, .165, z+d*.016), (.010, .306, .040), .003, st); k.block('out'+n, 'rust', (.347, .165, z+d*.016), (.010, .306, .040), .003, 1.0)
        for i, y in enumerate((.040, .290)): k.block(f'stiff{n}{i}', 'steel', (.311, y, z+d*.013), (.064, .009, .024), .002, st)
        for i in range(5): k.bolt(f'rivet{n}{i}', 'steel', (.3525, .045+.060*i, z+d*.016), (1, 0, 0), .0075, .005, 1.0)
    post('F', -.108, -1); post('B', .168, 1)
    # 前の溝: 油圧の筒と棒、横に細い管
    k.lathe('cyl', 'steel', (.304, 0, -.128), (0, 1, 0), [(.013, .046), (.019, .052), (.019, .068), (.0165, .070), (.0165, .164), (.020, .167), (.020, .182), (.014, .187)], .45, 8)
    k.tube('rod', 'iron', [V3(.304, .180, -.128), V3(.304, .284, -.128)], .0085, .45, 8); k.lathe('rodend', 'dark', (.304, 0, -.128), (0, 1, 0), [(.013, .252), (.015, .256), (.015, .276), (.012, .284)], .45, 8)
    k.tube('feed', 'rust', [V3(.304, .078, -.138), V3(.326, .080, -.140), V3(.332, .100, -.136), V3(.332, .180, -.134), V3(.332, .284, -.134)], .0065, [.45, .75, .8, .8, .8], 6)
    # 後ろの溝: 縦の管を2本、締め具で留める
    for i, (x, q, w) in enumerate(((.298, .0135, .35), (.325, .0105, .75))): k.tube(f'riser{i}', 'rust' if i else 'steel', [V3(x, .046, .186), V3(x, .165, .186), V3(x, .284, .186)], q, w, 8)
    for i, y in enumerate((.100, .220)): k.block(f'strap{i}', 'dark', (.311, y, .1995), (.062, .016, .007), .002, st)
    k.block('beam', 'rust', (.311, .322, .030), (.080, .024, .330), .005, st); k.block('sill', 'rust', (.309, .012, .030), (.076, .024, .330), .005, st)
    for i, z in enumerate((-.080, .030, .140)): k.slab(f'knee{i}', 'steel', [(.268, .334), (.330, .334), (.346, .334), (.300, .350), (.284, .352), (.268, .352)], z-.007, z+.007, .002, st, along=2)
    # 大歯車と小歯車。歯車の前半分は覆いの板で包む
    gear(k, 'gear', 'steel', V3(.306, H[1], H[2]), .108, .015, 18, .022, .7); gear(k, 'pinion', 'iron', V3(.302, .078, -.050), .042, .012, 9, .030, .7, .2); gear(k, 'idler', 'iron', V3(.302, .070, .118), .037, .011, 8, .026, .7, .1)
    for n, y, z in (('p', .078, -.050), ('i', .070, .118)): k.lathe('shaft'+n, 'dark', (0, y, z), (1, 0, 0), [(.018, .322), (.018, .336), (.013, .341), (.012, .350)], .8, 8)
    g = [[V3(x, H[1]+q*np.sin(R(t)), H[2]-q*np.cos(R(t))) for t in np.linspace(-32, 74, 8)] for x, q in ((.302, .118), (.334, .118), (.342, .110), (.342, .088))]
    g = np.array(g); g = g if np.einsum('jik,jik->ji', normals(g), g-V3(.29, H[1], H[2])).mean() > 0 else g[:, ::-1]; k.shell('guard', 'rust', g, .006, .002, .8)
    for i, t in enumerate((-22, 21, 64)): k.bolt(f'gbolt{i}', 'steel', (.342, H[1]+.099*np.sin(R(t)), H[2]-.099*np.cos(R(t))), (1, 0, 0), .0065, .005, .8)
    # 胴にもとからある2本の軸を、覆いの上で受ける
    k.block('seat0', 'iron', (.341, .218, -.0295), (.018, .056, .054), .003, .8); k.block('seat1', 'iron', (.341, .3005, -.0445), (.018, .044, .044), .003, .8)
    k.lathe('flange', 'rust', H, (1, 0, 0), [(.040, .322), (.074, .322), (.079, .328), (.079, .342), (.070, .346), (.066, .346), (.062, .362), (.044, .364)], 1.0, closed=True)
    for a in range(8): q = R(45*a+22.5); k.bolt(f'bolt{a}', 'steel', H+V3(.343, .0725*np.sin(q), .0725*np.cos(q)), (1, 0, 0), .0060, .006, 1.0)
    # 軸受けを斜めに支える板ばねと、張りのばね
    a, b = V3(.336, .026, .030), V3(.342, .128, .034); k.slab('strut', 'rust', [(.004, .024), (.060, .024), (.052, .060), (.056, .140), (.012, .140), (.014, .060)], .328, .342, .003, .85)
    a, b = V3(.332, .028, .142), V3(.336, .262, .142); X = frame(b-a); L = np.linalg.norm(b-a); n = 8*8; k.tube('spring', 'steel', [a+X[2]*L*t+.014*(np.cos(16*np.pi*t)*X[0]+np.sin(16*np.pi*t)*X[1]) for t in np.linspace(.30, .80, n+1)], .0036, .75, 4)
    k.tube('springrod', 'dark', [a, b], .0075, .75, 8)
    for i, t in enumerate((.27, .83)): k.lathe(f'cup{i}', 'iron', a+(b-a)*t, b-a, [(.020, -.006), (.020, .006)], .75, 8)
    return k
