"""Run only three reviewed MCP-for-Blender inspection handlers inside Blender.
No addon registration, socket, execute_code, telemetry, or external API.
"""
import argparse,ast,hashlib,json,sys,traceback
from pathlib import Path
import bpy,mathutils
BLOB="c4463a82f72b2c91b29a226206e64dd339ce2f4f"
REV="69efd711b98d028424098e6deeb77f0327e2dcd6"
def sha(p):
    with p.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()
def handlers(p):
    raw=p.read_bytes()
    if hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()!=BLOB:raise ValueError("Reviewed addon blob mismatch")
    tree=ast.parse(raw,filename=str(p))
    klass=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=="BlenderMCPServer")
    names={"get_scene_info","get_object_info","_get_aabb"}
    methods=[n for n in klass.body if isinstance(n,ast.FunctionDef) and n.name in names]
    if {n.name for n in methods}!=names:raise ValueError("Unexpected handler set")
    # Only the exact reviewed source blob; no top-level code, other methods or arbitrary input.
    cls=ast.ClassDef(name="Inspection",bases=[],keywords=[],body=methods,decorator_list=[])
    ctx={"bpy":bpy,"mathutils":mathutils,"traceback":traceback}
    exec(compile(ast.fix_missing_locations(ast.Module(body=[cls],type_ignores=[])),str(p),"exec"),ctx)
    return ctx["Inspection"]()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--addon",type=Path,required=True);p.add_argument("--output",type=Path,required=True)
    p.add_argument("--synthetic",action="store_true");p.add_argument("--object",action="append",default=[])
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    out=a.output.resolve()
    if out.exists():raise ValueError("New output file required")
    h=handlers(a.addon.resolve())
    if a.synthetic:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.mesh.primitive_cube_add(size=2,location=(1,2,3))
        bpy.context.object.name="InspectionCube";a.object=["InspectionCube"]
    source=Path(bpy.data.filepath).resolve() if bpy.data.filepath else None
    if not a.synthetic and (source is None or not source.is_file()):raise ValueError("Reviewed source blend required")
    before=sha(source) if source else None
    bpy.context.view_layer.update()
    scene=h.get_scene_info()
    if "error" in scene:raise RuntimeError(scene["error"])
    if len(a.object)>100:raise ValueError("At most 100 explicit object names")
    items=[h.get_object_info(name) for name in a.object]
    if source and sha(source)!=before:raise RuntimeError("Source changed")
    if a.synthetic:
        assert scene["object_count"]==1 and items[0]["mesh"]=={"vertices":8,"edges":12,"polygons":6}
        assert items[0]["world_bounding_box"]==[[0,1,2],[2,3,4]]
    report={"engine":"MCP for Blender isolated inspection handlers","revision":REV,"addon_blob":BLOB,
       "blender":bpy.app.version_string,"source_sha256":before,"scene":scene,"objects":items,
       "quality_approved":False,"status":"inspection_only",
       "limits":["No MCP server or transport, no addon registration, no arbitrary command execution",
                 "Scene summary limited to first ten objects; object names explicitly selected",
                 "Counts and world AABB only; native Godot visual approval separate"]}
    out.parent.mkdir(parents=True,exist_ok=True)
    with out.open("x",encoding="utf-8") as stream:json.dump(report,stream,indent=2,allow_nan=False)
    print(json.dumps(report))
if __name__=="__main__":main()
