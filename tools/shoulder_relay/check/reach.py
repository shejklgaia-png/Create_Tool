"""腕ごとに、肩の軸のまわりで腕の外装が始まるx(伸ばす前)。結果は WORK/inner番号.json。reach.py 番号 分ける数"""
import sys,json; sys.argv,av=[sys.argv[0]],sys.argv[1:]
from room import *
HX=dict(TAR=(.053,.032),WHT=(.154,.078),BLD=(.146,.056),MAK=(.200,.035))
out={}
J=[(a,t) for t in HX for a in sorted(PT) if a in R and any(s=='arms' for s,_ in PT[a]) and (f'{a}/{t}' in SEAT)]
for a,t in J[int(av[0])::int(av[1])]:
    TB[f'{a}/{t}']=[0,0]+list(TB.get(f'{a}/{t}',[0,0,0,0]))[2:]
    try: P,H,B=cloud(a,t,[0])
    except Exception as e: out[f'{a}/{t}']=None; continue
    P=P-[.08,0,0]; r=np.hypot(P[:,1]-H[1],P[:,2]-H[2]); q=np.floor(np.arctan2(P[:,1]-H[1],P[:,2]-H[2])/np.pi*6+6).astype(int)%12
    m=[P[(q==k)&(r>.045)&(r<.115),0].min() for k in range(12) if ((q==k)&(r>.045)&(r<.115)).sum()>3]
    out[f'{a}/{t}']=[round(float(np.median(m)),4) if m else None,round(float(np.min(m)),4) if m else None,len(m),*np.round(H-[.08,0,0],4).tolist()]
json.dump(out,open(f'inner{av[0]}.json','w'))
