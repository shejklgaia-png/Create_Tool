"""部品の内側の深さの格子。前後・左右・上下の6方向のうち5方向以上を面に囲まれた所を内側とみなす(中が空洞の部品でも測れるように)"""
import struct,json,glob,sys,numpy as np
from scipy import ndimage as nd
def geo():
    out={}
    for f in sorted(glob.glob('geo/g*.bin')):
        d=open(f,'rb').read(); i=0
        while i<len(d):
            n=struct.unpack_from('<I',d,i)[0]; h=json.loads(d[i+4:i+4+n]); i+=4+n; o={}
            for s,b,c,name in h['parts']:
                o.setdefault((s,b),[]).append(np.frombuffer(d,'<f4',c*3,i).reshape(-1,3,3)); i+=c*12
            k=h['id']; k=k if ':' not in k else k.split(':')[1]+'*'
            out[k]={x:np.concatenate(v) for x,v in o.items()}
    return out
def dense(T,gap):
    out=[]
    e=np.maximum(np.maximum(np.linalg.norm(T[:,1]-T[:,0],axis=1),np.linalg.norm(T[:,2]-T[:,0],axis=1)),np.linalg.norm(T[:,2]-T[:,1],axis=1)); K=np.maximum(1,np.ceil(e/gap)).astype(int)
    for k in np.unique(K):
        t=T[K==k]; u,v=np.meshgrid(np.arange(k+1),np.arange(k+1)); q=(u+v)<=k; u=u[q]/k; v=v[q]/k
        out.append((t[:,None,0]+u[None,:,None]*(t[:,None,1]-t[:,None,0])+v[None,:,None]*(t[:,None,2]-t[:,None,0])).reshape(-1,3))
    p=np.concatenate(out); return p[np.unique(np.round(p/(gap*.6)).astype(np.int32),axis=0,return_index=True)[1]].astype('f4')
def field(T,step=.01):
    lo=T.min((0,1))-2*step; n=np.ceil((T.max((0,1))+2*step-lo)/step).astype(int)+1; ax=np.meshgrid(*[np.arange(k)*step+lo[a] for a,k in enumerate(n)],indexing='ij',sparse=True); hit=np.zeros(n,np.int8)
    p=dense(T,step*.45); ijk=np.round((p-lo)/step).astype(int)
    for a in range(3):
        u,v=[x for x in range(3) if x!=a]; lw=np.full((n[u],n[v]),np.inf); up=-lw; np.minimum.at(lw,(ijk[:,u],ijk[:,v]),p[:,a]); np.maximum.at(up,(ijk[:,u],ijk[:,v]),p[:,a])
        hit+=(ax[a]>np.expand_dims(lw,a)).astype(np.int8); hit+=(ax[a]<np.expand_dims(up,a)).astype(np.int8)
    inside=hit>=5
    s=np.where(inside,(nd.distance_transform_edt(inside)-.5)*step,-(nd.distance_transform_edt(~inside)-.5)*step).astype('f4')
    return lo,step,s,float(inside.sum()*step**3*1e3)
def job(a):
    k,T=a; return k,field(T)
if __name__=='__main__':
    from multiprocessing import Pool
    import pickle,time; t=time.time(); G=geo(); J=[]
    for m,o in G.items():
        for (s,b),T in o.items():
            if m=='S13' and s=='head': J.append(((m,s,'Head'),T))
            elif (s=='head' and b=='Head') or (s=='torso') or (s=='legs' and 'Foot' not in b): J.append(((m,s,b),T))
    if 'D*' in G: print({k:len(v) for k,v in G['D*'].items()},{k:len(v) for k,v in G['E*'].items()})
    with Pool(4) as p: F=dict(p.imap_unordered(job,J,8))
    P={m:{k:dense(T,.02) for k,T in o.items() if k[0] in ('arms','torso','booster','weapon_r','weapon_l','head')} for m,o in G.items()}
    pickle.dump((F,P),open('fields.pkl','wb')); print(len(F),round(time.time()-t,1),{m:sum(len(x) for k,x in o.items() if k[0]=='arms') for m,o in list(P.items())[:6]})
    for m in ('PAK','TAR','S04','D*'): print(m,[(k[1],k[2],v[2].shape,round(v[3],1),round(float(v[2].max()),3)) for k,v in F.items() if k[0]==m][:9])
