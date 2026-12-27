const live=!!space.member||space.provider==="development"||location.origin==='http://127.0.0.1:8191'
const liveURL=live?new URL('field.html',location.href).href:'http://127.0.0.1:8191/diffusion-experiments/field-guide/field.html'
const jobs=new Map()
const axes={printLayer:'Print layer',hue:'Hue',temperature:'Temperature',saturation:'Saturation',balance:'Pigment balance',ink:'Ink',sides:"Order",turn:"Rotation",radius:"Radius",position:'Image',palette:'Palette',finish:'Finish',opacity:'Opacity',blend:'Blend',...geometryLabels,plateDepth:"Pattern depth",plateRatio:"Pattern ratio",platePhase:"Pattern phase",plateWeight:"Line width",steps:'Steps',sampler_name:'Sampler',seed:'Seed',cfg:'Guidance',scheduler:'Schedule',mix:'Noise mix',threshold:'Threshold',denoise:'Denoise'}
const choices={plateRatio:["1:1","2:1","3:2","4:3","5:4","5:3","7:4","8:5","9:8","7:5","9:5","11:6","11:8","13:8","13:9","15:8"],sampler_name:samplerNames,scheduler:['normal','karras','exponential','simple']}
const active=j=>j&&['queued','running','stopping'].includes(j.status)
const total=j=>j.values.length*(j.rowValues?.length||1)
const axisTitle=j=>j.mode==='layers'?(j.variation?'Print · layer '+(j.index+1)+' · '+j.variation:'Layered print'):j.mode==='snapshot'?'Shared by '+j.author:j.mode==='import'?j.story.title+' · '+j.story.provider:(j.mode&&j.mode!=='replay'?j.mode+' · ':'')+(j.rowAxis?axes[j.rowAxis]+' × '+axes[j.axis]:axes[j.axis])
const cellLabel=(j,n)=>[j.rowAxis?j.rowValues[Math.floor(n/j.values.length)]:null,j.values[n%j.values.length]].filter(v=>v!=null).join(' / ')
const pathLabel=(j,x)=>j.mode==='layers'?(j.variation?j.variation[0].toUpperCase()+j.variation.slice(1)+' · '+x.params.printLayer:'Layered print'):j.mode==='snapshot'?'Shared by '+j.author+' · '+x.params.position:j.mode==='print'?[x.params.palette,x.params.finish,...(x.printSettings?.region==='plate'?['Geometry alone']:[x.params.blend,Math.round(100*x.params.opacity)+'% opacity'])].join(' · '):j.mode==='import'?(x.editStep?.title||j.story.title):[j.rowAxis,j.axis].filter(Boolean).map(k=>axes[k]+' '+String(x.params[k]).replaceAll('_',' ')).join(' × ')
const fieldTitle=j=>j.displayName||axisTitle(j)
const liveTitle=k=>jobs.get(k)?.displayName||defaultTitle(k)
const defaultTitle=k=>jobs.get(k)?.mode==='import'?jobs.get(k).story.title:jobs.has(k)?axisTitle(jobs.get(k))+' · '+k.slice(-5):''
let manualSize=false
$('size').addEventListener('input',()=>manualSize=true)
if(live)option($('family'),'Generated fields','generated')
function childrenOf(x){return [...jobs.values()].filter(j=>!j.binned&&j.parent===x.file)}
function diveButton(x,n){
 const count=childrenOf(x).length
 return count?'<button title="Open nested field" onclick="dive('+n+')">&#8600; '+count+'</button>':''
}
function dive(n){
 const kids=childrenOf(view[n])
 if(kids.length===1)enter(kids[0].id)
 else inspect(n)
}
let selected,revision='',busy=false
function action(el,label,fn){
 const b=document.createElement('button');b.textContent=label;b.onclick=fn;el.append(b);return b
}
function ancestors(k){
 const out=[]
 while(jobs.has(k)){const j=jobs.get(k);out.unshift(j);k=j.parentRun}
 return out
}
function storyText(j){
 const s=j.story
 return [s.title,s.provider,s.date,'User request: '+s.request,s.decision,s.followUp,s.returnRequest,'Edit prompt: '+s.editPrompt,s.thread&&'codex://threads/'+s.thread].filter(Boolean).join('\n')
}
function editSequence(x){
 const steps=[]
 while(x?.editStep&&steps.length<jobs.get(x.k).images.length){
  steps.push(x)
  const source=lookup.get(x.editStep.source)
  if(source?.k!==x.k)break
  x=source
 }
 return steps.reverse()
}
function showAncestry(x){
 const box=$('ancestry'),chain=ancestors(x.k),edits=chain.filter(j=>j.story)
 box.replaceChildren();box.hidden=!edits.length&&!chain.some(j=>j.concept||['print','construction','color','layers'].includes(j.mode))
 if(box.hidden)return
 function add(tag,text,container=box){
 const el=document.createElement(tag);el.textContent=text;container.append(el);return el
 }
 add('small','Creative history')
 for(const {concept} of chain.filter(j=>j.concept)){
  add('blockquote',concept.brief)
  add('small',concept.title)
  add('p',concept.direction)
 }
 const film=add('div','');film.className='film'
 const path=[...chain.filter(j=>j.parent).map(j=>lookup.get(j.parent)).filter(Boolean),x]
 for(const item of path.flatMap(value=>value.editStep?editSequence(value):[value])){
 const j=jobs.get(item.k)
 const a=add('a','',film);a.href=imageURL(item)
 if(item===x)a.setAttribute('aria-current','true')
 const img=new Image();img.src=item.thumb||item.file;img.alt=''
 a.append(img,item.editStep?.title||j?.displayName||(j?.mode==='import'?j.story.title:j?.mode==='seed'?'Geometry · SDXL':j?axisTitle(j):title(item.k)))
 a.title=item.model+' · '+item.file
 }
 for(const j of edits){
 const s=j.story,src=lookup.get(j.parent)
 if(src?.plate&&src.params?.mix!=null)add('p',patternName(src.plate)+' · mix '+src.params.mix+' · seed '+src.params.seed)
 const selected=path.find(item=>item.k===j.id)
 if(selected?.editStep){
  const steps=editSequence(selected)
  add('small',s.provider+' · '+s.title)
  add('p',s.decision)
  for(const {editStep:step} of steps){
   const entry=add('details','')
   entry.open=step===selected.editStep
   add('summary',step.title,entry)
   add('p',step.instruction,entry)
  }
  continue
 }
 if(s.reference){
  add('p','Curiosities · '+s.reference.role)
  add('blockquote',s.reference.observation||s.request)
  const provenance=add('details','')
  add('summary','Library source and observation',provenance)
  add('p',s.reference.libraryObservation,provenance)
  add('p',s.reference.reference+' · '+s.reference.asset+' · '+s.reference.sha256,provenance)
  continue
 }
 add('blockquote',s.request)
 const more=add('details','')
 add('summary','Conversation & edit prompt',more)
 add('p',s.decision,more)
 for(const quote of [s.followUp,s.returnRequest])if(quote)add('blockquote',quote,more)
 add('small',s.provider+' · '+s.date,more)
 add('p',s.editPrompt,more)
 if(s.thread&&/^[0-9a-f-]{36}$/.test(s.thread))add('a','Open conversation ↗',more).href='codex://threads/'+s.thread
 }
 if(x.imported&&!x.snapshot)add('p','Original '+x.params.width+' × '+x.params.height+' · SDXL branches use a 768 × 768 copy.')
}
function lineage(x){
 return ancestors(x.k).map((j,i,a)=>{
 const item=lookup.get(a[i+1]?.parent||x.file)
 if(item?.editStep)return [j.story.title,item.model,...editSequence(item).map(y=>y.editStep.title+' · '+y.editStep.instruction)].join('\n')
 return (j.story?storyText(j)+'\n':'')+pathLabel(j,item)+(j.parent?' from '+j.parent:' from prompt · '+j.prompt)}).join('\n')
}
async function request(route,body){
 const r=await studioFetch('/api/'+route,body?{method:'POST',headers:{'Content-Type':'application/json','X-Field':'1'},body:JSON.stringify(body)}:{cache:'no-store'})
 const data=await r.json()
 if(!r.ok)throw Error(data.error||'Field service unavailable')
 return data
}
function resetRoute(){history.replaceState(null,'',location.pathname)}
function enter(k,push=true){
 if($('detail').open)$('detail').close()
 if(push)history.pushState(null,'',location.pathname+(k?'?run='+encodeURIComponent(k):''))
 exact=k;filters(k);show('browse');window.scrollTo(0,0)
}
window.onpopstate=()=>{
 const q=new URLSearchParams(location.search)
 for(const dialog of document.querySelectorAll('dialog[open]'))dialog.close()
 const savedView=history.state
 if(savedView?.gallery){
  exact=savedView.exact
  $('family').value=savedView.family;$('subject').value=savedView.subject
  show(savedView.page)
 }else enter(q.get('run')||'',false)
 const i=view.findIndex(x=>x.file===q.get('image'))
 if(i>=0)inspect(i)
}
// The same field route owns source selection, editing and resumable drafts.
function workspaceURL(tool,x){
 const url=new URL('field.html',location.href)
 url.searchParams.set('workspace',tool)
 if(x){url.searchParams.set('run',x.k);url.searchParams.set('image',x.file)}
 return url.href
}
function workspaceControls(panel,x,tool){
 const row=document.createElement('div')
 row.className='workspaceBar'
 const back=document.createElement('a')
 back.href=imageURL(x);back.textContent='Source field ↗'
 row.append(back)
 action(row,'Change image',()=>location.assign(workspaceURL(tool)))
 action(row,'Start over',()=>location.assign(workspaceURL(tool,x)))
 action(row,'Share…',()=>shareSheet(x))
 panel.querySelector('h2').after(row)
}
function openWorkspace(tool){
 const motion=tool==='motion'
 const main=document.createElement('main')
 main.className='sourceDesk'
 $('fieldBar').before(main)
 document.body.classList.add('inWorkspace')
 main.innerHTML='<div class="workspaceBar"><h2></h2><button>Recent</button><button>Starred</button><select aria-label="Choose a field"><option value="">All fields</option></select><a></a></div><p role="status"></p><div class="sourceGrid"></div>'
 const [recent,stars]=main.querySelectorAll('button')
 const select=main.querySelector('select'),status=main.querySelector('p'),grid=main.querySelector('.sourceGrid')
 const link=main.querySelector('a')
 const path=new URL(workspaceURL(tool))
 path.pathname=space.shared?path.pathname.slice(7):'/shared'+path.pathname
 link.href=path.href;link.textContent=space.shared?'My studio ↗':'Shared ↗'
 link.hidden=!space.user
 const name=motion?'Motion':'Design'
 main.querySelector('h2').textContent=name
 document.title=name+' · Shadow Cauldron'
 const groups=[...jobs.values()].filter(j=>!j.binned&&j.images.length).sort((a,b)=>b.created.localeCompare(a.created))
 for(const j of groups)select.add(new Option(fieldTitle(j),j.id))
 const starters=all.filter(x=>x.starter&&!jobs.has(x.k))
 if(starters.length)select.add(new Option('Starting patterns','seedplates'))
 const items=groups.flatMap(j=>j.images).concat(starters)
 const resolve=f=>items.find(x=>x.file===f)
 const draft=workEntry?.tool===tool?workEntry:null
 function open(x,resume){
  if(space.readonly){status.textContent='This studio is read only.';return}
  if(motion){
   const frames=resume?resume.state.frames.map(resolve):[x]
   if(!frames.length||frames.some(f=>!f)){status.textContent='Restore the missing guide in Studio before resuming.';return}
   directMotion(x,frames,resume)
  }else exchangeDesign(x,resume)
 }
 function list(starred=false){
  recent.setAttribute('aria-pressed',String(!starred&&!select.value))
  stars.setAttribute('aria-pressed',String(starred))
  grid.replaceChildren()
  const filtered=items.filter(x=>(!select.value||x.k===select.value)&&(!starred||saved[x.file]))
  status.textContent=filtered.length?(motion?'Pick the opening still. Add more guides in playback order.':'Choose a starting image. Your original stays in its field.'):(starred?'Star an image in Fields to find it here.':'Start a field in Studio to make your first image.')
  if(motion&&space.provider!=='host')status.textContent='Rendering requires a hosted studio with an H3 or LTX worker. You can still prepare a draft.'
  let offset=0
  function more(){
   grid.querySelector('.moreSources')?.remove()
   for(const x of filtered.slice(offset,offset+60)){
    const card=document.createElement('div'),img=new Image()
    const b=action(card,'',()=>open(x))
    img.src=x.thumb||x.file;img.loading='lazy';img.alt=name+' · '+(jobs.has(x.k)?fieldTitle(jobs.get(x.k)):'Starting pattern')
    b.append(img)
    if(x.clip||x.comparison)action(card,'▷ Play',()=>playMotion(x)).className='sourcePlay'
    grid.append(card)
   }
   offset+=60
   if(filtered.length>offset)action(grid,'More images',more).className='moreSources'
  }
  more()
 }
 recent.onclick=()=>{select.value='';list()}
 stars.onclick=()=>{select.value='';list(true)}
 select.onchange=()=>list()
 list()
 const file=draft?.file||params.get('image')
 const incoming=resolve(file)
 if(incoming)open(incoming,draft)
 else if(file)status.textContent='This source is unavailable. Choose another image or restore it in Studio.'
}
function imageActions(n){
 const x=view[n]
 stopDrift()
 const panel=studioDialog('Image actions')
 const choose=(label,fn)=>action(panel,label,()=>{panel.close();fn()})
 if(!space.readonly&&live){
  choose('Edit in Design',()=>exchangeDesign(x))
  if(space.provider==='host')choose('Animate in Motion',()=>directMotion(x))
 }
 if(x.clip||x.comparison)choose('▷ Play',()=>playMotion(x))
 choose('Share…',()=>shareSheet(x))
 panel.showModal()
}
function frameCanvas(media){
 const canvas=document.createElement('canvas')
 canvas.width=media.videoWidth||media.naturalWidth
 canvas.height=media.videoHeight||media.naturalHeight
 if(!canvas.width||!canvas.height)throw Error('Wait for the image to load.')
 canvas.getContext('2d').drawImage(media,0,0)
 return canvas
}
function imageBlob(canvas){
 return new Promise((resolve,reject)=>canvas.toBlob(blob=>blob?resolve(blob):reject(Error('Cannot prepare image.')),'image/png'))
}
function shareSheet(x,video=null,comparison=false){
 const panel=studioDialog('Share')
 panel.classList.add('sendSheet')
 const title=document.createElement('p'),status=document.createElement('p')
 status.setAttribute('role','status')
 title.textContent=(space.shared?'Shared':'My studio')+' · '+(comparison?'Comparison':video?'Clip':'Image')
 panel.append(title)
 const media=new Image()
 media.src=x.file
 const format=video?'MP4':'PNG'
 const external=async()=>{
  if(!video){await media.decode();return imageBlob(frameCanvas(media))}
  const response=await fetch(comparison?x.comparison:x.clip)
  if(!response.ok)throw Error('Clip unavailable.')
  return response.blob()
 }
 const label='shadow-cauldron.'+format.toLowerCase()
 function option(text,fn){
  return action(panel,text,async()=>{
   status.textContent=''
   try{await fn()}catch(e){if(e.name!=='AbortError')status.textContent=e.message+' Try saving the file instead.'}
  })
 }
 if(navigator.share&&navigator.canShare){
  const send=option('Share via device…',()=>navigator.share({files:[send.prepared]}))
  send.disabled=true
  external().then(blob=>{
   send.prepared=new File([blob],label,{type:video?'video/mp4':'image/png'})
   send.disabled=!navigator.canShare({files:[send.prepared]})
   send.hidden=send.disabled
  }).catch(()=>send.hidden=true)
 }
 option('Save '+format,async()=>{
  const a=document.createElement('a')
  a.href=URL.createObjectURL(await external());a.download=label;a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),60000)
 })
 if(window.ClipboardItem&&navigator.clipboard?.write)option(video?'Copy frame':'Copy image',async()=>{
  const blob=video?imageBlob(frameCanvas(video)):external()
  await navigator.clipboard.write([new ClipboardItem({'image/png':blob})])
  status.textContent='Copied to the clipboard.'
 })
 option('Copy link',async()=>{
  await navigator.clipboard.writeText(imageURL(x)+(video?'&watch=1':''))
  status.textContent=space.shared?'Copied. Studio access required.':'Copied. Only your account can open this private link.'
 })
 if(!space.shared&&!space.readonly&&space.user){
  if(video&&jobs.get(x.k)?.mine)option('Add to Shared…',async()=>{
   if(!confirm('Everyone in Shared can view and save the '+(comparison?'comparison':'clip')+' and its poster. Your private prompt stays here. Continue?'))return
   const job=await request('share',{file:x.file,hash:x.hash,[comparison?'comparison':'clip']:true})
   location.assign('/shared/'+location.pathname.slice(1)+'?run='+job.id+'&watch=1')
  })
  if(!video)option('Add image or field to Shared…',()=>{panel.close();offerCopy(x.k,x)})
 }
 if(video)option('Share poster instead…',()=>{panel.close();shareSheet(x)})
 panel.append(status)
 panel.showModal()
}
async function saveFrame(x,v,tool){
 v.pause()
 const png=frameCanvas(v).toDataURL().split(',')[1]
 let token,offset=0
 while(offset*4/3<png.length){
  const chunk=png.slice(offset*4/3,offset*4/3+524288)
  const result=await request('design',{action:'return',file:x.file,hash:x.hash,note:'Film still at '+v.currentTime.toFixed(2)+' s',offset,upload:token,chunk,last:offset*4/3+chunk.length===png.length})
  if(result.url){
   const url=new URL(result.url,location.origin)
   url.searchParams.delete('design');url.searchParams.set('workspace',tool)
   location.assign(url.href);return
  }
  token=result.upload;offset=result.offset
 }
}
function playerTools(panel,x,v,comparison=false){
 const row=document.createElement('div')
 row.className='workspaceBar'
 panel.querySelector('h2').after(row)
 const star=action(row,'',async()=>{
  const index=view.indexOf(x)
  if(accountPicks)await changePick(x,!saved[x.file])
  else if(index>=0)toggle(index)
  mark()
 })
 function mark(){star.textContent=saved[x.file]?'★ Starred':'☆ Star';star.setAttribute('aria-pressed',String(!!saved[x.file]))}
 mark()
 star.hidden=!accountPicks&&!view.includes(x)
 action(row,'Share…',()=>{v.pause();shareSheet(x,v,comparison)})
 if(space.readonly||comparison)return
 const j=jobs.get(x.k)
 const guides=j?.motion?.sources?.map(f=>lookup.get(f))
 action(row,'Make another take',()=>{v.pause();directMotion(x,[x],j?.renderer==='h3'?{state:{renderer:'h3',loop:j.motion.loop}}:null)})
 if(guides?.length&&guides.every(Boolean)&&!j.motion.sourceShared)action(row,'Edit guides',()=>{
  v.pause();directMotion(guides[0],guides,{state:{...j.motion,renderer:j.renderer,frames:j.motion.sources}})
 })
 for(const tool of ['design','motion']){
  const b=action(row,tool==='design'?'Edit frame':'Use frame as guide',async()=>{
   b.disabled=true
   try{await saveFrame(x,v,tool)}catch(e){alert(e.message);b.disabled=false}
  })
 }
}

