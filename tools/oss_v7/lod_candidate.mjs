// Output-only mesh candidate generation. No source or production approval mutations.
import fs from 'node:fs/promises';
import path from 'node:path';
import {createHash} from 'node:crypto';
import {NodeIO} from '@gltf-transform/core';
import {ALL_EXTENSIONS} from '@gltf-transform/extensions';
import {simplify} from '@gltf-transform/functions';
import {MeshoptSimplifier, MeshoptDecoder, MeshoptEncoder} from 'meshoptimizer';
import validator from 'gltf-validator';

const [sourceArg,outputArg,ratioArg='0.75']=process.argv.slice(2);
if(!sourceArg||!outputArg) throw Error('usage: node lod_candidate.mjs source.glb new_directory [ratio]');
const source=await fs.realpath(sourceArg), out=path.resolve(outputArg);
const ratio=Number(ratioArg);
if(!Number.isFinite(ratio)||ratio<0.1||ratio>0.95||!source.endsWith('.glb'))throw Error('Invalid source or ratio');
await fs.mkdir(out,{recursive:false});
const sha=b=>createHash('sha256').update(b).digest('hex');
const original=await fs.readFile(source);
const inputHash=sha(original);
await Promise.all([MeshoptSimplifier.ready,MeshoptDecoder.ready,MeshoptEncoder.ready]);
const io=new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({'meshopt.decoder':MeshoptDecoder,'meshopt.encoder':MeshoptEncoder});
const counts=d=>{
  const r=d.getRoot(), meshes=r.listMeshes();
  let triangles=0,vertices=0,primitives=0;
  for(const m of meshes)for(const p of m.listPrimitives()){
    if(p.getMode()!==4||!p.getAttribute('POSITION'))throw Error('Triangle primitives required');
    const n=p.getAttribute('POSITION').getCount(),i=p.getIndices()?.getCount()??n;
    if(i%3)throw Error('Invalid triangle count');
    triangles+=i/3;vertices+=n;primitives++;
  }
  return {triangles,vertices,primitives,meshes:meshes.length,nodes:r.listNodes().length,
    skins:r.listSkins().length,animations:r.listAnimations().length,materials:r.listMaterials().length,
    textures:r.listTextures().length};
};
const validation=async bytes=>{const v=await validator.validateBytes(new Uint8Array(bytes));return {errors:v.issues.numErrors,warnings:v.issues.numWarnings};};
const a=await validation(original);
if(a.errors)throw Error('Source GLB validation failed');
const doc=await io.readBinary(new Uint8Array(original));
const before=counts(doc);
if(before.skins||before.animations)throw Error('Static export only; rig/animation simplification requires separate adapter');
await doc.transform(simplify({simplifier:MeshoptSimplifier,ratio,error:0.001,lockBorder:true}));
const candidate=await io.writeBinary(doc);
const after=counts(await io.readBinary(candidate));
const b=await validation(candidate);
const protectedCounts=['primitives','meshes','nodes','skins','animations','materials','textures'];
const rejected=b.errors>0||b.warnings>a.warnings||protectedCounts.some(k=>before[k]!==after[k])||after.triangles>=before.triangles;
if(sha(await fs.readFile(source))!==inputHash)throw Error('Source changed; quarantine');
await fs.writeFile(path.join(out,'candidate.glb'),candidate,{flag:'wx'});
const evidence={source_sha256:inputHash,candidate_sha256:sha(candidate),requested_ratio:ratio,
  before,after,source_validation:a,candidate_validation:b,source_bytes:original.length,candidate_bytes:candidate.length,
  reduction:1-after.triangles/before.triangles,status:rejected?'rejected_numeric':'numeric_candidate_pending_visual',
  quality_approved:false,limits:['Triangle export candidate only; original quad authoring remains authoritative',
  'Meshopt error threshold is not a measured silhouette error; inspect material/UV/attachment/geometry and native render before adoption']};
await fs.writeFile(path.join(out,'lod_evidence.json'),JSON.stringify(evidence,null,2),{flag:'wx'});
console.log(JSON.stringify(evidence));
