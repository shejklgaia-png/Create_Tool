"""体のバランスをスカベンジャー(PAK)へ寄せる値を作る。関節は PAK と同じ位置、太さは輪切りごとの比 ** 強さ。"""
from shape_read import *
import sys
M=load();ORD='PAK TAR RBD MNO WHT D02 S04 FUJ FIN RAI MAK ARIA TIN NEON GAI'.split();rng=np.random.default_rng(1)
CH={'core':['Waist','Torso','Chest','Neck'],'leg':['Thigh_R','LowerLeg_R','Foot_R'],'arm':['UpperArm_R','Forearm_R','Hand_R']}
AX={'core':(1,0,2),'leg':(1,0,2),'arm':(0,1,2)} # 長さの向き、幅、厚み
POW={'core':.9,'leg':.75,'arm':.7};LIM={'core':(.5,2.0),'leg':(.5,1.5),'arm':(.5,1.7)}
def floor(h): return min(t[:,:,1].min() for *_,t in h['tri'])
def joints(h):
    f=floor(h);return {k:[v[0],v[1]-f,v[2]] for k,v in h['joints'].items()}
def samples(h,chain):
    f=floor(h);P=[]
    for s,_,b,n,t in h['tri']:
        if s=='head' or '_L' in b: continue
        if chain=='core' and not(s=='torso' or b=='Waist'): continue
        if chain=='leg' and not(s=='legs' and b!='Waist' and 'Foot' not in b): continue
        if chain=='arm' and not(s=='arms' and b!='Chest' and 'Hand' not in b and 'Digit' not in b and 'Thumb' not in b): continue
        a=np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)/2;n=rng.poisson(a*60000);i=np.repeat(np.arange(len(t)),n);u,v=rng.random((2,len(i)));q=u+v>1;u[q],v[q]=1-u[q],1-v[q]
        p=t[i,0]+u[:,None]*(t[i,1]-t[i,0])+v[:,None]*(t[i,2]-t[i,0]);p=p.copy();p[:,1]-=f;P.append(p)
    return np.concatenate(P)
def local(p,J,chain):
    a,c,d=AX[chain];K=np.array([J[k] for k in CH[chain]]);o=np.argsort(K[:,a]);t=p[:,a]
    cx=np.interp(t,K[o,a],K[o,c]) if chain!='core' else 0*t;cz=np.interp(t,K[o,a],K[o,d]);return t,p[:,c]-cx,p[:,d]-cz
JP=joints(M['PAK'])
def lin(t,a,b): # 折れ線。端の外は端の傾き(0.6〜1.6倍に抑える)
    o=np.argsort(a);a=np.array(a)[o];b=np.array(b)[o];r=np.interp(t,a,b)
    s0=np.clip((b[1]-b[0])/(a[1]-a[0]),.6,1.6);s1=np.clip((b[-1]-b[-2])/(a[-1]-a[-2]),.6,1.6)
    return np.where(t<a[0],b[0]+(t-a[0])*s0,np.where(t>a[-1],b[-1]+(t-a[-1])*s1,r))
KN={'core':np.arange(.92,1.80,.055),'leg':np.arange(.14,1.18,.065),'arm':np.arange(.20,.80,.05)}
ZO={'core':[(.96,1.14),(1.18,1.31),(1.36,1.56)],'leg':[(.30,.66),(.82,1.04)],'arm':[(.25,.46),(.53,.74)]}
def girth(h,chain,J): # 区間ごとの 半幅・半厚
    t,x,z=local(samples(h,chain),J,chain);a=AX[chain][0];t=lin(t,[J[k][a] for k in CH[chain]],[JP[k][a] for k in CH[chain]]);o=[]
    for lo,hi in ZO[chain]:
        r=[]
        for c in np.linspace(lo,hi,5):
            w=np.abs(t-c)<.05
            if w.sum()>80: r.append([np.percentile(np.abs(x[w]),88),np.percentile(np.abs(z[w]),88)])
        o.append(np.mean(r,0) if r else [np.nan]*2)
    return np.array(o)
T={c:girth(M['PAK'],c,JP) for c in CH}
def table(h,c,J):
    g=np.log(T[c]/girth(h,c,J));g=np.where(np.isnan(g),0,g);m=g.mean(1,keepdims=True);g=m+(g-m)*.6;W=np.full_like(g,POW[c])
    if c=='core': W[g>0]=.75 # 広げる時は控えめに
    if c=='arm': W[0][g[0]<0]=.3 # 肩の装甲は、縮める時は個性を残す
    g=np.exp(np.clip(g*W,np.log(LIM[c][0]),np.log(LIM[c][1]))) # 幅と厚みの比は6割だけ寄せる
    if c=='leg': # 左右のすねが重ならない太さまで
        t,x,z=local(samples(h,c),J,c);a=AX[c][0];t=lin(t,[J[k][a] for k in CH[c]],[JP[k][a] for k in CH[c]]);w=(t<.7);inner=np.percentile(-x[w],99);q=min(1,.165/max(inner*g[0,0],.01));g[0]*=[q,(q+1)/2]
    if h['id']=='TIN' and c=='core': g[2,0]=max(g[2,0],1.08) # 肩との間が空かない幅
    if c=='leg' and h['id'] in('TIN','NEON','GAI'): g=np.minimum(g,1.28) # 細い機械の脚は太らせ過ぎない
    mid=[(lo+hi)/2 for lo,hi in ZO[c]];q=[]
    for x in KN[c]:
        i=int(np.clip(np.searchsorted(mid,x)-1,0,len(mid)-2));u=np.clip((x-mid[i])/(mid[i+1]-mid[i]),0,1);u=u*u*(3-2*u);v=g[i]*(1-u)+g[i+1]*u
        if c=='core': r=np.clip((x-1.50)/.12,0,1);v=v*(1-r)+np.minimum(v,1.05)*r # 襟は開かない
        q.append(v)
    return np.array(q),g
