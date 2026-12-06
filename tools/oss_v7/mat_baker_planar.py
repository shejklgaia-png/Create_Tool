"""Blender production-only adapter for a reviewed Mat-Baker installation.
Run on a reviewed .blend material or explicitly request a synthetic diagnostic.
No writes to source blend; procedural emission baking is not a replacement for SERA authored UV.
"""
import argparse, hashlib, importlib.util, json, sys
from pathlib import Path
import bpy
import numpy as np

def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--addon",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--material")
    p.add_argument("--synthetic",action="store_true")
    p.add_argument("--size",type=int,default=1024,choices=[128,256,512,1024])
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if bool(a.material)==a.synthetic:raise ValueError("Choose reviewed source material or synthetic diagnostic")
    addon=a.addon.resolve();out=a.output.resolve()
    if out.exists():raise ValueError("New output required")
    spec=importlib.util.spec_from_file_location("mat_baker",addon)
    mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
    source=Path(bpy.data.filepath).resolve() if bpy.data.filepath else None
    if not a.synthetic and (source is None or not source.is_file()):raise ValueError("Reviewed source blend required")
    before=sha(source) if source else None
    if a.synthetic:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        mat=bpy.data.materials.new("diagnostic");mat.use_nodes=True
        nt=mat.node_tree;pr=nt.nodes.get("Principled BSDF")
        tex=nt.nodes.new("ShaderNodeTexChecker");tex.inputs["Scale"].default_value=4
        tex.inputs["Color1"].default_value=(.2,.2,.2,1)
        tex.inputs["Color2"].default_value=(.8,.8,.8,1)
        uv=nt.nodes.new("ShaderNodeTexCoord");nt.links.new(uv.outputs["UV"],tex.inputs["Vector"])
        nt.links.new(tex.outputs["Color"],pr.inputs["Roughness"])
        pr.inputs["Metallic"].default_value=.6
    else:
        mat=bpy.data.materials.get(a.material)
        if not mat or not mat.use_nodes:raise ValueError("Missing node material")
    copy=mat.copy();nt=copy.node_tree
    output=mod.get_output_node(nt);pr=mod.find_principled(nt,output)
    if output is None or pr is None:raise ValueError("Principled material required")
    scene=bpy.context.scene;scene.render.engine="CYCLES";scene.cycles.device="CPU";scene.cycles.samples=1
    scene.render.threads_mode="FIXED";scene.render.threads=2
    scene.render.bake.margin=0
    for ob in bpy.context.selected_objects:ob.select_set(False)
    plane=mod.make_plane(scene,2,copy);plane.select_set(True);bpy.context.view_layer.objects.active=plane
    out.mkdir(parents=True,exist_ok=False)
    arrays={}
    for key,socket_name in (("roughness","Roughness"),("metallic","Metallic")):
        socket=pr.inputs[socket_name]
        img=bpy.data.images.new(key,width=a.size,height=a.size,alpha=True,float_buffer=True)
        mod.set_colorspace(img,"Non-Color")
        src=socket.links[0].from_socket if socket.is_linked else None
        v=float(socket.default_value)
        mod.bake_emission(nt,output,img,source_socket=src,constant=(v,v,v,1))
        arrays[key]=mod.read_channel(img)
        if not np.isfinite(arrays[key]).all():raise ValueError("Nonfinite baked map")
        mod.save_image(img,str(out/(key+".png")),"PNG","8","BW",True)
    orm=bpy.data.images.new("orm",width=a.size,height=a.size,alpha=True,float_buffer=True)
    mod.set_colorspace(orm,"Non-Color")
    orm.pixels.foreach_set(mod.pack_channels(mod.PACKS["ORM"]["channels"],arrays,(a.size,a.size)))
    orm.update();mod.save_image(orm,str(out/"orm.png"),"PNG","8","RGB",True)
    if a.synthetic:
        assert arrays["roughness"].max()-arrays["roughness"].min()>.4
        assert np.max(np.abs(arrays["metallic"]-.6))<.01
    if source and before!=sha(source):raise RuntimeError("Source changed")
    report={"engine":"Mat-Baker","addon_sha256":sha(addon),"source_sha256":before,
            "size":a.size,"scope":"synthetic planar UV" if a.synthetic else "planar tileable material; not object UV",
            "maps":{k:{"min":float(v.min()),"max":float(v.max())} for k,v in arrays.items()},
            "outputs":{f.name:sha(f) for f in out.glob("*.png")},"ao":"constant 1, not geometry bake",
            "quality_approved":False}
    (out/"receipt.json").write_text(json.dumps(report,indent=2));print(json.dumps(report))
if __name__=="__main__":main()
