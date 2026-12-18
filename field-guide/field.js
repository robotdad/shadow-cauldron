const $=id=>document.getElementById(id)

const labels={seedplates:'Geometry plates',starter:'Geometry studies','low-mix-noise':'Fine noise mix',convergence:'Sampler & steps',schedules:'Noise schedule',cfg:'Guidance', 'threshold-perlin':'Threshold × Perlin','structured-noise':'Noise fields','soft-masks':'Soft masks','soft-ring':'Feathered ring','animated-mask':'Moving mask',source:'Source images','extension-control':'Sampler control'}
const subjects={forest:'Forest monument',elder:'Elder idol',ribbon:'Ribbon',urban:'Laundromat',crystal:'Crystal'}
const runs=Object.keys(studies).filter(k=>Array.isArray(studies[k]))
const group=k=>Object.keys(labels).find(g=>k===g||k.startsWith(g+'-'))
const subject=k=>Object.keys(subjects).find(s=>k.split('-').includes(s))||''
const title=k=>liveTitle(k)||[labels[group(k)],subjects[subject(k)],k.match(/\d{8}$/)?.[0]].filter(Boolean).join(' · ')
const all=runs.flatMap(k=>studies[k].map(x=>({...x,k})))
const lookup=new Map(all.map(x=>[x.file,x]))
const option=(el,label,value)=>el.add(new Option(label,value))
const abs=f=>new URL(f,location.href).href
const notes=new Map();const key='ghoul.field.1'
let saved={},plans=[],view=[],cur=0,page='browse',timer,editing,parentFile
function notify(msg){$('notice').hidden=false;$('notice').textContent=msg;clearTimeout(timer);timer=setTimeout(()=>$('notice').hidden=true,3000)}
window.addEventListener('storage',e=>{
 if(e.key!==storagePrefix+key)return
 saved={};plans=[];readLocal()
 if($('detail').open)starLabel()
 else if(page==='plans')desk()
 else render()
 $('saved').textContent='Starred · '+Object.keys(saved).length
})
function persist(){
 try{
  const state=accountPicks?{saved:oldStars,plans,observations:Object.fromEntries(notes)}:{saved,plans}
  studioStorage.setItem(key,JSON.stringify(state))
 }
 catch{alert('Storage unavailable. Export a backup before leaving this page.')}
 $('saved').textContent='Starred · '+Object.keys(saved).length
}
function restore(d){
 if(!Array.isArray(d.plans)||!d.saved||d.plans.some(p=>!p.id||typeof p.name!=='string'||!p.kind||!p.prompt||!p.status||(p.file&&(!lookup.has(p.file)||lookup.get(p.file).hash!==p.hash)))||Object.entries(d.saved).some(([f,x])=>!lookup.has(f)||lookup.get(f).hash!==x.hash))throw Error('Backup does not match these studies')
 saved={...d.saved,...saved};plans=plans.concat(d.plans.filter(p=>!plans.some(q=>p.id===q.id)))
}
function readLocal(){try{const s=studioStorage.getItem(key);if(s){
 const data=JSON.parse(s)
 if(accountPicks)for(const [f,n] of Object.entries(data.observations||{}))notes.set(f,n)
 restore(data)
}}catch{notify('Could not load browser storage.')}}
option($('family'),'All studies','')
for(const [g,label] of Object.entries(labels))if(runs.some(k=>group(k)===g))option($('family'),label,g)
option($('subject'),'All subjects','')
for(const [s,label] of Object.entries(subjects))if(runs.some(k=>subject(k)===s))option($('subject'),label,s)
$('subject').hidden=$('subject').options.length===1
for(const k of ['Steps & sampler','Seed variants','Guidance sweep','Noise mix','Threshold × Perlin','Masked edit','Image to image','Moving mask','LTX video','Custom'])option($('kind'),k,k)
$('size').value=innerWidth<700?3:5
$('size').oninput=()=>$('tiles').style.setProperty('--cols',$('size').value)
$('size').oninput()
const params=new URLSearchParams(location.search)
let exact=params.get('run')
if(!runs.includes(exact))exact=''
function filters(k){
 $('family').value=group(k)||'';$('subject').value=subject(k)
}
filters(exact)
let pickFilter='mine',pickFiles=new Set(),oldStars={}
function listNames(){
 return [...new Set([...(space.shared?[websiteList]:[]),...picks.map(r=>r.collection).filter(Boolean)])]
}
function renderPickBar(){
 const panel=$('pickBar')
 panel.hidden=!accountPicks||page!=='saved'
 if(panel.hidden)return
 const menu=$('pickFilter')
 menu.replaceChildren(new Option('My stars','mine'))
 if(space.shared){
  menu.add(new Option('Everyone’s stars','all'))
  for(const user of new Set(picks.filter(r=>!r.collection).map(r=>r.user))){
   if(user!==space.user)menu.add(new Option('★ '+user,'user:'+user))
  }
 }
 for(const name of listNames())menu.add(new Option(name,'list:'+name))
 if(!Array.from(menu.options).some(o=>o.value===pickFilter))menu.add(new Option(pickFilter.slice(5),pickFilter))
 menu.value=pickFilter
 pickFiles=new Set(picks.filter(r=>r.collection?pickFilter==='list:'+r.collection:
  pickFilter==='all'||pickFilter==='user:'+r.user||(pickFilter==='mine'&&r.user===space.user)).map(r=>r.file))
 $('pickHint').textContent=pickFilter==='list:'+websiteList?'Shortlist only. Nothing is published.':
  space.shared?'Members can see stars and collections.':'Only you can see these selections.'
 $('olderPicks').hidden=!Object.keys(oldStars).length
}
function showPicks(){
 resetRoute()
 if(pickFilter.startsWith('list:'))history.replaceState(null,'','?collection='+encodeURIComponent(pickFilter.slice(5)))
 exact='';filters('');show('saved')
}
$('pickFilter').onchange=e=>{pickFilter=e.target.value;showPicks()}
function applyPicks(){
 saved=myStars()
 for(const [file,row] of Object.entries(saved))row.note=notes.get(file)||''
 $('saved').textContent='Starred · '+Object.keys(saved).length
 if($('detail').open)starLabel()
 else if(page!=='plans'&&!wallCols)render()
}
function drawPicks(x){
 if(!accountPicks)return
 const area=$('pickPanel'),rows=picks.filter(r=>r.file===x.file)
 area.hidden=false
 const people=rows.filter(r=>!r.collection).map(r=>r.user)
 $('starPeople').textContent=space.shared?(people.length?'★ '+people.join(', '):'Stars here are visible to studio members.'):'Only you can see your stars and collections.'
 const buttons=$('pickLists')
 buttons.replaceChildren()
 for(const name of listNames()){
  const members=rows.filter(r=>r.collection===name).map(r=>r.user)
  const mine=members.includes(space.user)
  const b=workButton((mine?'✓ ':'＋ ')+name,()=>changePick(x,!mine,name))
  b.setAttribute('aria-pressed',String(mine))
  b.title=mine?'Remove my selection':'Add my selection'
  const wrap=document.createElement('div');wrap.append(b)
  if(space.shared&&members.length)wrap.append(document.createTextNode(' · '+members.join(', ')))
  buttons.append(wrap)
 }
 $('pickMessage').textContent=''
}
const pendingPicks=new Set()
async function changePick(x,on,collection){
 const key=JSON.stringify([x.file,collection])
 if(pendingPicks.has(key))return
 pendingPicks.add(key)
 try{
  await setPick(x,on,collection)
  applyPicks()
  if(collection&&$('detail').open&&view[cur]?.file===x.file)$('pickPanel').querySelector('details').open=false
  if(!collection&&!$('detail').open)notify(on?(space.shared?'Starred in Shared':'Starred in Personal'):'Star removed')
 }catch(e){
  if($('detail').open)$('pickMessage').textContent='Could not save. '+e.message
  else notify('Could not save. '+e.message)
 }finally{pendingPicks.delete(key)}
}
$('makeList').onsubmit=e=>{
 e.preventDefault()
 const name=$('listName').value.trim()
 if(!name)return
 changePick(view[cur],true,name)
 $('listName').value=''
}
async function importStars(stars){
 const items=Object.entries(stars).map(([file,x])=>({file,hash:x.hash}))
 if(!items.length)return
 if(space.shared&&!confirm('Add '+items.length+' stars under your name in Shared? Members will see the selections. Notes stay private.'))return
 await syncPicks('favorite',{items,on:true})
 for(const file of Object.keys(stars))delete oldStars[file]
 applyPicks()
 persist()
}
$('olderPicks').onclick=()=>importStars(oldStars).catch(e=>notify(e.message))
async function startPicks(){
 if(!accountPicks)return
 $('reason').placeholder='Private observation for this tab…'
 oldStars=saved
 for(const [file,row] of Object.entries(saved))if(row.note)notes.set(file,row.note)
 saved={}
 try{await syncPicks();applyPicks()}catch{notify('Could not load stars. Retrying…')}
 for(const file of Object.keys(saved))delete oldStars[file]
 followPicks(applyPicks,notify)
}

