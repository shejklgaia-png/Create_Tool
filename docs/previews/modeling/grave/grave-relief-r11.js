/* R11 deterministic surface relief and maintained-state wear. No geometry change, no AI images.
 * The surface factor is evaluated in mesh coordinates, before illumination, not a screen-space shadow.
 */
const GraveRelief=(()=>{
const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),sub=(a,b)=>a.map((v,i)=>v-b[i]),dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],len=a=>Math.hypot(...a);
const key=v=>v.map(x=>Math.round(x*1e6)).join(',');
function edges(name,pos,norm){
 const count=pos.length/9,out=Array.from({length:count},()=>[]);if(!/^Armor|^RearServiceHatch|^CheekCarrier/.test(name))return out;
 const adj=new Map();
 for(let t=0;t<count;t++){
  const a=[0,1,2].map(k=>pos.slice(t*9+k*3,t*9+k*3+3)),cr=cross(sub(a[1],a[0]),sub(a[2],a[0])),l=len(cr);if(l<1e-10)continue;
  let n=cr.map(v=>v/l);if(dot(n,norm.slice(t*9,t*9+3))<0)n=n.map(v=>-v);
  for(let k=0;k<3;k++){const u=a[(k+1)%3],v=a[(k+2)%3],h=l/Math.max(1e-9,len(sub(v,u))),id=[key(u),key(v)].sort().join('|'),row={t,k,h,n,u,opp:a[k]};if(!adj.has(id))adj.set(id,[]);adj.get(id).push(row);}
 }
 for(const rows of adj.values()){
  if(rows.length!==2)continue;const [a,b]=rows,cos=clamp(dot(a.n,b.n),-1,1),angle=Math.acos(cos);if(angle<Math.PI/6)continue;
  const sa=dot(a.n,sub(b.opp,a.u)),sb=dot(b.n,sub(a.opp,b.u));if(Math.abs(sa)<.00012||Math.abs(sb)<.00012||sa*sb<=0)continue;
  const convex=sa<0,strength=clamp((angle-Math.PI/6)/(Math.PI/2),.22,1),width=convex?.0032:.0065;
  for(const q of rows)out[q.t].push({k:q.k,h:q.h,width:Math.min(width,q.h*.35),gain:(convex?.17:-.31)*strength});
 }
 return out;
}
function factor(es,a,b,c){let hi=0,lo=0;const w=[a,b,c];for(const e of es){const q=clamp(1-Math.max(0,w[e.k])*e.h/e.width),v=e.gain*q*q;if(v>0)hi=Math.max(hi,v);else lo=Math.min(lo,v);}return clamp(1+hi+lo,.65,1.18);}
function lip(d){const s=Math.abs(d);if(s<.0012||s>.008)return 1;const f=clamp(1-Math.abs(s-.0034)/.0046);return 1+(d>0?.14:-.23)*f;}
function maintained(parts){
 const target={ArmorCrownUnified:2,ArmorCheek_R:0,ArmorCheek_L:0,ArmorRearUpper:1};
 const full=GraveWear.build(parts,1);return full.map((maps,pid)=>{
  if(!maps||!Object.prototype.hasOwnProperty.call(target,parts[pid].name))return null;
  return maps.map((m,axis)=>{const out=new Uint8Array(m.out.length);if(axis!==target[parts[pid].name])return {...m,out};
   const candidates=[];for(let i=0;i<m.out.length;i++)if(m.out[i]===1)candidates.push(i);
   if(candidates.length){const i=candidates[Math.floor(candidates.length*.57)],x=i%m.w,y=Math.floor(i/m.w);for(let dy=-1;dy<=1;dy++)for(let dx=-1;dx<=1;dx++){const xx=x+dx,yy=y+dy;if(xx>=0&&xx<m.w&&yy>=0&&yy<m.h&&m.out[yy*m.w+xx]===1)out[yy*m.w+xx]=1;}}
   return {...m,out};
  });
 });
}
return {edges,factor,lip,maintained};})();
