"""CPU-only TripoSR reference inference; official network, CPU isosurface extraction.
No background removal, external service, CUDA, image generation or texture bake.
Only reviewed pinned source/config and official checkpoint SHA; outputs are references.
"""
import argparse,hashlib,json,os,subprocess,sys,time,types
from pathlib import Path
REV="107cefdc244c39106fa830359024f6a2f1c78871"
WEIGHT_SHA="429e2c6b22a0923967459de24d67f05962b235f79cde6b032aa7ed2ffcd970ee"
CONFIG_SHA="74ca708ce086bf68e97709ea6b3d91f14717921c04691e84043f0eb8fcc68e62"
DINO_SHA="b87c0270b97db085fd82cf114a761fd0f62ae7914fbd407c752a2260646b689c"
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("checkout","weights","dino_config","image","output"):p.add_argument(name,type=Path)
    p.add_argument("--config-sha256",required=True);p.add_argument("--dino-sha256",required=True)
    p.add_argument("--resolution",type=int,choices=[64,96,128],default=64)
    p.add_argument("--threads",type=int,choices=[1,2,4,8],default=4)
    a=p.parse_args()
    checkout,weights,dino,image,out=[x.resolve() for x in (a.checkout,a.weights,a.dino_config,a.image,a.output)]
    if out.exists() or any(out.is_relative_to(x) for x in (checkout,weights)):raise ValueError("New output outside source required")
    git=lambda *args:subprocess.check_output(["git","-C",str(checkout),*args],text=True,timeout=20).strip()
    if git("rev-parse","HEAD")!=REV or git("status","--porcelain"):raise ValueError("Clean pinned checkout required")
    config=weights/"config.yaml";ckpt=weights/"model.ckpt"
    files=[config,ckpt,dino,image];before={str(x):sha(x) for x in files}
    if a.config_sha256!=CONFIG_SHA or a.dino_sha256!=DINO_SHA or before[str(config)]!=CONFIG_SHA or before[str(dino)]!=DINO_SHA or before[str(ckpt)]!=WEIGHT_SHA:raise ValueError("Reviewed model/config SHA mismatch")
    os.environ.update(CUDA_VISIBLE_DEVICES="",HF_HUB_OFFLINE="1",TRANSFORMERS_OFFLINE="1",HF_DATASETS_OFFLINE="1",PYTHONDONTWRITEBYTECODE="1")
    sys.dont_write_bytecode=True
    import torch,numpy as np,trimesh
    from PIL import Image
    from omegaconf import OmegaConf
    from skimage.measure import marching_cubes
    if torch.version.cuda is not None or torch.cuda.is_available():raise RuntimeError("CPU-only PyTorch build required")
    torch.set_num_threads(a.threads);torch.set_num_interop_threads(1)
    sys.path.insert(0,str(checkout))
    # The upstream utility imports rembg even for already prepared RGB input.
    # Fail closed for background removal; no ONNX model or remote downloads.
    unused=types.ModuleType("rembg")
    def disabled(*args,**kwargs):raise RuntimeError("Background removal disabled; supply prepared RGB")
    unused.remove=disabled;unused.new_session=disabled;sys.modules["rembg"]=unused
    # CPU implementation of the single interface used by upstream MarchingCubeHelper.
    # torchmcubes gives z,y,x; scikit-image gives array-axis order x,y,z.
    mc=types.ModuleType("torchmcubes")
    def cpu_mc(level,iso):
        arr=level.detach().cpu().numpy()
        if arr.ndim!=3 or not np.isfinite(arr).all() or not arr.min()<iso<arr.max():raise ValueError("Invalid/empty isosurface")
        v,f,_,_=marching_cubes(arr,level=iso,allow_degenerate=False,gradient_direction="ascent")
        return torch.from_numpy(v[:,::-1].copy()).float(),torch.from_numpy(f.copy()).long()
    mc.marching_cubes=cpu_mc;sys.modules["torchmcubes"]=mc
    # Verify axis conversion on an asymmetric volume, not a symmetric sphere.
    grid=np.indices((16,16,16),dtype=np.float32)
    field=1-((grid[0]-4)/2)**2-((grid[1]-7)/3)**2-((grid[2]-10)/4)**2
    vs,fs=cpu_mc(torch.from_numpy(field),0.)
    center=(vs.min(0).values+vs.max(0).values)/2
    if not torch.allclose(center,torch.tensor([10.,7.,4.]),atol=.01):raise RuntimeError("CPU isosurface axes incorrect")
    orientation_probe=trimesh.Trimesh(vertices=vs[:,[2,1,0]].numpy(),faces=fs.numpy(),process=False)
    if not orientation_probe.is_volume:raise RuntimeError("CPU isosurface winding must enclose positive volume")
    from tsr.system import TSR
    from tsr.models.tokenizers import image as image_module
    def local_config(repo_id,filename,**kwargs):
        if repo_id!="facebook/dino-vitb16" or filename!="config.json":raise RuntimeError("Remote model lookup blocked")
        return str(dino)
    image_module.hf_hub_download=local_config
    cfg=OmegaConf.load(config);OmegaConf.resolve(cfg)
    expected={"image_tokenizer_cls":"tsr.models.tokenizers.image.DINOSingleImageTokenizer","tokenizer_cls":"tsr.models.tokenizers.triplane.Triplane1DTokenizer","backbone_cls":"tsr.models.transformer.transformer_1d.Transformer1D","post_processor_cls":"tsr.models.network_utils.TriplaneUpsampleNetwork","decoder_cls":"tsr.models.network_utils.NeRFMLP","renderer_cls":"tsr.models.nerf_renderer.TriplaneNeRFRenderer"}
    if any(cfg[k]!=v for k,v in expected.items()):raise ValueError("Unexpected class config")
    start=time.monotonic()
    print("Initializing reviewed CPU model",flush=True)
    model=TSR(cfg)
    state=torch.load(ckpt,map_location="cpu",weights_only=True,mmap=True)
    model.load_state_dict(state,strict=True);del state
    model.eval();model.renderer.set_chunk_size(4096)
    with Image.open(image) as im:
        if im.mode!="RGB":raise ValueError("Supply prepared RGB on gray background")
        if im.width*im.height>4096**2:raise ValueError("Input too large")
        rgb=np.array(im)
    print("CPU model forward",flush=True)
    with torch.inference_mode():
        codes=model([rgb],device="cpu")
        if not torch.isfinite(codes).all():raise RuntimeError("Nonfinite codes")
        print("CPU surface extraction",flush=True)
        meshes=model.extract_mesh(codes,True,resolution=a.resolution)
    m=meshes[0]
    if not len(m.vertices) or not len(m.faces) or not np.isfinite(m.vertices).all():raise RuntimeError("Empty/invalid mesh")
    if not m.is_volume:raise RuntimeError("CPU reference is not a consistently oriented positive volume; no candidate published")
    if any(sha(Path(k))!=v for k,v in before.items()):raise RuntimeError("Source changed")
    out.mkdir(parents=True,exist_ok=False)
    candidate=out/"reference.glb";m.export(candidate)
    loaded=trimesh.load(candidate,force="scene")
    if len(loaded.geometry)!=1 or not next(iter(loaded.geometry.values())).is_volume:raise RuntimeError("GLB roundtrip invalid volume")
    d={"engine":"TripoSR CPU with scikit-image isosurface adapter","revision":REV,"device":"cpu","torch":torch.__version__,"inputs_sha256":before,"seconds":time.monotonic()-start,"grid_resolution":a.resolution,"vertices":len(m.vertices),"triangles":len(m.faces),"watertight":bool(m.is_watertight),"winding_consistent":bool(m.is_winding_consistent),"signed_volume":float(m.volume),"positive_volume_verified":bool(m.is_volume),"candidate_sha256":sha(candidate),"quality_approved":False,"status":"triangle_reference_pending_visual","limits":["Official weights and network, adapted surface extraction; not stock torchmcubes","Prepared RGB only; no segmentation, texture bake, quad authoring, native visual approval","Offline flags are not a network sandbox"]}
    (out/"receipt.json").write_text(json.dumps(d,indent=2,allow_nan=False));print(json.dumps(d),flush=True)
if __name__=="__main__":main()
