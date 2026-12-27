"""腕ごとに、肩の軸のまわりで腕の外装が始まるx(伸ばす前)。結果は WORK/inner番号.json。 reach.py 番号 分ける数
まとめる時: reach.py join 結果.json... → ../reach.json(r1 で決めた4種の値はそのまま、ほかの45種を fit.json の外の面と合わせて書く)"""
import sys,json; sys.argv,av=[sys.argv[0]],sys.argv[1:]
if av[0]=='join':
    from pathlib import Path; import os
    H=Path(__file__).resolve().parents[1]; RE=json.loads((H/'reach.json').read_text()); FIT=json.loads((H/'fit.json').read_text()); TB=json.load(open(os.environ['TABLE'])); inner={}
    for f in av[1:]: inner.update(json.load(open(f)))
    for t,f in FIT.items():
        if t in ('TAR','WHT','BLD','MAK'): continue
        gap=f['face']-f['side']; was=RE.get(t,{}); RE[t]=dict(face=f['face'],least=-round(min(.055,.65*gap),3),most=.055,tall=was.get('tall',.70),rise=was.get('rise',.05),arms={}) # tall, rise = 胴だけを見る時の高さと、胸からの中心。外形を絵で測って決めた値を残す
        for k,v in sorted(TB.items()):
            a,b=k.split('/')
            if b!=t: continue
            use=v[0] and v[2]>50 and v[2]-v[3]>5; i=inner.get(k); RE[t]['arms'][a]=[i[0] if i and i[0] else f['face'],*(v[:2] if use else (0,0)),v[2],v[3] if use else v[2]]
    (H/'reach.json').write_text(json.dumps(RE,separators=(',',':'))); print(len(RE),'胴',sum(1 for b in RE.values() for v in b['arms'].values() if v[1]),'組'); sys.exit()
from room import *
need=sorted({k.split('/')[1] for k,v in TB.items() if v[2]>50 and v[0] and v[2]-v[3]>5}); out={}
J=[(a,t) for t in need for a in sorted(PT) if a in R and any(s=='arms' for s,_ in PT[a]) and (f'{a}/{t}' in SEAT)]
for a,t in J[int(av[0])::int(av[1])]:
    TB[f'{a}/{t}']=[0,0,0,0]
    try: P,H,B=cloud(a,t,[0],False)
    except Exception as e: out[f'{a}/{t}']=None; continue
    P=P-[.08,0,0]; r=np.hypot(P[:,1]-H[1],P[:,2]-H[2]); q=np.floor(np.arctan2(P[:,1]-H[1],P[:,2]-H[2])/np.pi*6+6).astype(int)%12
    m=[P[(q==k)&(r>.045)&(r<.115),0].min() for k in range(12) if ((q==k)&(r>.045)&(r<.115)).sum()>3]
    out[f'{a}/{t}']=[round(float(np.median(m)),4) if m else None,round(float(np.min(m)),4) if m else None,len(m),*np.round(H-[.08,0,0],4).tolist()]
json.dump(out,open(f'inner{av[0]}.json','w'))
