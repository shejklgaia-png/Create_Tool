"""中継ぎに使える幅: 胴の横から腕の内側まで。腕は待機と、動き全体の両方"""
import sys,os,json; W=os.environ['WORK']; sys.path.insert(0,W); os.chdir(W) # ../body_balance/check/measure の道具と記録を置いた作業フォルダ
import clash,glob
from clash import *
for q in glob.glob('seatx[0-3].json'): SEAT.update(json.load(open(q)))
TB=json.load(open(os.environ['TABLE'])) # {腕/胴: [外へm, 下へm, 食い込みなしmm, ありmm]}
def arms(t): return [k.split('/')[0] for k,v in TB.items() if k.endswith('/'+t) and v[2]>50 and v[0] and v[2]-v[3]>5]
def cloud(a,t,frames,skip=True):
    o,dn=TB[f'{a}/{t}'][:2]; B=Body(a,t,1); x,z=B.sh['R']; z=z.copy(); z[:,0]+=o*np.sign(np.median(z[:,0])); z[:,1]-=dn; B.sh['R']=(x,z); H=z[0]; out=[]
    for (s,b),P in PT[a].items():
        if s!='arms' or b not in B.r['i'] or not b.endswith('_R'): continue
        Rp,tp=B.arm(b)
        for f in frames:
            if f>=B.n: continue
            q=tp[f]+(P*B.ka)@Rp[f]
            if skip and b=='Shoulder_R': q=q[np.hypot(q[:,1]-H[1],q[:,2]-H[2])>.075]
            out.append(q+[.08-o,dn,0])   # いちばん長い時の座標にそろえる
    return np.concatenate(out) if out else np.zeros((0,3)),H+[.08-o,dn,0],B
if __name__=='__main__':
    for t in sys.argv[1:]:
        A=arms(t); Y=np.arange(-.3,.42,.04) if t=='MAK' else np.arange(-.14,.3,.03); Z=np.arange(-.24,.26,.06); m=[]
        for a in A:
            P,H,B=cloud(a,t,[0]); g=np.full((len(Y),len(Z)),9.); i=np.floor((P[:,1]-Y[0])/(Y[1]-Y[0])).astype(int); j=np.floor((P[:,2]-Z[0])/.06).astype(int); ok=(i>=0)&(i<len(Y))&(j>=0)&(j<len(Z)); np.minimum.at(g,(i[ok],j[ok]),P[ok,0]); m.append(g)
        m=np.array(m); print(t,len(A),A,'肩の中心',np.round(H,3)); print('腕の内側のx: 小さい方から1/4の腕 / 真ん中の腕。行=高さ、列=z',np.round(Z+.03,2))
        q=np.sort(m,0)
        for k in range(len(Y))[::-1]: print(f'{Y[k]+(Y[1]-Y[0])/2:6.2f}',' '.join('  . ' if v>8 else f'{v:.2f}' for v in q[len(A)//4][k]),' | ',' '.join('  . ' if v>8 else f'{v:.2f}' for v in q[len(A)//2][k]))
