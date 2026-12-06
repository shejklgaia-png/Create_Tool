"""Readiness only. Never downloads weights or starts GPU inference."""
import json,shutil,subprocess
from pathlib import Path
MODELS={
 "triposr":{"repo":"https://github.com/VAST-AI-Research/TripoSR","vram_gb":6,"license":"MIT per upstream README; dependencies require review","scope":"image to 3D"},
 "trellis2":{"repo":"https://github.com/microsoft/TRELLIS.2","vram_gb":24,"license":"MIT code/model; nvdiffrast/nvdiffrec separate","scope":"shape and texture"},
 "hunyuan3d":{"repo":"https://github.com/Tencent-Hunyuan/Hunyuan3D-2.1","vram_gb":29,"shape_only_gb":10,"texture_only_gb":21,"license":"custom license requires review","scope":"shape and texture"},
 "hy-motion":{"repo":"https://github.com/Tencent-Hunyuan/HY-Motion-1.0","vram_gb":26,"lite_gb":24,"license":"custom license requires review","scope":"human motion only; SERA retarget required"},
 "mdm":{"repo":"https://github.com/GuyTevet/motion-diffusion-model","vram_gb":None,"license":"MIT code; datasets and dependencies separate","scope":"human motion only; SERA retarget required"},
}
def main():
    cmd=shutil.which("nvidia-smi")
    devices=[]
    if cmd:
        r=subprocess.run([cmd,"--query-gpu=name,memory.total,driver_version","--format=csv,noheader,nounits"],capture_output=True,text=True,timeout=20)
        if r.returncode==0:
            for row in r.stdout.splitlines():
                name,mem,driver=[s.strip() for s in row.split(",")]
                devices.append({"name":name,"vram_mib":int(mem),"driver":driver})
    torch_info={"installed":False,"cuda":False}
    try:
        import torch
        torch_info={"installed":True,"version":torch.__version__,"cuda":bool(torch.cuda.is_available()),"compiled_cuda":torch.version.cuda}
    except ImportError:pass
    mem=max([d["vram_mib"] for d in devices],default=0)
    for model in MODELS.values():
        model["hardware_candidate"]=bool(devices and torch_info["cuda"] and model["vram_gb"] is not None and mem>=model["vram_gb"]*1024)
        model["status"]="license_weights_dependencies_and_inference_unverified"
    print(json.dumps({"devices":devices,"torch":torch_info,"models":MODELS,"inference_executed":False,"quality_approved":False},indent=2))
if __name__=="__main__":main()
