(async function viewer(){
 const $=id=>document.getElementById(id), std=globalThis.SeraMotionViewerStandard;
 if(!std)throw Error("共通ビューア基盤が読み込めません");
 const T=await import("three"), {GLTFLoader}=await import("three/addons/loaders/GLTFLoader.js");
 const rad=Math.PI/180, deg=180/Math.PI, clamp=(x,a,b)=>Math.min(b,Math.max(a,x)), wrap=(x,n)=>((x%n)+n)%n;
 const names=["Waist","Torso","Chest","Neck","Head","Shoulder_L","UpperArm_L","Forearm_L","Hand_L","Shoulder_R","UpperArm_R","Forearm_R","Hand_R","Thigh_L","LowerLeg_L","Foot_L","Thigh_R","LowerLeg_R","Foot_R"], parents=[-1,0,1,2,3,2,5,6,7,2,9,10,11,0,13,14,0,16,17];
 const binds=[[0,1.05102907,0],[0,.14720738,-.0189945],[0,.13296151,.0063315],[0,.24059701,.0316575],[0,.03640613,0],[-.26434014,.15037313,.075978],[0,0,0],[-.2443326,0,0],[-.26908876,0,0],[.26434014,.15037313,.075978],[0,0,0],[.2443326,0,0],[.26908876,0,0],[-.17411626,-.00474863,0],[0,-.24376277,.03482325],[0,-.56825216,.03324038],[.17411626,-.00474863,0],[0,-.24376277,.03482325],[0,-.56825216,.03324038]];
 const zipSHA="8fd3b36a94e507ec30dde3e131c4575db2ff479e135a7e48a904bd0cf8aa459f", gdSHA="e0c40990bcd291bd47a75874f7aa2660871a0925d9cb765231473214557b8715";
 async function hash(buf){return Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256",buf)),v=>v.toString(16).padStart(2,"0")).join("")}
 async function inflate(buf,type){return await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream(type))).arrayBuffer()}
 async function parseBank(text,expected){
   const h=text.match(/const HEADINGS\s*=\s*(\[[0-9,\s]+\])/), d=text.match(/const DATA\s*=\s*"([A-Za-z0-9+/=]+)"/);
   if(!h||!d)throw Error("モーション形式不一致");
   const headings=JSON.parse(h[1]), data=Uint8Array.from(atob(d[1]),x=>x.charCodeAt(0)), raw=await inflate(data,"deflate");
   if(headings.length!==expected||headings[0]!==0||headings.some((x,i)=>x<0||x>=360||(i&&x<=headings[i-1]))||raw.byteLength!==expected*32*266)throw Error("方向数またはフレームサイズ不一致");
   return {headings,data:new DataView(raw)};
 }
 async function candidateBytes(file){
   const bytes=await file.arrayBuffer(),sha=await hash(bytes);
   if(sha===gdSHA)return bytes;
   if(sha!==zipSHA)throw Error("台帳登録のR17.7 draft3とSHA-256が一致しません");
   const d=new DataView(bytes), decoder=new TextDecoder();
   for(let i=0;i+30<=d.byteLength&&d.getUint32(i,true)===0x04034b50;){
     const flags=d.getUint16(i+6,true),method=d.getUint16(i+8,true),n=d.getUint32(i+18,true),nl=d.getUint16(i+26,true),extra=d.getUint16(i+28,true),start=i+30+nl+extra;
     if(flags&8||start+n>d.byteLength)throw Error("ZIP形式不一致");
     if(decoder.decode(bytes.slice(i+30,i+30+nl))==="candidate/sera_r177_motion_data.gd"){
       const raw=method===8?await inflate(bytes.slice(start,start+n),"deflate-raw"):method===0?bytes.slice(start,start+n):null;
       if(!raw||await hash(raw)!==gdSHA)throw Error("ZIP内候補の原本ハッシュ不一致");
       return raw;
     }i=start+n;
   }throw Error("候補ファイルがZIP内にありません");
 }
 const renderer=new T.WebGLRenderer({antialias:true});renderer.setPixelRatio(Math.min(devicePixelRatio,1.7));renderer.outputColorSpace=T.SRGBColorSpace;renderer.toneMapping=T.ACESFilmicToneMapping;renderer.toneMappingExposure=1.15;$("view").append(renderer.domElement);
 const scene=new T.Scene();scene.background=new T.Color("#70899a");scene.fog=new T.Fog("#70899a",20,60);
 const camera=new T.PerspectiveCamera(61,1,.03,100),ambient=new T.HemisphereLight(0xe7f5ff,0x4a5260,2.1),key=new T.DirectionalLight(0xfff5e6,2.7),fill=new T.DirectionalLight(0xb0d8ff,1.1);
 key.position.set(-4,8,6);fill.position.set(4,4,-6);scene.add(ambient,key,fill);
 const floor=new T.Mesh(new T.PlaneGeometry(100,100),new T.MeshStandardMaterial({color:0x536678,roughness:1}));floor.rotation.x=-Math.PI/2;floor.position.y=-.015;scene.add(floor,new T.GridHelper(80,20,0xa2bdcd,0x7b91a3));
 const actor=new T.Group();scene.add(actor);const bones=[];
 for(let i=0;i<names.length;i++){const g=new T.Group();g.name=names[i];g.position.fromArray(binds[i]);(parents[i]<0?actor:bones[parents[i]]).add(g);bones.push(g)}
 const target=new T.Group(),targetMesh=new T.Mesh(new T.CapsuleGeometry(.28,.7,4,8),new T.MeshStandardMaterial({color:0xff7f49}));targetMesh.position.y=.65;target.add(targetMesh);scene.add(target);
 const loader=new GLTFLoader(), edges=[], covers=[];
 function decor(mesh){
   const materials=Array.isArray(mesh.material)?mesh.material:[mesh.material];for(const m of materials){m.flatShading=true;m.needsUpdate=true}
   const edge=new T.LineSegments(new T.EdgesGeometry(mesh.geometry,32),new T.LineBasicMaterial({color:0x1b2730,transparent:true,opacity:.7}));edge.visible=false;mesh.add(edge);edges.push(edge);return mesh;
 }
 const [white,swordData,shieldData,bank0]=await Promise.all([loader.loadAsync("./white.glb"),loader.loadAsync("./wr04.glb"),loader.loadAsync("./wl03.glb"),fetch("./r176.gd").then(r=>{if(!r.ok)throw Error("R17.6取得失敗 "+r.status);return r.text()}).then(t=>parseBank(t,124))]);
 let count=0;white.scene.traverse(n=>{if(!n.isMesh)return;const i=names.indexOf(n.name.split("__")[1]);if(i<0)throw Error("未知の機体メッシュ: "+n.name);const mesh=decor(new T.Mesh(n.geometry,n.material));mesh.name=n.name;bones[i].add(mesh);if(i===5||i===9)covers.push({mesh,i});count++});
 if(count!==23)throw Error("White R9 メッシュ数不一致: "+count);
 function weapon(gltf,hand){const g=new T.Group();g.add(gltf.scene);const meshes=[];gltf.scene.traverse(n=>{if(n.isMesh)meshes.push(n)});if(!meshes.length)throw Error("装備GLBが空です");meshes.forEach(decor);bones[hand].add(g);return g}
 const sword=weapon(swordData,12),shield=weapon(shieldData,8);
 sword.position.set(.134,-.10925,.040);sword.rotation.x=Math.PI/2;sword.scale.setScalar(1.62);
 const shTilt=new T.Quaternion().setFromAxisAngle(new T.Vector3(0,0,1),13.6*rad);
 shield.quaternion.copy(shTilt).multiply(new T.Quaternion().setFromRotationMatrix(new T.Matrix4().makeBasis(new T.Vector3(0,0,1),new T.Vector3(1,0,0),new T.Vector3(0,1,0))));
 shield.position.set(0,.082,0).add(new T.Vector3(0,.06432922184467316,0).applyQuaternion(shTilt));
 const banks={"R17.6":bank0};let version="R17.6",mode="arena",phase=0,heading=0,paused=false,sweep=false,bodyYaw=0,cam= {yaw:0,focus:[0,.85,0],radius:7.5},enemy=std.defaults(),keys=new Set(),joy=[0,0],pointer=null,last=performance.now(),travel=0;
 const qa=new T.Quaternion(),qb=new T.Quaternion(),qc=new T.Quaternion(),qd=new T.Quaternion(),inv=new T.Quaternion(),eu=new T.Euler(0,0,0,"YXZ"),rot=new T.Quaternion(),v=new T.Vector3(),r0=new T.Vector3(),r1=new T.Vector3(),r2=new T.Vector3(),r3=new T.Vector3();
 function sample(){
   const b=banks[version],hs=b.headings,d=b.data,h=wrap(heading,360),p=wrap(phase,1)*32;
   let ai=0;while(ai+1<hs.length&&hs[ai+1]<=h)ai++;const bi=(ai+1)%hs.length,a=(h-hs[ai])/((bi===0?360:hs[bi])-hs[ai]),pi=Math.floor(p),pj=(pi+1)%32,f=p-pi;
   const o=(i,j)=>(i*32+j)*266, offsets=[o(ai,pi),o(ai,pj),o(bi,pi),o(bi,pj)];
   function readQ(q,base,i){const x=base+(i<13?i*8:164+(i-13)*8);return q.set(d.getInt16(x,true),d.getInt16(x+2,true),d.getInt16(x+4,true),d.getInt16(x+6,true)).normalize()}
   for(let i=0;i<19;i++){readQ(qa,offsets[0],i).slerp(readQ(qb,offsets[1],i),f);readQ(qc,offsets[2],i).slerp(readQ(qd,offsets[3],i),f);bones[i].quaternion.copy(qa.slerp(qc,a))}
   function readP(out,base){const x=base+158;return out.set(d.getInt16(x,true),d.getInt16(x+2,true),d.getInt16(x+4,true)).multiplyScalar(.0001)}
   readP(r0,offsets[0]).lerp(readP(r1,offsets[1]),f);readP(r2,offsets[2]).lerp(readP(r3,offsets[3]),f);bones[0].position.fromArray(binds[0]).add(r0.lerp(r2,a));
   for(const {mesh,i} of covers){inv.copy(bones[i].quaternion).invert();eu.setFromQuaternion(bones[i].quaternion,"YXZ");eu.y=0;mesh.position.set(i===5?-.020:.020,0,0).applyQuaternion(inv);mesh.quaternion.copy(inv).multiply(rot.setFromEuler(eu))}
 }
 function cycle(h){const x=clamp((90-Math.abs(wrap(h,360)-180))/45,0,1),t=x*x*(3-2*x);return (4.0625/1.875)*(1-t)+2.10*t}
 function setMode(m){mode=m;$("arena").classList.toggle("active",m==="arena");$("inspect").classList.toggle("active",m==="inspect");target.visible=m==="arena";if(m==="inspect"){actor.position.set(0,0,0);bodyYaw=0;actor.rotation.y=0;cam.focus=[0,.85,0];$("follow").checked=false}else{$("follow").checked=true;enemy=std.defaults()}sweep=false;$("sweep").classList.remove("active");keys.clear();joy=[0,0]}
 function setPaused(p){paused=p;$("pause").textContent=p?"再生":"一時停止";$("pause").classList.toggle("active",p)}
 $("arena").onclick=()=>setMode("arena");$("inspect").onclick=()=>setMode("inspect");$("pause").onclick=()=>setPaused(!paused);
 $("reset").onclick=()=>{setMode("arena");setPaused(false);phase=heading=bodyYaw=travel=0;actor.position.set(0,0,0);cam={yaw:0,focus:[0,.85,0],radius:7.5};$("zoom").value=1;$("pitch").value=12};
 function selectAngle(h){if(mode!=="inspect")setMode("inspect");heading=wrap(h,360);sweep=false;$("sweep").classList.remove("active")}
 $("angle").oninput=e=>selectAngle(+e.target.value);
 for(const h of [0,45,80,90,135,180,225,252,270,280,315]){const b=document.createElement("button");b.textContent=h+"°";b.onclick=()=>selectAngle(h);$("presets").append(b)}
 $("phase").oninput=e=>{setPaused(true);phase=+e.target.value};$("step").onclick=()=>{setPaused(true);phase=wrap(phase+1/32,1)};
 $("sweep").onclick=()=>{if(mode!=="inspect")setMode("inspect");sweep=!sweep;$("sweep").classList.toggle("active",sweep)};
 $("version").onchange=e=>{if(banks[e.target.value])version=e.target.value;else e.target.value=version};
 $("candidate").onchange=async e=>{const f=e.target.files[0];if(!f)return;$("message").textContent="原本照合中…";try{const bytes=await candidateBytes(f);banks["R17.7"]=await parseBank(new TextDecoder().decode(bytes),180);$("version").options[1].disabled=false;$("version").value=version="R17.7";$("message").textContent="R17.7 draft3原本一致・未承認。版の切替で比較できます。"}catch(err){$("message").textContent=String(err)}finally{e.target.value=""}};
 $("warp").onclick=()=>std.warp(enemy);$("ratio").onclick=()=>$("stage").classList.toggle("tall");
 $("views").querySelectorAll("[data-yaw]").forEach(b=>b.onclick=()=>{$("follow").checked=false;cam.yaw=+b.dataset.yaw*rad+bodyYaw});
 const keyMap={w:[0,-1],a:[-1,0],s:[0,1],d:[1,0],arrowup:[0,-1],arrowleft:[-1,0],arrowdown:[0,1],arrowright:[1,0]};
 window.addEventListener("keydown",e=>{const k=e.key.toLowerCase();if(keyMap[k]&&!/INPUT|SELECT|BUTTON|TEXTAREA/.test(document.activeElement?.tagName)){keys.add(k);e.preventDefault()}});
 window.addEventListener("keyup",e=>keys.delete(e.key.toLowerCase()));window.addEventListener("blur",()=>{keys.clear();joy=[0,0];pointer=null;$("stick").style.display="none"});
 const stage=$("stage");
 stage.addEventListener("pointerdown",e=>{if(pointer!==null)return;const b=stage.getBoundingClientRect(),x=e.clientX-b.left,y=e.clientY-b.top;pointer={id:e.pointerId,x:e.clientX,y:e.clientY,ox:e.clientX,oy:e.clientY,kind:mode==="arena"&&x>b.width/2?"stick":"camera"};stage.setPointerCapture(e.pointerId);if(pointer.kind==="stick"){$("stick").style.display="block";$("stick").style.left=x+"px";$("stick").style.top=y+"px";$("knob").style.transform="translate(-50%,-50%)"}else $("follow").checked=false});
 stage.addEventListener("pointermove",e=>{if(!pointer||pointer.id!==e.pointerId)return;if(pointer.kind==="stick"){let x=e.clientX-pointer.ox,y=e.clientY-pointer.oy,n=Math.max(56,Math.hypot(x,y));joy=[x/n,y/n];$("knob").style.transform="translate(calc(-50% + "+(joy[0]*40)+"px),calc(-50% + "+(joy[1]*40)+"px))"}else{cam.yaw-=(e.clientX-pointer.x)*.009;$("pitch").value=clamp(+$("pitch").value+(e.clientY-pointer.y)*.35,0,65)}pointer.x=e.clientX;pointer.y=e.clientY});
 function release(e){if(pointer?.id===e.pointerId){pointer=null;joy=[0,0];$("stick").style.display="none"}}for(const k of ["pointerup","pointercancel","lostpointercapture"])stage.addEventListener(k,release);
 stage.addEventListener("wheel",e=>{e.preventDefault();$("zoom").value=clamp(+$("zoom").value*Math.exp(e.deltaY*.001),.5,2)},{passive:false});
 function resize(){const w=stage.clientWidth,h=stage.clientHeight;if(w&&h){renderer.setSize(w,h,false);camera.aspect=w/h;camera.updateProjectionMatrix()}}new ResizeObserver(resize).observe(stage);resize();
 function draw(now){
   const delta=Math.min(.05,Math.max(0,(now-last)/1000));last=now;const dt=paused?0:delta*(+$("playSpeed").value);
   let speed=0;
   if(mode==="arena"){
     if(dt)std.advance(enemy,dt,$("enemy").value);target.position.fromArray(enemy.pos);
     const dx=enemy.pos[0]-actor.position.x,dz=enemy.pos[2]-actor.position.z;if(Math.hypot(dx,dz)>.01)bodyYaw=Math.atan2(-dx,-dz);
     actor.rotation.y=bodyYaw;
     let x=joy[0],y=joy[1];for(const k of keys){x+=keyMap[k][0];y+=keyMap[k][1]}let n=Math.hypot(x,y);if(n>.08){x/=Math.max(1,n);y/=Math.max(1,n);v.set(x,0,y).applyAxisAngle(new T.Vector3(0,1,0),cam.yaw);heading=wrap(Math.atan2(v.x*Math.cos(bodyYaw)-v.z*Math.sin(bodyYaw),-(v.x*Math.sin(bodyYaw)+v.z*Math.cos(bodyYaw)))*deg,360);speed=4.0625*Math.min(1,n);if(dt){actor.position.addScaledVector(v,4.0625*dt);travel+=speed*dt}}
   }else{bodyYaw=0;actor.rotation.y=0;speed=4.0625;if(sweep&&dt)heading=wrap(heading+dt*45,360)}
   if(dt&&speed>0)phase=wrap(phase+dt*speed/cycle(heading),1);
   sample();sword.visible=$("sword").checked;shield.visible=$("shield").checked;for(const e of edges)e.visible=$("outline").checked;key.intensity=$("shade").checked?2.7:0;fill.intensity=$("shade").checked?1.1:0;ambient.intensity=$("shade").checked?2.1:3;
   const pos=actor.position.toArray();cam=std.camera(cam,pos,enemy.pos,delta,$("follow").checked&&mode==="arena",$("close").checked,mode==="inspect");
   const r=cam.radius*(+$("zoom").value),pitch=+$("pitch").value*rad;camera.position.set(cam.focus[0]+Math.sin(cam.yaw)*r*Math.cos(pitch),cam.focus[1]+Math.sin(pitch)*r,cam.focus[2]+Math.cos(cam.yaw)*r*Math.cos(pitch));camera.lookAt(...cam.focus);renderer.render(scene,camera);
   $("radar").style.display=mode==="arena"?"block":"none";if(mode==="arena")std.radar($("radar"),pos,enemy.pos,cam.yaw,bodyYaw,bodyYaw);
   $("angle").value=Math.floor(heading);$("angleVal").textContent=Math.round(heading)%360+"°";$("phase").value=phase;$("phaseVal").textContent=Math.floor(phase*100)+"%";
   $("hud").textContent=version+" | WHITE R9\n"+Math.round(heading)%360+"° / "+Math.floor(phase*100)+"%\n"+speed.toFixed(2)+" m/s  "+(paused?"PAUSE":mode==="arena"?"ARENA":"INSPECT")+"\n周期 "+cycle(heading).toFixed(3)+" m";
   requestAnimationFrame(draw);
 }
 sample();$("loading").hidden=true;requestAnimationFrame(draw);
})().catch(e=>{console.error(e);document.getElementById('loading').textContent='起動失敗: '+e.message;});
