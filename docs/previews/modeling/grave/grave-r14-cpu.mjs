/* GRAVE R1.4: software rasterizer. Orthographic z-buffer, exact baked UVs, flat normals.
 * No generated substitute textures. Canvas2D is the display surface. */
export function raster(parts, tex, o) {
 const w=o.w,h=o.h, image=new Uint8ClampedArray(w*h*4),depth=new Float32Array(w*h),owner=new Int32Array(w*h);
 depth.fill(-Infinity);owner.fill(-1);
 for(let i=0;i<w*h;i++){image[4*i]=16;image[4*i+1]=25;image[4*i+2]=35;image[4*i+3]=255;}
 const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=a=>{const d=Math.hypot(...a)||1;return a.map(x=>x/d)},cl=(x,l,h)=>Math.max(l,Math.min(h,x));
 const r=[Math.cos(o.yaw),Math.sin(o.yaw),0],v=[Math.sin(o.yaw)*Math.cos(o.pitch),-Math.cos(o.yaw)*Math.cos(o.pitch),Math.sin(o.pitch)],u=cross(v,r),scale=Math.min(w,h)*o.zoom/.83, light=unit([-.45,-.8,1]),half=unit(light.map((x,i)=>x+v[i]));
 const res=o.res||2048;let tris=0,pixels=0;
 for(let pid=0;pid<parts.length;pid++){const p=parts[pid];if(o.selected&&p.name!==o.selected||!o.selected&&!o.armor&&['armor','mount'].includes(p.group))continue;
 const off=o.explode?p.loc.map((x,i)=>(x-(i===2?.3:0))*.7):[0,0,0],rgb=p.color,em=p.emission||0;
 for(let i=0;i<p.pos.length/9;i++){
  const a=[];for(let k=0;k<3;k++){const j=i*9+k*3,q=[p.pos[j]+off[0],p.pos[j+1]+off[1],p.pos[j+2]+off[2]-.3];a.push([w/2+dot(q,r)*scale,h/2-dot(q,u)*scale,dot(q,v)])}
  const [A,B,C]=a,den=(B[0]-A[0])*(C[1]-A[1])-(B[1]-A[1])*(C[0]-A[0]);if(Math.abs(den)<1e-9)continue;tris++;
  const loX=cl(Math.floor(Math.min(A[0],B[0],C[0])),0,w-1),hiX=cl(Math.ceil(Math.max(A[0],B[0],C[0])),0,w-1),loY=cl(Math.floor(Math.min(A[1],B[1],C[1])),0,h-1),hiY=cl(Math.ceil(Math.max(A[1],B[1],C[1])),0,h-1);
  let n=p.norm.slice(i*9,i*9+3);if(dot(n,v)<0)n=n.map(x=>-x);const diffuse=o.shade?.46+.54*Math.max(0,dot(n,light)):1,hs=Math.max(0,dot(n,half)),ui=i*6;
  for(let y=loY;y<=hiY;y++)for(let x=loX;x<=hiX;x++){const dx=x+.5-A[0],dy=y+.5-A[1],b=(dx*(C[1]-A[1])-dy*(C[0]-A[0]))/den,c=((B[0]-A[0])*dy-(B[1]-A[1])*dx)/den,a0=1-b-c;if(a0< -1e-7||b< -1e-7||c< -1e-7)continue;const z=A[2]*a0+B[2]*b+C[2]*c,idx=y*w+x;if(z<=depth[idx])continue;depth[idx]=z;owner[idx]=pid;pixels++;
   let al=1,rough=.6,metal=0,wear=0;if(tex&&o.textured){const U=p.uv[ui]*a0+p.uv[ui+2]*b+p.uv[ui+4]*c,V=p.uv[ui+1]*a0+p.uv[ui+3]*b+p.uv[ui+5]*c,tx=cl(U*res-.5,0,res-1),ty=cl(V*res-.5,0,res-1),ix=Math.floor(tx),iy=Math.floor(ty),jx=Math.min(ix+1,res-1),jy=Math.min(iy+1,res-1),fx=tx-ix,fy=ty-iy;const sample=k=>((tex[(iy*res+ix)*4+k]*(1-fx)+tex[(iy*res+jx)*4+k]*fx)*(1-fy)+(tex[(jy*res+ix)*4+k]*(1-fx)+tex[(jy*res+jx)*4+k]*fx)*fy)/255;al=sample(0);rough=cl(sample(1),.12,.95);metal=sample(2);wear=sample(3)*o.wear*.8;}
   const spec=o.shade&&tex&&o.textured?Math.pow(hs,64-56*rough)*(1-rough):0;
   for(let k=0;k<3;k++){const base=rgb[k]*al*(1-wear)+[.39,.40,.41][k]*wear;const col=(base*diffuse+(.028*(1-metal)+base*.20*metal)*spec)*(1-em)+rgb[k]*em;image[idx*4+k]=Math.round(Math.pow(cl(col,0,1),.4545)*255);}
  }
 }
 }
 if(o.outline){const edge=new Uint8Array(w*h);for(let y=0;y<h;y++)for(let x=0;x<w;x++){const i=y*w+x;if(owner[i]<0)continue;if((x>0&&owner[i-1]!==owner[i])||(x+1<w&&owner[i+1]!==owner[i])||(y>0&&owner[i-w]!==owner[i])||(y+1<h&&owner[i+w]!==owner[i]))edge[i]=1;}for(let i=0;i<edge.length;i++)if(edge[i]){image[i*4]=12;image[i*4+1]=16;image[i*4+2]=20;}}
 return {image,triangles:tris,pixels,visible:owner.reduce((n,x)=>n+(x>=0?1:0),0)};
}
export function prepare(data,normalData,uv,manifest){
 const transform=(v,p,translate)=>{let [x,y,z]=v;const [a,b,k]=p.rot.map(x=>x*Math.PI/180);[y,z]=[y*Math.cos(a)-z*Math.sin(a),y*Math.sin(a)+z*Math.cos(a)];[x,z]=[x*Math.cos(b)+z*Math.sin(b),-x*Math.sin(b)+z*Math.cos(b)];[x,y]=[x*Math.cos(k)-y*Math.sin(k),x*Math.sin(k)+y*Math.cos(k)];return translate?[x+p.loc[0],y+p.loc[1],z+p.loc[2]]:[x,y,z];};
 let at=0;return data.parts.map(p=>{const pos=[],norm=[];let n=0;for(const f of p.f)for(const id of f){pos.push(...transform(p.v[id],p,true));norm.push(...transform(normalData.parts[p.name].corner_normals[n++],p,false));}const count=p.f.length*6,coords=uv.subarray(at,at+count);at+=count;return {name:p.name,group:p.group,loc:p.loc,pos,norm,uv:coords,color:p.rgb,material:manifest.part_materials[p.name],emission:0};});
}