function show(p){
 page=p
 $('pickBar').hidden=true
 $('sourceChoice').hidden=true
 if(p==='plans'){leaveWall();stopDrift();$('discovery').hidden=true}
 for(const k of ['browse','saved','plans'])$(k).classList.toggle('active',p===k)
 $('fieldTools').hidden=p==='plans'
 $('zoom').hidden=p==='plans'||!jobs.get(exact)?.rowAxis
 $('field').hidden=p==='plans';$('desk').hidden=p!=='plans'
 $('saved').textContent='Starred · '+Object.keys(saved).length
 if(p==='plans')desk();else render()
}
for(const k of ['browse','saved','plans'])$(k).onclick=()=>{resetRoute();exact='';filters('');show(k)}
$('family').onchange=$('subject').onchange=()=>{resetRoute();exact='';render()}
$('help').onclick=()=>$('keys').showModal()
// Keep a mix stable through polling, opening an image and returning to the gallery.
let mixOrder=[],mixScope='',mixKey='',driftTimer,driftCursor=0,settleUntil=0
const swaps=[]
function shuffled(items){
 for(let i=items.length-1;i>0;i--){
  const j=Math.floor(Math.random()*(i+1))
  ;[items[i],items[j]]=[items[j],items[i]]
 }
 return items
}
function mixed(items){
 const groups=new Map()
 for(const x of items){
  if(!groups.has(x.k))groups.set(x.k,[])
  groups.get(x.k).push(x)
 }
 let pools=[...groups.values()].map(shuffled)
 const out=[]
 while(pools.length){
  for(const bag of shuffled(pools))out.push(bag.pop())
  pools=pools.filter(bag=>bag.length)
 }
 return out
}
function orderGallery(){
 const scope=JSON.stringify([page,$('family').value,$('subject').value])
 const key=scope+exact+$('ordering').value
 $('fieldTools').textContent=!exact&&($('family').value||$('subject').value)?'Filters •':'Filters'
 if(key!==mixKey){
  stopDrift();swaps.length=0;mixKey=key;driftCursor=0
  $('rewind').disabled=true
 }
 $('discovery').hidden=!!exact||view.length<2
 if(exact||view.length<2){leaveWall();stopDrift();return}
 if($('ordering').value==='recent'){
  const rank=new Map([...jobs.keys()].map((k,i)=>[k,i]))
  view.sort((a,b)=>(rank.get(a.k)??jobs.size)-(rank.get(b.k)??jobs.size))
 }else if($('ordering').value==='mix'){
  if(mixScope!==scope){mixScope=scope;mixOrder=[]}
  const remaining=new Set(view)
  const kept=mixOrder.filter(x=>remaining.delete(x))
  view=kept.concat(mixed(remaining))
  mixOrder=view
 }
}
function stopDrift(){
 clearInterval(driftTimer);driftTimer=null
 $('drift').textContent='▷ Drift'
 $('drift').setAttribute('aria-pressed','false')
}
function canDrift(timer){
 return timer&&timer===driftTimer&&!document.hidden&&!document.querySelector('dialog[open]')&&
   !$('tiles').contains(document.activeElement)&&performance.now()>settleUntil
}
function swapTiles(a,b){
 const tiles=$('tiles').children
 ;[view[a],view[b]]=[view[b],view[a]]
 for(const n of [a,b])tiles[n].outerHTML=tileHTML(view[n],n)
}
async function driftStep(){
 const timer=driftTimer
 if(!canDrift(timer)||$('tiles').querySelector('.arriving'))return
 const tiles=$('tiles').children
 const top=wallCols?0:$('fieldBar').getBoundingClientRect().bottom
 const visible=[],outside=[]
 const cols=wallCols||+$('size').value
 for(let n=0;n<view.length;n+=cols){
  const rect=tiles[n].getBoundingClientRect()
  const hidden=rect.bottom<=0||rect.top>=innerHeight
  const center=rect.top+rect.height/2
  for(let i=n;i<Math.min(n+cols,view.length);i++){
   if(hidden)outside.push(i)
   else if(center>top&&center<innerHeight&&!tiles[i].matches(':hover'))visible.push(i)
  }
 }
 if(!outside.length){stopDrift();notify('All images fit here. Try Remix for another arrangement.');return}
 if(!visible.length)return
 const prior=swaps.at(-1)?.[1]
 const choices=visible.filter(i=>view[i]!==prior)
 const a=choices.length?choices[Math.floor(Math.random()*choices.length)]:visible[0]
 const b=outside[driftCursor++%outside.length]
 const tile=tiles[a],other=tiles[b],incoming=new Image()
 incoming.src=view[b].thumb||view[b].file
 incoming.alt='';incoming.className='arriving'
 try{await incoming.decode()}catch{return}
 if(!canDrift(timer)||tiles[a]!==tile||tiles[b]!==other||tile.matches(':hover'))return
 tile.append(incoming)
 if(!matchMedia('(prefers-reduced-motion: reduce)').matches){
  const fade=incoming.animate([{opacity:0},{opacity:1}],{duration:Math.min(1050,driftInterval()*.55),easing:'ease-in-out'})
  // Show the original immediately if the artist reaches for it mid-transition.
  const cancel=()=>fade.cancel()
  tile.addEventListener('pointerenter',cancel)
  tile.addEventListener('focusin',cancel)
  try{await fade.finished}catch{return}
  finally{
   tile.removeEventListener('pointerenter',cancel)
   tile.removeEventListener('focusin',cancel)
   incoming.remove()
  }
 }else incoming.remove()
 if(!canDrift(timer)||tiles[a]!==tile||tiles[b]!==other||tile.matches(':hover'))return
 swaps.push([view[a],view[b]])
 if(swaps.length>40)swaps.shift()
 swapTiles(a,b)
 $('rewind').disabled=false
}
$('rewind').onclick=()=>{
 stopDrift()
 while(swaps.length){
  const [old,next]=swaps.pop(),a=view.indexOf(next),b=view.indexOf(old)
  if(a<0||b<0)continue
  swapTiles(a,b)
  $('tiles').children[a].scrollIntoView({block:'nearest'})
  break
 }
 $('rewind').disabled=!swaps.length
}
$('ordering').onchange=()=>{render();window.scrollTo(0,0)}
const pace=$('driftSpeed')
try{
 const prior=studioStorage.getItem('drift.speed')
 if([...pace.options].some(o=>o.value===prior))pace.value=prior
}catch{}
const driftInterval=()=>1800/Number(pace.value)
function startDrift(){
 if($('ordering').value!=='mix'){$('ordering').value='mix';render()}
 $('drift').textContent='Ⅱ Pause'
 $('drift').setAttribute('aria-pressed','true')
 clearInterval(driftTimer)
 driftTimer=setInterval(driftStep,driftInterval())
 driftStep()
}
pace.onchange=()=>{
 try{studioStorage.setItem('drift.speed',pace.value)}catch{}
 if(driftTimer)startDrift()
}
$('drift').onclick=()=>driftTimer?stopDrift():startDrift()
$('shuffle').onclick=()=>{
 const playing=!!driftTimer
 mixOrder=[];mixKey='';$('ordering').value='mix';render()
 if(playing)startDrift()
}

