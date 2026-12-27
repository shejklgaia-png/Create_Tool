"""選んだ組を、本編のリグで実際に動かした記録(組み立て計算なし)から、食い込みの深さを測る"""
import clash as K,json,glob,struct,numpy as np
def recs(pat):
    out={}
    for f in sorted(glob.glob(pat)):
        d=open(f,'rb').read(); i=0
        while i<len(d):
            a,b=struct.unpack_from('<II',d,i); h=json.loads(d[i+8:i+8+a]); h['x']=np.frombuffer(d,'<f4',b//4,i+8+a).reshape(len(h['clips']),len(h['bones']),15); i+=8+a+b
            h['i']={n:k for k,n in enumerate(h['bones'])}; out['/'.join(h['ids'][:5])]=h
    return out
SL=['head','torso','arms','legs','booster']
def measure(h,rel,mix):
    w=dict(zip(SL,h['worn'][:5])); n=len(h['clips']); R=lambda b:h['x'][:,h['i'][b],6:15].reshape(-1,3,3); p=lambda b:h['x'][:,h['i'][b],3*mix:3*mix+3]
    slot={'腕':'arms','胴':'torso','背部':'booster','武器':'weapon_r','盾':'weapon_l','腕と胴':'arms','腕と脚':'arms'}[rel]
    src=w.get(slot,None); pts=K.PT.get(src) if src else K.PT['PAK']
    if slot=='booster' and not any(k[0]=='booster' for k in pts): pts=K.PT[src+'*']
    if rel=='腕と胴': tg=[('Chest',K.F[(w['torso'],'torso','Chest')],K.kk(w['torso'],'torso',mix))]
    elif rel=='腕と脚': tg=[(b,f,K.kk(w['legs'],'legs',mix)) for (m,s,b),f in K.F.items() if m==w['legs'] and s=='legs']
    else: tg=[('Head',K.F[(K.HID(w['head']),'head','Head')],K.kk(w['head'],'head',mix))]
    best=None; tot=np.zeros(n)
    for (s,b),P in pts.items():
        if s!=slot or b not in h['i'] or (slot=='arms' and b=='Chest'): continue
        if rel in('腕と胴','腕と脚') and not(b.startswith(('Forearm','Hand')) or 'Elbow' in b): continue
        ks=K.kk(src,slot,mix) if src else 1.0
        for tb,f,k in tg:
            if tb not in h['i']: continue
            o,_=K.deep(P,ks,R(b).astype('f8'),p(b).astype('f8'),R(tb).astype('f8'),p(tb).astype('f8'),f,k); i=int(np.argmax(o)); np.maximum(tot,o,out=tot)
            if best is None or o[i]>best[0]: best=(float(o[i]),i,s,b,[round(float(v),4) for v in K.LAST[0][0][K.LAST[0][1][i]]])
    return best,int((tot>20).sum()),n
if __name__=='__main__':
    from plan import ids,N
    H=recs('real/r*.mot'); E=json.load(open('ex1.json')); worst=0
    for r in E:
        h=H['/'.join(ids(r)[:5])]; a,b=measure(h,r['rel'],0),measure(h,r['rel'],1); m=a if r['group']=='better' else b
        d0,d1=a[0][0]-r['now'],b[0][0]-r['new']; worst=max(worst,abs(d0),abs(d1)); flag='***' if max(abs(d0),abs(d1))>15 else ''
        print(r['group'],r['cat'],r['kind'],N[r['a']],'→',N[r['b']],'計算',round(r['now']),round(r['new']),'実測',round(a[0][0]),round(b[0][0]),h['clips'][m[0][1]],m[0][1],flag)
        r.update(now=round(a[0][0],1),new=round(b[0][0],1),i=m[0][1],clip=h['clips'][m[0][1]],spot=[0,*m[0][2:5],m[0][1]],frames=[a[1],b[1],a[2]],clips=h['clips'],worn=h['worn'])
    print('計算と実測の差 最大',round(worst,1),'mm'); json.dump(E,open('ex2.json','w'),ensure_ascii=False)
