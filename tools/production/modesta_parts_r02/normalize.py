"""Raw TripoSR native x-depth, y-width, z-up -> glTF x-width, y-up, z-depth.
Preserve original bytes; normalized candidate remains an unapproved triangle reference.
"""
import hashlib,json,sys
from pathlib import Path
import numpy as np,trimesh
src,out=map(Path,sys.argv[1:])
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
before=sha(src)
out.mkdir(parents=True,exist_ok=False)
scene=trimesh.load(src,force="scene")
assert len(scene.geometry)==1
m=scene.to_mesh()
assert m.is_volume
T=np.array([[0,1,0,0],[0,0,1,0],[1,0,0,0],[0,0,0,1]],dtype=float)
assert np.isclose(np.linalg.det(T[:3,:3]),1)
old_ext=m.extents.copy()
m.apply_transform(T)
assert m.is_volume and np.allclose(m.extents,old_ext[[1,2,0]])
p=out/"reference_yup.glb"
m.export(p)
r=trimesh.load(p,force="scene").to_mesh()
assert r.is_volume and len(r.faces)==len(m.faces)
assert sha(src)==before
(out/"receipt.json").write_text(json.dumps({"raw_sha256":before,"normalized_sha256":sha(p),"transform":T.tolist(),"raw_extents":old_ext.tolist(),"normalized_extents":r.extents.tolist(),"vertices":len(r.vertices),"triangles":len(r.faces),"quality_approved":False,"coordinate_basis":"R01 observed source axes; front alignment still needs visual confirmation"},indent=2))
