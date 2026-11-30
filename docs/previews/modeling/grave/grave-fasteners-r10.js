/* GRAVE R10, actual Q08 surface anchors, not added geometry.
 * 32 near-flush hex socket fasteners; local position/normal/radius in metres.
 * Independent metallic fastener finish, with limited wear. All locations derived from the corresponding mesh. */
const GraveFasteners=(()=>{
const raw={"ArmorCheek_R":[[0.168523,-0.158,0.349,0.98143,-0.13878,-0.13245,0.00702],[0.192169,0.014,0.344,0.98143,-0.13878,-0.13245,0.00702],[0.152379,-0.15,0.221,0.98143,-0.13878,-0.13245,0.00702],[0.169097,-0.027,0.216,0.98143,-0.13878,-0.13245,0.00702]],"ArmorRearFlank_R":[[0.1589,0.076,0.229,0.9959,0.01393,-0.08936,0.006075],[0.159283,0.209,0.254,0.9959,0.01393,-0.08936,0.006075]],"ArmorRearShoulder_R":[[0.159911,0.105,0.433,0.99614,0.02784,-0.08328,0.006075],[0.155975,0.195,0.416,0.99614,0.02784,-0.08328,0.006075]],"ArmorCheek_L":[[-0.168523,-0.158,0.349,-0.98143,-0.13878,-0.13245,0.00702],[-0.192169,0.014,0.344,-0.98143,-0.13878,-0.13245,0.00702],[-0.152379,-0.15,0.221,-0.98143,-0.13878,-0.13245,0.00702],[-0.169097,-0.027,0.216,-0.98143,-0.13878,-0.13245,0.00702]],"ArmorRearFlank_L":[[-0.1589,0.076,0.229,-0.9959,0.01393,-0.08936,0.006075],[-0.159283,0.209,0.254,-0.9959,0.01393,-0.08936,0.006075]],"ArmorRearShoulder_L":[[-0.159911,0.105,0.433,-0.99614,0.02784,-0.08328,0.006075],[-0.155975,0.195,0.416,-0.99614,0.02784,-0.08328,0.006075]],"ArmorCrownUnified":[[-0.118,-0.103,0.497876,-0.32044,-0.43155,0.84326,0.00675],[-0.11,0.075,0.529872,-0.33563,0.3275,0.88323,0.00675],[-0.061,-0.245,0.431146,-0.27242,-0.64175,0.7169,0.00675],[0.118,-0.103,0.497876,0.32044,-0.43155,0.84326,0.00675],[0.11,0.075,0.529872,0.33563,0.3275,0.88323,0.00675],[0.061,-0.245,0.431146,0.27242,-0.64175,0.7169,0.00675]],"ArmorChinGuard":[[-0.072,-0.222403,0.244,-0.803,-0.46944,-0.36717,0.00567],[-0.041,-0.216378,0.171,-0.78826,-0.5439,-0.28779,0.00567],[0.072,-0.222116,0.244,0.82123,-0.44201,-0.36084,0.00567],[0.041,-0.20926,0.171,0.67015,-0.42602,-0.60779,0.00567]],"ArmorRearUpper":[[-0.093,0.22,0.48315,0,0.63638,0.77137,0.006075],[0.093,0.22,0.48315,0,0.63638,0.77137,0.006075]],"RearServiceHatch":[[-0.045,0.252222,0.28,-0.04924,0.99876,-0.00754,0.006075],[-0.045,0.252924,0.373,-0.04924,0.99876,-0.00754,0.005625],[0.045,0.251971,0.28,0.01257,0.99847,-0.05388,0.006075],[0.045,0.25699,0.373,0.01257,0.99847,-0.05388,0.006075]]};
const dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],unit=a=>{const l=Math.hypot(...a)||1;return a.map(x=>x/l);};
const cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const data=Object.fromEntries(Object.entries(raw).map(([name,rows])=>[name,rows.map(a=>{
 const p=a.slice(0,3),n=unit(a.slice(3,6)),ref=Math.abs(n[2])<.8?[0,0,1]:[1,0,0],u=unit(ref.map((x,i)=>x-n[i]*dot(ref,n))),v=cross(n,u);return {p,n,u,v,r:a[6]};
})]));
const dark=[.034,.043,.052],bevelHi=[.86,.90,.94],bevelLo=[.33,.39,.45],head=[.55,.63,.70],socket=[.025,.032,.040],lip=[.73,.79,.83];
function triangle(part,i){
 const list=data[part.name];if(!list)return null;
 const a=part.pos,j=i*9;
 const selected=list.filter(f=>{for(let k=0;k<3;k++){const min=Math.min(a[j+k],a[j+k+3],a[j+k+6]),max=Math.max(a[j+k],a[j+k+3],a[j+k+6]);if(f.p[k]<min-f.r-.0018||f.p[k]>max+f.r+.0018)return false;}return true;});
 return selected.length?selected:null;
}
function sample(list,x,y,z){
 for(const f of list){
 const dx=x-f.p[0],dy=y-f.p[1],dz=z-f.p[2],plane=dx*f.n[0]+dy*f.n[1]+dz*f.n[2];
 if(Math.abs(plane)>=.0018)continue;
 const X=(dx*f.u[0]+dy*f.u[1]+dz*f.u[2])/f.r,Y=(dx*f.v[0]+dy*f.v[1]+dz*f.v[2])/f.r,rho=Math.hypot(X,Y);
 if(rho>1)continue;
 const pi=Math.PI,ang=Math.atan2(Y,X),period=pi/3,hex=rho*Math.cos((((ang+pi/6)%period)+period)%period-pi/6),hi=Y+X*.25>0;
 if(hex<.39)return {rgb:socket,wear:0,rough:.65,metal:.25};
 if(hex<.49&&hi)return {rgb:lip,wear:.08,rough:.27,metal:.88};
 if(rho>.86)return {rgb:dark,wear:.08,rough:.54,metal:.45};
 if(rho>.65)return {rgb:hi?bevelHi:bevelLo,wear:.10,rough:.24,metal:.92};
 return {rgb:head,wear:.20,rough:.32,metal:.88};
 }
 return null;
}
return {triangle,sample,count:Object.values(raw).reduce((s,a)=>s+a.length,0)};})();
