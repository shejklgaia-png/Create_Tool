"""中継ぎに頭が入る深さ(全部の頭、全動作のコマ)。もとの胴より8mm以上深くなる頭には、当たる部品の名前も出す。環境変数 WORK = ../body_balance/check/measure の道具と記録を置いた作業フォルダ。heads.py 胴"""
import sys,os; t=sys.argv[1]; W=os.environ['WORK']; HOME=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0]=[W,HOME]; os.chdir(W)
import clash,glob
from clash import *
for q in glob.glob('seatx[0-3].json'): SEAT.update(json.load(open(q)))
import export
RE=json.load(open(HOME+'/reach.json'))[t]; k=export.shape(t); rng=np.random.RandomState(1); pts=[];ws=[];nm=[]
for q in k.parts:
    for f in q['f']:
        p=q['v'][f]; w=q['w'][f]; n=max(1,int(np.linalg.norm(np.cross(p[2]-p[0],p[3]-p[1]))/2/2.5e-5))
        u=rng.rand(n,2); c=np.stack([(1-u[:,0])*(1-u[:,1]),u[:,0]*(1-u[:,1]),u[:,0]*u[:,1],(1-u[:,0])*u[:,1]],1); pts.append(c@p); ws.append(c@w); nm+=[q['name']]*n
P=np.concatenate(pts); W=np.concatenate(ws); nm=np.array(nm); B=Body(t,t,1); I=np.tile(np.eye(3),(B.n,1,1)); z=np.zeros((B.n,3)); out=[]
TT=[p for (s,b),p in PT[t].items() if s=='torso' and b=='Chest'][0]
for h in PT:
    if not any(s=='head' for s,_ in PT[h]) or f'{h}/{t}' not in SEAT or (HID(h),'head','Head') not in F: continue
    Rh,ph,kh=B.head(h); fld=F[(HID(h),'head','Head')]; base,_=deep(TT,B.kt,I,z,Rh,ph,fld,kh)
    r=[]
    for sx,d in ((0,0),(RE['most'],0),(RE['least'],0),(0,.03)):
        q=P+W[:,None]*np.array([sx,-d,0]); q=np.concatenate([q,q*[-1,1,1]]); o,_=deep(q,1.0,I,z,Rh,ph,fld,kh); i=int(np.argmax(o)); r.append((round(float(o[i])),nm[LAST[0][1][i]%len(P)] if o[i]>0 else '',B.r['clips'][i]))
    if max(x[0] for x in r)-base.max()>=8:
        m={}
        for sx,d in ((0,0),(RE['most'],0),(RE['least'],0),(0,.03)):
            for x in set(nm):
                g=nm==x; q=P[g]+W[g][:,None]*np.array([sx,-d,0]); q=np.concatenate([q,q*[-1,1,1]]); o,_=deep(q,1.0,I,z,Rh,ph,fld,kh); m[x]=max(m.get(x,0),round(float(o.max()-base.max())))
        print('  ',t,h,sorted([(v,x) for x,v in m.items() if v>=5],reverse=True)[:9])
    out.append((max(x[0] for x in r),h,round(float(base.max())),r))
out.sort(key=lambda x:x[2]-x[0]); print(t,'頭',len(out),'(もとの胴より深くなる分mm, 頭, 中継ぎへ, もとの胴へ)',[(o[0]-o[2],o[1],o[0],o[2]) for o in out[:6]])
