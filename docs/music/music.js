'use strict';
const official=/^https:\/\/raw\.githubusercontent\.com\/shejklgaia-png\/-\/[0-9a-f]{40}\/(?:BGM\/[a-z0-9_]+\.ogg|assets\/neural_flow_loop\.ogg|opening\/audio\/phase_lock_r03\/phase_(?:op|battle)\.ogg)$/;
function checkedMusicPath(value){
 if(typeof value!=='string')return null;
 if(official.test(value))return value;
 return /^media\/bgm\/[a-z0-9][a-z0-9_-]*\.(?:mp3|ogg)$/i.test(value)?value:null;
}
function tracksFromCatalog(catalog){
 if(catalog?.schema!=='sera.portal.bgm.v1'||!Array.isArray(catalog.tracks))throw Error('bad catalogue');
 const seen=new Set(),songs=[];
 for(const track of catalog.tracks){
  if(!track||typeof track.id!=='string'||!track.id||seen.has(track.id)||typeof track.title!=='string'||!track.title.trim())continue;
  const src=checkedMusicPath(track.src);if(!src)continue;
  seen.add(track.id);songs.push({id:track.id,title:track.title.trim(),src,category:typeof track.category==='string'?track.category.trim():'制作曲'});
 }
 return songs;
}
function run(){
 const by=(id)=>document.getElementById(id),input=by('filter'),audio=by('audio'),player=by('player'),status=by('status'),list=by('catalog');
 let songs=[],active='';
 function select(track){
  player.hidden=false;active=track.id;by('current').textContent=track.title;by('audio-message').textContent='';
  for(const b of list.querySelectorAll('button'))b.setAttribute('aria-pressed',String(b.dataset.id===active));
  if(audio.getAttribute('src')!==track.src)audio.src=track.src;
  audio.play().catch(error=>{if(active===track.id&&error?.name!=='AbortError')by('audio-message').textContent='再生できない場合はプレイヤーの再生ボタンをお試しください。';});
 }
 function draw(){
  const filter=input.value.normalize('NFKC').toLocaleLowerCase('ja').trim();
  const groups=new Map();let found=0;list.replaceChildren();
  for(const track of songs){
   if(!track.title.normalize('NFKC').toLocaleLowerCase('ja').includes(filter))continue;
   const group=track.category||'制作曲';
   if(!groups.has(group)){
    const section=document.createElement('section'),h=document.createElement('h2'),ul=document.createElement('ul');
    section.className='group';h.textContent=group;section.append(h,ul);list.append(section);groups.set(group,ul);
   }
   const li=document.createElement('li'),b=document.createElement('button'),mark=document.createElement('span'),label=document.createElement('span');
   b.type='button';b.className='track';b.dataset.id=track.id;b.setAttribute('aria-pressed',String(track.id===active));
   mark.className='mark';mark.setAttribute('aria-hidden','true');mark.textContent='▶';
   label.className='title';label.textContent=track.title;b.append(mark,label);
   b.addEventListener('click',()=>select(track));li.append(b);groups.get(group).append(li);found++;
  }
  status.textContent=found?found+'件の音源':'一致する音源はありません。';
 }
 input.addEventListener('input',draw);audio.addEventListener('error',()=>{by('audio-message').textContent='この音源を読み込めませんでした。';});
 fetch('bgm-catalog.json',{cache:'no-cache'}).then(r=>{if(!r.ok)throw Error(r.status);return r.json();}).then(c=>{songs=tracksFromCatalog(c);draw();}).catch(()=>{status.textContent='曲目を読み込めませんでした。ページを再読み込みしてください。';});
}
if(typeof document!=='undefined')run();
if(typeof module!=='undefined')module.exports={checkedMusicPath,tracksFromCatalog};
