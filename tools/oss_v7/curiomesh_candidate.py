"""CurioMesh hard-surface candidate diagnostic, kept separate from approved originals."""
import argparse,hashlib,importlib.util,json,sys
from pathlib import Path
from collections import Counter
import bpy,bmesh

def digest_mesh(obj):
    data={"vertices":[list(v.co) for v in obj.data.vertices],"faces":[list(p.vertices) for p in obj.data.polygons]}
    return hashlib.sha256(json.dumps(data,separators=(",",":")).encode()).hexdigest()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--addon-dir",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--object")
    p.add_argument("--synthetic",action="store_true")
    p.add_argument("--target-faces",type=int,default=100)
    a=p.parse_args(sys.argv[sys.argv.index("--")+1:])
    if bool(a.object)==a.synthetic or a.target_faces<4:raise ValueError("Choose a source object or diagnostic")
    out=a.output.resolve()
    if out.exists():raise ValueError("New output directory required")
    source=Path(bpy.data.filepath).resolve() if bpy.data.filepath else None
    if not a.synthetic and (source is None or not source.is_file()):raise ValueError("Reviewed .blend required")
    source_sha=hashlib.file_digest(source.open("rb"),"sha256").hexdigest() if source else None
    if a.synthetic:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.mesh.primitive_cube_add()
        obj=bpy.context.object;obj.name="diagnostic_source"
        bm=bmesh.new();bm.from_mesh(obj.data)
        bmesh.ops.subdivide_edges(bm,edges=list(bm.edges),cuts=3,use_grid_fill=True)
        bmesh.ops.triangulate(bm,faces=list(bm.faces))
        bm.to_mesh(obj.data);bm.free();obj.data.update()
    else:
        obj=bpy.data.objects.get(a.object)
        if not obj or obj.type!="MESH":raise ValueError("Source mesh missing")
        if obj.modifiers or obj.data.shape_keys or obj.vertex_groups:raise ValueError("Static unrigged source only")
    addon=a.addon_dir.resolve()
    spec=importlib.util.spec_from_file_location("curiomesh",addon/"__init__.py",submodule_search_locations=[str(addon)])
    mod=importlib.util.module_from_spec(spec);sys.modules[spec.name]=mod;spec.loader.exec_module(mod)
    from curiomesh.bridge import RemeshConfig,run_curiomesh
    before=digest_mesh(obj)
    orig_count=len(obj.data.polygons)
    cfg=RemeshConfig(target_faces=a.target_faces,engine="FLAT_QUADS",quality="BALANCED",output_mode="NEW",
        topology_policy="PRESERVE",require_quads=True,triad_force_quads=True,preserve_sharp=True,
        preserve_boundary=True,preserve_seams=True,preserve_attributes=True,smooth_normals=False,
        voxel_repair=False,apply_source_modifiers=False,texture_mode="NONE",bake_fallback=False)
    result=run_curiomesh(obj,cfg)
    if not result.success or not result.output_object:raise RuntimeError(str(result.message))
    candidate=result.output_object
    faces=Counter(len(f.vertices) for f in candidate.data.polygons)
    if candidate==obj or digest_mesh(obj)!=before:raise RuntimeError("Original mesh changed")
    if not faces or set(faces)!={4}:raise RuntimeError("Candidate not pure quads")
    if source and hashlib.file_digest(source.open("rb"),"sha256").hexdigest()!=source_sha:raise RuntimeError("Source file changed")
    out.mkdir(parents=True,exist_ok=False)
    bpy.ops.wm.save_as_mainfile(filepath=str(out/"candidate.blend"))
    report={"engine":result.engine,"source_faces":orig_count,"candidate_faces":sum(faces.values()),
            "face_arity_counts":dict(faces),"source_geometry_sha256":before,
            "geometry_p95":result.geometry_p95,"geometry_max":result.geometry_max,
            "topology_status":result.topology_status,"quad_only_verified":result.quad_only_verified,
            "scope":"synthetic hard-surface cube" if a.synthetic else "static geometry candidate, UV not transferred",
            "quality_approved":False}
    (out/"receipt.json").write_text(json.dumps(report,indent=2));print(json.dumps(report))
if __name__=="__main__":main()
