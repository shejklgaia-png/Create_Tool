import json,collections
O=json.load(open('clash.json')); N=json.load(open('../work/names.json')); N.update(E='グレイブ',C='F1')
SETS=json.load(open('sets.json')); R={}
own={b:o for k,a,b,o,s in O if k=='own'}
def base(rel,k,a,b): # もとの機体どうしの食い込み(試作の値)
    v=[own[m][rel][1][0] for m in (a,b) if m in own and own[m].get(rel)]; return max(v or [0])
rows=[]
for k,a,b,o,s in O:
    if k=='own': continue
    for rel,v in o.items():
        if v and rel in s: rows.append(dict(kind=k,a=a,b=b,rel=rel,now=v[0][0],new=v[1][0],clip=v[1][1],i=v[1][2],n=v[1][3],of=v[1][4],ex=v[1][0]-base(rel,k,a,b),spot=s[rel],worst_now=v[0][1:3]))
REL=['腕','胴','背部','武器','盾','腕と胴','腕と脚']
def choose(q,num,per=2,used=None):
    used=used if used is not None else collections.Counter(); out=[]
    for r in q:
        k1=(r['kind'],r['a']); k2=r['b']
        if used[k1]>=per or used[k2]>=per or used[(r['a'],r['b'])] or used[(r['b'],r['a'])]: continue
        used[k1]+=1; used[k2]+=1; used[(r['a'],r['b'])]+=1; out.append(r)
        if len(out)==num: break
    return out
if __name__=='__main__':
    print(len(rows)); T=set(SETS['targets'])
    for rel,num in zip(REL,(12,10,8,5,5,8,10)):
        q=sorted([r for r in rows if r['rel']==rel and r['ex']>20],key=lambda r:-r['ex']); print('==',rel,len(q))
        for r in choose(q,num): print('  ',r['kind'],N[r['a']],'→',N[r['b']],round(r['now']),round(r['new']),'差',round(r['ex']),r['clip'],r['i'],f"{r['n']}/{r['of']}",r['spot'][1:3])
