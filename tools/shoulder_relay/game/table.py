"""本編の大きさでの 腕/胴 -> [外へ, 下へ, なし, あり]"""
import json,glob,collections
G=[(0,0)]+[(o,d) for o in(.02,.04,.06,.08) for d in(0,.03)]
def solve(rs,goal=20):
    n=max(len(r) for r in rs); c=[max(max(r[i].values()) if i<len(r) else max(r[0].values()) for r in rs) for i in range(n)]
    if c[0]<=goal: return 0,c[0],c[0]
    o=sorted(range(n),key=lambda i:(G[i][0],G[i][1])); i=next((i for i in o if c[i]<=goal),min(o,key=lambda i:(round(c[i]/5),G[i][0]))); return i,c[0],c[i]
P=collections.defaultdict(list)
for f in glob.glob('../bal/needN[0-3].json'):
    for a,t,k,r in json.load(open(f)): P[a,t].append(r)
T={}
for (a,t),rs in P.items(): i,b,e=solve(rs); T[f'{a}/{t}']=[*G[i],round(b),round(e)]
json.dump(T,open('table.json','w'))
use={k for k,v in T.items() if v[0] and v[2]>50 and v[2]-v[3]>5}; O=json.load(open('../rl/table.json')); was={k for k,v in O.items() if v[0] and v[2]>50 and v[2]-v[3]>5 and 'C' not in k.split('/')}
print('組',len(T),'要る',len(use),'試作',len(was),'共通',len(use&was),'長さ同じ',sum(T[k][:2]==O[k][:2] for k in use&was),'5cm以下に',sum(T[k][3]<=50 for k in use),'胴',len({k.split('/')[1] for k in use}),'届かない',sum(v[2]>50 and k not in use for k,v in T.items()))
print('新しい',sorted(use-was)[:40]); print('外れた',sorted(was-use)[:60])
