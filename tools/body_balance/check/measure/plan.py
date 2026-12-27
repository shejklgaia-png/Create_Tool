import json,sys
from pick import *
def path(b):
    side='_L' if b.endswith('_L') else '_R'; sh='Waist/Torso/Chest/Shoulder'+side; up=sh+'/UpperArm'+side; fo=up+'/Forearm'+side; ha=fo+'/Hand'+side
    if b.startswith('SPLIT_'): return (sh if 'ShoulderArmor' in b else up)+'/'+b
    return {'Shoulder':sh,'UpperArm':up,'Forearm':fo,'Hand':ha}.get(b.split('_')[0]) or {'Chest':'Waist/Torso/Chest','Neck':'Waist/Torso/Chest/Neck','Sword':'Waist/Torso/Chest/Shoulder_R/UpperArm_R/Forearm_R/Hand_R/Sword','Shield':'Waist/Torso/Chest/Shoulder_L/UpperArm_L/Forearm_L/Hand_L/Shield'}.get(b) or 'Waist/Torso/Chest/'+b
def ids(r):
    b=r['b']; o=[b,b,b,b,BOO[b],'AMB','AMB']; o[['head','torso','arms','legs','booster'].index(r['kind'])]=r['a']; return o
def when(r):
    """記録のコマ番号 → 画面の動作と、そこからのコマ数"""
    c=CLIPS[r['b'] if r['kind']!='arms' else r['a']]; i=min(r['i'],len(c)-1); name=c[i]; j=i-c.index(name)
    if name=='待機': return 'wait',30
    if name=='前進': return 'front',31+4*j
    if name=='ブースト': return 'boost',30+6*j
    if name=='ガード': return 'guard',6+5*j
    order=[x for x in dict.fromkeys(c) if x.startswith('攻撃')]; return 'strike%d'%(order.index(name)+1),3*j+1
try: BOO=json.load(open('boo.json')); CLIPS=json.load(open('clips.json'))
except FileNotFoundError: pass
