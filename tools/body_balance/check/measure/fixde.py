"""頭だけの2種は首の付け根が動くので、組み立て計算ではなく本編の記録から測る"""
import real,json,numpy as np
H=real.recs('sing/r*.mot'); O=[o for o in json.load(open('clash.json')) if not(o[0]=='head' and o[1] in 'DE')]
for key,h in H.items():
    a,b=h['ids'][0],h['ids'][1]; v={}; s={}
    for rel in ('腕','胴','背部','武器','盾'):
        if rel=='背部' and h['worn'][4]=='NONE': continue
        if rel in('武器','盾') and h['worn'][5 if rel=='武器' else 6]!='AMB': continue
        m=[real.measure(h,rel,k) for k in(0,1)]
        if m[1][0] is None: continue
        v[rel]=[[round(x[0][0],1),h['clips'][x[0][1]],x[0][1],x[1],x[2]] for x in m]; q=m[1][0]; s[rel]=[q[0],q[2],q[3],q[4],q[1]]
    O.append(['head',a,b,v,s])
json.dump(O,open('clash.json','w'),ensure_ascii=False); print(len(O))