function directMotion(x,initial=[x],resume=null){
 const panel=studioDialog('Motion')
 panel.classList.add('directMotion')
 panel.insertAdjacentHTML('beforeend',`
  <label>Renderer<select class="motionModel"><option value="ltx">LTX 2.5 · One direction</option><option value="h3">H3 · Direct each transition</option></select></label>
  <p class="motionHelp"></p>
  <p class="timing"></p>
  <div class="frames" aria-label="Playback order"></div>
  <details><summary>Add a guiding image</summary>
   <select aria-label="Choose a field"></select><div class="choices"></div>
  </details>
  <div class="flow"><label><input type="checkbox"> Loop to first image</label><div class="edges"></div></div>
  <label class="single">What moves?<textarea rows="3" maxlength="1200" placeholder="The bird dips its head. The thread swings out over the water. The camera stays still."></textarea></label>
  <label>Title <input class="motionTitle" maxlength="100" placeholder="Optional"></label>
  <label class="destination">Save to <select><option value="personal">My studio</option><option value="shared">Shared · everyone sees the clip and prompt</option></select></label>
  <p class="availability"></p>
  <p role="status"></p>`)
 const frames=initial.slice(),strip=panel.querySelector('.frames'),list=panel.querySelector('.choices')
 const model=panel.querySelector('.motionModel'),loop=panel.querySelector('.flow input'),edges=panel.querySelector('.edges')
 const prior=resume?.state||{}
 model.value=prior.renderer||(resume?'ltx':space.preferences?.motion||'ltx')
 loop.checked=prior.loop===true
 const ids=prior.guideIds?.slice()||initial.map((_,i)=>i)
 let next=Math.max(...ids)+1,available=null
 const words=new Map(prior.directions||[])
 const pairs=()=>ids.slice(0,ids.length-1+Number(loop.checked)).map((id,i)=>id+'-'+ids[(i+1)%ids.length])
 if(prior.transitions)pairs().forEach((key,i)=>words.set(key,prior.transitions[i]||''))
 const flow=()=>model.value==='h3'
 function capability(){
  const ok=flow()?available?.h3:available?.keyframes
  const hint=panel.querySelector('.availability')
  hint.textContent=available&&!ok?'No compatible '+(flow()?'H3':'LTX')+' worker is connected. You can still save a draft.':''
  if(flow()&&ok&&available.h3State==='busy')hint.textContent='H3 is connected and busy. Your clip will wait in the queue until a worker is free.'
 }
 function redrawEdges(){
  const h=flow(),n=frames.length
  panel.querySelector('.single').hidden=h
  panel.querySelector('.flow').hidden=!h
  panel.querySelector('.motionHelp').textContent=h?'Arrange two to five images. Describe how one becomes the next.':'Choose one to five images and describe the whole movement.'
  const total=h?56+51*(n-2)+(loop.checked?46:0):57
  panel.querySelector('.timing').textContent=h&&n<2?'Add another guide to begin.':
   'Silent · '+(total/24).toFixed(2)+' seconds · '+total+' frames · 24 fps · 512 × 512 center crop'
  edges.replaceChildren()
  if(h&&n>1)pairs().forEach((key,i)=>{
   const j=(i+1)%n,label=document.createElement('label'),text=document.createElement('textarea')
   label.className='motionEdge'
   const from=thumb(frames[i],'Guide '+(i+1)),to=thumb(frames[j],'Guide '+(j+1))
   label.append(from,' → ',to,(j===0?' Return · ':' ')+(i+1)+' → '+(j+1))
   text.rows=3;text.maxLength=1200;text.placeholder='What changes between these two images?'
   text.value=words.get(key)||''
   text.oninput=()=>words.set(key,text.value)
   label.append(text);edges.append(label)
  })
  capability()
 }
 model.onchange=loop.onchange=redrawEdges
 function move(i,j){
  for(const items of [frames,ids]){
   const [value]=items.splice(i,1)
   if(j!=null)items.splice(j,0,value)
  }
  for(const key of words.keys())if(key.split('-').some(n=>!ids.includes(Number(n))))words.delete(key)
 }
 const picker=panel.querySelector('details'),select=picker.querySelector('select'),message=panel.querySelector('[role=status]')
 panel.querySelector('.destination').hidden=!space.shared
 const thumb=(item,title)=>{
  const img=new Image();img.alt=title;img.src=item.thumb||item.file;img.loading='lazy'
  return img
 }
 function draw(){
  strip.replaceChildren()
  frames.forEach((item,i)=>{
   const cell=document.createElement('div')
   cell.append(thumb(item,'Frame '+(i+1)),document.createTextNode((i+1)+' '))
   function control(label,text,fn){
    const b=action(cell,text,()=>{fn();draw()})
    b.title=label;b.setAttribute('aria-label',label+' '+(i+1))
   }
   if(i)control('Move earlier','←',()=>move(i,i-1))
   if(frames.length>1)control('Remove','×',()=>move(i))
   if(i+1<frames.length)control('Move later','→',()=>move(i,i+1))
   strip.append(cell)
  })
  picker.hidden=frames.length===5
  redrawEdges()
 }
 for(const j of [...jobs.values()].filter(j=>j.images.length&&!j.binned).sort((a,b)=>b.created.localeCompare(a.created))){
  select.add(new Option(j.displayName||axisTitle(j)+' · '+j.id.slice(-5),j.id))
 }
 const starters=all.filter(i=>i.starter&&!jobs.has(i.k))
 if(starters.length)select.add(new Option('Starting patterns','seedplates'))
 select.value=x.k
 select.onchange=()=>{
  list.replaceChildren()
  ;(select.value==='seedplates'?starters:jobs.get(select.value)?.images||[]).forEach((item,i)=>{
   const b=action(list,'',()=>{if(frames.length<5){frames.push(item);ids.push(next++)}picker.open=false;draw()})
   b.append(thumb(item,'Add image '+(i+1)))
  })
 }
 const direction=panel.querySelector('.single textarea'),nameInput=panel.querySelector('.motionTitle'),destination=panel.querySelector('.destination select')
 if(resume){
  direction.value=prior.renderer==='h3'&&prior.transitions?'':prior.prompt||''
  nameInput.value=resume.state.name||''
  destination.value=space.shared&&resume.state.destination==='shared'?'shared':'personal'
 }
 select.onchange();draw()
 workspaceControls(panel,x,'motion')
 const preview=action(panel,'Preview order',()=>{
  const demo=studioDialog('Guide order')
  const still=new Image()
  still.className='guideStill'
  const label=document.createElement('p')
  demo.append(still,label)
  let index=0
  function tick(){
   still.src=frames[index].file
   label.textContent='Still '+(index+1)+' of '+frames.length+' · Preview only'
   index=(index+1)%frames.length
  }
  tick()
  const timer=setInterval(tick,950)
  demo.addEventListener('close',()=>clearInterval(timer))
  demo.showModal()
 })
 strip.after(preview)
 const saveDraft=watchWork('motion',panel,()=>({
  file:frames[0].file,title:nameInput.value||direction.value||'Motion',
  state:{frames:frames.map(f=>f.file),guideIds:ids.slice(),directions:[...words],renderer:model.value,loop:loop.checked,
   prompt:direction.value,name:nameInput.value,destination:destination.value}
 }),resume)
 panel.addEventListener('close',saveDraft,{once:true})
 const button=action(panel,'Generate motion',async()=>{
  const prompt=direction.value.trim()
  if(flow()&&frames.length<2){message.textContent='Choose at least two images for H3.';picker.open=true;return}
  const missing=flow()?[...edges.querySelectorAll('textarea')].find(t=>!t.value.trim()):!prompt&&direction
  if(missing){message.textContent='Describe the movement first.';missing.focus();return}
  if(space.provider!=='host'){message.textContent='You can save a draft here. Render in a connected studio.';return}
  const recipe=flow()?{renderer:'h3',loop:loop.checked,transitions:pairs().map(key=>words.get(key).trim())}:{prompt}
  button.disabled=true;message.textContent='Preparing your frames…'
  try{
   const name=nameInput.value.trim()
   const result=await request('start',{mode:'motion',...recipe,...(name?{name}:{}),
    destination:panel.querySelector('.destination select').value,keyframes:frames.map(({file,hash})=>({file,hash}))})
   location.assign(result.url+'&watch=1')
  }catch(e){message.textContent=e.message;button.disabled=false}
 })
 button.className='primary'
 panel.showModal()
 request('worker').then(w=>{available=w;capability()}).catch(()=>{})
}

