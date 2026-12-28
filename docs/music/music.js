'use strict';
const official=/^https:\/\/raw\.githubusercontent\.com\/shejklgaia-png\/-\/[0-9a-f]{40}\/(?:BGM\/[a-z0-9_]+\.ogg|assets\/neural_flow_loop\.ogg|opening\/audio\/phase_lock_r03\/phase_(?:op|battle)\.ogg)$/;
const atlas=/^https:\/\/raw\.githubusercontent\.com\/shejklgaia-png\/bgm\/[0-9a-f]{40}\/battle-atlas\/(?:areas|bosses)\/[a-z0-9][a-z0-9-]*\/[a-z0-9][a-z0-9-]*\.mp3$/;
const hubPath=/^https:\/\/raw\.githubusercontent\.com\/shejklgaia-png\/bgm\/[0-9a-f]{40}\/(?:home-lights(?:-watch)?|sanctuary|weathered|plain)\/(starter|base|nexus)\/\1-0[1-3]\.mp3$/;
function checkedMusicPath(value){
 if(typeof value!=='string')return null;
 if(official.test(value)||atlas.test(value)||hubPath.test(value))return value;
 return /^media\/bgm\/[a-z0-9][a-z0-9_-]*\.(?:mp3|ogg)$/i.test(value)?value:null;
}
const modes={area:'エリア',boss:'ボス',hub:'拠点'};
const hubKeywords={starter:'初期拠点',base:'BASE ベース',nexus:'NEXUS ネクサス'};
const mixLabels={plain:'淡白版',weathered:'風の通る拠点',sanctuary:'再構成版',game:'現行曲',watch:'静かな警戒',original:'通常版',
 weatheredcompare:'風の通る拠点と現行曲',pair:'風の通る拠点と再構成版',both:'静かな警戒と通常版'};
