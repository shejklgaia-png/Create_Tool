"""recorded game movement + the game's speeds -> machines/<id>/config.json "travel" and "kind".
usage (inside the sera-motion folder): travel_config.py travel_raw.json      (travel_raw.json comes from record_travel.gd)"""
import json,struct,sys
raw=json.load(open(sys.argv[1],encoding='utf-8'))
def clips(m):
    b=open(f'machines/{m}/model.glb','rb').read(); l=struct.unpack('<I',b[12:16])[0]; j=json.loads(b[20:20+l]); 
    return {a['name']:max(j['accessors'][s['input']]['max'][0] for s in a['samplers']) for a in j['animations']}
def rdp(p,e):
    if len(p)<3: return p
    a,b=p[0],p[-1]; w,k=0,0
    for i in range(1,len(p)-1):
        u=(p[i][0]-a[0])/((b[0]-a[0]) or 1); d=max(abs(p[i][c]-a[c]-(b[c]-a[c])*u)*(.03 if c==4 else 1) for c in range(1,5))
        if d>w: w,k=d,i
    return [a,b] if w<=e else rdp(p[:k+1],e)[:-1]+rdp(p[k:],e)
def keys(rows,dur):
    r=[x for i,x in enumerate(rows) if i==0 or x[0]>rows[i-1][0]+1e-6]; o=[]; add=0; last=r[0][4]
    for x in r:
        d=x[4]-last
        if d>180: add-=360
        if d<-180: add+=360
        last=x[4]; o.append([x[0],x[1]-r[0][1],x[2]-r[0][2],x[3]-r[0][3],x[4]+add-r[0][4]])
    k=rdp(o,.02); k[0][0]=0
    if k[-1][0]<dur: k.append([dur]+k[-1][1:])
    return [[round(v,3) if i<4 else round(v,1) for i,v in enumerate(x)] for x in k]
def go(dur,ahead=0,left=0,yaw=0): return [[0,0,0,0,0],[round(dur,4),round(left*dur,3),0,round(ahead*dur,3),round(yaw*dur,2)]]
KIND=dict.fromkeys('sera-white aria d02 vespa s04 neon sera-01 heavy-sera classic scavenger orange sera-13-heavy krg heavy-white'.split(),'player')|dict.fromkeys('kite sera-boss bittaran killer-bee tusker orblance quad sera-boss-h sera-boss-b sera-boss-g sera-boss-i'.split(),'boss')|{'target':'npc'}
RUN,BOOST=4.0625,6.09375; T={m:{} for m in KIND}
for m in KIND:
    c=clips(m)
    if '前進-loop' in c:
        for n,a in {'前進-loop':(RUN,0),'後退-loop':(-RUN,0),'左移動-loop':(0,RUN),'右移動-loop':(0,-RUN),'ブースト-loop':(BOOST,0)}.items(): T[m][n]=go(c[n],*a)
c=clips('sera-13-heavy'); T['sera-13-heavy'].update({'走り-loop':go(c['走り-loop'],8.9),'ブースト_以前-loop':go(c['ブースト_以前-loop'],BOOST)})
c=clips('bittaran'); T['bittaran']={'Approach':[[0]*5,[round(c['Approach'],4),0,0,1.25,0]],'Turn':go(c['Turn'],yaw=-32/c['Turn']),'Turn_R':go(c['Turn_R'],yaw=32/c['Turn_R'])}
c=clips('tusker'); T['tusker']={'Drive-loop':go(c['Drive-loop'],5.445),'SteerL-loop':go(c['SteerL-loop'],5.2,yaw=18.4),'SteerR-loop':go(c['SteerR-loop'],5.2,yaw=-18.4),'Charge-loop':go(c['Charge-loop'],10.89)}
for n in ('Claw','ClawGrab','Tusk','ChargeEnd'): T['tusker'][n]=keys(raw['tusker'][n],c[n])
c=clips('orblance'); T['orblance']={'Walk-loop':[[0]*5,[round(c['Walk-loop'],4),0,0,2.6,0]],'Turn-loop':go(c['Turn-loop'],yaw=57.3),'Dash-loop':go(c['Dash-loop'],17),'Attack_JumpSlam':keys(raw['orblance']['Attack_JumpSlam'],c['Attack_JumpSlam'])}
# 白い大型機4体。進む動作は1周で6m。体ごと進む技だけを書く
for m,n in (('sera-boss-h',()),('sera-boss-b',('Attack_BladeRush','Attack_BladeSweep')),('sera-boss-g',()),('sera-boss-i',('Attack_TurboRam',))):
    c=clips(m); T[m]={'Move-loop':go(c['Move-loop'],3.0)}|{x:keys(raw[m][x],c[x]) for x in n}
c=clips('kite'); T['kite']={'Walk-loop':go(c['Walk-loop'],1.14)}
for n,r in raw['kite'].items():
    if n!='天鉤・空振り': T['kite'][n]=keys(r,c[n])
for m,k in KIND.items():
    p=f'machines/{m}/config.json'; j=json.load(open(p,encoding='utf-8')); j.pop('travel',None); j.pop('kind',None); o={}
    for a,b in j.items():
        o[a]=b
        if a=='name': o['kind']=k
    if m=='bittaran': o['clipLabels'].update({'Turn':'右旋回','Turn_R':'左旋回'})
    if T[m]: o['travel']=T[m]
    s=json.dumps(o,ensure_ascii=False,indent=1)
    if T[m]:
        t='{\n'+',\n'.join('  '+json.dumps(n,ensure_ascii=False)+': '+json.dumps(v,separators=(',',':')) for n,v in T[m].items())+'\n }'
        i=s.index('\n "travel": {'); e=s.index('\n }',i)+3; s=s[:i]+'\n "travel": '+t+s[e:]
    assert json.loads(s)==o; open(p,'w',encoding='utf-8').write(s+'\n'); print(m,k,len(T[m]),sum(len(v) for v in T[m].values()))
