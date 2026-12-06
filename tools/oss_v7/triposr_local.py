"""Run a separately reviewed, local TripoSR installation; no download or remote runner.
Candidate output only. Requires an explicit execution flag and reviewed local assets.
"""
import argparse,hashlib,json,os,subprocess,sys
from pathlib import Path

REV="107cefdc244c39106fa830359024f6a2f1c78871"
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def command(argv,**kw):
    return subprocess.run(argv,check=True,capture_output=True,text=True,timeout=30,**kw).stdout.strip()
def probe(python,device):
    code="import torch,json; n="+str(device)+"; ok=torch.cuda.is_available() and n<torch.cuda.device_count(); print(json.dumps({'torch':torch.__version__,'cuda':bool(ok),'vram_bytes':torch.cuda.get_device_properties(n).total_memory if ok else 0,'free_bytes':torch.cuda.mem_get_info(n)[0] if ok else 0}))"
    return json.loads(command([str(python),"-c",code]))
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("python",type=Path,help="Reviewed dedicated Python executable")
    p.add_argument("--device",type=int,default=0)
    p.add_argument("--run",action="store_true")
    p.add_argument("--checkout",type=Path);p.add_argument("--weights",type=Path)
    p.add_argument("--weight-sha256");p.add_argument("--config-sha256")
    p.add_argument("--image",type=Path);p.add_argument("--output",type=Path)
    p.add_argument("--acknowledge-reviewed-license-and-dependencies",action="store_true")
    a=p.parse_args()
    if a.device<0:raise ValueError("Nonnegative device required")
    python=a.python.absolute()
    hw=probe(python,a.device)
    print(json.dumps({"hardware":hw,"upstream_revision":REV,"inference_executed":False}),flush=True)
    if not a.run:return
    if not a.acknowledge_reviewed_license_and_dependencies or not all((a.checkout,a.weights,a.image,a.output,a.weight_sha256,a.config_sha256)):
        raise ValueError("Execution requires local reviewed checkout, weights/config hashes, source image, new output and license acknowledgment")
    if not hw["cuda"] or hw["free_bytes"]<6*1024**3:
        raise RuntimeError("CUDA device with at least 6 GiB free required; no silent CPU fallback")
    checkout,weights,image,out=map(lambda x:x.resolve(),(a.checkout,a.weights,a.image,a.output))
    if command(["git","-C",str(checkout),"rev-parse","HEAD"])!=REV or command(["git","-C",str(checkout),"status","--porcelain"]):
        raise ValueError("Use clean pinned reviewed checkout")
    sources=[image,weights/"config.yaml",weights/"model.ckpt"]
    if any(not x.is_file() for x in sources):raise ValueError("Missing local source or weights")
    original={str(x):sha(x) for x in sources}
    if original[str(sources[1])]!=a.config_sha256.lower() or original[str(sources[2])]!=a.weight_sha256.lower():
        raise ValueError("Local reviewed weight/config hash mismatch")
    if out.exists() or out.is_relative_to(checkout) or out.is_relative_to(weights):
        raise ValueError("Use a new output directory outside code and weights")
    out.mkdir(parents=True,exist_ok=False);(out/"0").mkdir()
    env=os.environ.copy();env.update(HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_DATASETS_OFFLINE="1")
    argv=[str(python),str(checkout/"run.py"),str(image),"--device",f"cuda:{a.device}",
          "--pretrained-model-name-or-path",str(weights),"--no-remove-bg","--model-save-format","glb",
          "--output-dir",str(out),"--chunk-size","8192","--mc-resolution","256"]
    with (out/"inference.log").open("x",encoding="utf-8") as log:
        subprocess.run(argv,cwd=checkout,env=env,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1800)
    candidate=out/"0"/"mesh.glb"
    if not candidate.is_file() or candidate.stat().st_size<20:raise RuntimeError("Missing candidate")
    with candidate.open("rb") as stream:
        if stream.read(4)!=b"glTF":raise RuntimeError("Invalid GLB magic")
    if original!={str(x):sha(x) for x in sources}:raise RuntimeError("Input changed; quarantine result")
    receipt={"engine":"TripoSR","revision":REV,"hardware":hw,"input_sha256":original,
             "candidate_sha256":sha(candidate),"inference_executed":True,"quality_approved":False,
             "status":"candidate_pending_validation","limits":["No texture baking, vertex color output only","GLB structure, source quads, retopology, visual and native approval separate","Offline environment flags are not a network sandbox"]}
    (out/"receipt.json").write_text(json.dumps(receipt,indent=2),encoding="utf-8")
    print(json.dumps(receipt),flush=True)
if __name__=="__main__":main()
