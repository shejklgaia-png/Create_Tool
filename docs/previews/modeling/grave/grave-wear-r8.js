/* GRAVE R8: deterministic, model-anchored pixel wear. No AI images. */
const GraveWear=(()=>{
const step=.0022, clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
const rgb=[[0,0,0,0],[.34,.37,.40,.42],[.18,.21,.23,.90],[.065,.077,.09,.88],[.115,.046,.021,.91],[.34,.126,.045,.83],[.22,.097,.037,.39],[.035,.04,.045,.96],[.008,.010,.013,1],[.56,.59,.60,.76],[.14,.125,.105,.29],[.55,.53,.47,.68]];
function random(seed){return ()=>{seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296;};}
function hash(x,y,s){let n=Math.imul(x,374761393)^Math.imul(y,668265263)^Math.imul(s,1274126177);n=Math.imul(n^(n>>>13),1274126177);return ((n^(n>>>16))>>>0)/4294967296;}
function projection(p,axis,stage,pid){
 const ax=axis===0?1:0, ay=axis===2?1:2, pts=p.pos;let lo=[Infinity,Infinity],hi=[-Infinity,-Infinity];
 for(let i=0;i<pts.length;i+=3){lo[0]=Math.min(lo[0],pts[i+ax]);hi[0]=Math.max(hi[0],pts[i+ax]);lo[1]=Math.min(lo[1],pts[i+ay]);hi[1]=Math.max(hi[1],pts[i+ay]);}
 const ox=Math.floor(lo[0]/step)-2,oy=Math.floor(lo[1]/step)-2,w=Math.ceil(hi[0]/step)-ox+3,h=Math.ceil(hi[1]/step)-oy+3,mask=new Uint8Array(w*h),out=new Uint8Array(w*h),dist=new Uint16Array(w*h);
 const coord=(i,k)=>[pts[i+k*3+ax]/step-ox,pts[i+k*3+ay]/step-oy];
 for(let i=0;i<pts.length;i+=9){const a=coord(i,0),b=coord(i,1),c=coord(i,2),den=(b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]);if(Math.abs(den)<1e-8)continue;
 for(let y=Math.max(0,Math.floor(Math.min(a[1],b[1],c[1])));y<=Math.min(h-1,Math.ceil(Math.max(a[1],b[1],c[1])));y++)for(let x=Math.max(0,Math.floor(Math.min(a[0],b[0],c[0])));x<=Math.min(w-1,Math.ceil(Math.max(a[0],b[0],c[0])));x++){const dx=x+.5-a[0],dy=y+.5-a[1],u=(dx*(c[1]-a[1])-dy*(c[0]-a[0]))/den,v=((b[0]-a[0])*dy-(b[1]-a[1])*dx)/den;if(u>=-.0001&&v>=-.0001&&u+v<=1.0001)mask[y*w+x]=1;}}
 for(let i=0;i<dist.length;i++)dist[i]=mask[i]?65535:0;
 for(let y=1;y<h-1;y++)for(let x=1;x<w-1;x++){let i=y*w+x;if(mask[i])dist[i]=Math.min(dist[i],dist[i-1]+1,dist[i-w]+1,dist[i-w-1]+1,dist[i-w+1]+1);}
 for(let y=h-2;y>0;y--)for(let x=w-2;x>0;x--){let i=y*w+x;if(mask[i])dist[i]=Math.min(dist[i],dist[i+1]+1,dist[i+w]+1,dist[i+w-1]+1,dist[i+w+1]+1);}
 const edge=[],inner=[],lower=[],all=[];for(let i=0;i<mask.length;i++)if(mask[i]){all.push(i);if(dist[i]<=3)edge.push(i);if(dist[i]>=4)inner.push(i);if(dist[i]<=5&&(axis===2||Math.floor(i/w)<h*.45))lower.push(i);}
 const major=/^Armor(CrownUnified|Cheek_|RearFlank_|RearUpper|RearShoulder_|ChinGuard|TempleInfill_|CrownSpine)/.test(p.name), painted=p.material==='ivory'||p.material==='chin_alloy'||p.material==='temple_alloy'||p.material==='bridge_alloy', rustable=painted||/^(metal|bearing|frame|heatsink|dark|core)$/.test(p.material), active=major?1: .58;
 const seed=(pid+1)*9109+axis*173, r=random(seed), set=(x,y,k)=>{x|=0;y|=0;if(x>=0&&x<w&&y>=0&&y<h&&mask[y*w+x])out[y*w+x]=k;};
 function center(pool){if(!pool.length)pool=all;const i=pool[Math.floor(r()*pool.length)]||0;return [i%w,Math.floor(i/w)];}
 function patch(cx,cy,rx,ry,k,salt){for(let y=Math.floor(cy-ry*1.3);y<=cy+ry*1.3;y++)for(let x=Math.floor(cx-rx*1.3);x<=cx+rx*1.3;x++){const d=((x-cx)/rx)**2+((y-cy)/ry)**2;if(d<.78+.54*hash(x,y,salt))set(x,y,k);}}
 if(!all.length)return {axis,ax,ay,ox,oy,w,h,out};
 const area=all.length, edgeN=Math.max(2,Math.round(edge.length*.095*active)), spotN=Math.max(1,Math.round(area/530*active)), scratchN=Math.max(1,Math.round(area/730*active));
 // All locations are seeded independently; previous damage remains and enlarges.
 for(let i=0;i<spotN*4;i++){const [x,y]=center(lower.length&&r()<.74?lower:inner),start=2+Math.floor(r()*4),size=1.5+r()*3.2,shape=.55+r()*.8,streak=r(),salt=seed+i*31; if(stage<start||!rustable)continue;const g=stage-start,rad=size*(.7+g*.45);patch(x,y,rad*1.8,rad*shape*1.45,10,salt);if(stage>=3||(stage===2&&i%4===0)){patch(x,y,rad,rad*shape,4,salt+1);patch(x+.4,y+.3,Math.max(.8,rad*.52),Math.max(.7,rad*shape*.5),5,salt+2);if(axis!==2&&streak<.73){let len=Math.round((g+1)*(5+size*2.3));for(let j=0;j<len;j++){const xx=x+Math.round(Math.sin(j*.41+salt)*.8);if(hash(xx,y-j,salt)>.16+j/(len*2))set(xx,y-j,6);if(stage>=5&&j<len*.6&&hash(xx+1,y-j,salt)>.48)set(xx+1,y-j,6);}}}}
 for(let i=0;i<edgeN*3;i++){const [x,y]=center(edge),start=1+Math.floor(r()*5),size=.8+r()*2.3,shape=.45+r()*.9,salt=seed+i*41+9,kind=r();if(stage<start||(stage===1&&i%3!==0))continue;const g=stage-start,rad=size*(.65+.31*g);if(stage>=3&&rustable&&kind<.58)patch(x,y,rad*1.7,rad*shape*1.7,4,salt);patch(x,y,rad,rad*shape,painted?3:2,salt+1);patch(x-.35,y+.35,Math.max(.65,rad*.52),Math.max(.6,rad*shape*.5),kind<.45?9:2,salt+2);}
 for(let i=0;i<scratchN*5;i++){const [x,y]=center(i%3===0?edge:inner),start=1+Math.floor(r()*5),ang=(r()-.5)*2.3,len0=2+r()*8,salt=seed+i*19+37; if(stage<start||(stage===1&&i%2!==0))continue;const len=Math.round(len0*(.65+.34*(stage-start))),dx=Math.cos(ang),dy=Math.sin(ang);for(let j=0;j<len;j++){const xx=Math.round(x+j*dx),yy=Math.round(y+j*dy);if(hash(xx,yy,salt)>.13)set(xx,yy,stage<=2?1:3);if(stage>=3&&j%3!==0)set(xx,yy+1,9);}}
 if(major&&painted){const num=Math.max(1,Math.round(area/950));for(let i=0;i<num*2;i++){const [x,y]=center(inner),start=3+Math.floor(r()*3),base=.9+r()*2.4,salt=seed+91+i*53; if(stage<start)continue;const rad=base*(.7+.55*(stage-start));patch(x,y,rad*1.5,rad*1.35,4,salt);patch(x,y,rad,rad*.86,7,salt+1);if(stage>=4&&i%4===0){const rr=rad*(stage===5?1.65:.85);patch(x,y,rr*1.4,rr*1.4,5,salt+5);patch(x,y,rr,rr*.8,8,salt+6);patch(x,y+rr*.87,rr*.65,.55,9,salt+7);}}}
 if(stage>=4)for(const i of all)if(out[i]===0){const x=i%w,y=Math.floor(i/w),noise=hash(Math.floor(x/5),Math.floor(y/5),seed);if(noise>(stage===5?.77:.93)&&hash(x,y,seed)>.36)out[i]=10;}
 return {axis,ax,ay,ox,oy,w,h,out};
}
function build(parts,stage){return parts.map((p,pid)=>{if(/^(cyan|cyan_core)$/.test(p.material)||/Lens/.test(p.name))return null;return [0,1,2].map(axis=>projection(p,axis,stage,pid));});}
function mapFor(maps,pid,n){const m=maps&&maps[pid];if(!m)return null;const a=Math.abs(n[0]),b=Math.abs(n[1]),c=Math.abs(n[2]);return m[a>=b&&a>=c?0:b>=c?1:2];}
function sample(m,x,y,z){if(!m)return 0;const pos=[x,y,z],xx=Math.floor(pos[m.ax]/step)-m.ox,yy=Math.floor(pos[m.ay]/step)-m.oy;if(xx<0||yy<0||xx>=m.w||yy>=m.h)return 0;return m.out[yy*m.w+xx];}
return {build,mapFor,sample,rgb,step};})();
if(typeof module!=='undefined')module.exports=GraveWear;
