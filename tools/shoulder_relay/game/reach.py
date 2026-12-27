"""本編の大きさの reach: 形の座標は試作の胴の倍率で割る"""
import json
FIT=json.load(open('../bal/fit.json')); RE=json.load(open('/home/user/create_tool/tools/shoulder_relay/reach.json')); T=json.load(open('table.json')); IN={}
for i in range(4): IN.update(json.load(open(f'ia{i}.json')))
O={}; n=0
for t,r in RE.items():
    k=1/FIT.get(t,[1,1])[0]; O[t]=dict(k=round(k,5),face=round(r['face']*k,4),least=round(r['least']*k,4),most=round(r['most']*k,4),arms={})
    for key,v in T.items():
        a,b=key.split('/')
        if b!=t or a=='C' or not(v[0] and v[2]>50 and v[2]-v[3]>5): continue
        i=IN.get(key); O[t]['arms'][a]=[i[0] if i and i[0] else O[t]['face'],*v]; n+=1
json.dump(O,open('reach.json','w')); print(len(O),n)