function playMotion(x){
 if(x.comparison)return compareMotion(x)
 const job=jobs.get(x.k),m=job?.motion
 const panel=studioDialog(job?.displayName||'Motion')
 panel.classList.add('directMotion')
 panel.insertAdjacentHTML('beforeend',`<video muted playsinline controls aria-label="Motion clip"></video>
  <div class="motionReview"><output></output><select aria-label="Playback speed">
   <option value="1">1×</option><option value=".5">½×</option><option value=".25">¼×</option></select></div>
  <div class="motionExport"><a download="motion.mp4">Save original MP4</a></div>
  <p role="status"></p><p class="directions"></p>`)
 const v=panel.querySelector('video'),controls=panel.querySelector('.motionReview'),info=controls.querySelector('output')
 const tools=panel.querySelector('.motionExport'),message=panel.querySelector('[role=status]')
 panel.querySelector('.directions').textContent=x.prompt
 const frames=m?.frames||57,fps=m?.fps||24
 v.loop=m?.loop!==false
 let start=0
 const frame=()=>Math.min(frames-1,Math.floor(v.currentTime*fps+.001))
 function seek(i){
  v.pause()
  v.currentTime=(v.loop?(i+frames)%frames:Math.max(0,Math.min(i,frames-1)))/fps
 }
 controls.querySelector('select').onchange=e=>{v.playbackRate=Number(e.target.value)}
 v.ontimeupdate=()=>{info.textContent='Frame '+(frame()+1)+' / '+frames}
 action(controls,'Previous frame',()=>seek(frame()-1))
 action(controls,'Next frame',()=>seek(frame()+1))
 if(m?.loop){
  action(controls,'Watch join',()=>{v.currentTime=(frames-18)/fps;v.play().catch(()=>{})})
 }
 if(m?.loop&&!space.readonly){
  const copies=document.createElement('select')
  copies.setAttribute('aria-label','Number of passes')
  for(const n of [1,2,3])copies.add(new Option(n===1?'One pass':n+' passes',n))
  const mark=action(tools,'Start here',()=>{
   v.pause();start=frame();mark.textContent='Start here · '+(start+1);message.textContent='Export begins at frame '+(start+1)+'. The original stays unchanged.'
  })
  tools.append(copies)
  const save=action(tools,'Export MP4',async()=>{
   save.disabled=mark.disabled=copies.disabled=true
   try{
    message.textContent='Preparing MP4…'
    const r=await studioFetch('/api/motion-export',{method:'POST',headers:{'Content-Type':'application/json','X-Field':'1'},
     body:JSON.stringify({file:x.file,hash:x.hash,start,copies:Number(copies.value)})})
    if(!r.ok)throw Error((await r.json()).error||'Could not export.')
    const a=document.createElement('a')
    a.href=URL.createObjectURL(await r.blob());a.download='motion-from-'+(start+1)+'-'+copies.value+'x.mp4'
    a.click();setTimeout(()=>URL.revokeObjectURL(a.href),30000)
    message.textContent='Exported from frame '+(start+1)+'.'
   }catch(e){message.textContent=e.message}
   finally{save.disabled=mark.disabled=copies.disabled=false}
  })
 }
 playerTools(panel,x,v)
 panel.onclose=()=>{v.pause();URL.revokeObjectURL(v.src);panel.remove()}
 panel.showModal()
 fetch(x.clip).then(r=>{if(!r.ok)throw Error();return r.blob()}).then(blob=>{
  if(!panel.open)return
  v.src=URL.createObjectURL(blob)
  tools.querySelector('a').href=v.src
  if(!matchMedia('(prefers-reduced-motion: reduce)').matches)v.play().catch(()=>{})
 }).catch(()=>message.textContent='Clip unavailable. Reopen the field to try again.')
}
let pendingMovie=''
function watchClip(){
 const x=jobs.get(pendingMovie)?.images[0]
 if(!x?.clip&&!x?.comparison)return
 pendingMovie=''
 playMotion(x)
}


function compareMotion(x){
 stopDrift()
 const panel=studioDialog('Compare motion')
 panel.classList.add('motionStudy')
 panel.insertAdjacentHTML('beforeend',`
  <div class="motionLabels"><span>Exact reveal</span><span>SDXL edits</span><span>LTX motion</span></div>
  <video controls muted playsinline loop preload="auto" aria-label="Synchronized motion comparison"></video>
  <div class="row"><button type="button">Previous frame</button><button type="button">Next frame</button>
   <output></output><select aria-label="Playback speed"><option value="1">1×</option><option value=".5">½×</option><option value=".25">¼×</option></select></div>
  <p>The moving mask reveals a second image over the original. SDXL redraws the masked area. LTX interprets the exact reveal as a motion guide.</p>
  <blockquote></blockquote><div class="row"><a download="comparison.mp4">Save comparison</a><a download="motion.mp4">Save LTX clip</a></div>`)
 const v=panel.querySelector('video'),links=panel.querySelectorAll('a')
 links[0].remove()
 if(x.clip)links[1].href=x.clip
 else links[1].remove()
 panel.querySelector('blockquote').textContent=x.prompt
 panel.querySelector('select').onchange=e=>v.playbackRate=+e.target.value
 const count=jobs.get(x.k).motion.frames
 function update(){panel.querySelector('output').textContent=Math.min(count,1+Math.floor(v.currentTime*24+.001))+' / '+count}
 panel.querySelectorAll('.row button').forEach((b,n)=>b.onclick=()=>{
  v.pause()
  v.currentTime=Math.max(0,Math.min(count-1,Math.floor(v.currentTime*24+.001)+(n?1:-1)))/24
 })
 v.ontimeupdate=v.onseeked=update
 v.onerror=()=>panel.querySelector('output').textContent='Clip unavailable'
 panel.addEventListener('close',()=>{v.pause();v.removeAttribute('src');v.load()})
 playerTools(panel,x,v,true)
 panel.showModal()
 // A local media URL allows seeking on hosts without HTTP range responses.
 fetch(x.comparison).then(r=>{if(!r.ok)throw Error();return r.blob()}).then(blob=>{
  if(!panel.open)return
  const url=URL.createObjectURL(blob)
  panel.addEventListener('close',()=>URL.revokeObjectURL(url))
  v.src=url
  if(!matchMedia('(prefers-reduced-motion: reduce)').matches)v.play().catch(()=>{})
 }).catch(()=>v.onerror())
}