// Use the same gallery and playback controls in the immersive view. When
// browser fullscreen is unavailable the image wall still fills the tab.
let wallCols=0,hideControls,ownsFullscreen=false,returnScroll=0
const wall=$('viewport'),expand=$('expandDrift')
function fitWall(){
 if(!wallCols)return
 const ratio=wall.clientHeight/wall.clientWidth
 let cols=Math.min(+$('size').value,view.length-1)
 while(cols>1&&cols*Math.max(1,Math.round(cols*ratio))>=view.length)cols--
 const rows=Math.max(1,Math.min(Math.floor((view.length-1)/cols),Math.round(cols*ratio)))
 wallCols=cols
 wall.style.setProperty('--wall-cols',cols)
 wall.style.setProperty('--wall-height',(wall.clientHeight+2)/rows-2+'px')
}
function revealControls(){
 if(!wallCols)return
 document.body.classList.remove('driftIdle')
 clearTimeout(hideControls)
 hideControls=setTimeout(()=>{
  if(!wallCols||document.querySelector('dialog[open]')||(keyboardUse&&$('discovery').contains(document.activeElement)))return
  document.body.classList.add('driftIdle')
 },2500)
}
function leaveWall(){
 if(!wallCols)return
 clearTimeout(hideControls)
 wallCols=0
 document.body.classList.remove('driftWall','driftIdle')
 expand.setAttribute('aria-pressed','false')
 expand.title='Full screen'
 expand.setAttribute('aria-label',expand.title)
 wall.scrollTop=0
 window.scrollTo(0,returnScroll)
 if(ownsFullscreen&&document.fullscreenElement===document.documentElement)document.exitFullscreen().catch(()=>{})
 ownsFullscreen=false
}
expand.onclick=()=>{
 if(wallCols){leaveWall();return}
 returnScroll=window.scrollY
 const first=$('tiles').firstElementChild
 const row=Math.max(0,Math.floor(-first.getBoundingClientRect().top/(first.offsetHeight+2)))
 const index=row*Number($('size').value)
 $('sourceChoice').hidden=true
 wallCols=1
 document.body.classList.add('driftWall')
 expand.setAttribute('aria-pressed','true')
 expand.title='Exit full screen'
 expand.setAttribute('aria-label',expand.title)
 fitWall()
 wall.scrollTop=Math.floor(index/wallCols)*($('tiles').firstElementChild.getBoundingClientRect().height+2)
 revealControls()
 if(!document.fullscreenElement&&document.fullscreenEnabled){
  ownsFullscreen=true
  document.documentElement.requestFullscreen().then(()=>{
   // Escape can arrive before the browser finishes entering fullscreen.
   if(!wallCols&&document.fullscreenElement===document.documentElement)return document.exitFullscreen()
  }).catch(()=>{ownsFullscreen=false})
 }
 if(!driftTimer)startDrift()
}
document.addEventListener('fullscreenchange',()=>{
 if(ownsFullscreen&&!document.fullscreenElement)leaveWall()
 else fitWall()
})
window.addEventListener('resize',fitWall)
let keyboardUse=false
document.addEventListener('pointermove',e=>{
 if(!wallCols||e.pointerType==='touch')return
 keyboardUse=false;revealControls()
})
document.addEventListener('pointerdown',e=>{
 keyboardUse=false
 if(!wallCols)return
 if(document.body.classList.contains('driftIdle'))e.preventDefault()
 else revealControls()
},true)
document.addEventListener('click',e=>{
 if(!wallCols)return
 if(document.body.classList.contains('driftIdle')&&e.detail){
  e.preventDefault();e.stopImmediatePropagation()
 }
 revealControls()
},true)
document.addEventListener('keydown',e=>{
 if(!wallCols||document.querySelector('dialog[open]'))return
 keyboardUse=true
 if(e.key==='Escape'){e.preventDefault();leaveWall()}
 else revealControls()
})
wall.addEventListener('scroll',()=>{settleUntil=performance.now()+500},{passive:true})
window.addEventListener('scroll',()=>settleUntil=performance.now()+800,{passive:true})
$('newField').onclick=()=>{stopDrift();$('fieldStart').showModal()}
$('pickSource').onclick=()=>{
 if(page==='plans'||!view.length)$('browse').click()
 $('sourceChoice').hidden=false
 window.scrollTo(0,0)
}
$('cancelSource').onclick=()=>$('sourceChoice').hidden=true
function imageTitle(x){
 const j=jobs.get(x.k)
 $('title').textContent=x.editStep?.title||j?.displayName||(j?.mode==='prompt'?'Explore this image':j?pathLabel(j,x):title(x.k))
}
function tileHTML(x,n,solo=false){return `<div class="tile"><button aria-label="Inspect ${title(x.k).replaceAll('&','&amp;').replaceAll('"','&quot;').replaceAll('<','&lt;')} ${n+1}" onclick="inspect(${n})"><img loading="lazy" decoding="async" alt="" src="${solo?x.file:x.thumb||x.file}"></button><div class="tools">${diveButton(x,n)}<button data-star title="${starHint(!!saved[x.file])}" class="${saved[x.file]?'mark':''}" onclick="toggle(${n})">${saved[x.file]?'★':'☆'}</button><button title="Branch from this result" onclick="branchFrom(${n})">＋</button></div></div>`}
function render(){
 trail()
 renderPickBar()
 view=all.filter(x=>(exact||!jobs.get(x.k)?.binned)&&(page!=='saved'||(accountPicks?pickFiles.has(x.file):saved[x.file]))&&(!exact||x.k===exact)&&(!$('family').value||(jobs.has(x.k)?'generated':group(x.k))===$('family').value)&&(!$('subject').value||subject(ancestors(x.k)[0]?.parentRun||x.k)===$('subject').value))
 $('count').textContent=view.length+(view.length===1?' image':' images')+(exact&&!jobs.has(exact)?' · '+exact:'')
 orderGallery()
 const job=jobs.get(exact)
 // A running field still needs room for its pending cells.
 const solo=view.length===1&&!job?.rowAxis&&(!active(job)||total(job)===1)
 $('tiles').classList.toggle('singleImage',solo)
 $('tiles').innerHTML=view.map((x,n)=>tileHTML(x,n,solo)).join('')||'<p style="grid-column:1/-1;padding:24px">No images here yet. Try another filter or star an image in the field.</p>'
 const samplerMatrix=job&&[job.axis,job.rowAxis].sort().join()==='sampler_name,steps'
 $('tiles').classList.toggle('samplerGrid',!!samplerMatrix)
 if(samplerMatrix){
  $('tiles').style.setProperty('--samplerRows',job.rowValues.length)
  for(const [i,x] of view.entries()){
   const tag=document.createElement('span')
   tag.className='samplerTag'
   tag.textContent=x.params.sampler_name.replaceAll('_',' ')+' · '+x.params.steps+' steps'
   $('tiles').children[i].append(tag)
  }
 }
 $('zoom').hidden=!job?.rowAxis
 $('size').disabled=solo||!!job?.rowAxis
 if($('viewport').dataset.run!==exact){
  $('viewport').dataset.run=exact
  if(samplerMatrix){
   $('axisKey').checked=innerWidth>=700
   $('axisKey').onchange?.()
  }
  $('viewport').classList.remove('zoom')
  $('zoom').textContent='Zoom'
  $('viewport').scrollLeft=0
 }
 if(!job&&!manualSize){$('size').value=innerWidth<700?3:5;$('size').oninput()}
 if(job?.rowAxis){
 $('size').value=job.values.length
 $('size').oninput()
 }else if(job&&!manualSize){
 $('size').value=innerWidth<700?3:Math.ceil(Math.sqrt(total(job)))
 $('size').oninput()
 }
 if(wallCols)fitWall()
 if(!view.length&&page==='saved'&&accountPicks){
  const empty=$('tiles').firstElementChild
  empty.textContent=pickFilter.startsWith('list:')?'No selections yet. Open an image and choose “'+pickFilter.slice(5)+'”. ':'No stars here yet. Open an image and choose ☆. '
  empty.append(workButton('Browse images',()=>$('browse').click()))
 }
 if(job&&!view.length)$('tiles').replaceChildren()
 if(active(job))for(let n=view.length;n<total(job);n++){
 const cell=document.createElement('div');cell.className='tile pending';cell.textContent=cellLabel(job,n);$('tiles').append(cell)
 }
}
function toggle(n){
 const x=view[n],f=x.file
 if(accountPicks)return changePick(x,!saved[f])
 if(saved[f])delete saved[f];else saved[f]={hash:x.hash,note:$('detail').open?$('reason').value:''}
 persist()
 const btn=$('tiles').children[n].querySelector('.tools button[data-star]')
 btn.textContent=saved[f]?'★':'☆';btn.classList.toggle('mark',!!saved[f])
 if($('detail').open)starLabel()
 else if(page==='saved'){swaps.length=0;$('rewind').disabled=true;render()}
 else notify(saved[f]?'Saved in this browser':'Star removed')
}
function starLabel(){
 const on=!!saved[view[cur].file]
 $('star').textContent=on?'★':'☆'
 $('star').setAttribute('aria-pressed',String(on))
 $('star').title=starHint(on)+' (S)'
 drawPicks(view[cur])
 $('star').setAttribute('aria-label',$('star').title)
}
function technique(x){
 if(jobs.get(x.k)?.mode==='prompt')return 'Text to image · empty latent · negative prompt '+(x.negative||'none')
 if(x.snapshot)return 'Shared copy · private metadata removed'
 if(x.starter)return 'Procedural geometry · '+JSON.stringify(x.plate)
 if(x.construction)return 'Construction · '+JSON.stringify(x.construction)
 if(x.printLayers)return 'Print layers · '+JSON.stringify(x.printLayers)
 if(x.printSettings)return 'Print room · '+JSON.stringify(x.printSettings)
 if(x.imported)return 'Reference edit · original file retained. Suggested SDXL prompt follows.'
 const p=x.params
 if(x.plate)return (p.noise_kind==='geometry'?'Starting noise':'Spatial mask')+' from '+JSON.stringify(x.plate)
 if(p.pattern==='painted')return 'Painted mask with radial transforms and a final masked composite.'
 if(p.pattern)return p.pattern==='unmasked'?'Full-frame image-to-image control without a mask.':'Image-to-image regeneration using a '+p.pattern+' mask.'
 if(p.noise_kind)return (p.normalize?'Normalized starting noise sweep.':'Historical Doctor Ghoul noise blend without normalization.')+' '+(p.threshold?'Guided prediction clamp with warmup.':'Threshold off.')
 return 'SDXL diffusion in ComfyUI. '+labels[group(x.k)]+' study.'
}
const settings=x=>Object.entries(x.params).filter(([k])=>k!=='sampler').map(([k,v])=>[k.replaceAll('_',' '),String(v)])
function recipe(x){return [title(x.k),imageURL(x),lineage(x),technique(x),x.model,settings(x).map(([k,v])=>k+' = '+v).join(', '),x.source&&'Source prompt: '+x.source,'Prompt: '+x.prompt,abs(x.file),abs(x.meta),x.aux&&abs(x.aux),'SHA-256: '+x.hash].filter(Boolean).join('\n')}
function describePlate(x){
 const p=x.params,g=x.plate,d=x.printSettings
 const color=jobs.get(x.k)?.mode==='color'?jobs.get(x.k):null
 $('medium').textContent=x.printLayers?'Layered print':color?'Color field':d?'Pigment print':x.snapshot?'Shared by '+jobs.get(x.k).author:x.starter?'Geometry':x.editStep?x.model:x.imported?'Reference edit':'SDXL study'
 const details=x.printLayers?[['Layers',x.printLayers.length],['Varying',jobs.get(x.k)?.variation?x.printLayers[jobs.get(x.k).index].kind:'None']]:color?[[axes[color.axis],p[color.axis]+(color.axis==='hue'?'°':'%')],['Surface',d.region==='image'?'Image':d.region==='plate'?g.family:'Print'],['Palette',p[color.axis]===0?'Base':'Variation']]:
 d?[['Palette',d.palette],['Finish',d.finish],['Layer',d.region==='plate'?'Plate':d.blend]]:
 (x.starter&&g)?[['Shape',g.family],['Ratio',g.ratio],['Depth',g.depth]]:
 x.imported?[['Width',p.width],['Height',p.height]]:[['Steps',p.steps],['Guidance',p.cfg],['Seed',p.seed]]
 $('measures').replaceChildren()
 for(const [label,value] of details){
  if(value==null)continue
  const unit=document.createElement('div'),key=document.createElement('small'),v=document.createElement('span')
  key.textContent=label;v.textContent=value;unit.append(key,v);$('measures').append(unit)
 }
 $('parameters').querySelector('summary').textContent=x.printLayers||d?'Print details':'Generation details'
 const strip=$('neighbors')
 const restoreFocus=strip.contains(document.activeElement)
 strip.replaceChildren()
 const first=Math.max(0,Math.min(view.length-7,cur-3))
 for(let i=first;i<Math.min(first+7,view.length);i++){
  const b=document.createElement('button'),img=new Image()
  img.src=view[i].thumb||view[i].file;img.alt='Image '+(i+1)
  if(i===cur)b.setAttribute('aria-current','true')
  b.onclick=()=>inspect(i)
  b.title=(view[i].editStep?.title||title(view[i].k))+' · '+(i+1)
  b.append(img);strip.append(b)
 }
 strip.hidden=view.length<2
 if(restoreFocus)strip.querySelector('[aria-current]').focus({preventScroll:true})
}
// Compare against the immediate source without changing the selected branch.
const compareEdit=$('compareEdit'),editSource=$('editSource')
function compareSource(active){
 active=active&&!compareEdit.hidden&&editSource.complete&&editSource.naturalWidth>0
 editSource.hidden=!active
 compareEdit.setAttribute('aria-pressed',String(active))
 compareEdit.textContent=active?'Source':'Hold for source'
}
function prepareComparison(x){
 compareEdit.hidden=true
 compareSource(false)
 const source=x.editStep&&lookup.get(x.editStep.source)
 if(!source||source.hash!==x.editStep.sourceHash)return
 editSource.onload=()=>{if(view[cur]===x)compareEdit.hidden=false}
 editSource.src=source.file
}
compareEdit.onpointerdown=e=>{
 if(!e.isPrimary||e.button!==0)return
 compareEdit.setPointerCapture(e.pointerId)
 compareSource(true)
}
compareEdit.onkeydown=e=>{
 if(e.key===' '||e.key==='Enter'){e.preventDefault();compareSource(true)}
}
compareEdit.onkeyup=e=>{if(e.key===' '||e.key==='Enter')compareSource(false)}
for(const event of ['pointerup','pointercancel','lostpointercapture','blur'])
 compareEdit.addEventListener(event,()=>compareSource(false))
