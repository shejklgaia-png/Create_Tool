"""Offline FreeMoCap filter candidate, not camera capture or SERA retargeting."""
import argparse,hashlib,importlib.util,json,math,sys,subprocess
from pathlib import Path
import numpy as np
REV="18901a2f4a1007aee25184de8ba37e7c535356b3"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load(name,p):
    spec=importlib.util.spec_from_file_location(name,p)
    m=importlib.util.module_from_spec(spec);sys.modules[name]=m;spec.loader.exec_module(m);return m
def run(checkout,source,manifest,out):
    checkout,source,manifest,out=map(lambda p:Path(p).resolve(),(checkout,source,manifest,out))
    git=lambda *a:subprocess.check_output(["git","-C",str(checkout),*a],text=True,timeout=20).strip()
    if git("rev-parse","HEAD")!=REV or git("status","--porcelain"):raise ValueError("Reviewed clean pinned checkout required")
    if out.exists():raise ValueError("New output required")
    root=checkout/"freemocap/core/tasks/mocap/realtime_filtering"
    paths=[source,manifest,root/"one_euro_filter.py",root/"realtime_point_gate.py"]
    before={str(p):sha(p) for p in paths}
    plan=json.loads(manifest.read_text())
    if plan.get("format")!="SERA_MOCAP_REFERENCE_V1" or plan.get("unit")!="mm":raise ValueError("Explicit mm-space reference manifest required")
    names=plan["landmark_names"]
    if not names or len(names)>256 or len(set(names))!=len(names) or not all(isinstance(n,str) and n for n in names):raise ValueError("Unique named landmarks required")
    fps=float(plan["fps"])
    if not math.isfinite(fps) or not 1<=fps<=240:raise ValueError("Invalid FPS")
    a=np.load(source,allow_pickle=False)
    if a.dtype.kind not in "fiu" or a.ndim!=3 or a.shape[1:]!=(len(names),3) or not 2<=len(a)<=20000 or not np.isfinite(a).all():raise ValueError("Finite [frame,landmark,xyz] data required; missing samples need separate review")
    a=a.astype(np.float64)
    if np.max(np.abs(a))>1e6:raise ValueError("Coordinates out of range")
    filt=load("sera_reviewed_one_euro",paths[2]);gate=load("sera_reviewed_point_gate",paths[3])
    cutoff=float(plan.get("min_cutoff_hz",1));beta=float(plan.get("beta_per_mm",.01));velocity=float(plan.get("max_velocity_mm_s",50000));streak=int(plan.get("max_rejected_streak",5))
    if not all(math.isfinite(x) for x in (cutoff,beta,velocity)) or not 0<cutoff<=60 or not 0<=beta<=.1 or not 0<velocity<=100000 or not 1<=streak<=20:raise ValueError("Filter settings out of range")
    g=gate.RealtimePointGate(max_velocity_mm_per_s=velocity,max_rejected_streak=streak)
    filters=[filt.OneEuroFilter3D(t0=0,x0=a[0,j],min_cutoff=cutoff,beta=beta) for j in range(len(names))]
    b=a.copy();held=np.zeros(a.shape[:2],bool);reacquired=np.zeros_like(held);run_lengths=np.zeros(len(names),int)
    for i,frame in enumerate(a):
        result=g.gate(t=i/fps,points=dict(zip(names,frame)))
        if not i:continue
        for j,n in enumerate(names):
            held[i,j]=n in result.held_names
            if held[i,j]:run_lengths[j]+=1
            else:
                reacquired[i,j]=run_lengths[j]>=streak
                run_lengths[j]=0
            b[i,j]=filters[j](t=i/fps,x=result.positions[n])
    if not np.isfinite(b).all() or any(sha(Path(p))!=h for p,h in before.items()):raise RuntimeError("Invalid output or changed input")
    def stats(x):
        speed=np.linalg.norm(np.diff(x,axis=0),axis=2)*fps
        return {"speed_p95_mm_s":float(np.percentile(speed,95)),"speed_max_mm_s":float(speed.max())}
    out.mkdir(parents=True,exist_ok=False)
    np.save(out/"filtered.npy",b,allow_pickle=False);np.save(out/"held.npy",held,allow_pickle=False);np.save(out/"reacquired.npy",reacquired,allow_pickle=False)
    report={"engine":"FreeMoCap One Euro and point gate","revision":REV,"frames":len(a),"landmarks":names,"fps":fps,"unit":"mm","coordinate_system":plan["coordinate_system"],"inputs_sha256":before,"held_samples":int(held.sum()),"reacquired_after_timeout":int(reacquired.sum()),"before":stats(a),"after":stats(b),"max_displacement_mm":float(np.linalg.norm(b-a,axis=2).max()),"outputs":{p.name:sha(p) for p in out.glob("*.npy")},"quality_approved":False,"status":"reference_pending_review","limits":["Human reference points only; no bone rotations or mechanical rig changes","No capture, triangulation, automatic gap fill, contact, limb-length or hinge certification","Velocity gate can accept after staleness timeout; held/reacquired samples require review"]}
    (out/"receipt.json").write_text(json.dumps(report,indent=2,allow_nan=False));return report
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("checkout","source","manifest","output"):p.add_argument(n,type=Path)
    a=p.parse_args();print(json.dumps(run(a.checkout,a.source,a.manifest,a.output)))