function playField(job,motion=false){
 stopDrift()
 const frames=job.images.slice(),mask=job.mode==='compose'&&frames.every(x=>x.aux)
 const panel=studioDialog(motion?'Make a motion study':mask?'Moving mask':'Play field')
 panel.classList.add('fieldPlayer')
 panel.insertAdjacentHTML('beforeend',`
  <div class="framePair">
   <figure><div class="film"></div><figcaption>Mask · white allows change</figcaption></figure>
   <figure><div class="film"></div><figcaption>Generated frame</figcaption></figure>
  </div>
  <div class="row"><button type="button" class="transport">Play</button>
   <input type="range" aria-label="Frame" min="0" value="0" step="1">
   <output></output></div>
  <div class="row">
   <select aria-label="Playback"><option>Ping-pong</option><option>Loop</option><option>Reverse</option></select>
   <select aria-label="Speed">${[1,2,4,6,8,12].map(n=>'<option value="'+n+'">'+n+' fps</option>').join('')}</select>
   <button type="button" class="pickFrame">Open frame</button>
  </div>
  <p class="playerStatus" role="status"></p>`)
 const [left,right]=panel.querySelectorAll('.film')
 const [path,speed]=panel.querySelectorAll('select')
 const slider=panel.querySelector('input'),toggle=panel.querySelector('.transport')
 const status=panel.querySelector('.playerStatus'),pick=panel.querySelector('.pickFrame')
 const label=right.nextElementSibling
 const memory=new Map()
 let index=0,step=1,timer=null,version=0,playing=false,reveal=null,reference=null
 slider.max=frames.length-1
 speed.value=mask?4:1
 if(!mask)left.parentElement.remove()
 function load(url){
  if(!memory.has(url)){
   const img=new Image()
   img.alt=''
   img.src=url
   memory.set(url,img.decode().then(()=>img))
  }
  // A large field should keep only a small window of decoded frames.
  if(memory.size>28)memory.delete(memory.keys().next().value)
  return memory.get(url)
 }
 function pause(){
  playing=false;clearTimeout(timer);toggle.textContent='Play'
 }
 async function show(n){
  const token=++version,x=frames[n]
  clearTimeout(timer)
  pick.disabled=true
  try{
   const [art,mat]=await Promise.all([load(motion?job.parent:x.file),mask?load(x.aux):null])
   if(!panel.open||token!==version)return
   index=n;slider.value=n
   if(mask)left.replaceChildren(mat)
   right.replaceChildren(art)
   if(reveal){
    const overlay=reveal.cloneNode()
    overlay.style.maskImage='url("'+mat.src+'")'
    right.append(overlay)
   }
   label.textContent=motion?(reveal?'Exact reveal · LTX guide':'Original · choose a reveal image'):reveal?'Reveal over generated frame':'Generated frame'
   panel.querySelector('output').textContent=(n+1)+' / '+frames.length
   status.textContent=x.editStep?.title||pathLabel(job,x)
   pick.disabled=false
   if(playing)timer=setTimeout(next,1000/Number(speed.value))
  }catch{
   if(token!==version)return
   pause();status.textContent='Frame unavailable. Try another position.'
  }
 }
 function next(){
  if(path.value==='Ping-pong'){
   if(index===frames.length-1)step=-1
   if(!index)step=1
  }else step=path.value==='Reverse'?-1:1
  show((index+step+frames.length)%frames.length)
 }
 toggle.onclick=()=>{
  if(playing)return pause()
  playing=true;toggle.textContent='Pause';show(index)
 }
 slider.oninput=()=>{pause();show(slider.valueAsNumber)}
 pick.onclick=()=>{
  const n=view.findIndex(x=>x.file===frames[index].file)
  if(n<0){pause();status.textContent='Clear filters to open this frame.';return}
  panel.close();inspect(n)
 }
 if(mask){
  const controls=document.createElement('details')
  controls.innerHTML='<summary>Reveal another image through this mask</summary><p>Preview only. Open frame returns to the generated image.</p><input type="url" aria-label="Image link" placeholder="Paste an image link from this studio">'
  const url=controls.querySelector('input')
  const message=document.createElement('p')
  const strip=document.createElement('div')
  strip.className='revealChoices'
  const recent=[...jobs.values()].filter(j=>!j.binned&&j.id!==job.id&&j.images.length)
   .sort((a,b)=>b.created.localeCompare(a.created)).slice(0,12)
  for(const j of recent){
   const x=j.images[0]
   const button=workButton('',()=>{url.value=imageURL(x);apply.click()})
   button.title=j.displayName||axisTitle(j)
   const img=new Image()
   img.alt=button.title;img.loading='lazy';img.src=x.thumb||x.file
   button.append(img);strip.append(button)
  }
  controls.insertBefore(strip,url)
  const apply=action(controls,'Reveal',async()=>{
   apply.disabled=true
   try{
    const {image}=await request('resolve',{url:url.value.trim()})
    if(!image?.file)throw Error()
    const next=(await load(image.file)).cloneNode()
    reveal=next;reference={file:image.file,hash:image.hash}
    message.textContent='';show(index)
   }catch{message.textContent='Choose an accessible image link from this studio.'}
   finally{apply.disabled=false}
  })
  action(controls,'Clear',()=>{reveal=null;reference=null;url.value='';message.textContent='';show(index)})
  controls.append(message);panel.append(controls)
  if(motion){
   controls.open=true;pick.hidden=true
   controls.querySelector('summary').textContent='Choose what the mask reveals'
   controls.querySelector('p').textContent='Pick a recent field cover or paste an image link and choose Reveal.'
   const text=document.createElement('textarea')
   text.setAttribute('aria-label','Motion prompt')
   text.maxLength=1200;text.rows=2
   text.value='The pattern moves like light across the surface. Keep the camera still and preserve the background.'
   const info=document.createElement('p')
   info.textContent='Compare the exact reveal, SDXL edits and LTX in one silent '+((8*(frames.length-1)+1)/24).toFixed(1)+' second loop. Auto sends the images and prompt to one trusted worker.'
   const report=document.createElement('p')
   report.setAttribute('role','status')
   panel.append(info,text)
   const submit=action(panel,'Generate comparison',async()=>{
    if(!reference||!reveal){report.textContent='Choose a reveal image first.';return}
    if(!text.value.trim()){report.textContent='Describe how the scene should move.';return}
    submit.disabled=true;pause();report.textContent='Preparing the guide…'
    try{
     const result=await request('start',{mode:'motion',run:job.id,reference,prompt:text.value.trim()})
     location.assign(result.url)
    }catch(e){report.textContent=e.message;submit.disabled=false}
   })
   submit.className='primary'
   panel.append(report)
  }
 }
 panel.addEventListener('close',()=>{pause();version++;memory.clear()})
 panel.showModal()
 show(0)
}

