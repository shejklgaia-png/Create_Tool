"""3DOM adaptive CGAL remesh, triangle reference only. Never replaces quad originals."""
import argparse, json,math,subprocess
from pathlib import Path
import numpy as np
from instant_meshes_candidate import sha,load_obj,compare,topology,triangle_mesh

def run(exe,source,out,expected,tolerance,edge_min,edge_max,iterations):
    exe,source,out=map(lambda p:Path(p).resolve(),(exe,source,out))
    if sha(exe)!=expected.lower():raise ValueError("Reviewed executable hash mismatch")
    if source.suffix.lower()!=".obj" or out.exists():raise ValueError("Geometry OBJ and new output required")
    if not all(math.isfinite(x) for x in (tolerance,edge_min,edge_max)) or not 0<tolerance<=.1 or not 0<edge_min<=edge_max<=.5 or not 1<=iterations<=10:raise ValueError("Invalid relative settings")
    before=sha(source);v,f=load_obj(source)
    if len(v)>100000 or len(f)>100000 or any(len(row)!=3 for row in f):raise ValueError("Bounded triangulated input required")
    t=topology(v,f);m=triangle_mesh(v,f)
    if t["nonmanifold_edges"] or not t["boundary_is_loops"] or t["used_vertices"]!=len(v) or not m.is_winding_consistent:raise ValueError("Input geometry needs review")
    scale=float(np.linalg.norm(np.ptp(v,axis=0)))
    if not math.isfinite(scale) or scale<=0:raise ValueError("Invalid extent")
    if edge_min<.005:raise ValueError("Minimum relative edge length 0.005")
    out.mkdir(parents=True,exist_ok=False)
    clean=out/"geometry_input.obj";candidate=out/"candidate.obj"
    with clean.open("x") as stream:
        for p in v:stream.write("v %.17g %.17g %.17g\n"%tuple(p))
        for row in f:stream.write("f "+" ".join(str(i+1) for i in row)+"\n")
    clean_before=sha(clean)
    with (out/"solver.log").open("x") as log:
        subprocess.run([str(exe),str(clean),str(candidate),str(tolerance*scale),str(edge_min*scale),str(edge_max*scale),str(iterations)],cwd=out,stdout=log,stderr=subprocess.STDOUT,timeout=180,check=True)
    if sha(source)!=before or sha(clean)!=clean_before:raise RuntimeError("Input changed")
    w,g=load_obj(candidate)
    if len(w)>150000 or len(g)>150000 or any(len(row)!=3 for row in g):raise ValueError("Unexpected output; quarantine")
    d=compare(clean,candidate)
    ok=all(d["checks"][k] for k in ("topology_indicators_match","same_closed_or_open","sampled_distance_within_provisional_1pct"))
    d.update(engine="3DOM CGAL adaptive remesh",source_sha256=before,candidate_sha256=sha(candidate),executable_sha256=expected.lower(),
        relative_settings={"tolerance":tolerance,"edge_min":edge_min,"edge_max":edge_max,"iterations":iterations},
        triangle_reference_status="numeric_reference_pending_visual" if ok else "rejected_numeric",
        draw_triangle_reduction=len(g)<len(f),status="triangle_reference_only_not_quad_source",quality_approved=False)
    d["limits"].extend(["3DOM remesh stage only; no PartUV, baking or full optimization pipeline","No sharp-feature preservation guarantee; triangulated candidates cannot replace SERA quad originals"])
    (out/"receipt.json").write_text(json.dumps(d,indent=2,allow_nan=False));return d
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("exe","source","output"):p.add_argument(n,type=Path)
    p.add_argument("--exe-sha256",required=True);p.add_argument("--tolerance",type=float,default=.001)
    p.add_argument("--edge-min",type=float,default=.05);p.add_argument("--edge-max",type=float,default=.2);p.add_argument("--iterations",type=int,default=2)
    a=p.parse_args();print(json.dumps(run(a.exe,a.source,a.output,a.exe_sha256,a.tolerance,a.edge_min,a.edge_max,a.iterations)))
