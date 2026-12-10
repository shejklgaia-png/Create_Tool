"""Actual GLB diagnostic renders, not authoring or quality approval."""
import bpy,sys,math,json,hashlib
from pathlib import Path
from mathutils import Vector
src,out=map(Path,sys.argv[sys.argv.index("--")+1:])
out.mkdir(parents=True,exist_ok=False)
before=hashlib.sha256(src.read_bytes()).hexdigest()
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=str(src.resolve()))
objects=[o for o in bpy.context.scene.objects if o.type=="MESH"]
assert objects
pts=[o.matrix_world@Vector(c) for o in objects for c in o.bound_box]
lo=Vector(tuple(min(p[i] for p in pts) for i in range(3)))
hi=Vector(tuple(max(p[i] for p in pts) for i in range(3)))
center=(hi+lo)/2
span=max(hi-lo)
assert span>0
scene=bpy.context.scene
scene.render.engine="CYCLES"
scene.cycles.device="CPU"
scene.cycles.samples=12
scene.cycles.use_denoising=True
scene.render.resolution_x=512
scene.render.resolution_y=512
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
scene.world=bpy.data.worlds.new("DiagnosticWorld")
scene.world.use_nodes=True
scene.world.node_tree.nodes["Background"].inputs[0].default_value=(.35,.35,.35,1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value=.65
for pos,power,size in [((3,-4,5),900,4),((-3,-1,2),500,3),((1,4,3),650,3)]:
    data=bpy.data.lights.new("Area","AREA");data.energy=power*span**2;data.shape="DISK";data.size=size*span
    ob=bpy.data.objects.new("Area",data);scene.collection.objects.link(ob)
    ob.location=center+Vector(pos)*span
    ob.rotation_euler=(center-ob.location).to_track_quat("-Z","Y").to_euler()
data=bpy.data.cameras.new("DiagnosticCamera")
cam=bpy.data.objects.new("DiagnosticCamera",data);scene.collection.objects.link(cam)
data.type="ORTHO";data.ortho_scale=span*1.22;data.clip_end=span*20;scene.camera=cam
files={}
for label,direction in [("front",(0,-1,0)),("side",(1,0,0)),("back",(0,1,0)),("quarter",(1,-1,.15))]:
    cam.location=center+Vector(direction).normalized()*span*3
    cam.rotation_euler=(center-cam.location).to_track_quat("-Z","Y").to_euler()
    path=out/(label+".png");scene.render.filepath=str(path.resolve())
    bpy.ops.render.render(write_still=True)
    files[path.name]=hashlib.sha256(path.read_bytes()).hexdigest()
assert hashlib.sha256(src.read_bytes()).hexdigest()==before
(out/"receipt.json").write_text(json.dumps({"source_sha256":before,"views":files,"quality_approved":False,"scope":"Cycles CPU diagnostic, camera directions in Blender coordinates, not game parity"},indent=2))
