"""頭身の実測。頭の本体=耳・アンテナ・角・髪を除いた、中央につながる塊の高さ"""
from load import *
from PIL import Image, ImageDraw
R=0.002
def raster(tris, u, v, u0,v0,W,H):
    im=Image.new('L',(W,H),0); d=ImageDraw.Draw(im)
    for t in tris:
        d.polygon([((p[u]-u0)/R,(p[v]-v0)/R) for p in t],fill=255,outline=255)
    return np.array(im)>0
def center_run(mask,u0):
    c=int(round(-u0/R)); W=mask.shape[1]; w=np.zeros(mask.shape[0])
    for y,row in enumerate(mask):
        near=np.flatnonzero(row[max(0,c-6):c+7])
        if len(near)==0: continue
        k=max(0,c-6)+near[len(near)//2]; a=k
        while a>0 and row[a-1]: a-=1
        b=k
        while b<W-1 and row[b+1]: b+=1
        w[y]=(b-a+1)*R
    return w
def head_box(h, thr=0.42):
    parts=[t for s,st,b,n,t in h['tri'] if s=='head' and b=='Head']
    if h['id']=='S13': parts=[t for s,st,b,n,t in h['tri'] if s=='head']
    t=np.concatenate(parts); p=t.reshape(-1,3)
    lo=p.min(0)-0.01; hi=p.max(0)+0.01
    W=int((hi[0]-lo[0])/R)+1; H=int((hi[1]-lo[1])/R)+1
    m=raster(t,0,1,lo[0],lo[1],W,H); w=center_run(m,lo[0])
    big=np.percentile(w[w>0],90)
    # 一番厚い帯から上へたどり、幅が big*thr を切る所を頭頂とする
    k=int(np.argmax(w)); top=k
    while top+1<H and w[top+1]>=big*thr: top+=1
    zc=np.median(p[:,2]); f=t[t[:,:,2].mean(1)<zc]
    m2=raster(f,0,1,lo[0],lo[1],W,H); w2=center_run(m2,lo[0])
    bot=min(k,int(np.argmax(w2)))
    while bot-1>=0 and w2[bot-1]>=big*0.22: bot-=1
    # 側面の奥行き
    ms=raster(t,2,1,lo[2],lo[1],int((hi[2]-lo[2])/R)+1,H)
    depth=np.percentile([r.sum()*R for r in ms[bot:top+1]],90)
    return dict(top=float(lo[1]+top*R),chin=float(lo[1]+bot*R),width=float(big),depth=float(depth))
def body(h):
    q=head_box(h); a=np.concatenate([t.reshape(-1,3) for *_,t in h['tri']]); fl=float(a[:,1].min())
    H=q['top']-fl; hh=q['top']-q['chin']; j=h['joints']
    tor=np.concatenate([t.reshape(-1,3) for s,_,b,n,t in h['tri'] if s=='torso'])
    q.update(id=h['id'],H=H,hh=hh,ratio=H/hh,full=float(a[:,1].max())-fl,hip=(j['Thigh_L'][1]-fl)/H,
        shoulder=2*abs(j['UpperArm_L'][0]),size=(q['width']*q['depth']*hh)**(1/3),torsoW=float(np.ptp(tor[:,0])),neck=j['Neck'][1]-fl)
    q['vol']=H/q['size']
    return q
if __name__=='__main__':
    M=load(); out=[body(h) for h in M.values()]; out.sort(key=lambda r:r['ratio'])
    json.dump(out,open(W+'/measure.json','w'),indent=1)
    print('id    頭身  本体高  頭高  幅    奥行 頭3軸平均 高/頭3軸 股比  肩幅 胴幅 全高')
    for r in out: print('%-5s %.2f  %.2f  %.3f %.3f %.3f  %.3f  %.2f  %.2f  %.2f %.2f %.2f'%tuple(r[k] for k in ['id','ratio','H','hh','width','depth','size','vol','hip','shoulder','torsoW','full']))