function trail(){
 const el=$('trail');el.replaceChildren()
 const place=$('fieldPlace'),current=jobs.get(exact)
 place.replaceChildren()
 $('latestField').hidden=true
 const key=current?.rowAxis==='sampler_name'?current.rowAxis:current?.axis
 place.dataset.lesson=current?.motion?'motion':current?.mode==='compose'&&current.images.length>1?'moving':current?.renderer==="ideogram"?"transform":({layers:'layers',construction:'drawing',color:'color',print:'layers',compose:'mask'})[current?.mode]||
  ({sampler_name:'sampler',scheduler:'schedule',steps:'steps',seed:'seed',cfg:'guidance',denoise:'denoise',mix:'noise',threshold:'threshold'})[key]||'fields'
 if(exact){
  const name=document.createElement('strong')
  name.textContent=current?.displayName||(current?(current.mode==='prompt'?current.prompt.slice(0,65):axisTitle(current)):title(exact))
  place.append(name)
  if(current?.images.length>1&&!current.binned)action(place,'▷ Play field',()=>playField(current))
  if(current?.images[0]?.clip&&!current.images[0].comparison)action(place,'▷ Play motion',()=>playMotion(current.images[0])).className='primary'
  if(current?.images[0]?.comparison)action(place,'▷ Compare motion',()=>compareMotion(current.images[0])).className='primary'
  if(current?.mode==='compose'&&current.status==='complete'&&current.mine&&!current.binned&&!current.rowAxis&&current.images.length>=2&&current.images.length<=16){
   const make=action(place,'Make motion',()=>playField(current,true))
   make.hidden=true
   request('worker').then(state=>make.hidden=!state.ltx).catch(()=>{})
  }
  if(current?.parent)action(place,'← Source image',()=>{enter(current.parentRun);inspect(view.findIndex(x=>x.file===current.parent))})
  if(current?.binned)place.append('In recycle bin')
  else if(current?.canBin)place.append(fieldActions(current))
 }else if(page==='saved')place.append(sharedStars?'Starred by everyone':accountPicks?'My stars':'Starred in this browser')
 $('newField').hidden=!!space.readonly||!live
 if(!live){
 const a=document.createElement('a');a.href=liveURL+location.search;a.textContent='Open live field to generate ↗';el.append(a);return
 }
 const j=jobs.get(exact)
 if(space.shared&&j)el.append('Shared · '+j.author)
 if(exact&&space.user&&!space.shared&&!active(j)&&(!j?.motion||j.images.length))action(el,j?.motion?'Share…':'Add field to Shared…',()=>j?.motion?playMotion(j.images[0]):offerCopy(exact))
 if(exact)action(el,'Copy field URL',()=>copyURL(liveURL+'?run='+encodeURIComponent(exact)))
 if(!j){
 const recent=[...jobs.values()].find(j=>!j.binned)
 if(recent&&page==='browse'&&!exact&&!$('family').value&&!$('subject').value){
  if(active(recent)){
   el.append('Rendering')
   action(el,title(recent.id)+' · '+progress(recent),()=>enter(recent.id)).className='jobControl'
  }else{
   $('latestField').hidden=false
   $('latestField').title=title(recent.id)
   $('latestField').onclick=()=>enter(recent.id)
  }
 }
 return
 }
 if(j.mode==='color'&&j.images[0])action(el,'Compare colors',()=>{
  location.href='studio.html?'+new URLSearchParams({palettes:'1',axis:j.axis,image:j.parent,settings:JSON.stringify(j.images[0].printSettings)})
 })
 const chain=ancestors(exact)
 action(el,'All images',()=>enter(''))
 const root=chain[0].parentRun
 if(root)action(el,title(root),()=>enter(root))
 for(const [n,a] of chain.entries()){
 el.append('›')
 const next=chain[n+1]
 const label=a.displayName||(next?pathLabel(a,lookup.get(next.parent)):axisTitle(a))
 if(next)action(el,label,()=>enter(a.id))
 else{const b=document.createElement('b');b.textContent=label;el.append(b)}
 }
 if(j.parent){
 const img=new Image();img.src=j.parent;img.alt='Parent image';el.append(img)
 action(el,'Inspect parent',()=>{enter(j.parentRun);inspect(view.findIndex(x=>x.file===j.parent))})
 }else if(j.mode==='prompt'){
  const prompt=document.createElement('span')
  prompt.textContent=j.prompt.slice(0,100);prompt.title=j.prompt;el.append(prompt)
 }
 if([j.axis,j.rowAxis].sort().join()==='sampler_name,steps'){
  const seed=j.images[0]?.params.seed??j.base?.seed??lookup.get(j.parent)?.branchDefaults?.seed??lookup.get(j.parent)?.params.seed
  if(seed!=null)el.append('Seed '+seed)
 }
 el.append(progress(j))
 if(j?.mine!==false&&active(j)&&j.status!=='stopping')action(el,j.status==='queued'?'Cancel queued field':'Stop after current',async()=>{
 try{await request('stop',{id:j.id,queuedOnly:j.status==='queued'});await refresh()}catch(e){notify(e.message)}
 }).className='jobControl'
 if(j.error)el.append(j.error)
}
function progress(j){
 const line=[...jobs.values()].filter(x=>x.status==='queued').reverse()
 const status=j.status==='queued'?'queued · waiting #'+(line.indexOf(j)+1):j.status
 return j.images.length+' / '+total(j)+' · '+status+(j.worker?' · '+j.worker:j.target&&j.target!=='auto'?' · waiting for '+j.target:'')
}
function liveDesk(){
 const box=$('liveList');box.replaceChildren()
 if(!jobs.size)return
 const h=document.createElement('h2');h.textContent='Generated fields';box.append(h)
 for(const j of jobs.values()){
 if(j.binned)continue
 const path=ancestors(j.id).map(fieldTitle).join(' › ')
 row('liveList',j.images[0]?.thumb||j.parent,(!j.displayName&&j.mode==='prompt'?j.prompt.slice(0,55)+' · ':'')+path+' · '+j.id.slice(-5),progress(j)+' · '+(j.rowAxis?j.rowValues.length+' rows × '+j.values.length+' columns':j.values.slice(0,12).join(', ')+(j.values.length>12?' …':'')),'Dive in',()=>enter(j.id))
 if(j.canBin)box.lastElementChild.querySelector('div').append(fieldActions(j))
 }
}
function designEditor(panel,x,original,resume){
 const proof=panel.querySelector('.proof')
 const editor=document.createElement('section')
 editor.className='designEditor'
 editor.innerHTML=`
  <div class="selectionTools" role="group" aria-label="Selection tools"></div>
  <div class="edges"><label>Size <input type="range" min="3" max="180" value="48"></label>
   <label>Soft edge <input type="range" min="0" max="24" value="4"></label></div>
  <small class="region">Draw to limit changes, or leave the whole image open.</small>
  <textarea rows="2" maxlength="1200" aria-label="Describe your change" placeholder="Describe your change. Name the object and how it should look."></textarea>
  <div class="row sendEdit"><small>Ideogram · local workers · saves to My studio</small></div>
  <p role="status"></p>`
 proof.after(editor)
 const canvas=document.createElement('canvas')
 canvas.className='inkMask'
 canvas.setAttribute('aria-label','Draw on the image to select where to edit')
 proof.append(canvas)
 const ctx=canvas.getContext('2d',{willReadFrequently:true})
 const q=s=>editor.querySelector(s),bar=q('.selectionTools'),text=q('textarea'),status=q('[role=status]')
 const [radius,edge]=editor.querySelectorAll('input')
 let tool='Brush',previous=[],drawing=null,ready=false,selected=false
 const historyLimit=8
 function size(){
  if(!original.naturalWidth)return
  if(!ready){
   canvas.width=original.naturalWidth;canvas.height=original.naturalHeight;ready=true
  }
  const scale=Math.min(proof.clientWidth/canvas.width,proof.clientHeight/canvas.height)
  canvas.style.width=canvas.width*scale+'px'
  canvas.style.height=canvas.height*scale+'px'
 }
 const observer=new ResizeObserver(size)
 observer.observe(proof)
 original.addEventListener('load',size);size()
 panel.addEventListener('close',()=>observer.disconnect())
 function snapshot(){return ctx.getImageData(0,0,canvas.width,canvas.height)}
 function remember(){
  previous.push(snapshot())
  if(previous.length>historyLimit)previous.shift()
 }
 function update(){
  const pixels=snapshot().data
  selected=false
  for(let i=3;i<pixels.length;i+=4)if(pixels[i]){selected=true;break}
  q('.region').textContent=selected?'Only the highlighted area may change.':'Whole image · draw to limit changes.'
  undo.disabled=!previous.length;clear.disabled=!selected
 }
 function choose(name){
  tool=name
  for(const button of bar.querySelectorAll('[aria-pressed]'))button.setAttribute('aria-pressed',String(button.textContent===tool))
  radius.disabled=!['Brush','Erase','Wand'].includes(name)
  radius.parentNode.firstChild.nodeValue=name==='Wand'?'Tolerance ':'Size '
  if(name==='Wand')q('.region').textContent='Tap a color to select its connected area. Lower tolerance for a tighter match.'
  else if(ready)update()
 }
 for(const name of ['Brush','Box','Lasso','Wand','Erase']){
  action(bar,name,()=>choose(name)).setAttribute('aria-pressed','false')
 }
 action(bar,'Geometry…',()=>{
  const picker=$('picker'),iframe=$('pickerFrame')
  const receive=async e=>{
   if(e.origin!==location.origin||e.source!==iframe.contentWindow||!e.data?.plate||!picker.open)return
   picker.close()
   try{
    const mask=new Image()
    mask.src=studioPath+'/api/geometry?plate='+encodeURIComponent(JSON.stringify(e.data.plate))
    await mask.decode()
    remember()
    ctx.clearRect(0,0,canvas.width,canvas.height)
    const size=Math.min(canvas.width,canvas.height)
    ctx.drawImage(mask,(canvas.width-size)/2,(canvas.height-size)/2,size,size)
    const layer=snapshot()
    for(let i=0;i<layer.data.length;i+=4){
     layer.data[i+3]=layer.data[i];layer.data[i]=255;layer.data[i+1]=182;layer.data[i+2]=51
    }
    ctx.putImageData(layer,0,0);update()
   }catch{status.textContent='Could not load this pattern.'}
  }
  window.addEventListener('message',receive)
  picker.addEventListener('close',()=>window.removeEventListener('message',receive),{once:true})
  iframe.contentWindow.location.replace('geometry.html?printPicker=1&selection=1')
  picker.showModal()
 })
 const undo=action(bar,'Undo',()=>{if(previous.length)ctx.putImageData(previous.pop(),0,0);update()})
 const clear=action(bar,'Clear',()=>{remember();ctx.clearRect(0,0,canvas.width,canvas.height);update()})
 action(bar,'Invert',()=>{
  remember();ctx.save();ctx.globalCompositeOperation='xor';ctx.fillStyle='#ffb633'
  ctx.fillRect(0,0,canvas.width,canvas.height);ctx.restore();update()
 })
 choose('Brush');undo.disabled=clear.disabled=true
 function point(e){
  const r=canvas.getBoundingClientRect()
  return [(e.clientX-r.left)*canvas.width/r.width,(e.clientY-r.top)*canvas.height/r.height]
 }
 // Connected colour selection at the original resolution, including on touch screens.
 function wand(e){
  const w=canvas.width,h=canvas.height
  const sample=document.createElement('canvas');sample.width=w;sample.height=h
  const src=sample.getContext('2d')
  src.drawImage(original,0,0,w,h)
  const data=src.getImageData(0,0,w,h).data
  const [a,b]=point(e).map(Math.floor),start=Math.min(h-1,b)*w+Math.min(w-1,a)
  const result=snapshot(),pixels=result.data
  const seen=new Uint8Array(w*h),queue=new Int32Array(w*h)
  const limit=3*(+radius.value)**2
  let head=0,tail=0
  function push(i){if(!seen[i]){seen[i]=1;queue[tail++]=i}}
  push(start)
  while(head<tail){
   const i=queue[head++],offset=i*4
   let delta=0
   for(let k=0;k<3;k++)delta+=(data[offset+k]-data[4*start+k])**2
   if(delta>limit)continue
   pixels[offset]=255;pixels[offset+1]=182;pixels[offset+2]=51;pixels[offset+3]=255
   if(i%w)push(i-1)
   if(i%w<w-1)push(i+1)
   if(i>=w)push(i-w)
   if(i<queue.length-w)push(i+w)
  }
  ctx.putImageData(result,0,0)
  update()
 }
 if(x.selection){
  const reuse=action(bar,'Reuse selection',async()=>{
   reuse.disabled=true
   try{
    const mask=new Image();mask.src=x.selection;await mask.decode()
    remember();ctx.clearRect(0,0,canvas.width,canvas.height)
    ctx.drawImage(mask,0,0)
    const layer=snapshot()
    for(let i=0;i<layer.data.length;i+=4){
     layer.data[i+3]=layer.data[i];layer.data[i]=255;layer.data[i+1]=182;layer.data[i+2]=51
    }
    ctx.putImageData(layer,0,0);edge.value='0';update()
   }catch{status.textContent='That selection is unavailable.'}
   finally{reuse.disabled=false}
  })
 }

 function draw(e){
  if(!drawing||drawing.id!==e.pointerId)return
  const pts=drawing.points,[a,b]=pts[0],[u,v]=pts.at(-1),[c,d]=point(e)
  pts.push([c,d])
  ctx.save();ctx.fillStyle=ctx.strokeStyle='#ffb633'
  ctx.lineWidth=+radius.value;ctx.lineCap='round'
  if(tool==='Brush'||tool==='Erase'){
   if(tool==='Erase')ctx.globalCompositeOperation='destination-out'
   ctx.beginPath();ctx.moveTo(u,v);ctx.lineTo(c,d);ctx.stroke()
   ctx.beginPath();ctx.arc(c,d,+radius.value/2,0,Math.PI*2);ctx.fill()
  }else{
   ctx.putImageData(previous.at(-1),0,0)
   if(tool==='Box')ctx.fillRect(a,b,c-a,d-b)
   else{
    ctx.beginPath();ctx.moveTo(a,b)
    for(const p of pts)ctx.lineTo(...p)
    ctx.closePath();ctx.fill()
   }
  }
  ctx.restore()
 }
 canvas.onpointerdown=e=>{
  if(!ready||drawing||e.button!==0)return
  e.preventDefault();canvas.setPointerCapture(e.pointerId);remember()
  if(tool==='Wand'){wand(e);return}
  drawing={id:e.pointerId,points:[point(e)]};draw(e)
 }
 canvas.onpointermove=draw
 canvas.onpointerup=e=>{if(drawing?.id===e.pointerId){draw(e);drawing=null;update()}}
 canvas.onpointercancel=e=>{if(drawing?.id===e.pointerId){drawing=null;ctx.putImageData(previous.pop(),0,0);update()}}
 const submit=action(q('.sendEdit'),'Apply edit',async()=>{
  if(!text.value.trim()){text.focus();status.textContent='Describe a change first.';return}
  if(!ready||drawing){status.textContent='Wait for the image and finish drawing first.';return}
  submit.disabled=true;status.textContent='Preparing a private revision…'
  try{
   const input={mode:'design',file:x.file,hash:x.hash,prompt:text.value.trim()}
   if(selected){
    input.selection=canvas.toDataURL().split(',')[1]
    input.feather=+edge.value
   }
   if(input.selection?.length>975000)throw Error('This selection is very detailed. Simplify the edge and try again.')
   const result=await request('start',input)
   location.assign(result.url+'&design=1')
  }catch(e){status.textContent=e.message;submit.disabled=false}
 })
 submit.className='primary'
 let maskData=resume?.state.mask||''
 if(resume){
  text.value=resume.state.prompt||''
  edge.value=resume.state.edge
  if(maskData){
   const prior=new Image()
   canvas.inert=true;submit.disabled=true
   prior.onload=()=>{
    size()
    if(!ready){original.addEventListener('load',prior.onload,{once:true});return}
    ctx.drawImage(prior,0,0)
    canvas.inert=false;submit.disabled=false;update()
   }
   prior.onerror=()=>{status.textContent='Cannot restore the saved selection.'}
   prior.src=maskData
  }
 }
 const stop=watchWork('design',panel,()=>({
  title:text.value||'Design selection',file:x.file,
  state:{prompt:text.value,edge:edge.value,mask:canvas.inert?maskData:selected?canvas.toDataURL():''}
 }),resume)
 panel.addEventListener('close',stop,{once:true})
 return active=>{editor.hidden=canvas.hidden=!active;if(active)size()}
}
let pendingDesign=''
function openDesignResult(){
 if(!pendingDesign||pendingDesign!==exact)return
 const j=jobs.get(pendingDesign)
 const x=j?.images[0]
 if(!x||$('detail').open||document.querySelector('dialog[open]'))return
 const n=view.findIndex(item=>item.file===x.file)
 if(n<0)return
 pendingDesign=''
 inspect(n)
 exchangeDesign(x)
}