def block(h,b): # 手と足は1つの倍率
    a=np.concatenate([t.reshape(-1,3) for s,_,k,n,t in h['tri'] if k==b]);return np.ptp(a,0)
heads=json.load(open(os.path.dirname(os.path.abspath(__file__))+'/fit.json'))['heads'];out={}
for i in ORD:
    h=M[i];J=joints(h);e=dict(joints={k:[round(float(x),4) for x in v] for k,v in J.items() if k.startswith(('SPLIT_'+i,'NEON','BOOSTER')) or k.split('_')[0] in('Waist','Torso','Chest','Neck','Head','Shoulder','UpperArm','Forearm','Hand','Thigh','LowerLeg','Foot')})
    for c in CH:
        k,zg=table(h,c,J);e.setdefault('girth',{})[c]=[[round(float(v),3) for v in r] for r in zg];e[c]=[[round(float(v),4) for v in r] for r in k] if i!='PAK' else [[1.0,1.0]]*len(k)
    f=(block(M['PAK'],'Foot_R')/block(h,'Foot_R'))**.7;hd=float(np.prod(block(M['PAK'],'Hand_R')/block(h,'Hand_R'))**(1/3))**.7
    e['foot']=[round(float(np.clip(f[0],.5,1.6)),4),round(JP['Foot_R'][1]/J['Foot_R'][1],4),round(float(np.clip(f[2],.5,1.7)),4)] if i!='PAK' else [1,1,1];e['hand']=round(float(np.clip(hd,.45,1.4)),4) if i!='PAK' else 1.0
    
    if i in('TAR','FUJ','RAI'): e['foot'][0],e['foot'][2]=[e['girth']['leg'][0][0]]*2 # 足先はすねの続き
    e['narrow']={'Shoulder':.8,'Thigh':.74} if i=='NEON' else {'Shoulder':1.0,'Thigh':1.0} # 細身は肩と股の幅を少し内側に
    if i=='NEON': e['foot'][0]=e['foot'][2]=1.25
    if i=='TIN': e['goal']={k:[(.115 if k[-1]=='R' else -.115)*np.sign(JP['Thigh_R'][0])*1.3,.965,JP[k][2]] for k in('Thigh_L','Thigh_R')} # 股の輪がベルトの横へ出ない高さ
    t,cn=heads[i];n=J['Head'][1]-J['Neck'][1];e['group']=6;e['head']={str(R):round(JP['Neck'][1]/(R*(t-cn)-(n+t)),4) for R in(5,6)} if i!='PAK' else {'5':1.0,'6':1.0}
    if i in('WHT','D02'): # あごの高さをスカベンジャーと同じ1.619mにして、首の長さを合わせる(ユーザー指示)。頭身は保つ
        c=n+cn;e['neck']={}
        for R in(5,6): k=1.619/(R-1)/(t-cn);e['head'][str(R)]=round(k,4);e['neck'][str(R)]=round(float(1.619-JP['Neck'][1]-k*c),4)
        print(i,'首を伸ばす',e['neck'],e['head'])
    if i in('FIN','ARIA'): # 採用済みの頭の大きさは変えず、見えているあごの先(頭の部品の下端)を1.619mへ上げる
        low=min(p[:,:,1].min() for s,_,b,_,p in h['tri'] if s=='head' and b=='Head')-floor(h)-J['Neck'][1]
        e['neck']={str(R):round(float(1.619-JP['Neck'][1]-e['head'][str(R)]*low),4) for R in(5,6)};print(i,'首を伸ばす',e['neck'],'下端',low)
    out[i]=e;print(i,'腰/腹/胸',e['girth']['core'],'すね/腿',e['girth']['leg'],'上腕/前腕',e['girth']['arm'])
for k in 'TAR RBD FUJ RAI MAK TIN GAI NEON MNO S04 D02'.split(): out.pop(k) # WHT、FIN、ARIA だけを対象にする。ほかは個性を残すため対象外(ユーザー指示)
json.dump(dict(knots={c:[round(float(v),4) for v in KN[c]] for c in KN},types=out),open(os.path.dirname(os.path.abspath(__file__))+'/body.json','w'),default=float)
