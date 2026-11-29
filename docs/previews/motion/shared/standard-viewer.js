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
// Rigid-leg retargeting: solve ankle target in mechanical joint coordinates.
function retargetLegs(o,legs,joints,math,options={}){
 const {quat,qm13,mm,tr,mv,add,sub,unit}=math, dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0), mul=(a,k)=>a.map(x=>x*k), cross=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]], length=a=>Math.hypot(...a), lim=(x,l,h)=>Math.max(l,Math.min(h,x)), rad=Math.PI/180;
 const rx=t=>qm13([Math.sin(t/2),0,0,Math.cos(t/2)]), ry=t=>qm13([0,Math.sin(t/2),0,Math.cos(t/2)]), rz=t=>qm13([0,0,Math.sin(t/2),Math.cos(t/2)]), euler=(x,y,z)=>mm(rz(z*rad),mm(ry(y*rad),rx(x*rad)));
 const I=rx(0), bird=legs[0].names[0].startsWith('Bird_'), baseW=bird?ry(-20*rad):I, slide=!!options.slide;
 function fromTo(a,b){a=unit(a);b=unit(b);let c=cross(a,b),d=lim(dot(a,b),-1,1);if(d<-.999999)return [...unit(cross(a,Math.abs(a[0])<.8?[1,0,0]:[0,0,1])),0];return unit([...c,1+d]);}
 function qmul(a,b){let c=add(add(mul(a.slice(0,3),b[3]),mul(b.slice(0,3),a[3])),cross(a,b));return [...c,a[3]*b[3]-dot(a.slice(0,3),b.slice(0,3))]}
 function noTwistMap(r,d,axis){let q=fromTo(r,d),rn=unit(r),A=dot(q.slice(0,3),axis),B=dot(add(mul(rn,q[3]),cross(q.slice(0,3),rn)),axis),n=Math.hypot(A,B);if(n<1e-8)return qm13(q);return qm13(unit(qmul(q,[...mul(rn,-A/n),B/n])));}
 const chains=legs.map((L,i)=>{
  const [h,k,f]=L.names,par=joints[h][0],bu=sub(joints[k][1],joints[h][1]),bv=sub(joints[f][1],joints[k][1]);
  let u=bu,v=bv,H0=I,K0=I;
  if(bird){
   u=[0,-length(bu),0];v=mul([0,-7,1],length(bv)/Math.sqrt(50));
   const angles=i===0?[46.8194634,19.4724423,-16.1718652,-27.6566502,.1703077,.1884580]:[5.9248371,.0870578,29.5430077,-25.0917327,-1.1875506,-1.1158978];
   H0=mm(baseW,euler(...angles.slice(0,3)));H0=mm(qm13(fromTo(mv(H0,u),bu)),H0);
   K0=mm(H0,euler(...angles.slice(3)));K0=mm(qm13(fromTo(mv(K0,v),bv)),K0);
  }
  const W=mm(o.M[par],baseW), Fm=o.M[f],goal=o.P[f].slice(),sole=Math.min(...L.verts.map(p=>mv(Fm,p)[1]));
  const ground=Math.max(0,goal[1]+sole);goal[1]=ground-sole;
  const A=u[1]*v[1]+u[2]*v[2],B=u[2]*v[1]-u[1]*v[2],phi=Math.atan2(B,A),R=Math.hypot(A,B),C=dot(u,u)+dot(v,v)+2*u[0]*v[0];
  const reach=t=>Math.sqrt(Math.max(0,C+2*R*Math.cos(t-phi)));
  const maxReach=reach(Math.min(0,phi-10*rad)),minReach=reach(phi-(slide?108:120)*rad),comfort=reach(phi-(slide?58:bird?72:63)*rad);
  return {L,h,k,f,W,H0,K0,u,v,Fm,goal,ground,original:o.P[f].slice(),phi,R,C,maxReach,minReach,comfort};
 });
 // Preserve the intended low-support and airborne phases; lift overly compressed pelvis
 // only when the desired ankle positions still fit within the fixed link lengths.
 // Keep an intentional flight phase, but remove the erroneous idle-derived
 // floor offset that can leave both A feet more than 30 cm above the arena.
 // Adjust the two targets together, not the upper body or relative swing height.
 const flightCap=slide?0:bird?(options.flightCap??.095):.055;
 const common=Math.max(0,Math.min(...chains.map(c=>c.ground))-flightCap);
 for(const c of chains){c.goal[1]-=common;c.ground-=common;}
 const right=unit(sub(o.P[chains[1].h],o.P[chains[0].h]));
 const horizontal=unit([right[0],0,right[2]]),gap=dot(sub(chains[1].goal,chains[0].goal),horizontal),minGap=slide?.18:bird?.19:.16;
 if(gap<minGap){let pad=(minGap-gap)/2;chains[0].goal=sub(chains[0].goal,mul(horizontal,pad));chains[1].goal=add(chains[1].goal,mul(horizontal,pad))}
 // Only suppress pathological target jumps across adjacent rendered frames.
 // The previous point is transformed into this frame's local space by the
 // viewer. Normal swing motion is unchanged below the speed cap.
 if(!slide&&options.previous&&options.dt>0){
   const capStep=(bird?9:10)*Math.min(options.dt,.1);
   for(let i=0;i<chains.length;i++){const c=chains[i],prev=options.previous[i];if(!prev||prev.some(x=>!Number.isFinite(x)))continue;
     const delta=sub(c.goal,prev),d=length(delta);
     if(d>capStep)c.goal=add(prev,mul(delta,capStep/d));
     const sole=Math.min(...c.L.verts.map(p=>mv(c.Fm,p)[1]));
     c.goal[1]=Math.max(c.goal[1],-sole);c.ground=c.goal[1]+sole;
   }
 }
 // Choose a common pelvis height using the two reachable vertical intervals.
 // Excess flight correction also moves the pelvis, rather than stranding feet
 // beyond their reach. Keep a low knee bend margin for the supporting leg.
 let want=0,cap=slide?.14:bird?.12:.14,lower=slide?0:-.22;
 for(const c of chains){let d=sub(c.goal,o.P[c.h]),xz=Math.hypot(d[0],d[2]),down=Math.max(0,-d[1]),support=lim(1-c.ground/.15,0,1);
   want=Math.max(want,(Math.sqrt(Math.max(0,c.comfort*c.comfort-xz*xz))-down)*support);
   cap=Math.min(cap,Math.sqrt(Math.max(0,c.maxReach*c.maxReach-xz*xz))-down);
 }
 let lift=lim(want,lower,Math.max(lower,cap));
 if(lift!==0)for(const n of Object.keys(o.P))o.P[n]=add(o.P[n],[0,lift,0]);
 let worst=0,twistError=0,kneeError=0,soleMin=Infinity,overBend=0;
 function solve(c){
  const H=o.P[c.h],d0=sub(c.goal,H),dy=d0[1],xz=Math.hypot(d0[0],d0[2]),maxXz=Math.sqrt(Math.max(0,c.maxReach*c.maxReach-dy*dy));
  let d=d0.slice();if(xz>maxXz&&xz>1e-8){d[0]*=maxXz/xz;d[2]*=maxXz/xz;}
  const n=length(d),dist=lim(n,c.minReach,c.maxReach);
  if(n<1e-8)d=[0,-dist,0];else d=mul(d,dist/n);
  const theta=Math.min(0,c.phi-Math.acos(lim((dist*dist-c.C)/(2*c.R),-1,1)));overBend=Math.max(overBend,Math.abs(theta)/rad);
  const knee=rx(theta),r=add(c.u,mv(knee,c.v)),local=mv(tr(c.W),d),hip=noTwistMap(r,local,unit(c.u)),Hm=mm(c.W,hip),Km=mm(Hm,knee);
  o.M[c.h]=mm(Hm,tr(c.H0));o.M[c.k]=mm(Km,tr(c.K0));o.M[c.f]=c.Fm;
  o.P[c.k]=add(H,mv(Hm,c.u));o.P[c.f]=add(o.P[c.k],mv(Km,c.v));
  c.twist=Math.abs(dot(quat(hip).slice(0,3),unit(c.u)));c.kneeError=Math.max(Math.abs(quat(knee)[1]),Math.abs(quat(knee)[2]));
 }
 for(const c of chains)solve(c);
 // Re-evaluate the solved joints, not merely the requested feet. Increase
 // lateral separation only if the knees/ankles actually cross. Refit both
 // legs in the allowed joint subspace, never rotate the knee off-axis.
 if(!slide){
   const axes=[horizontal,unit([o.M.Waist[0][0],0,o.M.Waist[2][0]])];
   for(let pass=0;pass<4;pass++){
     let correction=[0,0,0],maxNeed=0;
     for(const axis of axes){
       const kneeGap=dot(sub(o.P[chains[1].k],o.P[chains[0].k]),axis),footGap=dot(sub(o.P[chains[1].f],o.P[chains[0].f]),axis);
       const need=Math.max(0,.075-kneeGap,.12-footGap);
       if(need>maxNeed){maxNeed=need;correction=mul(axis,Math.min(.12,need*.62))}
     }
     if(maxNeed<.002)break;
     chains[0].goal=sub(chains[0].goal,correction);chains[1].goal=add(chains[1].goal,correction);
     for(const c of chains)solve(c);
   }
 }
 for(const c of chains){worst=Math.max(worst,length(sub(o.P[c.f],c.goal)));twistError=Math.max(twistError,c.twist);kneeError=Math.max(kneeError,c.kneeError);soleMin=Math.min(soleMin,...c.L.verts.map(p=>add(o.P[c.f],mv(c.Fm,p))[1]));}
 // If an unreachable target still penetrates, raise the whole rig, never bend the knee sideways.
 let armourMin=soleMin;
 if(options.parts)for(const part of options.parts){if(!chains.some(c=>[c.h,c.k,c.f].includes(part.group)))continue;for(const p of part.v)armourMin=Math.min(armourMin,add(o.P[part.group],mv(o.M[part.group],sub(p,joints[part.group][1])))[1]);}
 const floorFix=Math.max(0,-armourMin);
 if(floorFix>1e-6)for(const n of Object.keys(o.P))o.P[n]=add(o.P[n],[0,floorFix,0]);
 o.legReview={lift:lift+floorFix,ankleError:Math.max(...chains.map(c=>length(sub(o.P[c.f],c.goal)))),sourceError:Math.max(...chains.map(c=>length(sub(o.P[c.f],c.original)))),commonFlightCorrection:common,maxKneeFlex:overBend,twistError,kneeError,soleMin:soleMin+floorFix};
 return o;
}
g.SeraMotionViewerStandard=Object.freeze({version:'1.3.1',enforceLegs,retargetLegs,defaults,advance,warp,camera,radar,css,route:route.map(x=>Object.freeze(x.slice()))});
})(globalThis);