const editions=['plain','weathered','sanctuary','watch','original'];
const pairs={plainpair:['plain','weathered'],pair:['weathered','sanctuary'],both:['watch','original']};
const latestMix=tracks=>editions.find(key=>tracks.some(t=>t.hubId&&(t.mix||'original')===key));
const gameMix=(tracks,mix)=>mix==='compare'?latestMix(tracks):mix==='weatheredcompare'?'weathered':null;
const mixName=track=>mixLabels[track.mix||'original'];
const gameReference=track=>['base','nexus'].includes(track.id)&&official.test(track.src);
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
  if(song.hubId&&track.mix!=='original'&&editions.includes(track.mix))song.mix=track.mix;
  seen.add(track.id);songs.push(song);
 }
 return songs;
}
function hubTracks(songs,mix){
 const tracks=songs.filter(t=>t.hubId);
 if(pairs[mix])return tracks.filter(t=>pairs[mix].includes(t.mix||'original'));
 const edition=gameMix(tracks,mix);
 if(!edition)return tracks.filter(t=>(t.mix||'original')===mix);
 // 比較時だけゲーム内音源を各拠点の先頭に置く。全曲リストの登録は一曲一件。
 const references=new Map(songs.filter(gameReference).map(t=>[t.id,t]));
 const result=[];
 for(const track of tracks){
  if((track.mix||'original')!==edition)continue;
  const {hubId,hubName}=track;
  if(references.has(hubId)){
   result.push({...references.get(hubId),hubId,hubName,mix:'game'});
   references.delete(hubId);
  }
  result.push(track);
 }
 return result;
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
 const past=by('past-mixes');
 let songs=[],active='',mode='all',mix=editions[0],queue=[];
 function select(track){
  player.hidden=false;active=track.id;
  by('context').textContent=gameReference(track)?track.id.toUpperCase()+' · 現行曲':
   track.hubId?track.hubName+' · '+mixName(track):track.bossName||track.areaName||'試聴';
  by('current').textContent=track.title;by('audio-message').textContent='';
  for(const b of list.querySelectorAll('button.track'))b.setAttribute('aria-pressed',String(b.dataset.id===active));
  if(audio.getAttribute('src')!==track.src)audio.src=track.src;
  audio.play().catch(error=>{if(active===track.id&&error?.name!=='AbortError')by('audio-message').textContent='再生できない場合はプレイヤーの再生ボタンをお試しください。';});
 }
 function draw(){
  const filter=normalize(input.value),groups=new Map();
  list.replaceChildren();queue=[];
  const tracksForView=mode==='hub'?hubTracks(songs,mix):songs;
  for(const track of tracksForView){
   const id=mode==='all'?(track.category||'制作曲'):track[mode+'Id'];
   if(!id||(picker.value&&picker.value!==id))continue;
   if(filter&&![track.title,track.category,track.areaName,track.bossName,track.hubName,hubKeywords[track.hubId],track.hubId&&mixName(track)].some(text=>typeof text==='string'&&normalize(text).includes(filter)))continue;
   if(!groups.has(id))groups.set(id,[]);
   groups.get(id).push(track);
  }
  for(const [id,tracks] of groups){
   // 曲番号ごとに新しい版を先に並べ、連続再生の順序もそろえる。
   const pair=mode==='hub'&&pairs[mix];
   if(pair)tracks.sort((a,b)=>a.id.slice(-2).localeCompare(b.id.slice(-2))||Number(b.mix===pair[0])-Number(a.mix===pair[0]));
   const section=document.createElement('section'),h=document.createElement('h2'),count=document.createElement('span'),ul=document.createElement('ul');
   section.className='group';h.textContent=mode==='all'?id:tracks[0][mode+'Name'];
   count.className='count';count.textContent=tracks.length+'件';h.append(count);
   section.append(h,ul);list.append(section);
   for(const track of tracks){
    const li=document.createElement('li'),b=document.createElement('button'),mark=document.createElement('span'),label=document.createElement('span');
    b.type='button';b.className='track';b.dataset.id=track.id;b.setAttribute('aria-pressed',String(track.id===active));
    mark.className='mark';mark.setAttribute('aria-hidden','true');mark.textContent='▶';
    b.append(mark);
    if(mode==='hub'&&(pair||mix==='compare'||mix==='weatheredcompare')){
     const badge=document.createElement('span');
     badge.className=track.mix===(pair?pair[0]:'game')?'edition live':'edition';badge.textContent=mixName(track);
     b.append(badge);
    }
    label.className='title';label.textContent=track.title;b.append(label);
    b.addEventListener('click',()=>select(track));li.append(b);ul.append(li);queue.push(track);
   }
  }
  const prefix=mode==='all'?'':groups.size+modes[mode]+'・';
  status.textContent=queue.length?prefix+queue.length+'件の音源':'一致する音源はありません。';
 }
 function loadView(resetSearch=true){
  const selection=selectionFromURL(location.search),requested=new URLSearchParams(location.search).get('mix');
  mode=selection.mode;
  const available=new Set(songs.filter(t=>t.hubId).map(t=>t.mix||'original'));
  const preferred=latestMix(songs);
  if(preferred&&songs.some(gameReference)){
   available.add('compare');
   if(available.has('weathered'))available.add('weatheredcompare');
  }
  for(const [key,editions] of Object.entries(pairs))if(editions.every(value=>available.has(value)))available.add(key);
  mix=mode==='hub'&&available.has(requested)?requested:preferred;
  by('hub-mixes').hidden=mode!=='hub'||available.size<2;
  for(const button of mixButtons){
   button.hidden=!available.has(button.dataset.mix);
   button.setAttribute('aria-pressed',String(button.dataset.mix===mix));
  }
  const pastKeys=[...editions.slice(1),'weatheredcompare','pair','both'].filter(key=>available.has(key));
  past.hidden=!pastKeys.length;
  past.replaceChildren();
  const placeholder=new Option('旧版を選択','');
  placeholder.disabled=true;
  past.add(placeholder);
  for(const key of pastKeys)past.add(new Option(mixLabels[key],key));
  past.value=pastKeys.includes(mix)?mix:'';
  past.className=past.value?'active':'';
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
  const note=by('mix-note'),compared=gameMix(songs,mix);
  note.hidden=mode!=='hub'||(!pairs[mix]&&!compared);
  if(!note.hidden){
   const latest=mixLabels[compared];
   note.textContent=pairs[mix]?pairs[mix].map(key=>'「'+mixLabels[key]+'」').join('と')+'を曲ごとに並べています。':
    picker.value==='starter'?'初期拠点には比較用の現行曲がないため、ここでは「'+latest+'」のみ表示します。':
    'BASEとNEXUSでは、ゲーム内の現行曲に続けて「'+latest+'」を聴けます。';
  }
  if(resetSearch)input.value='';
  draw();
 }
 function navigate(next,id='',nextMix=mix,resetSearch=true){
  const url=new URL(location.href);
  for(const key of [...Object.keys(modes),'group','mix'])url.searchParams.delete(key);
  if(id)url.searchParams.set(next,id);
  else if(next!=='all')url.searchParams.set('group',next);
  if(next==='hub'&&nextMix&&nextMix!==editions[0])url.searchParams.set('mix',nextMix);
  if(url.href!==location.href)history.pushState(null,'',url);
  loadView(resetSearch);
 }
 for(const button of buttons)button.addEventListener('click',()=>navigate(button.dataset.mode));
 for(const button of mixButtons)button.addEventListener('click',()=>navigate('hub',picker.value,button.dataset.mix,false));
 past.addEventListener('change',()=>navigate('hub',picker.value,past.value,false));
 picker.addEventListener('change',()=>navigate(mode,picker.value));
 window.addEventListener('popstate',()=>loadView());
 input.addEventListener('input',draw);
 audio.addEventListener('ended',()=>{
  if(!by('continuous').checked)return;
  const index=queue.findIndex(track=>track.id===active);
  if(index>=0&&index+1<queue.length)select(queue[index+1]);
 });
 audio.addEventListener('error',()=>{by('audio-message').textContent='この音源を読み込めませんでした。';});
 fetch('bgm-catalog.json?v=20261228-plain',{cache:'no-cache'}).then(r=>{if(!r.ok)throw Error(r.status);return r.json();}).then(c=>{songs=tracksFromCatalog(c);loadView(false);}).catch(()=>{status.textContent='曲目を読み込めませんでした。ページを再読み込みしてください。';});
}
if(typeof document!=='undefined')run();
if(typeof module!=='undefined')module.exports={checkedMusicPath,tracksFromCatalog,selectionFromURL};