function exchangeDesign(x,resume=null){
 const panel=studioDialog('Design')
 panel.classList.add('designSpace')
 panel.insertAdjacentHTML('beforeend',`
  <div class="proof"><img alt="Source"><img hidden alt="Selected revision"><i hidden></i></div>
  <input type="range" min="0" max="100" value="50" aria-label="Before and after" hidden>
  <p class="caption"></p><div class="choices"></div>
  <div class="row designActions"></div>
  <details><summary>Image Design · exchange PNG revisions</summary>
   <p>Download the original for your local Image Design workspace. Choose one or several edited PNGs to compare here. Only the version you save is uploaded.</p>
   <button type="button" class="takeDesign">Download PNG</button>
   <label>Revisions · up to 12 MiB each<input type="file" multiple accept="image/png"></label>
  </details>
  <div class="commit" hidden>
   <label>What changed?<textarea maxlength="1200" rows="2" placeholder="Describe the edit and how you made it"></textarea></label>
   <button type="button" class="primary">Save to my studio</button>
  </div><p role="status"></p>`)
 const q=s=>panel.querySelector(s)
 const [original,preview]=panel.querySelectorAll('img'),status=q('[role=status]')
 const picker=q('[type=file]'),notes=q('textarea'),save=q('.primary'),take=q('.takeDesign')
 const source={file:x.file,hash:x.hash},slider=q('[type=range]'),choices=q('.choices')
 const tools=q('.designActions'),caption=q('.caption'),urls=[]
 let selectedFile=null,busy=false
 original.src=x.file
 workspaceControls(panel,x,'design')
 const editing=space.provider==='host'?designEditor(panel,x,original,resume):null
 slider.oninput=()=>{
  preview.style.clipPath='inset(0 0 0 '+slider.value+'%)'
  q('i').style.left=slider.value+'%'
 }
 function choose(item,label,button){
  if(busy)return
  for(const b of choices.children)b.setAttribute('aria-pressed',String(b===button))
  const different=item.file!==x.file
  const toggle=q('.compareRevision')
  if(toggle)toggle.textContent=button===before?'Continue editing':'Compare with previous'
  editing?.(!different)
  selectedFile=item.local||null
  q('.commit').hidden=!selectedFile
  preview.hidden=slider.hidden=q('i').hidden=!different
  if(different)preview.src=item.file
  slider.oninput()
  caption.textContent=different?'Left · starting image   /   Right · '+label:'Choose a related image or bring in a revision to compare.'
  tools.replaceChildren()
  if(selectedFile)return
  if(different&&item.original){
   action(tools,'Back to editing',()=>start.click())
   return
  }
  if(different){
   const a=document.createElement('a')
   a.href=imageURL(item)+'&design=1';a.textContent='Continue from this version →';tools.append(a)
  }else{
   if(!editing&&!$('transformEdit').hidden)action(tools,'Describe an edit',()=>{panel.close();openTransform()})
   if(!editing)action(tools,'Paint a mask',()=>{panel.close();branchFrom(cur,'compose')})
  }
  if(space.provider==='host'){
   action(tools,'Motion',()=>directMotion(item))
   if(different)action(tools,'Animate both',()=>directMotion(x,[x,item]))
   else if(parent)action(tools,'Animate from previous',()=>directMotion(parent,[parent,x]))
  }
 }
 function add(item,label){
  const b=action(choices,'',()=>choose(item,label,b))
  const img=new Image()
  img.alt=label;img.loading='lazy';img.src=item.thumb||item.file
  b.append(img);b.title=label
  return b
 }
 const start=add(x,'Starting image'),job=jobs.get(x.k)
 const parent=lookup.get(job?.parent)
 let before=parent&&add(parent,'Previous version')
 if(job?.design){
  caption.before(Object.assign(document.createElement('p'),{textContent:job.story.request,className:'editNote'}))
  if(!parent)before=add({file:x.file.replace('/images/000.png','/inputs/source.png'),original:true},'Before')
  const toggle=action(panel,'Compare with previous',()=>{
   if(before.getAttribute('aria-pressed')==='true')start.click()
   else before.click()
  })
  toggle.className='compareRevision'
  q('.proof').before(toggle)
  for(const j of ancestors(x.k).reverse().slice(1)){
   const earlier=lookup.get(j.parent)
   if(earlier&&earlier!==parent)add(earlier,'Earlier version')
  }
 }
 if(job?.sharedDesignSource){
  const a=document.createElement('a')
  a.href='/shared/'+location.pathname.slice(1)+'?image='+encodeURIComponent(job.sharedDesignSource)
  a.textContent='Open Shared original ↗';panel.append(a)
 }
 for(const j of jobs.values()){
  if(j.binned||!(j.parent===x.file||j.id===x.k))continue
  for(const item of j.images)if(item.file!==x.file)add(item,item.editStep?.instruction||j.displayName||j.story?.title||fieldTitle(j))
 }
 start.click()
 panel.addEventListener('close',()=>urls.forEach(url=>URL.revokeObjectURL(url)))
 take.onclick=async()=>{
  take.disabled=true
  try{
   const result=await request('design',{...source,action:'export'})
   const a=document.createElement('a')
   a.download=result.name;a.href='data:image/png;base64,'+result.png;a.click()
   status.textContent='Keep the filename for the Image Design bridge.'
  }catch(e){status.textContent=e.message}
  finally{take.disabled=false}
 }
 picker.onchange=()=>{
  status.textContent=''
  let first
  for(const file of picker.files){
   const match=/^sc-([a-f0-9]{64})(?:-(v[0-9]+))?/i.exec(file.name)
   if(file.type!=='image/png'||file.size>12*1024*1024||match&&match[1]!==x.hash){
    status.textContent='Skipped incompatible files. Choose PNGs for this source up to 12 MiB.'
    continue
   }
   const url=URL.createObjectURL(file)
   urls.push(url)
   const b=add({file:url,local:file},match?.[2]||file.name)
   first ||= b
  }
  first?.click()
  first?.scrollIntoView({block:'nearest'})
 }
 save.onclick=async()=>{
  const note=notes.value.trim(),file=selectedFile
  if(!file)return
  if(!note){notes.focus();status.textContent='Add a short note about the change.';return}
  busy=picker.disabled=save.disabled=true
  try{
   let upload,offset=0
   while(offset<file.size&&panel.open){
    const bytes=new Uint8Array(await file.slice(offset,offset+512*1024).arrayBuffer())
    let raw=''
    for(let i=0;i<bytes.length;i+=8192)raw+=String.fromCharCode(...bytes.subarray(i,i+8192))
    status.textContent='Saving revision…'
    const result=await request('design',{...source,action:'return',note,offset,upload,chunk:btoa(raw),last:offset+bytes.length===file.size})
    if(result.url){location.assign(result.url);return}
    offset=result.offset;upload=result.upload
   }
  }catch(e){status.textContent=e.message}
  finally{busy=picker.disabled=save.disabled=false}
 }
 panel.showModal()
}

