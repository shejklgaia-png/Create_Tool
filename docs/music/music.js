'use strict';
const official=/^https:\/\/raw\.githubusercontent\.com\/shejklgaia-png\/-\/[0-9a-f]{40}\/(?:BGM\/[a-z0-9_]+\.ogg|assets\/neural_flow_loop\.ogg|opening\/audio\/phase_lock_r03\/phase_(?:op|battle)\.ogg)$/;
const atlas=/^https:\/\/raw\.githubusercontent\.com\/shejklgaia-png\/bgm\/[0-9a-f]{40}\/battle-atlas\/(?:areas|bosses)\/[a-z0-9][a-z0-9-]*\/[a-z0-9][a-z0-9-]*\.mp3$/;
const homeLights=/^https:\/\/raw\.githubusercontent\.com\/shejklgaia-png\/bgm\/[0-9a-f]{40}\/home-lights(?:-watch)?\/(starter|base|nexus)\/\1-0[1-3]\.mp3$/;
function checkedMusicPath(value){
 if(typeof value!=='string')return null;
 if(official.test(value)||atlas.test(value)||homeLights.test(value))return value;
 return /^media\/bgm\/[a-z0-9][a-z0-9_-]*\.(?:mp3|ogg)$/i.test(value)?value:null;
}
const modes={area:'エリア',boss:'ボス',hub:'拠点'};
const hubKeywords={starter:'初期拠点',base:'BASE ベース',nexus:'NEXUS ネクサス'};
const mixName=track=>track.mix==='watch'?'静かな警戒':'通常版';
function tracksFromCatalog(catalog){
 if(catalog?.schema!=='sera.portal.bgm.v1'||!Array.isArray(catalog.tracks))throw Error('bad catalogue');
 const seen=new Set(),songs=[];
 for(const track of catalog.tracks){
  if(!track||typeof track.id!=='string'||!track.id||seen.has(track.id)||typeof track.title!=='string'||!track.title.trim())continue;
  const src=checkedMusicPath(track.src);if(!src)continue;
  const song={id:track.id,title:track.title.trim(),src,category:typeof track.category==='string'?track.category.trim():'制作曲'};
  for(const mode of Object.keys(modes)){
   const id=track[mode+'Id'],name=track[mode+'Name'];
   if(typeof id==='string'&&id.trim()&&typeof name==='string'&&name.trim()){
    song[mode+'Id']=id.trim();song[mode+'Name']=name.trim();
   }
  }
  if(song.hubId&&track.mix==='watch')song.mix='watch';
  seen.add(track.id);songs.push(song);
 }
 return songs;
}
function selectionFromURL(search){
 const params=new URLSearchParams(search);
 for(const mode of Object.keys(modes)){
  if(params.get(mode))return {mode,id:params.get(mode)};
 }
 const group=params.get('group');
 return {mode:Object.keys(modes).includes(group)?group:'all',id:''};
}
const normalize=text=>text.normalize('NFKC').toLocaleLowerCase('ja').trim();
function run(){
 const by=id=>document.getElementById(id),input=by('filter'),audio=by('audio'),player=by('player'),status=by('status'),list=by('catalog');
 const buttons=document.querySelectorAll('[data-mode]'),picker=by('group'),mixButtons=document.querySelectorAll('[data-mix]');
 let songs=[],active='',mode='all',mix='watch',queue=[];
 function select(track){
  player.hidden=false;active=track.id;
  by('context').textContent=track.hubId?track.hubName+' · '+mixName(track):track.bossName||track.areaName||'試聴';
  by('current').textContent=track.title;by('audio-message').textContent='';
  for(const b of list.querySelectorAll('button.track'))b.setAttribute('aria-pressed',String(b.dataset.id===active));
  if(audio.getAttribute('src')!==track.src)audio.src=track.src;
  audio.play().catch(error=>{if(active===track.id&&error?.name!=='AbortError')by('audio-message').textContent='再生できない場合はプレイヤーの再生ボタンをお試しください。';});
 }
 function draw(){
  const filter=normalize(input.value),groups=new Map();
  list.replaceChildren();queue=[];
  for(const track of songs){
   const id=mode==='all'?(track.category||'制作曲'):track[mode+'Id'];
   if(!id||(picker.value&&picker.value!==id))continue;
   if(mode==='hub'&&mix!=='both'&&(track.mix||'original')!==mix)continue;
   if(filter&&![track.title,track.category,track.areaName,track.bossName,track.hubName,hubKeywords[track.hubId],track.hubId&&mixName(track)].some(text=>typeof text==='string'&&normalize(text).includes(filter)))continue;
   if(!groups.has(id))groups.set(id,[]);
   groups.get(id).push(track);
  }
  for(const [id,tracks] of groups){
   // 同じ曲の警戒・通常版を隣に並べ、連続再生の順序もそろえる。
   const comparing=mode==='hub'&&mix==='both';
   if(comparing)tracks.sort((a,b)=>a.id.slice(-2).localeCompare(b.id.slice(-2))||Number(b.mix==='watch')-Number(a.mix==='watch'));
   const section=document.createElement('section'),h=document.createElement('h2'),count=document.createElement('span'),ul=document.createElement('ul');
   section.className='group';h.textContent=mode==='all'?id:tracks[0][mode+'Name'];
   count.className='count';count.textContent=tracks.length+'件';h.append(count);
   section.append(h,ul);list.append(section);
   for(const track of tracks){
    const li=document.createElement('li'),b=document.createElement('button'),mark=document.createElement('span'),label=document.createElement('span');
    b.type='button';b.className='track';b.dataset.id=track.id;b.setAttribute('aria-pressed',String(track.id===active));
    mark.className='mark';mark.setAttribute('aria-hidden','true');mark.textContent='▶';
    label.className='title';label.textContent=(comparing&&!track.mix?'通常版 · ':'')+track.title;b.append(mark,label);
    b.addEventListener('click',()=>select(track));li.append(b);ul.append(li);queue.push(track);
   }
  }
  const prefix=mode==='all'?'':groups.size+modes[mode]+'・';
  status.textContent=queue.length?prefix+queue.length+'件の音源':'一致する音源はありません。';
 }
 function loadView(resetSearch=true){
  const selection=selectionFromURL(location.search),requested=new URLSearchParams(location.search).get('mix');
  mode=selection.mode;
  const hasWatch=songs.some(track=>track.mix==='watch');
  mix=!hasWatch?'original':mode==='hub'&&['original','both'].includes(requested)?requested:'watch';
  by('hub-mixes').hidden=mode!=='hub'||!hasWatch;
  for(const button of mixButtons)button.setAttribute('aria-pressed',String(button.dataset.mix===mix));
  for(const button of buttons)button.setAttribute('aria-pressed',String(button.dataset.mode===mode));
  by('group-picker').hidden=mode==='all';
  picker.replaceChildren();
  if(mode!=='all'){
   by('group-label').textContent=modes[mode]+'を選択';
   const names=new Map();
   for(const track of songs){
    const id=track[mode+'Id'];
    if(id)names.set(id,track[mode+'Name']);
   }
   picker.add(new Option('すべての'+modes[mode],''));
   for(const [id,name] of names)picker.add(new Option(name,id));
   if(names.has(selection.id))picker.value=selection.id;
  }
  if(resetSearch)input.value='';
  draw();
 }
 function navigate(next,id='',nextMix=mix,resetSearch=true){
  const url=new URL(location.href);
  for(const key of [...Object.keys(modes),'group','mix'])url.searchParams.delete(key);
  if(id)url.searchParams.set(next,id);
  else if(next!=='all')url.searchParams.set('group',next);
  if(next==='hub'&&nextMix!=='watch')url.searchParams.set('mix',nextMix);
  if(url.href!==location.href)history.pushState(null,'',url);
  loadView(resetSearch);
 }
 for(const button of buttons)button.addEventListener('click',()=>navigate(button.dataset.mode));
 for(const button of mixButtons)button.addEventListener('click',()=>navigate('hub',picker.value,button.dataset.mix,false));
 picker.addEventListener('change',()=>navigate(mode,picker.value));
 window.addEventListener('popstate',()=>loadView());
 input.addEventListener('input',draw);
 audio.addEventListener('ended',()=>{
  if(!by('continuous').checked)return;
  const index=queue.findIndex(track=>track.id===active);
  if(index>=0&&index+1<queue.length)select(queue[index+1]);
 });
 audio.addEventListener('error',()=>{by('audio-message').textContent='この音源を読み込めませんでした。';});
 fetch('bgm-catalog.json',{cache:'no-cache'}).then(r=>{if(!r.ok)throw Error(r.status);return r.json();}).then(c=>{songs=tracksFromCatalog(c);loadView(false);}).catch(()=>{status.textContent='曲目を読み込めませんでした。ページを再読み込みしてください。';});
}
if(typeof document!=='undefined')run();
if(typeof module!=='undefined')module.exports={checkedMusicPath,tracksFromCatalog,selectionFromURL};
