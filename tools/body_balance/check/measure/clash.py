"""1か所だけ換装した時の食い込みを、全組み合わせ・要所の全コマで、今と試作で比べる"""
import json,struct,glob,pickle,sys,os,ctypes as ct,numpy as np
fr=lambda a:np.ascontiguousarray(a,'f4'); P_=lambda a:a.ctypes.data_as(ct.POINTER(ct.c_float)); lib=ct.CDLL('./depth.so')
SETS=json.load(open('sets.json')); T=set(SETS['targets']); FIT=json.load(open('fit.json')); MS=SETS['machines']
SEAT={}; BS={}
for f in glob.glob('seat[0-3].json'): SEAT.update(json.load(open(f)))
for f in glob.glob('bs[0-3].json'): BS.update(json.load(open(f)))
def recs():
    out={}
    for f in sorted(glob.glob('mot/m*.mot')):
        d=open(f,'rb').read(); i=0
        while i<len(d):
            a,b=struct.unpack_from('<II',d,i); h=json.loads(d[i+8:i+8+a]); x=np.frombuffer(d,'<f4',b//4,i+8+a).reshape(len(h['clips']),len(h['bones']),15); i+=8+a+b
            h['x']=x; h['i']={n:k for k,n in enumerate(h['bones'])}; out[h['ids'][1]]=h
    return out
R=recs(); F,PT=pickle.load(open('fields.pkl','rb'))
pos=lambda r,b:r['x'][:,r['i'][b],:3].astype('f8'); rot=lambda r,b:r['x'][:,r['i'][b],6:15].reshape(-1,3,3).astype('f8') # 行=軸
into=lambda A,v:np.einsum('fij,fj->fi',A,v)      # 世界→骨
out=lambda A,v:np.einsum('fij,fi->fj',A,v)       # 骨→世界
kk=lambda m,s,mix:FIT.get(m,[1,1])[1 if s=='head' else 0] if mix else 1.0
LAST=[None]
def deep(P,ks,Rp,tp,Rs,ts,fld,k):
    n=len(tp); ix=np.zeros(n,'i4'); o=np.zeros(n,'f4'); c=np.zeros(n,'f4'); lo,st,s,_=fld; P=fr(P); Rp=fr(Rp.reshape(n,9)); Rs=fr(Rs.reshape(n,9)); tp=fr(tp);ts=fr(ts); s=fr(s); d=(ct.c_int*3)(*s.shape); lo=fr(lo)
    lib.run(P_(P),len(P),ct.c_float(ks),P_(Rp),P_(tp),P_(Rs),P_(ts),n,P_(s),d,P_(lo),ct.c_float(st),ct.c_float(k),P_(o),P_(c),ix.ctypes.data_as(ct.POINTER(ct.c_int))); LAST[0]=(P,ix); return o*1000,c
def cut(A,n): return A[:n]
class Body:
    """腕aの動きを、胴tに着けて、胸から見た位置で組み立てる"""
    def __init__(s,a,t,mix,clip_from=None):
        r=R[a]; s.r=r; C=rot(r,'Chest'); pc=pos(r,'Chest'); s.C=C; s.a=a; s.t=t; s.mix=mix; s.kt=kk(t,'torso',mix); s.ka=kk(a,'arms',mix); s.n=len(pc)
        s.rel=lambda b:np.einsum('fij,fkj->fik',rot(r,b),C) # 骨の軸を胸の座標で
        s.at=lambda b:into(C,pos(r,b)-pc)
        own=SEAT.get(f'{a}/{a}') ; S=SEAT[f'{a}/{t}']; s.sh={}
        for q,o in (('L',6),('R',9)):
            b='Shoulder_'+q; s.sh[q]=(s.at(b),s.kt*(np.array(S[o:o+3])+s.at(b)-np.array(own[o:o+3])))
    def arm(s,b):
        q='L' if (b.endswith('_L') or b=='Shield') else 'R'; a,z=s.sh[q]; return s.rel(b),z+s.ka*(s.at(b)-a)
    def head(s,h):
        S=SEAT.get(f'{h}/{s.t}'); kh=kk(h,'head',s.mix); n=np.array(S[:3])*s.kt; N=s.rel('Neck')
        if h=='S13': return N,n,kh
        return s.rel('Head'),n+out(N,np.tile(np.array(S[3:6])*kh,(s.n,1))),kh
HID=lambda h:h+'*' if h in 'DE' else h
SPOT={}
def spot(key,s,b,o):
    P,ix=LAST[0]; i=int(np.argmax(o)); v=SPOT.get(key)
    if ix[i]>=0 and (v is None or o[i]>v[0]): SPOT[key]=(float(o[i]),s,b,[round(float(x),4) for x in P[ix[i]]],i)
def best(o,clips):
    i=int(np.argmax(o)); return [round(float(o[i]),1),clips[i],i,int((o>20).sum()),len(o)]
def pair_head(h,t,a,boo=None):
    """頭hに、腕・胴・背部・武器・盾が入る深さ"""
    res={}
    for mix in (0,1):
        B=Body(a,t,mix); Rh,ph,kh=B.head(h); fld=F[(HID(h),'head','Head')]; cl=B.r['clips']; g={}
        def add(key,P,k,Rp,tp):
            o,c=deep(P,k,Rp,tp,Rh,ph,fld,kh); mix and spot(key,s,b,o); x=g.setdefault(key,[np.zeros(B.n),np.zeros(B.n)]); np.maximum(x[0],o,out=x[0]); x[1]+=c
        for (s,b),P in PT[a].items():
            if b not in B.r['i']: continue
            if s=='arms' and b!='Chest': add('腕',P,B.ka,*B.arm(b))
            if s in('weapon_r','weapon_l') and B.r['worn'][5 if s=='weapon_r' else 6]=='AMB': add('武器' if s=='weapon_r' else '盾',P,1.0,*B.arm(b))
        I=np.tile(np.eye(3),(B.n,1,1))
        for (s,b),P in PT[t].items():
            if s=='torso' and b in('Chest','Neck'): add('胴',P,B.kt,I if b=='Chest' else B.rel('Neck'),np.zeros((B.n,3)) if b=='Chest' else np.tile(np.array(SEAT[f'{h}/{t}'][:3])*B.kt,(B.n,1)))
        boo=boo or R[t]['worn'][4]; key=f'{boo}/{t}'
        if key in BS and boo in PT or (boo+'*') in PT and key in BS:
            x=np.array(BS[key]); X=np.tile(x[3:].reshape(3,3),(B.n,1,1)); src=PT.get(boo) if boo in PT and any(k[0]=='booster' for k in PT[boo]) else PT.get(boo+'*',{})
            for (s,b),P in src.items():
                if s=='booster' and b.startswith('BOOSTER_'): add('背部',P,kk(boo,'booster',mix),X,np.tile(x[:3]*B.kt,(B.n,1)))
        for k,(o,c) in g.items(): res.setdefault(k,[]).append(best(o,cl))
    return res
def pair_torso(a,t):
    """腕a(ひじから先)が胴tに入る深さ"""
    res=[]
    for mix in(0,1):
        B=Body(a,t,mix); o=np.zeros(B.n); I=np.tile(np.eye(3),(B.n,1,1)); z=np.zeros((B.n,3))
        for (s,b),P in PT[a].items():
            if s=='arms' and b in B.r['i'] and (b.startswith(('Forearm','Hand')) or 'Elbow' in b):
                Rp,tp=B.arm(b); q,_=deep(P,B.ka,Rp,tp,I,z,F[(t,'torso','Chest')],B.kt); mix and spot('腕と胴',s,b,q); np.maximum(o,q,out=o)
        res.append(best(o,B.r['clips']))
    return {'腕と胴':res}
def pair_legs(a,t,l):
    """腕a(ひじから先)が脚lに入る深さ。同じ動作のコマどうしだけを比べる"""
    ra,rt,rl=R[a],R[t],R[l]; same=ra['clips']==rl['clips']; n=len(ra['clips']) if same else 11; st=ra['clips']==rt['clips']; res=[]
    for mix in(0,1):
        B=Body(a,t,mix); Wa=rot(ra,'Waist')[:n]; Wt=rot(rt,'Waist'); up=into(Wt,pos(rt,'Chest')-pos(rt,'Waist')); up=up[:n] if (st or n==11) else np.tile(up[:1],(n,1))
        Cw=np.einsum('fij,fkj->fik',rot(ra,'Chest')[:n],Wa); Wl=rot(rl,'Waist')[:n]; pw=pos(rl,'Waist')[:n]; kl=kk(l,'legs',mix); o=np.zeros(n)
        for (s,b),P in PT[a].items():
            if s=='arms' and b in B.r['i'] and (b.startswith(('Forearm','Hand')) or 'Elbow' in b):
                Rp,tp=B.arm(b); Rp=np.einsum('fij,fjk->fik',Rp[:n],Cw); tp=B.kt*up+out(Cw,tp[:n])
                for (m,s2,b2),f in F.items():
                    if m==l and s2=='legs' and b2 in rl['i']:
                        q,_=deep(P,B.ka,Rp,tp,np.einsum('fij,fkj->fik',rot(rl,b2)[:n],Wl),kl*into(Wl,pos(rl,b2)[:n]-pw),f,kl); mix and spot('腕と脚',s,b,q); np.maximum(o,q,out=o)
        res.append(best(o,ra['clips'][:n]))
    return {'腕と脚':res}
def work(j):
    kind,a,b=j; o={}; SPOT.clear()
    if kind=='own': o=pair_head(b if b!='C' else 'WHT',b,b); o.update(pair_torso(b,b)); o.update(pair_legs(b,b,b) if b!='C' else {})
    if kind=='head': o=pair_head(a,b,b)
    if kind=='torso': o=pair_head(b,a,b); o.update(pair_torso(b,a)); o.update(pair_legs(b,a,b))
    if kind=='arms': o=pair_head(b,b,a); o.update(pair_torso(a,b)); o.update(pair_legs(a,b,b))
    if kind=='legs': o=pair_legs(b,b,a)
    if kind=='booster': o={'背部':pair_head(b,b,b,a).get('背部')}
    return kind,a,b,o,dict(SPOT)
if __name__=='__main__':
    from multiprocessing import Pool
    import time; t0=time.time(); full=[m for m in MS if m!='C']; J=[('own',m,m) for m in full]
    hit=lambda a,b:a!=b and (a in FIT or b in FIT)
    for b in full:
        J+=[('head',a,b) for a in full+['D','E'] if hit(a,b) and f'{a}/{b}' in SEAT]+[('torso',a,b) for a in full if hit(a,b)]+[('arms',a,b) for a in full if hit(a,b)]+[('legs',a,b) for a in full if hit(a,b)]
        J+=[('booster',a,b) for a in SETS['options']['booster'] if f'{a}/{b}' in BS and a!=R[b]['worn'][4] and a!='C' and b in FIT]
    if len(sys.argv)>1: J=J[::int(sys.argv[1])]
    with Pool(4) as p: O=p.map(work,J,8)
    json.dump(O,open('clash.json','w'),ensure_ascii=False); print(len(J),round(time.time()-t0,1),'秒')
