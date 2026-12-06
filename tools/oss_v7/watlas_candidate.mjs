// WASM UV proposal: geometry and attributes remain in the caller's source.
import fs from 'node:fs/promises';
import {createHash} from 'node:crypto';
import * as watlas from 'watlas';
const [input,output]=process.argv.slice(2);
if(!input||!output)throw Error('usage: node watlas_candidate.mjs input.json new-output.json');
const raw=await fs.readFile(input),g=JSON.parse(raw);
const hash=b=>createHash('sha256').update(b).digest('hex');
if(!Array.isArray(g.vertices)||!Array.isArray(g.faces)||!g.vertices.length||!g.faces.length||
   g.vertices.some(v=>!Array.isArray(v)||v.length!==3||!v.every(Number.isFinite))||
   g.faces.some(f=>!Array.isArray(f)||f.length!==3||f.some(i=>!Number.isInteger(i)||i<0||i>=g.vertices.length)))throw Error('Expected indexed triangles');
const vertices=new Float32Array(g.vertices.flat()), indices=new Uint32Array(g.faces.flat());
if(!vertices.every(Number.isFinite))throw Error('Nonfinite float32 geometry');
await watlas.Initialize();
const atlas=new watlas.Atlas();
try{
  atlas.addMesh({vertexPositionData:vertices,vertexCount:g.vertices.length,vertexPositionStride:12,indexData:indices,indexCount:indices.length});
  atlas.generate({}, {resolution:1024,padding:8,bilinear:true});
  if(atlas.atlasCount!==1||atlas.width>1024||atlas.height>1024)throw Error('Single 1024 atlas required');
  const mesh=atlas.getMesh(0),newIndices=new Uint32Array(mesh.indexCount);
  mesh.getIndexArray(newIndices);
  const mapping=[],uv=[],charts=[];
  for(let i=0;i<mesh.vertexCount;i++){
    const v=mesh.getVertex(i);
    if(v.atlasIndex!==0||v.xref>=g.vertices.length||!v.uv.every(Number.isFinite))throw Error('Invalid vertex mapping');
    mapping.push(v.xref);uv.push(v.uv.map(x=>x/1024));charts.push(v.chartIndex);
  }
  if(newIndices.length!==indices.length||newIndices.some((x,i)=>mapping[x]!==indices[i]))throw Error('Triangle/corner identity changed');
  if(uv.some(v=>v.some(x=>x<0||x>1)))throw Error('UV outside atlas');
  if(hash(await fs.readFile(input))!==hash(raw))throw Error('Source changed');
  const data={format:'SERA_WATLAS_TRIANGLE_PROPOSAL_V1',source_sha256:hash(raw),atlas_size:[atlas.width,atlas.height],
    source_faces:g.faces.length,vertex_mapping:mapping,indices:Array.from(newIndices),uv,charts,quality_approved:false,
    limits:['Triangle export only; no original polygon reconstruction','Overlap, padding, native render and manual approval separate']};
  await fs.writeFile(output,JSON.stringify(data),{flag:'wx'});
  console.log(JSON.stringify({source_faces:data.source_faces,output_vertices:mapping.length,atlas_size:data.atlas_size,chart_count:atlas.chartCount,source_sha256:data.source_sha256,quality_approved:false}));
}finally{atlas.delete();}