function detailLinks(x){
 $('motionEdit').hidden=!live||space.readonly||space.provider!=='host'
 $('motionEdit').textContent=x.clip&&!x.comparison?'▷ Play motion':'Motion'
 $('motionEdit').onclick=()=>x.clip&&!x.comparison?playMotion(x):directMotion(x)
 $('exchangeDesign').hidden=!live||space.readonly||!(space.provider==='host'||location.origin==='http://127.0.0.1:8191')
 $('exchangeDesign').onclick=()=>exchangeDesign(x)
 $('offer').hidden=false
 $('offer').onclick=()=>shareSheet(x)
 showAncestry(x)
 const box=$('children');box.replaceChildren()
 if(x.comparison)action(box,'▷ Compare motion',()=>compareMotion(x)).className='primary'
 if(live){
 const recipeLink=$('recipeLink')
 recipeLink.href='studio.html?'+new URLSearchParams({edit:'new',image:x.file})

 const savedRecipe=studioStorage.getItem('shadow.run.'+x.k)
 if(savedRecipe){
  const original=document.createElement('a')
  original.href='studio.html?'+new URLSearchParams({recipe:savedRecipe})
  original.textContent='Reopen incantation'
  box.append(original)
 }
 const parentPrint=lookup.get(jobs.get(x.k)?.parent)?.printSettings
 if(parentPrint&&studioStorage.getItem('shadow.seams.'+x.k)){
  const layer=document.createElement('a')
  const settings={...parentPrint,plate:{...parentPrint.plate,layer:'seams'},region:'shape',blend:'screen',opacity:.56,tone:0}
  layer.href='print.html?'+new URLSearchParams({image:x.file,settings:JSON.stringify(settings)})
  layer.textContent='Reapply seams · Screen 56%'
  box.append(layer)
 }
 const b=$('copyImage')
 b.textContent='Copy image URL'
 b.onclick=async()=>{await copyURL(imageURL(x));b.textContent='Link copied'}
 }
 $('grid').hidden=jobs.has(x.k)||!!x.starter
 $('branch').textContent=live?(pendingPlate?'Use selected geometry':'Make variations'):'Follow-up'
 $('replayField').hidden=!live||!!x.imported||!!pendingPlate
 for(const id of ['recipeLink','colorLink','geometryLink','printLink','constructLink','copyImage'])$(id).hidden=!live
 if(!live){
 action(box,'Draft offline',()=>editPlan(cur))
 const a=document.createElement('a');a.href=liveURL+'?run='+x.k+'&image='+encodeURIComponent(x.file);a.textContent='Generate from this image ↗';box.append(a)
 }
 if(live){
 const link=$('geometryLink');link.href=patternURL(x,x.plate);link.title=x.plate?'Inspect geometry':'Explore geometry'
 $('constructLink').href='construction.html?'+new URLSearchParams({image:x.file})
 const print=$('printLink');print.title=x.printSettings?'Add another layer':'Print room'
 print.href='print.html?'+new URLSearchParams({image:x.file})
 if(x.printLayers){
  print.textContent='Edit layers'
  const flat=document.createElement('a')
  flat.href=print.href+'&flat=1';flat.textContent='Use flattened print';box.append(flat)
 }else print.textContent='Print room'
 const color=$('colorLink')
 const input=x.printSettings?{image:jobs.get(x.k).parent,settings:JSON.stringify(x.printSettings)}:{image:x.file}
 if(jobs.get(x.k)?.mode==='color')input.axis=jobs.get(x.k).axis
 color.href='studio.html?'+new URLSearchParams({palettes:'1',...input})
 if(x.printSettings&&x.printSettings.region!=='image'){
 const edit=document.createElement('a');edit.textContent='Edit print'
 edit.href='print.html?'+new URLSearchParams({image:jobs.get(x.k).parent,settings:JSON.stringify(x.printSettings)});box.append(edit)
 }
 if(pendingPlate)action(box,params.get('use')==='seed'?'Use starting noise':'Use geometry mask',()=>branchFrom(cur)).className='primary'
 }
 if(jobs.has(x.k))action(box,'Open this field',()=>enter(x.k))
 const related=jobs.get(x.k)
 if(related?.canBin&&!related.binned)box.append(fieldActions(related))
 for(const j of jobs.values())if(!j.binned&&j.parent===x.file)action(box,fieldTitle(j)+' › '+progress(j),()=>enter(j.id))
}
function branchFrom(n,initialMode='evolve',work=null){
 stopDrift();$('sourceChoice').hidden=true
 if(!live){location.href=liveURL+'?run='+view[n].k+'&image='+encodeURIComponent(view[n].file)+'&branch=1';return}
 selected=view[n].imported?{...view[n],params:view[n].branchDefaults}:view[n]
 $('sample').src=selected.file
 $('base').textContent='Your source image stays intact.'
 beginStudio(initialMode)
 if(work){
  const d=work.state
  restoreDraft(d)
  $('target').value=d.prompt
  $('diameter').value=d.diameter;setTool(d.tool)
  $('values').value=d.raw;$('rowValues').value=d.rawRow
  tune(d.advanced||!['compose','evolve'].includes(d.mode))
  count()
 }
 const stop=watchWork('variations',$('branchWork'),()=>({
  file:selected.file,title:(mode==='compose'?'Mask · ':mode+' · ')+$('target').value.slice(0,70),
  state:{...payload(),mask:maskSpec(),prompt:$('target').value,diameter:$('diameter').value,tool,
   raw:$('values').value,rawRow:$('rowValues').value,advanced:!$('sweep').classList.contains('simple'),
   denoise:+$('strength').value,mix:+$('mixAmount').value}
 }),work)
 $('sweep').addEventListener('close',stop,{once:true})
 $('draft').onclick=()=>{$('sweep').close();editPlan(n)}
 $('sweep').showModal();$('sweep').scrollTop=0
 $('modes').querySelector('.active')?.focus({preventScroll:true})
}
const sequence=(n,f)=>Array.from({length:n},(_,i)=>f(i))
const linear=(n,from,to)=>sequence(n,i=>+(from+(to-from)*i/(n-1)).toFixed(3))
function series(k,n){
 const p=selected.params
 if(k==='plateDepth')return sequence(Math.min(n,10),i=>i+1)
 if(k==='platePhase')return linear(n,0,90)
 if(k==='plateWeight')return linear(n,2,30)
 if(geometryLabels[k])return geometrySeries(k,n)
 if(k==='denoise'&&mode!=='replay'&&n===8)return [.2,.3,.4,.5,.6,.7,.8,.95]
 if(choices[k])return choices[k].slice(0,n)
 if(k==='mix'&&mode==='seed'&&n===8)return [0,.05,.1,.15,.2,.25,.32,.4]
 if(k==='steps')return comparisonSteps[n]||sequence(n,i=>2*(i+1))
 if(k==='seed')return sequence(n,i=>Math.min(p.seed,Number.MAX_SAFE_INTEGER-n)+i+1)
 if(k==='cfg')return n===16?linear(n,1,16):linear(n,1,18)
 if(k==='threshold')return linear(n,0,10)
 return linear(n,k==='denoise'?.05:0,1)
}
for(const [i,grid] of samplerGrids.entries())$('compareSize').add(new Option(grid.label,i))
function compareSamplers(){
 const grid=samplerGrids[$('compareSize').value]||samplerGrids[0]
 $('axis').value='steps'
 $('down').value='sampler_name'
 changeAxis()
 fill(grid.steps,grid.samplers)
}
$('compareSamplers').onclick=$('compareSize').onchange=compareSamplers
function changeAxis(){
 $('compareBranch').hidden=!available('steps')||!available('sampler_name')
 const a=$('axis').value,d=$('down')
 if(d.value===a)d.value=''
 for(const opt of d.options)opt.disabled=opt.value===a
 const presets=$('presets');presets.replaceChildren()
 const preset=(text,k,v,r='',w=[])=>{
 if(!available(k)||(r&&!available(r)))return
 const btn=action(presets,text,()=>{
 $('axis').value=k;d.value=r;changeAxis();fill(v,w)
 for(const b of presets.children)b.classList.toggle('active',b.textContent===text)
 });btn.type='button'
 btn.dataset.shape=r?'matrix':'line'
 btn.style.setProperty('--spacing',(v.length>16?3:v.length>8?4:6)+'px')
 btn.title=(r?w.length+' rows × ':'')+v.length+' '+axes[k]+' values'
 }
 if(plate&&(mode==='seed'||mode==='compose')){
 const axis=mode==='seed'?'mix':'denoise'
 const vs=mode==='seed'?[0,.08,.16,.24]:[.35,.5,.65,.8]
 preset('Ratio × '+axes[axis],'plateRatio',['2:1','3:2','4:3','5:4'],axis,vs)
 preset('Depth × '+axes[axis],'plateDepth',[1,3,5,7],axis,vs)
 }
 if(mode==='seed'){
 preset('Fine mix','mix',[0,.025,.05,.075,.1,.15,.2,.3])
 preset('Mix × seed','mix',[0,.05,.15,.3],'seed',[selected.params.seed,...series('seed',4).filter(v=>v!==selected.params.seed)].slice(0,4))
 }
 if(mode==='compose'){
 preset('Radial study · 4 × 4','copies',[3,5,8,12],'rotation',[0,7.5,15,22.5])
 preset('Scale × denoise','denoise',[.35,.5,.65,.8],'scale',[.6,.85,1,1.25])
 preset('Edge softness','feather',[0,4,8,16,32,64])
 }
 const row=d.value
 const sizes=row?[8,16,32]:choices[a]?[4,choices[a].length]:a==='seed'?[16,64,256]:[8,16,32]
 const seen=new Set()
 for(const n of sizes){
 const v=series(a,n),w=row?series(row,n):[]
 const name=(row?w.length+' × ':'')+v.length+(row?'':' values')
 if(!seen.has(name))preset(name,a,v,row,w)
 seen.add(name)
 }
 {
 if(a==='steps'){
 const classic=comparisonSteps.classic
 preset('Ghoul · 10–300',a,classic)
 preset(samplerGrids.find(g=>g.steps===classic).label,a,classic,'sampler_name',choices.sampler_name)
 }
 if(a==='cfg')preset('Ghoul · 2–19',a,linear(18,2,19))
 preset('8 samplers × 16 steps','steps',series('steps',16),'sampler_name',choices.sampler_name)
 preset('16 seeds × 16 steps','steps',series('steps',16),'seed',[selected.params.seed,...series('seed',16).filter(v=>v!==selected.params.seed)].slice(0,16))
 preset('16 CFG levels × 16 steps','steps',series('steps',16),'cfg',series('cfg',16))
 preset('32 seeds × 32 steps','steps',series('steps',32),'seed',series('seed',32))
 if(selected.params.noise_kind==='perlin')preset('Ghoul · 9 thresholds × 11 mixes','mix',linear(11,0,1),'threshold',[0,1,2,3,4,5,10,20,100])
 }
 const n=row?4:8
 fill(series(a,n),row?series(row,n):[])
}
function fill(v,w){
 for(const [r,arr] of [[false,v],[true,w]]){
 const k=$(r?'down':'axis').value,box=$(r?'rowChoices':'choices')
 box.replaceChildren()
 $(r?'rowNumbers':'numbers').hidden=!k||!!choices[k]
 if(choices[k])for(const item of choices[k]){
 const l=document.createElement('label'),input=document.createElement('input')
 input.type='checkbox';input.value=item;input.checked=arr.includes(item)
 l.append(input,item.replaceAll('_',' '));box.append(l)
 }else $(r?'rowValues':'values').value=arr.join(', ')
 }
 $('share').textContent='Copy draft URL'
 $('numbers').firstChild.textContent=axes[$('axis').value]+' values'
 if($('down').value)$('rowNumbers').firstChild.textContent=axes[$('down').value]+' values'
 count()
}
function values(row=false){
 const k=$(row?'down':'axis').value
 if(!k)return []
 if(choices[k])return [...$(row?'rowChoices':'choices').querySelectorAll(':checked')].map(c=>c.value)
 return $(row?'rowValues':'values').value.trim().split(/[,\s]+/).filter(Boolean).map(Number)
}
const limits={...geometryLimits,plateDepth:[1,10],platePhase:[0,360],plateWeight:[1,36],steps:[1,300],seed:[0,Number.MAX_SAFE_INTEGER],cfg:[0,20],mix:[0,1],threshold:[0,100],denoise:[.01,1]}
function tune(open){
 $('sweep').classList.toggle('simple',!open)
 $('tuning').setAttribute('aria-expanded',open)
 $('tuning').textContent=open?'Hide variation settings':'More variation settings'
}
$('tuning').onclick=()=>{
 tune($('sweep').classList.contains('simple'))
}
const strengths={near:linear(8,.12,.4),range:[.2,.3,.4,.5,.6,.7,.8,.95],far:linear(8,.58,.98)}
for(const b of $('quickChanges').querySelectorAll('button'))b.onclick=()=>{
 $('axis').value='denoise';$('down').value=''
 changeAxis();fill(strengths[b.dataset.change],[])
}
function count(){
 $('share').textContent='Copy draft URL'
 const a=$('axis').value,r=$('down').value,v=values(),w=values(true),n=v.length*(r?w.length:1)
 for(const b of $('quickChanges').querySelectorAll('button'))b.setAttribute('aria-pressed',a==='denoise'&&!r&&v.join()===strengths[b.dataset.change].join())
 let error=''
 for(const [k,list] of [[a,v],[r,w]])if(k){
 const max=r?32:256
 if(!list.length||list.length>max||new Set(list).size!==list.length)error='Choose 1–'+max+' distinct '+axes[k].toLowerCase()+' values.'
 if(limits[k]){
 const [lo,hi]=limits[k]
 if(list.some(x=>!Number.isFinite(x)||x<lo||x>hi||(['steps','seed','copies','plateDepth'].includes(k)&&!Number.isSafeInteger(x))))error=axes[k]+' must be '+lo+'–'+hi+(['steps','seed','copies','plateDepth'].includes(k)?' in whole numbers.':'.')
 }
 }
 const p=selected.params,avg=(k,f)=>{const list=k===a?v:k===r?w:[p[k]];return list.reduce((sum,x)=>sum+f(x),0)/list.length}
 const seconds=n*(.9+.15*avg('steps',Number)*avg('sampler_name',s=>['heun','dpm_2','dpmpp_sde'].includes(s)?2:1))
 const summary=(k,l)=>axes[k]+' · '+(l.length>16||k==='seed'&&l.length>5?l.slice(0,3).join(', ')+' … '+l.at(-1)+' ('+l.length+')':l.join(', '))
 $('compareSize').querySelector('option[value="custom"]')?.remove()
 const matrix=a==='steps'&&r==='sampler_name'
 $('compareSamplers').setAttribute('aria-pressed',matrix)
 if(matrix){
  const match=samplerGrids.findIndex(g=>g.steps.join()===v.join()&&g.samplers.join()===w.join())
  $('compareSize').selectedIndex=match
  if(match<0){
   const custom=new Option('Custom','custom',false,true)
   custom.disabled=true;$('compareSize').add(custom)
  }
 }else $('compareSize').selectedIndex=0
 $('sweep').classList.toggle('customRange',!$('quickChanges').querySelector('[aria-pressed=true]'))
 const preview=$('preview');preview.replaceChildren()
 const text=document.createElement('b')
 text.textContent=error?'Check values':(r?w.length+' rows × '+v.length+' columns · ':'')+n+' images · roughly '+(seconds<60?Math.ceil(seconds)+' sec':Math.ceil(seconds/60)+' min')
 preview.append(text)
 $('denoiseControl').hidden=mode==='seed'||[a,r].includes('denoise')
 $('mixControl').hidden=mode!=='seed'||[a,r].includes('mix')
 const fixed=document.createElement('p')
 const defaults=selected.branchDefaults||selected.params
 const held=['seed','steps','cfg','sampler_name','scheduler'].filter(k=>![a,r].includes(k)&&defaults[k]!=null)
 fixed.textContent='Local SDXL · Fixed '+held.map(k=>axes[k]+' '+defaults[k]).join(' · ')
 preview.append(fixed)
 for(const [k,l] of [[a,v],[r,w]])if(k){const line=document.createElement('p');line.textContent=summary(k,l);preview.append(line)}
 if(mode==='seed'&&!plate)error='Choose a geometric pattern.'
 if(mode==='compose'&&!strokes.length&&!plate)error='Paint a region or try a motif.'
 $('launch').textContent=([...jobs.values()].some(active)?'Queue ':'Generate ')+n+' image'+(n===1?'':'s')
 if(mode!=='replay'&&!$('target').value.trim())error='Enter a target prompt.'
 $('share').disabled=$('launch').disabled=busy||!!error
 $('failure').textContent=error
}
$('target').oninput=count
$('axis').onchange=$('down').onchange=changeAxis
$('tune').oninput=()=>{for(const b of $('presets').children)b.classList.remove('active');count()}
$('sweepForm').onsubmit=async e=>{
 e.preventDefault();if(busy)return
 busy=true;count()
 try{
 const result=await request('start',{...payload(),...renderTarget()})
 $('sweep').close()
 try{
  if(params.has('seams'))studioStorage.setItem('shadow.seams.'+result.id,'1')
  const original=studioStorage.getItem('shadow.run.'+selected.k)
  if(original&&params.has('draft'))studioStorage.setItem('shadow.run.'+result.id,original)
 }catch{notify('Generation started. Could not store the local recipe link.')}
 await refresh();enter(result.id)
 }catch(err){$('failure').textContent=err.message}
 finally{busy=false;$('share').disabled=$('launch').disabled=false}
}
let seq=0
document.addEventListener('fieldRenamed',()=>refresh().catch(offline))
async function refresh(first=false){
 const id=++seq
 const since=Object.fromEntries([...jobs].map(([k,j])=>[k,j.images.length]))
 const data=await request('fields'+(first?'':'?since='+encodeURIComponent(JSON.stringify(since))))
 if(id!==seq)return
 $('offline').hidden=true
 if(!first)for(const j of data)if(jobs.has(j.id))j.images=jobs.get(j.id).images.concat(j.images)
 const rev=JSON.stringify(data.map(j=>[j.id,j.status,j.images.length,j.binned,j.displayName,j.worker]))
 if(!first&&rev===revision)return
 if(!first){
  const removed=new Set([...jobs.keys()].filter(k=>!data.some(j=>j.id===k)))
  for(let i=all.length-1;i>=0;i--)if(removed.has(all[i].k)){lookup.delete(all[i].file);all.splice(i,1)}
 }
 revision=rev;jobs.clear()
 for(const j of data){
 jobs.set(j.id,j)
 for(const x of j.images)if(!lookup.has(x.file)){lookup.set(x.file,x);all.push(x)}
 }
 if(first||document.body.classList.contains('inWorkspace'))return
 if(pendingMovie&&pendingMovie===exact)watchClip()
 if(page==='plans')liveDesk()
 else if(!$('detail').open&&!$('sweep').open)render()
 else{trail();if($('detail').open){imageTitle(view[cur]);detailLinks(view[cur])}if($('sweep').open)count()}
 if(pendingDesign)openDesignResult()
}
function offline(){ $('offline').hidden=false;$('offline').textContent='Field service unavailable. Reconnecting…' }
if(live)request('worker').then(state=>{$('transformEdit').hidden=!state.ideogram}).catch(()=>{})
function openTransform(){
 const x=view[cur],form=$('transformForm'),dialog=$('transformDialog')
 const lineInput=$('editLines'),ref=$('referenceURL'),submit=$('queueEdit'),hint=$('transformHint')
 const lines=()=>lineInput.value.split(/\r?\n/).map(s=>s.trim()).filter(Boolean)
 const draftKey=storagePrefix+'transform.'+x.file
 const saved=JSON.parse(sessionStorage.getItem(draftKey)||'{}')
 form.reset()
 form.querySelector('details').open=!!saved.reference
 $('transformSource').src=x.thumb||x.file
 lineInput.value=saved.text||''
 $('transformName').value=saved.name||''
 ref.value=saved.reference||''
 form.elements.flow.value=saved.flow||'each'
 const strip=$('referenceStrip')
 strip.replaceChildren()
 for(const item of view.filter(y=>y.k===x.k&&y.file!==x.file).slice(0,24)){
  const b=workButton('',()=>{ref.value=ref.value===imageURL(item)?'':imageURL(item);update()})
  b.title=item.editStep?.title||'Use reference '+(strip.children.length+1)
  const img=new Image()
  img.alt=b.title;img.src=item.thumb||item.file
  b.dataset.url=imageURL(item);b.append(img);strip.append(b)
 }
 function update(){
  const n=lines().length
  const many=form.querySelector('[value=many]')
  many.disabled=n>1
  if(many.checked&&many.disabled)form.elements.flow.value='each'
  const flow=form.elements.flow.value
  const count=flow==='many'?8:n
  $('eachLabel').textContent=n>1?'Independent':'One edit'
  for(const b of strip.children)b.setAttribute('aria-pressed',String(ref.value===b.dataset.url))
  const issue=n>8?'Use up to eight lines.':flow==='chain'&&n<2?'Add a second line for the next step.':lines().some(s=>s.length>1200)?'Shorten each line to 1,200 characters.':''
  hint.textContent=issue||'Auto picks an available worker. Your selected images and instructions go to that machine.'
  submit.disabled=!n||!!issue
  submit.textContent=count>1?'Queue '+count+' edits':'Queue edit'
  try{sessionStorage.setItem(draftKey,JSON.stringify({text:lineInput.value,name:$('transformName').value,reference:ref.value,flow}))}catch{}
 }
 form.oninput=update
 form.onsubmit=async e=>{
  e.preventDefault()
  if(submit.disabled)return
  const flow=form.elements.flow.value,name=$('transformName').value.trim()
  const body={mode:'transform',file:x.file,hash:x.hash,instructions:lines(),copies:flow==='many'?8:1,sequence:flow==='chain'}
  if(name)body.name=name
  if(ref.value)body.reference=ref.value
  submit.disabled=true;hint.textContent='Queuing edits…'
  try{
   const result=await request('start',body)
   sessionStorage.removeItem(draftKey)
   location.assign(result.url)
  }catch(err){hint.textContent=err.message;submit.disabled=false}
 }
 update()
 dialog.showModal()
 lineInput.focus()
}
$('transformEdit').onclick=openTransform
async function boot(){
 if(live){
 try{await refresh(true)}catch{offline()}
 setInterval(()=>refresh().catch(offline),2200)
 }
 readLocal();await startPicks();pickPlate()
 if(accountPicks&&params.has('stars')&&!params.has('run')&&!params.has('image')){
  exact='';filters('');show('saved');return
 }
 const workspace=params.get('workspace')
 if(['design','motion'].includes(workspace)){
  openWorkspace(workspace)
  return
 }
 const k=params.get('run')
 const fromImage=lookup.get(params.get('image'))?.k
 if(jobs.has(k)||(!k&&fromImage)){exact=k||fromImage;filters(exact)}
 show('browse')
 if(params.get('design')==='1'&&!params.has('image')&&jobs.get(k)?.design){
  pendingDesign=k;openDesignResult();return
 }
 if(params.get('watch')==='1'&&jobs.get(k)?.motion){pendingMovie=k;watchClip();return}
 const n=view.findIndex(x=>x.file===params.get('image'));if(n>=0){inspect(n);if(params.get('design')==='1'&&!$('exchangeDesign').hidden)exchangeDesign(view[n]);else if(workEntry?.tool==='variations')branchFrom(n,workEntry.state.mode,workEntry)
 else if(params.has('draft')){
 try{
 const ref=await request('resolve',{url:liveURL+'?'+params.toString()})
 branchFrom(n);restoreDraft(ref.draft)
 }catch(e){notify(e.message)}
 }else if(pendingPlate||params.get('branch')==='1')branchFrom(n,['seed','compose'].includes(params.get('lesson'))?params.get('lesson'):'evolve')}
}
boot()