$('detail').addEventListener('close',()=>compareSource(false))
window.addEventListener('blur',()=>compareSource(false))
function inspect(n){
 stopDrift()
 if(!$('sourceChoice').hidden){
  $('sourceChoice').hidden=true
  branchFrom(n)
  return
 }
 cur=(n+view.length)%view.length
 const x=view[cur]
 $('listName').value=''
 $('pickPanel').querySelector('details').open=false
 prepareComparison(x)
 describePlate(x);rememberImage(x);detailLinks(x);$('photo').src=x.file;$('place').textContent=(cur+1)+' / '+view.length
 const job=jobs.get(x.k)
 imageTitle(x)
 $('prompt').textContent=(x.imported?'Suggested SDXL prompt · ':'')+x.prompt
 $('facts').replaceChildren()
 if(job?.mode==='prompt')$('medium').textContent=pathLabel(job,x)
 for(const [k,v] of [['model',x.model],...(x.negative?[['negative prompt',x.negative]]:[]),...settings(x)]){
 const dt=document.createElement('dt'),dd=document.createElement('dd');dt.textContent=k;dd.textContent=v;$('facts').append(dt,dd)}
 $('record').href=x.meta;$('input').hidden=!x.aux;$('input').href=x.aux||'';$('grid').href='../runs/round-02-main/'+x.k+'/index.html'
 $('download').href=x.file;$('download').download=x.k+'-'+x.file.split('/').pop()
 $('reason').value=notes.get(x.file)??saved[x.file]?.note??'';$('recipe').value=recipe(x);starLabel()
 $('copy').textContent='Copy note'
 if(!$('detail').open){$('ref').open=false;$('detail').showModal()}
 if($('ref').open)previewCollection()

}
let collectionVersion=0
const collecting=new Set(),receipts=new Map(),collectionNames=new Map()
function collectionStatus(x){
 $('collectSave').disabled=collecting.has(x.file)||$('ref').dataset.ready!==x.file
 $('collected').textContent=collecting.has(x.file)?'Collecting original…':receipts.get(x.file)||''
}
async function previewCollection(){
 const version=++collectionVersion,x=view[cur]
 $('ref').dataset.ready=''
 $('collection').value=collectionNames.get(x.file)||''
 $('collectLink').hidden=$('collectionLabel').hidden=$('collectSave').hidden=!live
 $('saveHelp').hidden=!live
 collectionStatus(x)
 if(!live)return
 $('collected').textContent='Checking library…'
 try{
  const result=await request('collection-preview',{file:x.file,hash:x.hash})
  if(version!==collectionVersion||x.file!==view[cur]?.file)return
  $('recipe').value=result.technique
  $('collection').value=collectionNames.get(x.file)??result.collection
  if(result.problem){$('collected').textContent=result.problem;return}
  $('ref').dataset.ready=x.file
  collectionStatus(x)
 }catch(error){if(version===collectionVersion)$('collected').textContent=error.message}
}
$('collectLink').hidden=space.provider==='host'||!space.member&&location.origin!=='http://127.0.0.1:8191'
$('collectLink').onclick=()=>{
 $('ref').open=true
 $('ref').scrollIntoView({block:'nearest'})
 $('reason').focus({preventScroll:true})
}
$('ref').ontoggle=()=>{if($('ref').open)previewCollection()}
$('collection').oninput=()=>collectionNames.set(view[cur].file,$('collection').value)
$('collectSave').onclick=async()=>{
 const x=view[cur]
 if($('ref').dataset.ready!==x.file||collecting.has(x.file))return
 const data={file:x.file,hash:x.hash,collection:$('collection').value,observation:$('reason').value}
 collecting.add(x.file);collectionStatus(x)
 try{
  const receipt=await request('collect',data)
  receipts.set(x.file,receipt.status==='complete'?
   'Saved to '+receipt.collection+' · verified original · '+receipt.reference.slice(0,12):
   'Partial receipt · the original was not verified. Check Curiosities and retry.')
 }catch(error){receipts.set(x.file,error.message)}
 finally{
  collecting.delete(x.file)
  if(x.file===view[cur]?.file)collectionStatus(x)
 }
}
$('reason').oninput=()=>{const x=view[cur];notes.set(x.file,reason.value);if(saved[x.file]){saved[x.file].note=$('reason').value;persist()}$('copy').textContent='Copy note'}
$('copy').onclick=async()=>{try{await navigator.clipboard.writeText($('reason').value+'\n'+$('recipe').value);$('copy').textContent='Copied'}catch{$('recipe').select()}}
$('detail').onclose=()=>{
 const file=view[cur]?.file
 revealControls()
 forgetImage()
 if(page==='saved'||live)render()
 if(document.querySelector('dialog[open]')||page==='plans')return
 const n=view.findIndex(x=>x.file===file)
 if(n<0&&page!=='saved')return
 const target=n>=0?n:Math.min(cur,view.length-1)
 $('tiles').children[target]?.querySelector('button')?.focus()
}
$('prev').onclick=()=>inspect(cur-1);$('next').onclick=()=>inspect(cur+1);$('star').onclick=()=>toggle(cur)
$('branch').onclick=()=>branchFrom(cur)
$('replayField').onclick=()=>branchFrom(cur,'replay')
$('detail').onkeydown=e=>{
 if(e.target.matches('input,textarea,select')||e.ctrlKey||e.metaKey||e.altKey)return
 const a={ArrowLeft:'prev',ArrowRight:'next',s:'star',n:'branch'}[e.key]
 if(a){e.preventDefault();$(a).click()}
}

