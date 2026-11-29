// Reproducible generator; pass parsed R04c body mesh.
export const buildHair = (body)=>{
const N=80,R=14,S=12,PI=Math.PI,C=[0,-.029,1.493],sin=Math.sin,cos=Math.cos,clamp=(x,a=0,b=1)=>Math.max(a,Math.min(b,x)),sm=x=>{x=clamp(x);return x*x*(3-2*x)},lerp=(a,b,t)=>a+(b-a)*t,add=(a,b)=>a.map((x,i)=>x+b[i]),sub=(a,b)=>a.map((x,i)=>x-b[i]),mul=(a,t)=>a.map(x=>x*t),dot=(a,b)=>a.reduce((s,x,i)=>s+x*b[i],0),cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],unit=a=>mul(a,1/(Math.hypot(...a)||1));
const head=[];for(const f of body.faces)for(let j=1;j<f.length-1;j++){const [a,b,c]=[f[0],f[j],f[j+1]].map(i=>body.vertices[i]);if(Math.min(a[2],b[2],c[2])<1.375)continue;head.push([sub(a,C),sub(b,a),sub(c,a)])}
function scalp(a,t){let d=[sin(t)*sin(a),-sin(t)*cos(a),cos(t)],r=0;for(const [v,e1,e2] of head){const p=cross(d,e2),det=dot(e1,p);if(Math.abs(det)<1e-10)continue;const inv=1/det,T=mul(v,-1),u=dot(T,p)*inv;if(u<0||u>1)continue;const q=cross(T,e1),w=dot(d,q)*inv;if(w<0||u+w>1)continue;const l=dot(e2,q)*inv;if(l>r)r=l;}if(r===0)throw Error("head ray missed");return add(C,mul(d,r))}
const cfgs=[
{id:"bob",name:"ショートボブ",end:1.36,wide:.104,back:.085,bangs:1.523,wave:.005,ridge:.003},
{id:"medium",name:"ミディアムヘア",end:1.24,wide:.154,back:.112,bangs:1.515,wave:.011,ridge:.004},
{id:"long",name:"ロングヘア",end:1.015,wide:.171,back:.138,bangs:1.522,wave:.014,ridge:.004},
{id:"pony",name:"ポニーテール",end:1.42,wide:.087,back:.079,bangs:1.545,wave:.002,ridge:.0025},
{id:"wolf",name:"ウルフカット",end:1.245,wide:.139,back:.115,bangs:1.511,wave:.020,ridge:.005}
];
const result=[];
for(const cfg of cfgs){
let V=[],F=[],groups=[];const push=p=>{V.push(p.map(x=>+x.toFixed(6)));return V.length-1};
const faces=(a,b,c,d)=>F.push([a,b,c,d]);
const angle=i=>2*PI*i/N;
function startTheta(a){let f=cos(a);return 1.15+.67*sm((1-f)/1.8)}
let scalpRows=[];for(let j=1;j<=R;j++){let row=[];for(let i=0;i<N;i++){let a=angle(i),t=startTheta(a)*j/R;row.push(scalp(a,t))}scalpRows.push(row)}
const top=scalp(0,0);
function outer(j,i){let a=angle(i),f=cos(a),s=sin(a),front=sm((f-.20)/.53),side=1-front,back=sm((-f+.08)/.8);
if(j<=R){let p=scalpRows[j-1][i],q=unit(sub(p,C));let u=j/R;const ridge=cfg.ridge*(.5+.5*cos(20*a+1.7*u+0.55*sin(3*a)))*sin(u*PI/2);return add(p,mul(q,.010+ridge+.006*sin(PI*u/2)));}
let p=outer(R,i),u=(j-R)/S;const asym=sin(9*a+.5)*.004+sin(15*a-1)*.002;
let endZ=lerp(cfg.end+(cfg.wave*(.5+.5*sin(7*a+1)))+(cfg.id==="wolf"?.045*(.5+.5*cos(11*a)):0),cfg.bangs+asym,front);
let targetX=s*lerp(cfg.wide, .072,front),targetY=lerp(-.028-cos(a)*(cfg.wide*.77),cfg.back,back);
if(front>.2)targetY=lerp(targetY,-.124-.004*cos(8*a),front);
if(cfg.id==="pony"){endZ=lerp(1.43+.05*(1-back),cfg.bangs+asym,front);targetX=s*.085;targetY=lerp(-.029-.085*cos(a),.083,back)}
// longer lengths sweep outward near the shoulders, leaving front of the face clear.
let wav=cfg.wave*sin(PI*u)*sin(a*3+u*4);
let x=lerp(p[0],targetX,sm(u))+s*wav, y=lerp(p[1],targetY,sm(u))+(-cos(a))*wav*.55,z=lerp(p[2],endZ,u);
let ridge=cfg.ridge*sin(PI*(.18+.70*u))*(.5+.5*cos(20*a+1.7+u*2.1+.55*sin(3*a)));
return [x+s*ridge,y-cos(a)*ridge,z];
}
const rings=R+S;
function shell(inner){let pole=push([top[0],top[1],top[2]+(inner?.003:.012)]),rows=[];for(let j=1;j<=rings;j++){let row=[];for(let i=0;i<N;i++){let p=outer(j,i),a=angle(i);if(inner){let dir=j<=R?unit(sub(p,C)):[sin(a),-cos(a),0];p=sub(p,mul(dir,.0038))}row.push(push(p));}rows.push(row)}
for(let i=0;i<N;i++){let k=(i+1)%N;F.push(inner?[pole,rows[0][k],rows[0][i]]:[pole,rows[0][i],rows[0][k]])}
for(let j=0;j<rows.length-1;j++)for(let i=0;i<N;i++){let k=(i+1)%N;let f=[rows[j][i],rows[j+1][i],rows[j+1][k],rows[j][k]];F.push(inner?f.slice().reverse():f)}
return rows.at(-1)}
let a=shell(false),b=shell(true);for(let i=0;i<N;i++){let k=(i+1)%N;faces(a[i],b[i],b[k],a[k])}groups.push({name:"scalp_and_layered_hair",faceCount:F.length});
// closed tapered solid clumps, lofted along explicit guides
function lock(points,widths,depths,label){let start=F.length,rows=[],K=10;for(let j=0;j<points.length;j++){let p=points[j],t=unit(sub(points[Math.min(j+1,points.length-1)],points[Math.max(0,j-1)])),u=unit(cross(t,[0,1,0]));if(Math.hypot(...u)<.1)u=[1,0,0];let n=unit(cross(t,u));let row=[];for(let k=0;k<K;k++){let th=2*PI*k/K;row.push(push(add(p,add(mul(u,widths[j]*cos(th)),mul(n,depths[j]*sin(th))))))}rows.push(row)}let p0=push(points[0]),p1=push(points.at(-1));for(let k=0;k<K;k++){let l=(k+1)%K;F.push([p0,rows[0][l],rows[0][k]],[p1,rows.at(-1)[k],rows.at(-1)[l]]);for(let j=0;j<rows.length-1;j++)faces(rows[j][k],rows[j][l],rows[j+1][l],rows[j+1][k])}groups.push({name:label,faceCount:F.length-start})}
if(cfg.id==="pony"){
lock([[0,.077,1.535],[0,.109,1.535],[0,.145,1.48],[.004,.165,1.405],[.013,.161,1.32],[.025,.139,1.245]], [.024,.028,.039,.036,.026,.005],[.020,.021,.030,.024,.018,.003],"ponytail_main");
for(let i=-2;i<=2;i++)lock([[i*.009,.106,1.53],[i*.014,.143,1.485],[i*.017,.17,1.405],[i*.012+.012,.17,1.33],[i*.01+.023,.143,1.24+Math.abs(i)*.014]], [.010,.013,.016,.012,.002],[.008,.009,.010,.009,.002],"ponytail_clump_"+i);
lock([[0,.088,1.536],[0,.104,1.536]],[.029,.029],[.025,.025],"hair_tie");
}
if(cfg.id==="wolf"){for(let i=0;i<10;i++){let a=angle(10+i*7);if(cos(a)>.65)continue;let p=outer(R+2,10+i*7),r=[sin(a),-cos(a),0];lock([p,add(p,[r[0]*.012,r[1]*.012,-.025]),add(p,[r[0]*.025,r[1]*.025,-.070]),add(p,[r[0]*.041,r[1]*.037,-.104])],[.012,.017,.013,.002],[.005,.007,.006,.001],"wolf_layer_"+i)}}
let edges=new Map(),deg=0,tri=0,vol=0;for(const f of F){for(let j=0;j<f.length;j++){let a=f[j],b=f[(j+1)%f.length],k=a<b?a+","+b:b+","+a;edges.set(k,(edges.get(k)||0)+1)}for(let j=1;j<f.length-1;j++){let [a,b,c]=[f[0],f[j],f[j+1]].map(i=>V[i]);let n=cross(sub(b,a),sub(c,a));if(Math.hypot(...n)<1e-10)deg++;vol+=dot(a,cross(b,c))/6;tri++}}
if(vol<0)F=F.map(f=>f.slice().reverse());
let report={vertices:V.length,triangles:tri,nonmanifold:[...edges.values()].filter(n=>n!==2).length,degenerate:deg,components:groups.length};
if(report.nonmanifold||deg)throw Error(cfg.id+JSON.stringify(report));
result.push({id:cfg.id,name:cfg.name,vertices:V,faces:F,groups,report});
}return result;
};