function offerCopy(run,image){
 const rows=all.filter(x=>x.k===run)
 if(!rows.length)return notify('Wait for the first image.')
 const panel=$('publish'),send=$('sendCopy'),one=$('oneImage'),whole=$('allImages')
 one.parentElement.hidden=!image
 one.checked=!!image;whole.checked=!image
 whole.disabled=active(jobs.get(run))
 $('scopeText').textContent='Entire field · '+rows.length+' images'+(whole.disabled?' (wait for completion)':'')
 $('publicPrompt').value=''
 $('shareStatus').replaceChildren()
 const present=()=>{
  const list=one.checked?[image]:rows
  $('sampleStrip').replaceChildren(...list.slice(0,6).map(x=>{
   const im=new Image();im.src=x.thumb||x.file;im.alt='';return im
  }))
  send.textContent=one.checked?'Share image':'Share field'
 }
 one.onchange=whole.onchange=present
 present()
 send.onclick=async()=>{
  const data=one.checked?{file:image.file,hash:image.hash}:{run,count:rows.length}
  data.prompt=$('publicPrompt').value
  const close=panel.querySelector('button')
  send.disabled=one.disabled=whole.disabled=close.disabled=true
  panel.oncancel=e=>e.preventDefault()
  $('shareStatus').textContent='Preparing copies…'
  try{
   const result=await request('share',data)
   location.href='/shared/'+location.pathname.slice(1)+'?run='+encodeURIComponent(result.id)
  }catch(e){
   $('shareStatus').textContent=e.message
   send.disabled=one.disabled=close.disabled=false
   whole.disabled=active(jobs.get(run))
  }finally{panel.oncancel=null}
 }
 panel.showModal()
}