$('create').onclick=()=>editPlan()
function editPlan(n,p){
 editing=p;parentFile=p?.file||view[n]?.file||''
 const x=lookup.get(parentFile)
 $('editTitle').textContent=p?'Edit experiment':x?'Follow-up experiment':'New experiment'
 $('parent').replaceChildren()
 if(x){const img=new Image();img.src=x.file;$('parent').append(img,document.createTextNode(title(x.k)+' / '+x.file.split('/').pop()))}
 $('name').value=p?.name||(x?'Follow-up · '+title(x.k):'')
 $('kind').value=p?.kind||(x?'Image to image':'Steps & sampler')
 $('words').value=p?.prompt||x?.prompt||'';$('intent').value=p?.intent||'';$('status').value=p?.status||'Draft'
 $('edit').showModal()
}
$('form').onsubmit=e=>{
 e.preventDefault()
 const x=lookup.get(parentFile)
 const p={id:editing?.id||crypto.randomUUID(),name:$('name').value,kind:$('kind').value,prompt:$('words').value,intent:$('intent').value,status:$('status').value,file:parentFile,hash:x?.hash,sourceRecipe:x?recipe(x):null}
 if(editing)plans[plans.indexOf(editing)]=p;else plans.unshift(p)
 persist();$('edit').close()
 if($('detail').open)$('detail').close()
 show('plans');window.scrollTo(0,0)
}
function row(el,img,name,info,action,fn){
 const a=document.createElement('article'),d=document.createElement('div'),txt=document.createElement('p'),btn=document.createElement('button')
 if(img){const thumb=new Image();thumb.loading='lazy';thumb.src=img;a.append(thumb)}
 d.textContent=name;txt.textContent=info;d.append(txt);btn.textContent=action;btn.onclick=fn;a.append(d,btn);$(el).append(a)
}
function desk(){
 liveDesk()
 $('list').replaceChildren();$('runs').replaceChildren()
 if(!plans.length)$('list').textContent='No plans yet. Choose New note or use ＋ on an image.'
 for(const p of plans)row('list',p.file,p.name,p.status+' · '+p.kind,'Edit note',()=>editPlan(null,p))
 for(const k of runs)row('runs',studies[k][0].file,title(k),studies[k].length+' images','View field',()=>enter(k))
 if(studies.reveal)row('runs',null,'LTX 2.5 · Sanctuary','Blender guide and two generated videos','Compare',()=>location.href='index.html#video-12')
}
$('backup').onclick=()=>{
 const refs=Object.entries(saved).filter(([f])=>lookup.has(f)).map(([f,x])=>({file:f,note:x.note,technique:recipe(lookup.get(f))}))
 const a=document.createElement('a');a.download='image-field-'+new Date().toISOString().slice(0,10)+'.json'
 a.href=URL.createObjectURL(new Blob([JSON.stringify({saved,plans,refs},null,2)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
$('restore').onclick=()=>$('upload').click()
$('upload').onchange=async e=>{
 try{
  const data=JSON.parse(await e.target.files[0].text())
  restore(data)
  if(accountPicks){
   saved=myStars()
   for(const [file,row] of Object.entries(data.saved))if(row.note&&!notes.has(file))notes.set(file,row.note)
   await importStars(data.saved)
   applyPicks()
  }
  persist();desk();notify('Backup merged. Existing entries kept.')
 }
 catch{notify('Could not import this backup. Check its format and source files.')}
 e.target.value=''
}
