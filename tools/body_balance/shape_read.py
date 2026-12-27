import struct, json, numpy as np, glob, os
W=__import__('sys').argv[1] # bodies.gd が書き出した b0〜b3.bin の置き場
def load(files=None):
    out={}
    for f in files or sorted(glob.glob(W+'/b[0-3].bin')):
        d=open(f,'rb').read(); i=0
        while i<len(d):
            n=struct.unpack_from('<I',d,i)[0]; i+=4
            h=json.loads(d[i:i+n]); i+=n
            ps=[]
            for s,st,bone,c,name in h['parts']:
                a=np.frombuffer(d,'<f4',c*3,i).reshape(-1,3,3); i+=c*12
                ps.append((s,st,bone,name,a))
            h['tri']=ps; out[h['id']]=h
    return out
