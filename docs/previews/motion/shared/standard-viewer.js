/* SERA Motion Viewer Standard v1 — UI and arena contract derived from approved RUN V107 / V116.
   The motion provider owns skeletal pose, speed policy and locomotion transitions. */
(function(g){
'use strict';
const route=[[5,0,-4],[6,0,2],[1,0,6],[-5,0,4],[-6,0,-2],[-2,0,-6],[2,0,-2],[-4,0,1]];
const add=(a,b)=>a.map((x,i)=>x+b[i]),sub=(a,b)=>a.map((x,i)=>x-b[i]),mul=(a,n)=>a.map(x=>x*n),len=a=>Math.hypot(...a),unit=a=>mul(a,1/Math.max(1e-9,len(a))),clamp=(a,l,h)=>Math.min(h,Math.max(l,a)),angle=(a,b)=>Math.atan2(Math.sin(b-a),Math.cos(b-a));
const defaults=()=>({pos:[0,0,-4.5],velocity:[0,0,0],elapsed:0,warps:0,nextWarp:2.8,routeIndex:0,ghost:null,flash:0});
function warp(a){a.ghost=a.pos.slice();a.flash=.42;let j=(a.warps*3+3)%route.length,p=route[j];if(len(sub(p,a.pos))<3)p=route[(j+4)%route.length];a.pos=p.slice();a.routeIndex=(route.indexOf(p)+2)%route.length;a.velocity=[0,0,0];a.warps++}
function advance(a,dt,mode){a.elapsed+=dt;a.flash=Math.max(0,a.flash-dt);const auto=mode==='warp'||mode==='all';if(auto&&a.elapsed>=a.nextWarp){warp(a);a.nextWarp+=2.8}if(!auto)a.nextWarp=a.elapsed+2.8;let d=sub(route[a.routeIndex],a.pos);if(len(d)<.6){a.routeIndex=(a.routeIndex+1)%route.length;d=sub(route[a.routeIndex],a.pos)}let t=a.elapsed,rate=mode==='fast'?7.2:mode==='warp'?2.8:mode==='stop'?0:mode==='all'&&Math.floor(t/2)%2===1?7.2:.7+3.8*(.5+.5*Math.sin(t*2.6))**2;let dv=sub(mul(unit(d),rate),a.velocity),cap=(mode==='fast'||mode==='all'?22:12)*dt;if(len(dv)>cap)dv=mul(unit(dv),cap);a.velocity=mode==='stop'?[0,0,0]:add(a.velocity,dv);a.pos=add(a.pos,mul(a.velocity,dt));return a.pos}
function camera(previous,actor,target,dt,follow,close,inspect){let d=sub(target,actor),range=len(d),wanted=Math.atan2(-d[0],-d[2]),yaw=previous.yaw;if(follow)yaw+=clamp(angle(yaw,wanted)*(1-Math.exp(-4*dt)),-2.7*dt,2.7*dt);let f=inspect?add(actor,[0,.72,0]):add(actor,add(mul(unit(d),Math.min(2.6,range*.34)),[0,.8,0])),focus=previous.focus.map((v,i)=>v+(f[i]-v)*(1-Math.exp(-9*dt)));return {yaw,focus,radius:inspect?4.25:Math.max(close?7.5:10,Math.min(23,5.5+range*.72))}}
function radar(canvas,actor,target,camYaw,bodyYaw,headYaw){let ctx=canvas.getContext('2d'),w=canvas.width,h=canvas.height,x=w/2,y=h/2,d=sub(target,actor),scale=48/Math.max(7,len(d)+1);let point=p=>{let v=sub(p,actor),c=Math.cos(camYaw),s=Math.sin(camYaw);return [x+(c*v[0]-s*v[2])*scale,y+(s*v[0]+c*v[2])*scale]};ctx.fillStyle='#151d26';ctx.fillRect(0,0,w,h);ctx.strokeStyle='#526575';ctx.beginPath();ctx.arc(x,y,48,0,2*Math.PI);ctx.stroke();function ray(yaw,l,color){ctx.strokeStyle=color;ctx.lineWidth=2;ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(...point(add(actor,[Math.sin(yaw)*l/scale,0,-Math.cos(yaw)*l/scale])));ctx.stroke()}ray(bodyYaw,24,'#91a9c0');ray(headYaw,32,'#83ded2');let z=point(target);ctx.strokeStyle='#ffb13666';ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(...z);ctx.stroke();ctx.fillStyle='#ffb136';ctx.beginPath();ctx.arc(...z,5,0,2*Math.PI);ctx.fill();ctx.fillStyle='#e8f2fa';ctx.beginPath();ctx.arc(x,y,3,0,2*Math.PI);ctx.fill();ctx.font='10px system-ui';ctx.fillText('橙:目標 / 白:自機',5,h-5)}
const css=`
body.standard-motion-viewer{margin:0;background:#101b26;color:#e5edf4;font:14px system-ui;overscroll-behavior:none}
body.standard-motion-viewer main{max-width:600px;margin:auto;padding:10px}
body.standard-motion-viewer header{padding:0;border:0;margin-bottom:5px}
body.standard-motion-viewer h1{font-size:18px;margin:0 0 4px;letter-spacing:.08em}
body.standard-motion-viewer section{padding:0;border:0;gap:5px;margin:5px 0}
body.standard-motion-viewer button,body.standard-motion-viewer select{background:#223646;color:#e5edf4;border:1px solid #55798a;border-radius:4px;padding:8px;font:12px system-ui;min-height:0;touch-action:manipulation}
body.standard-motion-viewer #arenaMenu{padding:0;gap:5px}
body.standard-motion-viewer #arenaMenu button{min-height:0}
body.standard-motion-viewer #arenaSettings{gap:5px}
body.standard-motion-viewer #stage{position:relative;overflow:hidden;background:#70899a;border:1px solid #55798a;touch-action:none;user-select:none;aspect-ratio:9/16}
body.standard-motion-viewer.arena-mode #stage{height:min(67vh,690px);width:100%;aspect-ratio:auto}
body.standard-motion-viewer #stage canvas{display:block;width:100%;height:100%;touch-action:none}
body.standard-motion-viewer.arena-mode #arenaStick{right:18px;bottom:26px;width:126px;height:126px;border:1px solid #bdcbd6a0;background:#14232e45;box-shadow:none}
body.standard-motion-viewer #arenaStick:before{content:'';position:absolute;inset:19%;border:1px solid #bdcbd640;border-radius:50%}
body.standard-motion-viewer #arenaKnob{width:48px;height:48px;border:1px solid #d9eaf1;background:#49677bd9;box-shadow:0 2px 8px #18232f99}
body.standard-motion-viewer #overlay{font:11px monospace;color:#e8f3fa;background:#182b36b5;padding:5px 7px;border-radius:3px;white-space:pre-line}
body.standard-motion-viewer #arenaInfo{font:11px monospace;white-space:pre-line;color:#e8f3fa}
body.standard-motion-viewer #stdPanel{display:flex;align-items:center;gap:8px;padding:2px 4px}
body.standard-motion-viewer #stdRadar{width:104px;height:88px;flex:none}
body.standard-motion-viewer #stdStatus{font:12px system-ui;color:#ffd091;line-height:1.4}
body.standard-motion-viewer #stdDisplay{display:flex;gap:5px;flex-wrap:wrap;margin:5px 0}
body.standard-motion-viewer:not(.arena-mode) #stdPanel,body.standard-motion-viewer:not(.arena-mode) #stdDisplay{display:none}
body.standard-motion-viewer #arenaHint{font-size:12px;color:#aabfcb;line-height:1.6}
body.standard-motion-viewer.arena-mode #stage.stdTall{height:auto;aspect-ratio:9/21;max-height:80vh;width:auto;margin:auto}
@media(min-width:700px){body.standard-motion-viewer main{max-width:700px}}
`;

// Shared mandatory rigid-leg constraint. Bind rotations of Standard and BirdLeg
// are identity. Work in parent-local axes, never in camera/world axes.
function enforceLegs(o,legs,joints,math){
 const {quat,qm13,mm,tr,mv,add,sub,unit}=math;
 function twist(q,axis){
  const d=q[0]*axis[0]+q[1]*axis[1]+q[2]*axis[2],w=q[3],n=Math.hypot(d,w);
  return n<1e-6?[0,0,0,1]:[axis[0]*d/n,axis[1]*d/n,axis[2]*d/n,w/n];
 }
 for(const L of legs){
  const [h,k,f]=L.names,par=joints[h][0];
  const u=sub(joints[k][1],joints[h][1]),v=sub(joints[f][1],joints[k][1]);
  if(Math.hypot(...u)<1e-8||!o.M[par])continue;
  const hipLocal=mm(tr(o.M[par]),o.M[h]),kneeLocal=mm(tr(o.M[h]),o.M[k]),footLocal=mm(tr(o.M[k]),o.M[f]);
  const hipSwing=mm(hipLocal,tr(qm13(twist(quat(hipLocal),unit(u)))));
  const kneeHinge=qm13(twist(quat(kneeLocal),[1,0,0]));
  o.M[h]=mm(o.M[par],hipSwing);
  o.M[k]=mm(o.M[h],kneeHinge);
  o.M[f]=mm(o.M[k],footLocal);
  o.P[k]=add(o.P[h],mv(o.M[h],u));
  o.P[f]=add(o.P[k],mv(o.M[k],v));
 }
 return o;
}
g.SeraMotionViewerStandard=Object.freeze({version:'1.1.0',enforceLegs,defaults,advance,warp,camera,radar,css,route:route.map(x=>Object.freeze(x.slice()))});
})(globalThis);
