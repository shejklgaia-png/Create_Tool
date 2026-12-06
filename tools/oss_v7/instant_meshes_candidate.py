"""Instant Meshes offline candidate adapter for a reviewed executable.
Geometry-only OBJ inputs; no UV/rig/material transfer or automatic approval.
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import subprocess
import numpy as np
import trimesh

def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def load_obj(path):
    vertices=[];faces=[]
    for line in path.read_text(encoding="utf-8").splitlines():
        a=line.split("#",1)[0].split()
        if not a:continue
        if a[0]=="v":
            if len(a)!=4:raise ValueError("Only xyz vertices supported")
            vertices.append([float(x) for x in a[1:]])
        elif a[0]=="f":
            if len(a) not in (4,5):raise ValueError("Only triangles/quads supported")
            row=[]
            for token in a[1:]:
                i=int(token.split("/")[0])
                if not i:raise ValueError("Invalid OBJ index")
                row.append(i-1 if i>0 else len(vertices)+i)
            if len(set(row))!=len(row):raise ValueError("Repeated face corner")
            faces.append(row)
    v=np.asarray(vertices,dtype=np.float64)
    if v.ndim!=2 or v.shape[1]!=3 or not len(faces) or not np.isfinite(v).all():
        raise ValueError("Invalid mesh geometry")
    if any(i<0 or i>=len(v) for f in faces for i in f):raise ValueError("Invalid face index")
    return v,faces

def topology(v,f):
    edges=Counter();adj=defaultdict(set);used=set()
    for row in f:
        used.update(row)
        for a,b in zip(row,row[1:]+row[:1]):
            e=tuple(sorted((a,b)));edges[e]+=1;adj[a].add(b);adj[b].add(a)
    def components(nodes,graph):
        unseen=set(nodes);n=0
        while unseen:
            n+=1;todo=[unseen.pop()]
            while todo:
                for j in graph[todo.pop()]:
                    if j in unseen:unseen.remove(j);todo.append(j)
        return n
    bd=defaultdict(set)
    for (a,b),count in edges.items():
        if count==1:bd[a].add(b);bd[b].add(a)
    counts=Counter(len(row) for row in f)
    return {"vertices":len(v),"used_vertices":len(used),"faces":len(f),
            "face_arity_counts":dict(sorted(counts.items())),"quad_ratio":counts[4]/len(f),
            "components":components(used,adj),"euler":len(used)-len(edges)+len(f),
            "boundary_edges":sum(n==1 for n in edges.values()),
            "boundary_components":components(bd,bd),
            "boundary_is_loops":all(len(n)==2 for n in bd.values()),
            "nonmanifold_edges":sum(n>2 for n in edges.values())}

def triangle_mesh(v,f):
    # Fixed diagonal 0-2 for quad measurement; concave/nonplanar quads need review.
    triangles=[tri for row in f for tri in ([row] if len(row)==3 else [[row[0],row[1],row[2]],[row[0],row[2],row[3]]])]
    mesh=trimesh.Trimesh(vertices=v,faces=triangles,process=False)
    if not np.isfinite(mesh.area_faces).all() or np.any(mesh.area_faces<=1e-15):
        raise ValueError("Degenerate triangulated face")
    return mesh

def directed(a,b,scale):
    tri=a.triangles
    points=np.concatenate([a.vertices,tri.mean(axis=1),(tri[:,0]+tri[:,1])/2,
                           (tri[:,1]+tri[:,2])/2,(tri[:,2]+tri[:,0])/2],axis=0)
    distances=[]
    for i in range(0,len(points),256):
        _,d,_=trimesh.proximity.closest_point(b,points[i:i+256]);distances.extend(d/scale)
    d=np.asarray(distances)
    if not np.isfinite(d).all():raise ValueError("Nonfinite surface distance")
    return {"samples":len(d),"rms":float(np.sqrt(np.mean(d*d))),"p95":float(np.percentile(d,95)),"max":float(d.max())}

def compare(source,candidate):
    v,f=load_obj(source);w,g=load_obj(candidate)
    a,b=topology(v,f),topology(w,g);am,bm=triangle_mesh(v,f),triangle_mesh(w,g)
    scale=float(np.linalg.norm(np.ptp(v,axis=0)))
    if scale<=0:raise ValueError("Zero extent")
    forward=directed(am,bm,scale);reverse=directed(bm,am,scale)
    checks={"all_quads":b["quad_ratio"]==1,
            "topology_indicators_match":a["components"]==b["components"] and a["euler"]==b["euler"] and a["boundary_components"]==b["boundary_components"] and a["boundary_is_loops"] and b["boundary_is_loops"] and a["nonmanifold_edges"]==b["nonmanifold_edges"]==0,
            "same_closed_or_open":(a["boundary_edges"]==0)==(b["boundary_edges"]==0),
            "sampled_distance_within_provisional_1pct":max(forward["max"],reverse["max"])<=.01}
    return {"source":a,"candidate":b,"source_to_candidate":forward,"candidate_to_source":reverse,
            "distance_unit":"fraction of source bbox diagonal","checks":checks,
            "status":"numeric_candidate_pending_visual" if all(checks.values()) else "rejected_numeric",
            "quality_approved":False,"limits":["Sampled distance, not exact Hausdorff distance",
            "Topology indicators do not prove topological equivalence; nonmanifold vertices and self-intersections not certified",
            "Geometry only, no material/UV/rig or native visual approval"]}

def run(exe,source,out,target,exe_sha):
    exe,source,out=map(lambda p:Path(p).resolve(),(exe,source,out))
    if not 4<=target<=250000 or source.suffix.lower()!=".obj":raise ValueError("Invalid target/input")
    if sha(exe)!=exe_sha.lower():raise ValueError("Reviewed executable hash mismatch")
    # Disallow foreign material file lookups; only geometry is sent to the solver.
    before=sha(source);v,f=load_obj(source);out.mkdir(parents=True,exist_ok=False)
    clean=out/"geometry_input.obj"
    with clean.open("x") as stream:
        for x,y,z in v:stream.write(f"v {x:.17g} {y:.17g} {z:.17g}\n")
        for row in f:stream.write("f "+" ".join(str(i+1) for i in row)+"\n")
    clean_hash=sha(clean)
    candidate=out/"candidate.obj"
    args=[str(exe),"-d","-t","2","-r","4","-p","4","-f",str(target),"-o",str(candidate),str(clean)]
    with (out/"solver.log").open("x") as log:
        subprocess.run(args,cwd=out,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=180)
    if before!=sha(source) or clean_hash!=sha(clean):raise RuntimeError("Source changed; quarantine")
    result=compare(clean,candidate)
    result.update({"engine":"Instant Meshes","executable_sha256":exe_sha.lower(),"source_sha256":before,
                   "geometry_sha256":sha(clean),"candidate_sha256":sha(candidate),"target_faces":target})
    (out/"receipt.json").write_text(json.dumps(result,indent=2),encoding="utf-8")
    return result

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="command",required=True)
    q=sub.add_parser("run");q.add_argument("exe",type=Path);q.add_argument("source",type=Path);q.add_argument("output",type=Path);q.add_argument("--target",type=int,required=True);q.add_argument("--exe-sha256",required=True)
    c=sub.add_parser("compare");c.add_argument("source",type=Path);c.add_argument("candidate",type=Path)
    a=p.parse_args()
    print(json.dumps(run(a.exe,a.source,a.output,a.target,a.exe_sha256) if a.command=="run" else compare(a.source,a.candidate)))
