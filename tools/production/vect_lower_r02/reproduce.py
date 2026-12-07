import json,copy,sys,hashlib
from pathlib import Path
import numpy as np,trimesh
base=json.loads(Path(sys.argv[1]).read_text());d=copy.deepcopy(base);d['name']='VECT / lower armor R02';d['quad_authoring']['asset_id']='VECT_LOWER_R02';d['design_intent']={'reference':'New original lightweight standard leg; AXIS R01 pivot and mechanism basis','common_connector':'Exact inherited WAIST_socket_R02 mesh, unchanged','limits':['concept candidate; ankle, knee and hip fit and motion not approved','local mesh construction and software diagnostic, not native Modesta build or Godot parity']}
d['materials']['armor']['rgb']=[.79,.83,.85];d['materials']['gray']['rgb']=[.29,.34,.38];d['materials']['frame']['rgb']=[.075,.09,.11];d['materials']['steel']['rgb']=[.43,.49,.52];d['materials']['light']['rgb']=[.04,.70,.83]
old={p['name']:p for p in base['parts']};keep=['Root','Waist','WAIST_socket_R02','PelvisLoadFrame','PelvisCentralKeel']
for s in ['R','L']:
 keep += [n+'_'+s for n in ['Thigh','KneeLink','LowerLeg','Foot','HipPin','ThighFrame','KneeUpperAxle','KneeUpperHub','KneeLinkBody','KneeLowerAxle','KneeLowerHub','ShinFrame','AnkleAxle','AnkleYoke','FootOutsole']]
d['parts']=[copy.deepcopy(p) for p in base['parts'] if p['name'] in keep]
for p in d['parts']:
 if p['name'].startswith(('KneeUpperHub','KneeLowerHub')):p['material']='steel'
 if p['name'].startswith('AnkleYoke'):p['material']='gray'
def section(z,w,yf,yb,cx=0,b=.022):
 b=min(b,w*.46,(yb-yf)*.25)
 return [[cx-w+b,yf,z],[cx+w-b,yf,z],[cx+w,yf+b,z],[cx+w,yb-b,z],[cx+w-b,yb,z],[cx-w+b,yb,z],[cx-w,yb-b,z],[cx-w,yf+b,z]]
def loft(name,parent,mat,rings,mirror=False):
 v=np.array(sum(rings,[]),float);n=8;N=len(rings);f=[]
 for j in range(N-1):
  for i in range(n):f.append([j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i])
 for j in [0,N-1]:
  c=len(v);v=np.vstack([v,v[j*n:j*n+n].mean(0)])
  for i in range(0,n,2):f.append([c,j*n+i,j*n+(i+1)%n,j*n+(i+2)%n])
 if mirror:v[:,0]*=-1
 edges={}
 for fi,face in enumerate(f):
  for a,b in zip(face,face[1:]+face[:1]):edges.setdefault(tuple(sorted((a,b))),[]).append((fi,a,b))
 assert all(len(x)==2 for x in edges.values());adj=[[] for _ in f]
 for e in edges.values():
  (a,x,y),(b,u,w)=e;adj[a].append((b,x==u));adj[b].append((a,x==u))
 flips={0:False};todo=[0]
 while todo:
  i=todo.pop()
  for j,same in adj[i]:
   flip=flips[i]^same
   if j not in flips:flips[j]=flip;todo.append(j)
   else:assert flips[j]==flip
 f=[list(reversed(face)) if flips[i] else face for i,face in enumerate(f)]
 tri=lambda F:np.array([[q[0],q[1],q[2]] for q in F]+[[q[0],q[2],q[3]] for q in F])
 m=trimesh.Trimesh(v,tri(f),process=False)
 if m.volume<0:f=[list(reversed(q)) for q in f]
 d['parts'].append({'name':name,'shape':'mesh','parent':parent,'location':[0,0,0],'material':mat,'vertices':v.round(6).tolist(),'faces':f})
loft('WaistCollar','Waist','armor',[section(-.085,.145,-.106,.087,b=.034),section(-.055,.172,-.111,.105,b=.042),section(-.028,.152,-.092,.092,b=.036)])
loft('WaistNose','Waist','armor',[section(-.152,.034,-.153,-.105,b=.009),section(-.098,.057,-.157,-.094,b=.016),section(-.075,.069,-.139,-.092,b=.017)])
loft('WaistBack','Waist','gray',[section(-.115,.104,.084,.137,b=.014),section(-.057,.127,.085,.137,b=.025),section(-.039,.105,.077,.118,b=.016)])
for side in ['R','L']:
 m=side=='L'; suf='_'+side
 def add(name,parent,mat,rs):loft(name+suf,parent+suf,mat,rs,m)
 add('ThighBlade','Thigh','armor',[section(-.193,.048,-.077,.032,cx=.006,b=.013),section(-.164,.077,-.111,.044,cx=.011,b=.022),section(-.070,.091,-.105,.044,cx=.014,b=.030),section(-.027,.070,-.071,.035,cx=.006,b=.018)])
 add('ThighRear','Thigh','gray',[section(-.18,.060,.034,.086,b=.016),section(-.065,.071,.034,.095,b=.018),section(-.040,.052,.035,.072,b=.015)])
 add('KneeGuard','KneeLink','armor',[section(-.054,.050,-.100,-.032,b=.013),section(-.024,.064,-.117,-.037,b=.017),section(.025,.058,-.097,-.032,b=.018)])
 add('ShinKeel','LowerLeg','armor',[section(-.377,.056,-.072,.054,cx=.002,b=.018),section(-.320,.077,-.101,.076,cx=.017,b=.026),section(-.155,.097,-.119,.088,cx=.016,b=.037),section(-.091,.089,-.107,.070,cx=.010,b=.028),section(-.051,.065,-.062,.052,cx=.004,b=.018)])
 add('CalfRear','LowerLeg','gray',[section(-.315,.062,.068,.115,cx=.008,b=.016),section(-.126,.074,.070,.122,cx=.009,b=.018),section(-.091,.060,.064,.099,cx=.005,b=.015)])
 add('ShinSignal','LowerLeg','light',[section(-.255,.006,-.115,-.108,cx=.022,b=.002),section(-.181,.008,-.122,-.113,cx=.035,b=.002)])
 add('FootShell','Foot','armor',[section(-.218,.100,-.234,.124,b=.024),section(-.185,.103,-.232,.123,b=.027),section(-.146,.084,-.198,.102,b=.025),section(-.106,.066,-.066,.073,b=.019)])
 add('ToeGuard','Foot','gray',[section(-.215,.087,-.244,-.180,b=.014),section(-.186,.086,-.241,-.181,b=.015),section(-.169,.071,-.213,-.180,b=.011)])
 add('HeelShield','Foot','armor',[section(-.212,.074,.067,.135,b=.017),section(-.147,.078,.061,.132,b=.018),section(-.113,.060,.052,.102,b=.014)])
 add('AnkleCuff','Foot','armor',[section(-.106,.059,-.051,.056,b=.015),section(-.080,.069,-.057,.062,b=.018),section(-.052,.057,-.042,.047,b=.012)])
assert next(p for p in d['parts'] if p['name']=='WAIST_socket_R02')==old['WAIST_socket_R02']
digest=hashlib.sha256(json.dumps(d,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
assert digest=='79c7aec5c4d02315f8081049a33ddd7cde263cbece45a4bf030dafb38125b71b',digest
Path(sys.argv[2]).write_text(json.dumps(d,ensure_ascii=False,indent=2))
print('VECT_R02_CANONICAL_SHA256',digest)
