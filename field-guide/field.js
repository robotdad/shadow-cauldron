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
 try{studioStorage.setItem(key,JSON.stringify({saved,plans}))}
 catch{alert('Storage unavailable. Export a backup before leaving this page.')}
 $('saved').textContent='Starred · '+Object.keys(saved).length
}
function restore(d){
 if(!Array.isArray(d.plans)||!d.saved||d.plans.some(p=>!p.id||typeof p.name!=='string'||!p.kind||!p.prompt||!p.status||(p.file&&(!lookup.has(p.file)||lookup.get(p.file).hash!==p.hash)))||Object.entries(d.saved).some(([f,x])=>!lookup.has(f)||lookup.get(f).hash!==x.hash))throw Error('Backup does not match these studies')
 saved={...d.saved,...saved};plans=plans.concat(d.plans.filter(p=>!plans.some(q=>p.id===q.id)))
}
function readLocal(){try{const s=studioStorage.getItem(key);if(s)restore(JSON.parse(s))}catch{notify('Could not load browser storage.')}}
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
function show(p){
 page=p
 for(const k of ['browse','saved','plans'])$(k).classList.toggle('active',p===k)
 $('field').hidden=p==='plans';$('desk').hidden=p!=='plans'
 $('saved').textContent='Starred · '+Object.keys(saved).length
 if(p==='plans')desk();else render()
}
for(const k of ['browse','saved','plans'])$(k).onclick=()=>{resetRoute();exact='';filters('');show(k)}
$('family').onchange=$('subject').onchange=()=>{resetRoute();exact='';render()}
$('help').onclick=()=>$('keys').showModal()
function render(){
 trail()
 view=all.filter(x=>(exact||!jobs.get(x.k)?.binned)&&(page!=='saved'||saved[x.file])&&(!exact||x.k===exact)&&(!$('family').value||(jobs.has(x.k)?'generated':group(x.k))===$('family').value)&&(!$('subject').value||subject(ancestors(x.k)[0]?.parentRun||x.k)===$('subject').value))
 $('count').textContent=view.length+(view.length===1?' image':' images')+(exact&&!jobs.has(exact)?' · '+exact:'')
 $('tiles').innerHTML=view.map((x,n)=>`<div class="tile"><button aria-label="Inspect ${title(x.k)} ${n+1}" onclick="inspect(${n})"><img loading="lazy" decoding="async" alt="" src="${x.thumb||x.file}"></button><div class="tools">${diveButton(x,n)}<button title="Toggle local save" class="${saved[x.file]?'mark':''}" onclick="toggle(${n})">${saved[x.file]?'★':'☆'}</button><button title="Branch from this result" onclick="branchFrom(${n})">＋</button></div></div>`).join('')||'<p style="grid-column:1/-1;padding:24px">No images here yet. Try another filter or star an image in the field.</p>'
 const job=jobs.get(exact)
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
 $('size').disabled=!!job?.rowAxis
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
 if(job&&!view.length)$('tiles').replaceChildren()
 if(active(job))for(let n=view.length;n<total(job);n++){
 const cell=document.createElement('div');cell.className='tile pending';cell.textContent=cellLabel(job,n);$('tiles').append(cell)
 }
}
function toggle(n){
 const x=view[n],f=x.file
 if(saved[f])delete saved[f];else saved[f]={hash:x.hash,note:$('detail').open?$('reason').value:''}
 persist()
 const btn=$('tiles').children[n].querySelector('.tools button[title="Toggle local save"]')
 btn.textContent=saved[f]?'★':'☆';btn.classList.toggle('mark',!!saved[f])
 if($('detail').open)starLabel()
 else if(page==='saved')render()
 else notify(saved[f]?'Saved in this browser':'Star removed')
}
function starLabel(){
 const on=!!saved[view[cur].file]
 $('star').textContent=on?'★':'☆'
 $('star').setAttribute('aria-pressed',String(on))
 $('star').title=on?'Remove star (S)':'Star in this browser (S)'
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
 $('medium').textContent=x.printLayers?'Layered print':color?'Color field':d?'Pigment print':x.snapshot?'Shared by '+jobs.get(x.k).author:x.starter?'Geometry':x.imported?'Reference edit':'SDXL study'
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
  b.title=title(view[i].k)+' · '+(i+1)
  b.append(img);strip.append(b)
 }
 strip.hidden=view.length<2
 if(restoreFocus)strip.querySelector('[aria-current]').focus({preventScroll:true})
}
function inspect(n){
 cur=(n+view.length)%view.length
 const x=view[cur]
 describePlate(x);rememberImage(x);detailLinks(x);$('photo').src=x.file;$('place').textContent=(cur+1)+' / '+view.length
 const job=jobs.get(x.k)
 const caption=job?pathLabel(job,x):title(x.k)
 $('title').textContent=job?.mode==='prompt'?'Explore this image':caption
 $('prompt').textContent=(x.imported?'Suggested SDXL prompt · ':'')+x.prompt
 $('facts').replaceChildren()
 if(job?.mode==='prompt')$('medium').textContent=caption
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
 if(e.target.matches('input,textarea')||e.ctrlKey||e.metaKey||e.altKey)return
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
 const refs=Object.entries(saved).map(([f,x])=>({file:f,note:x.note,technique:recipe(lookup.get(f))}))
 const a=document.createElement('a');a.download='image-field-'+new Date().toISOString().slice(0,10)+'.json'
 a.href=URL.createObjectURL(new Blob([JSON.stringify({saved,plans,refs},null,2)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
$('restore').onclick=()=>$('upload').click()
$('upload').onchange=async e=>{
 try{restore(JSON.parse(await e.target.files[0].text()));persist();desk();notify('Backup merged. Existing entries kept.')}
 catch{notify('Could not import this backup. Check its format and source files.')}
 e.target.value=''
}
