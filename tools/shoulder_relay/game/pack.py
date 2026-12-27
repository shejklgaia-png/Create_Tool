"""中継ぎを本編の形式で書き出す。 pack.py relay.bin 本編の大きさの reach.json 出力 assets/shoulder_relay/relay.bin
出力 = 見出しの長さ(uint32) + 見出しJSON{胴:{at,size,raw,face,least,most,arms:{腕:[装甲の始まり,外へ,下へ]},groups:[[部品名,点の数]]}} + 胴ごとの zlib。
点 = int16×4 (x,y,z 0.1mm / 重み 1000分の1) + uint16×2 (絵の場所 65535分の1)。座標は本編の胴の大きさに直してある"""
import gzip,json,struct,sys,zlib,numpy as np
src=open(sys.argv[1],'rb').read(); n=struct.unpack_from('<I',src)[0]; head=json.loads(src[4:4+n]); RE=json.load(open(sys.argv[2])); H={}; body=b''; tris={}
for t,(at,size) in head.items():
    kit=json.loads(gzip.decompress(src[4+n+at:4+n+at+size])); r=RE[t]; raw=b''; groups=[]
    for g in kit:
        a=np.array(g['v'],float).reshape(-1,6); p=np.round(a[:,:3]*r['k']); uv=a[:,4:]/1e5; assert abs(p).max()<32767 and uv.min()>=0 and uv.max()<=1,(t,g['mesh'],uv.min(),uv.max())
        rec=np.zeros(len(a),[('p','<i2',4),('u','<u2',2)]); rec['p'][:,:3]=p; rec['p'][:,3]=a[:,3]; rec['u']=np.round(uv*65535); raw+=rec.tobytes(); groups.append([g['mesh'],len(a)])
    z=zlib.compress(raw,9); H[t]=dict(at=len(body),size=len(z),raw=len(raw),face=r['face'],least=r['least'],most=r['most'],arms={a:v[:3] for a,v in r['arms'].items()},groups=groups); body+=z; tris[t]=len(raw)//36*2
h=json.dumps(H,separators=(',',':')).encode(); open(sys.argv[3],'wb').write(struct.pack('<I',len(h))+h+body)
print(4+len(h)+len(body),'bytes 胴',len(H),'組',sum(len(x['arms']) for x in H.values()),'三角(左右)',min(tris.values()),sorted(tris.values())[24],max(tris.values()))
