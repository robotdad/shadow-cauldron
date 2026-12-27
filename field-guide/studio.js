'use strict'
const el=id=>document.getElementById(id)
const query=new URLSearchParams(location.search)
const families={mandala:'Lotus mandala',rosette:'Compass rose',vesica:'Vesica piscis',orbit:'Tangent circles',crown:'Radial inlay',harmonic:'Harmonic curves',polygon:'Nested polygons',partition:'Recursive partitions'}
const panels=['mandala','rosette','vesica','orbit','crown']
const storage='shadow.incantations.1'
const library=()=>JSON.parse(studioStorage.getItem(storage)||'[]')
const url=(page,args)=>page+'.html?'+new URLSearchParams(args)
const presets=[
 ['The Second Sun','orbit','3:2','Verdigris',51,'An antique celestial instrument, engraved brass and blue enamel, studio photograph on slate'],
 ['Vesica Piscis','vesica','1:1','Garnet',90,'A lens of ruby stained glass, gilded edges, warm backlight'],
 ['Flower of Life','rosette','1:1','Cyanotype',0,'An intricate botanical specimen in blue porcelain, delicate petals, silver filigree'],
 ['Radial Inlay','crown','5:4','Lichen',18,'Marquetry of moss and pale oak, radial pattern'],
 ['Harmonic Drift','harmonic','5:3','Orchid',32,'Woven silk, violet petals, gossamer ribbon'],
 ['Nested Divisions','polygon','8:5','Sumi',5,'A spiral staircase in a hewn stone tower']
].map(([name,family,ratio,palette,phase,prompt],i)=>({name,prompt,evolve:i<3,seams:i<3,variation:i?'save':'field',
 settings:{plate:{family,ratio,phase,depth:i===2?1:3,weight:6},palette,finish:'relief',region:'plate',blend:'screen',opacity:.56,tone:0}}))
let images=[],jobs=[],notice,discarded=[]
function tell(msg){
 el('message').hidden=false;el('message').textContent=msg
 clearTimeout(notice);notice=setTimeout(()=>el('message').hidden=true,6500)
}
window.addEventListener('unhandledrejection',e=>tell(e.reason.message))
async function post(path,data){
 const res=await studioFetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json','X-Field':'1'},body:JSON.stringify(data)})
 if(!res.ok)throw Error((await res.json()).error||'Request failed')
 return res.headers.get('content-type').includes('image')?res.blob():res.json()
}
function node(tag,text,cls){
 const n=document.createElement(tag);n.textContent=text||'';if(cls)n.className=cls;return n
}
function ornament(type){
 const ring=(r,x=0,y=0)=>'<circle cx="'+x+'" cy="'+y+'" r="'+r+'"/>'
 const spin=(n,shape)=>Array.from({length:n},(_,i)=>'<g transform="rotate('+360*i/n+')">'+shape+'</g>').join('')
 const shapes={
  orbit:ring(25,-12)+ring(16,29)+ring(12,-12)+spin(8,ring(30,0,13)),
  vesica:ring(30,15)+ring(30,-15)+ring(26,15)+ring(26,-15)+'<path d="M0 -44L36 0 0 44 -36 0Z M-52 0H52 M0 -52V52"/>',
  rosette:spin(6,ring(22,0,22))+ring(22)+spin(6,'<path d="M0 -44L38 22 -38 22Z"/>'),
 }
 return '<svg aria-hidden="true" viewBox="-54 -54 108 108" fill="none" stroke="currentColor" stroke-width=".85">'+ring(46)+ring(44)+spin(4,'<path d="M0 -54L1 -47 4 -46 1 -45 0 -40 -1 -45 -4 -46 -1 -47Z" fill="currentColor"/>')+(shapes[type]||spin(9,'<rect x="-30" y="-30" width="60" height="60"/>'))+'</svg>'
}
async function home(){
 const config=await (await studioFetch("/api/print")).json()
 const full=query.has('library')
 el('home').hidden=false;el('table').hidden=el('recent').hidden=el('libraryLink').hidden=full
 el('ledger').classList.toggle('library',full)
 el('libraryIntro').hidden=full
 el('recipes').querySelector('h2').hidden=full
 if(full)document.title='Incantations · Shadow Cauldron'
 const saved=library()
 el('recipes').hidden=!full
 if(!full){
  if(saved.length){
   const libraryLink=node('a','','Saved recipes')
   libraryLink.href='?library';el('startHere').append(libraryLink)
  }
  el('ledger').classList.add('recentOnly')
 }
 const recipes=full?[...saved,...presets]:[]
 for(const [i,r] of recipes.slice(0,full?undefined:3).entries()){
  const a=node('a','','spell'),g=r.settings.plate
  a.href=url('studio',{recipe:JSON.stringify(r)})
  a.innerHTML=ornament(g.family)
  const dots=node('div','','inks')
  for(const ink of r.settings.colors||config.palettes[r.settings.palette]||[]){
   const dot=node('i');dot.style.backgroundColor=ink;dots.append(dot)
  }
  const copy=node('div')
  copy.append(node('h3',r.name),node('span',g.ratio+'  ·  '+r.settings.palette+'  ·  '+(r.evolve?'SDXL':'Print')))
  a.append(copy,dots,node('span','↗','arrow'))
  if(i<saved.length&&full){
   const remove=node('button','Remove saved version')
   remove.onclick=()=>{if(confirm('Remove this saved version from this browser?')){saved.splice(i,1);studioStorage.setItem(storage,JSON.stringify(saved));location.reload()}}
   const wrap=node('div');wrap.append(a,remove);el('spells').append(wrap)
  }else el('spells').append(a)
 }
 if(full)return
 if(!space.readonly){
  workShelf()
  document.addEventListener('workSaved',workShelf)
  window.addEventListener('focus',()=>{if(!el('workCards').querySelector('input'))workShelf()})
 }
 promptField()
 if(query.has('idea'))reviewIdea().catch(error=>tell(error.message))
 if(accountPicks){
  try{await syncPicks()}catch{tell('Could not load stars. Retrying…')}
 }
 lightTable()
 recentFields()
}
document.addEventListener('fieldRenamed',({detail})=>{
 const field=jobs.find(j=>j.id===detail.id)
 if(field)field.displayName=detail.displayName
 recentFields()
})
function recentFields(){
 showQueue()
 el("studies").replaceChildren()
 const rows=jobs.filter(j=>j.images.length||j.status!=='cancelled')
 if(!rows.length)rows.push({id:images[0].k,images:images,axis:'Geometry studies'})
 for(const j of rows.slice(0,6)){
  const a=node('a','','study'),strip=node('div','','strip')
  a.href=url('field',{run:j.id})
  if(!j.images.length)strip.textContent=['queued','running'].includes(j.status)?'Awaiting first image':j.status
  const n=Math.min(5,j.images.length)
  for(let i=0;i<n;i++){
   const x=j.images[n===1?0:Math.round(i*(j.images.length-1)/(n-1))],img=new Image()
   img.src=x.thumb||x.file;img.alt='';strip.append(img)
  }
  const settings=j.images[0]?.printSettings
  const single=settings&&n===1?[settings.palette,settings.finish,settings.region==='plate'?'plate':'overlay'].join(' '):''
  const names={printLayer:j.variation?'Print · '+j.variation:'Layered print',hue:'Color · Hue',temperature:'Color · Temperature',saturation:'Color · Saturation',balance:'Color · Pigment balance',ink:'Construction · Ink',sides:'Construction · Order',radius:'Construction · Radius',turn:'Construction · Rotation',sampler_name:'Sampler',cfg:'Guidance',mix:'Noise mix'}
  const title=j.displayName||(j.mode==='snapshot'?'Shared by '+j.author:JSON.parse(studioStorage.getItem('shadow.run.'+j.id)||'null')?.name||j.story?.title||(j.mode==="prompt"?j.prompt.slice(0,42):"")||single||[j.rowAxis,j.axis].filter(Boolean).map(k=>names[k]||k).join(' × ').replaceAll('_',' '))
  const desc=node('div')
  const date=j.created?new Date(j.created).toLocaleDateString(undefined,{month:'short',day:'numeric'}):''
  desc.append(node('h3',title+(space.shared&&(j.displayName||j.mode!=='snapshot')?' · '+j.author:'')),node('span',j.images.length+' '+(j.images.length===1?'image':'images')+(j.status&&j.status!=='complete'?' · '+j.status:'')))
  if(['queued','running','stopping'].includes(j.status)){
   const total=j.values.length*(j.rowValues?.length||1)
   desc.lastChild.textContent=j.images.length+' / '+total+' · '+j.status
   const progress=node('progress')
   progress.max=total;progress.value=j.images.length
   desc.append(progress)
  }
  a.append(strip,desc,node('time',date),node('span','↗','arrow'))
  const entry=node('div','','studyEntry')
  entry.append(a)
  if(j.canBin)entry.append(fieldActions(j))
  el('studies').append(entry)
 }
}
function setupPicker(trigger,onPick){
 function chooseSource(){
  const key=el('search').value.trim().toLowerCase()
  el('sources').replaceChildren()
  for(const x of images){
   const caption=[x.k,x.prompt,x.printSettings?.palette,x.printSettings?.finish].join(' ')
   if(!caption.toLowerCase().includes(key))continue
   const b=node('button'),img=new Image()
   img.loading='lazy';img.src=x.thumb||x.file;img.alt=caption.slice(0,110)
   b.title=img.alt;b.append(img)
   b.onclick=()=>{
    el('picker').close()
    onPick(x)
   }
   el('sources').append(b)
  }
  if(!el('sources').childElementCount)el('sources').textContent='No matches'
 }
 trigger.onclick=()=>{el('picker').showModal();chooseSource()}
 el('closePicker').onclick=()=>el('picker').close()
 el('search').oninput=chooseSource
}

async function paletteDesk(){
 document.title='Color field · Shadow Cauldron'
 const config=await (await studioFetch('/api/print')).json()
 const inherited=JSON.parse(query.get('settings')||'null')
 const requested=query.get('image')
 let source=requested?images.find(x=>x.file===requested):images.find(x=>x.starter)||images.find(x=>!x.k.startsWith("field-"))||images[0]
 if(!source){tell('Open a source in this studio first.');return}
 const axis=el('colorAxis'),target=el('colorTarget'),pattern=el('colorPattern')
 const save=el('saveColors'),status=el('colorStatus'),proofs=el('proofs')
 const explanations={
  hue:'Rotate all five hues together around the color wheel.',
  temperature:'Compare cool blue and warm amber washes.',
  saturation:'Move from muted pigments to intense color.',
  balance:'Shift the middle colors toward the shadows or highlights.'
 }
 let plate=inherited?.plate||(requested&&source.plate)||presets[2].settings.plate
 let colors=(inherited?.colors||config.palettes[inherited?.palette]||config.palettes.Verdigris).slice()
 let sample=inherited?.sample,variants=[],selected=0,revision=0,timer
 if(inherited&&!['image','plate'].includes(inherited.region))target.add(new Option('Current print','print'))
 target.value=inherited?(inherited.region==='image'||inherited.region==='plate'?inherited.region:'print'):requested?'image':'plate'
 if(Object.hasOwn(explanations,query.get('axis')))axis.value=query.get('axis')
 for(const [id,name] of Object.entries(families))pattern.add(new Option(name,id))
 pattern.value=plate.family
 const lab=Palettes.mount({root:el('deskLab'),image:()=>source,presets:config.palettes,startFree:!requested||target.value==='plate',
  apply:(values,hash)=>{colors=values.slice();sample=hash;paint()}})
 const stops=colors.map((_,i)=>{
  const label=node('label'),picker=node('input'),code=node('span')
  picker.type='color';picker.setAttribute('aria-label','Color '+(i+1))
  picker.oninput=()=>{
   colors=active().slice();colors[i]=picker.value;sample=null;paint()
  }
  label.append(picker,code);el('stops').append(label)
  return {picker,code}
 })
 function active(){return variants[selected]?.settings.colors||colors}
 function settings(){
  const input=target.value==='print'?inherited:target.value==='image'?
   {region:'image',tone:inherited?.region==='image'?inherited.tone:.86,finish:'flat'}:
   {region:'plate',finish:inherited?.finish||'relief'}
  const result={...input,plate,palette:'Custom',colors}
  if(sample)result.sample=sample
  else delete result.sample
  return result
 }
 function payload(action){
  return {action,axis:axis.value,file:source.file,hash:source.hash,settings:settings()}
 }
 function select(i){
  selected=i
  const current=active()
  lab.preview(current)
  stops.forEach(({picker,code},k)=>picker.value=code.textContent=current[k])
  for(const [j,b] of [...proofs.children].entries())b.setAttribute('aria-pressed',i===j)
  el('proofLabel').textContent=i?'Selected · '+proofs.children[i].title:'Base palette'
  el('promote').disabled=i===0
  const recipe=structuredClone(presets[2])
  Object.assign(recipe.settings,{plate,palette:'Custom',colors:current})
  recipe.image=source.file
  el('useColors').href=url('studio',{recipe:JSON.stringify(recipe)})
 }
 function paint(){
  const id=++revision
  clearTimeout(timer)
  save.disabled=true
  variants=[]
  proofs.replaceChildren()
  select(0)
  const geometry=target.value==='plate'
  el('patternChoice').hidden=!geometry
  el('colorChoose').hidden=geometry
  el('colorSource').src=source.thumb||source.file
  el('axisHelp').textContent=explanations[axis.value]+' The first tile is the base.'
  status.textContent='Mixing eight previews…'
  const data=payload('variations')
  history.replaceState(null,'',url('studio',{palettes:1,image:source.file,axis:data.axis,settings:JSON.stringify(data.settings)}))
  timer=setTimeout(async()=>{
   try{
    const result=await post('print',data)
    if(id!==revision)return
    variants=result.variants
    for(const [i,v] of variants.entries()){
     const b=node('button'),img=new Image(),strip=node('span')
     const label=i?(v.value>0?'+':'')+v.value+(axis.value==='hue'?'°':'%'):'Base'
     b.title=axis.selectedOptions[0].text+' · '+label
     img.src='data:image/png;base64,'+v.proof;img.alt=b.title
     for(const c of v.settings.colors){
      const color=node('i');color.style.backgroundColor=c;strip.append(color)
     }
     b.append(img,strip,node('small',label))
     b.onclick=()=>select(i)
     proofs.append(b)
    }
    select(0)
    const distinct=new Set(variants.map(v=>v.settings.colors.join().toLowerCase())).size===8
    save.disabled=!!space.readonly||!distinct
    status.textContent=space.readonly?'Read-only studio.':!distinct?'Some palettes repeat. Choose another axis or add color.':'Tap a tile to inspect its palette. Generate saves all eight to Fields.'
   }catch(e){if(id===revision)status.textContent=e.message}
  },200)
 }
 setupPicker(el('colorChoose'),x=>{source=x;lab.render();paint()})
 axis.onchange=target.onchange=paint
 pattern.onchange=()=>{plate={...plate,family:pattern.value};delete plate.layer;paint()}
 el('promote').onclick=()=>{colors=active().slice();paint()}
 el('reverseColors').onclick=()=>{colors=active().slice().reverse();paint()}
 el('keepColors').onclick=()=>{
  lab.keep('My palette',active())
  tell(space.provider==='host'?'Saved for this session':'Saved in this browser')
 }
 save.onclick=async()=>{
  save.disabled=true
  el('colorDesk').inert=true
  status.textContent='Rendering eight colors…'
  try{
   const result=await post('print',payload('color'))
   location.assign(result.url)
  }catch(e){
   el('colorDesk').inert=false;save.disabled=false;status.textContent=e.message
  }
 }
 if(requested&&!inherited){
  const im=new Image()
  im.src=source.file
  await im.decode()
  colors=Palettes.sample(im).colors
  sample=source.hash
 }
 el('colorDesk').hidden=false
 paint()
 watchWork('colors',el('colorDesk').querySelector('section'),()=>({title:'Color · '+axis.value,file:source.file,state:{search:location.search}}))
}
async function init(){
 const rows=await (await studioFetch('/api/fields')).json()
 discarded=rows.filter(j=>j.binned&&j.mine)
 jobs=rows.filter(j=>!j.binned)
 images=[...jobs.flatMap(j=>j.images.map(x=>({...x,k:j.id}))),...Object.entries(studies).flatMap(([k,v])=>Array.isArray(v)?v.map(x=>({...x,k})):[])]
 if(workEntry?.file&&!images.some(x=>x.file===workEntry.file)){
  const source=rows.flatMap(j=>j.images).find(x=>x.file===workEntry.file)
  if(source)images.push(source)
 }
 if(query.has('palettes'))return paletteDesk()
 if(query.has('resume')&&!resumeDraft('recipe')){await home();tell('This draft is no longer in this tab. Open Incantations for saved recipes.');return}
 if(query.has('recipe')||query.has('edit')||query.has('editWork')||query.has('resume'))await editor()
 else await home()
}

async function editor(){
 document.title='Compose an incantation · Shadow Cauldron'
 const config=await (await studioFetch('/api/print')).json()
 const r=workEntry?.state.recipe||resumeDraft('recipe')||(query.has('recipe')?JSON.parse(query.get('recipe')):structuredClone(presets[2]))
 el('editJump').onclick=()=>el('recipeName').scrollIntoView({block:'start'})
 el('previewJump').onclick=()=>el('recipeProof').scrollIntoView({block:'start'})
 const d=r.settings
 if(query.has('plate'))d.plate=JSON.parse(query.get('plate'))
 const g=d.plate
 const original=query.get('image')||r.image
 const source=images.find(x=>x.file===original)||images.find(x=>x.starter)||images[0]
 if(query.has('edit')){
  r.name='Untitled incantation';r.evolve=false;r.seams=false
  if(original){d.region='shape';r.prompt=source.prompt}
 }
 function options(id,values,selected){
  const entries=Array.isArray(values)?values.map(v=>[v,v]):Object.entries(values)
  for(const [key,label] of entries)el(id).add(new Option(label,key,false,String(key)===String(selected)))
 }
 options('family',families,g.family)
 options('ratio',[...new Set(['1:1','2:1','3:2','4:3','5:4','5:3','7:4','8:5','9:8','7:5','9:5','11:6','11:8','13:8','13:9','15:8',g.ratio])],g.ratio)
 options('depth',Array.from({length:10},(_,i)=>i+1),g.depth)
 options('layer',{'':'All layers',inlay:'Inlay',seams:'Seams',nodes:'Nodes',lens:'Lens',crescents:'Crescents'},g.layer)
 options('region',{plate:'Geometry only',shape:'Inside shape',edges:'Edges',outside:'Outside',whole:'Whole image'},d.region)
 for(const key of ['palette','finish','blend'])options(key,config.axes[key],d[key])
 for(const [key,val] of Object.entries({recipeName:r.name,phase:g.phase,weight:g.weight,opacity:Math.round(d.opacity*100),notes:r.notes,prompt:r.prompt,variation:r.variation}))el(key).value=val??''
 for(const key of ['evolve','seams'])el(key).checked=!!r[key]
 const byFile=new Map(images.map(x=>[x.file,x]))
 let custom=d.colors||config.palettes[d.palette],sample=d.sample,previous
 el('palette').add(new Option('Custom','Custom',false,d.palette==='Custom'))
 const lab=Palettes.mount({root:el('paletteLab'),image:()=>byFile.get(el('source').value),
  presets:config.palettes,startFree:!original||d.region==='plate',
  apply:(colors,hash)=>{custom=colors;sample=hash;el('palette').value='Custom';update()}})
 images.forEach((x,i)=>el('source').add(new Option((i+1)+' · '+x.k+' / '+x.file.split('/').pop(),x.file,false,x===source)))
 el('editor').hidden=false
 const value=id=>el(id).value
 function read(){
  const plate={family:value('family'),ratio:value('ratio'),phase:+value('phase'),weight:+value('weight'),depth:+value('depth')}
  if(panels.includes(plate.family)&&value('layer'))plate.layer=value('layer')
  return {name:value('recipeName').trim()||'Untitled incantation',image:value('source'),notes:value('notes'),prompt:value('prompt'),variation:value('variation'),evolve:el('evolve').checked,seams:el('seams').checked&&panels.includes(plate.family),
   settings:{plate,region:value('region'),palette:value('palette'),
    ...(value('palette')==='Custom'?{colors:custom,...(sample?{sample}:{})}:{}),finish:value('finish'),blend:value('blend'),opacity:+value('opacity')/100,tone:0}}
 }
 function print(action,recipe){
  const x=byFile.get(recipe.image)
  return post('print',{action,file:x.file,hash:x.hash,settings:recipe.settings,row:'finish'})
 }
 let timer,version=0,preview
 function update(){
  for(const o of el('layer').options)if(['lens','crescents'].includes(o.value))o.hidden=value('family')!=='vesica'
  if(el('layer').selectedOptions[0]?.hidden)el('layer').value=''
  const recipe=read(),s=recipe.settings,x=byFile.get(recipe.image)
  lab.preview(s.colors||config.palettes[s.palette])
  if(previous!==x.file){previous=x.file;lab.render()}
  const count=config.axes.palette.length+Number(s.palette==='Custom')
  el('variation').options[1].textContent=count+' palettes × 4 finishes'
  const single=recipe.variation==='save',alone=s.region==='plate',panel=panels.includes(s.plate.family)
  el('sourceThumb').src=x.thumb||x.file
  el('layer').disabled=el('seams').disabled=!panel
  el('opacity').disabled=el('blend').disabled=alone
  el('model').hidden=!recipe.evolve
  el('coverage').textContent=(alone?'Only the drawing and pigment appear. The source supplies generation settings.':'The colored drawing blends with the selected source pixels.')+(single?'':' The preview shows one combination. The field varies both palette and finish.')
  el('fineTune').href=url('print',{image:x.file,settings:JSON.stringify(s)})
  el('summary').textContent=recipe.evolve?'Choose a print next to prepare AI variations.':'Saves a new result in Fields.'
  el('run').textContent=single?'Make one print':'Make '+count*4+' prints'
  el('results').hidden=true
  const revision=++version
  clearTimeout(timer)
  el('run').disabled=true
  const status=el('renderStatus')
  status.hidden=false;status.textContent='Preparing preview…'
  timer=setTimeout(async()=>{
   let blob
   try{blob=await print('preview',recipe)}
   catch(e){if(revision===version)status.textContent='Could not update the preview. '+e.message;return}
   if(revision!==version)return
   if(preview)URL.revokeObjectURL(preview)
   el('preview').src=preview=URL.createObjectURL(blob)
   el('preview').hidden=false;status.hidden=true
   el('run').disabled=false
  },230)
 }
 setupPicker(el('choose'),x=>{el('source').value=x.file;update()})
 watchWork('recipe',el('editor').querySelector('.actions'),()=>({title:read().name,file:read().image,state:{recipe:read()}}))
 el('editor').oninput=e=>{if(!['recipeName','notes','prompt'].includes(e.target.id))update()}
 el('saveRecipe').onclick=()=>{
  const recipe=read(),items=library()
  if(!items.some(x=>JSON.stringify(x)===JSON.stringify(recipe)))items.unshift(recipe)
  studioStorage.setItem(storage,JSON.stringify(items))
  tell('Saved in Incantations on this browser')
 }
 el('copy').onclick=async()=>{
  const link=new URL(url('studio',{recipe:JSON.stringify(read())}),location.href)
  await navigator.clipboard.writeText(link.href);tell('Local recipe URL copied, including the prompt and notes')
 }
 el('run').onclick=async()=>{
  const recipe=read()
  if(recipe.evolve&&!recipe.prompt.trim())return tell('Enter a prompt for SDXL.')
  const button=el('run'),label=button.textContent
  el('editor').querySelector('.workbench > div').inert=true
  el('choose').disabled=button.disabled=true;button.textContent='Printing…'
  try{
   const result=await print(recipe.variation,recipe)
   try{studioStorage.setItem('shadow.run.'+result.id,JSON.stringify(recipe))}
   catch{tell('Print saved. This browser could not store the recipe link.')}
   el('output').href=result.url;el('results').hidden=false
   el('picks').replaceChildren()
   el('pick').textContent=recipe.evolve?'Choose a print to review the five-image SDXL draft.':'Saved to Fields.'
   if(recipe.evolve){
    const ref=await post('resolve',{url:result.url})
    for(const x of ref.image?[ref.image]:ref.images){
     const b=node('button'),img=new Image()
     img.src=x.thumb||x.file;img.alt=x.params.palette+' '+x.params.finish
     b.append(img);b.title=img.alt
     b.onclick=async()=>{
      const draft=await post('draft',{file:x.file,hash:x.hash,mode:'evolve',axis:'denoise',values:[.3,.48,.62,.76,.88],prompt:recipe.prompt})
      const next=new URL(draft.url)
      if(recipe.seams)next.searchParams.set('seams','1')
      location.href=next
     }
     el('picks').append(b)
    }
   }
   el('results').scrollIntoView({block:'nearest'})
  }finally{
   el('editor').querySelector('.workbench > div').inert=false
   el('choose').disabled=button.disabled=false;button.textContent=label
  }
 }
 update()
 if(original&&source.file!==original){el('run').disabled=true;tell('Original source unavailable. Check the replacement source before printing.')}
}

// Compare coarse color and spatial contrast locally. No changes to source files.
const signatures=new Map()
function signature(x){
 if(!signatures.has(x.hash))signatures.set(x.hash,(async()=>{
  const img=new Image()
  img.src=x.thumb||x.file
  try{
   await img.decode()
   const canvas=document.createElement('canvas')
   canvas.width=canvas.height=8
   const ctx=canvas.getContext('2d')
   ctx.imageSmoothingQuality='high'
   ctx.drawImage(img,0,0,8,8)
   const data=ctx.getImageData(0,0,8,8).data
   const out=[]
   for(let i=0;i<data.length;i+=4){
    const light=j=>(data[j]+2*data[j+1]+data[j+2])/4
    out.push(data[i],data[i+1],data[i+2],i%32?light(i)-light(i-4):0,i>=32?light(i)-light(i-32):0)
   }
   return out
  }catch{return null}
 })())
 return signatures.get(x.hash)
}
function separation(a,b){
 if(!a||!b)return 0
 let sum=0
 for(let i=0;i<a.length;i++)sum+=(a[i]-b[i])**2
 return Math.sqrt(sum/a.length)
}
function lightTable(){
 const storageKey='ghoul.field.1'
 const wall=el('exposures')
 let feed=studioStorage.getItem('shadow.feed')||'mix',playing=false,history=[],pos=-1,revision=0
 const perPage=()=>innerWidth<=610?2:innerWidth<940?3:5
 const jobIds=new Set(jobs.map(j=>j.id))
 const catalog=images.filter(x=>!jobIds.has(x.k))
 let updating=false
 async function refresh(){
  if(updating||document.hidden)return
  updating=true
  try{
   const existing=new Map(jobs.map(j=>[j.id,j]))
   const counts=Object.fromEntries(jobs.map(j=>[j.id,j.images.length]))
   const response=await studioFetch('/api/fields?since='+encodeURIComponent(JSON.stringify(counts)))
   if(!response.ok)return
   const updates=(await response.json()).filter(j=>!j.binned)
   if(updates.length!==jobs.length&&jobs.some(j=>!updates.some(u=>u.id===j.id)))return location.reload()
   if(!updates.some(j=>j.images.length||existing.get(j.id)?.status!==j.status||existing.get(j.id)?.displayName!==j.displayName)){if(activeFields().length)workerState();return}
   jobs=updates.map(j=>({...j,images:[...(existing.get(j.id)?.images||[]),...j.images]}))
   recentFields()
   if(feed!=='stars'&&pool().length>wall.children.length)el('nextSet').disabled=el('rotate').disabled=false
  }catch{ /* Retain the last visible work while the server reconnects. */ }
  finally{updating=false}
 }
 setInterval(refresh,6000)
 document.addEventListener('visibilitychange',refresh)
 if(accountPicks)followPicks(()=>{
  if(feed==='stars'||pos<0)reset()
  else display(history[pos])
 },tell)
 const starred=()=>accountPicks?myStars():JSON.parse(studioStorage.getItem(storageKey)||'{}').saved||{}
 function pool(){
  const saved=starred()
  const recent=jobs.flatMap(j=>[...j.images].reverse())
  const all=[...recent,...catalog]
  const byFile=new Map(all.map(x=>[x.file,x]))
  const files=sharedStars?[...starMembers.keys()]:Object.keys(saved)
  const favorites=files.reverse().map(f=>byFile.get(f)).filter(x=>x&&(sharedStars||saved[x.file].hash===x.hash))
  const starButton=el('feeds').lastElementChild
  starButton.textContent=(favorites.length?'★':'☆')+' Starred'+(favorites.length?' '+favorites.length:'')
  if(feed==='stars')return favorites
  if(feed==='recent')return recent.length?recent:catalog
  return [...new Map([...favorites,...all].map(x=>[x.hash,x])).values()]
 }
 function display(set){
  wall.replaceChildren()
  // Keep the artwork stable when the viewport changes or an inspector closes.
  const snapshot={feed,pos,sets:history.map(row=>row.map(x=>x.file))}
  try{sessionStorage.setItem(storagePrefix+'shadow.table',JSON.stringify(snapshot))}catch{}
  const saved=starred()
  for(const x of set){
   const frame=node('div','','frame')
   const open=node('a'),img=new Image()
   open.href=url('field',{run:x.k,image:x.file})
   img.src=x.file;img.alt=x.printSettings?[x.printSettings.palette,x.printSettings.finish,'print'].join(' '):x.prompt?.slice(0,100)||'Inspect image'
   open.append(img)
   const isStar=saved[x.file]?.hash===x.hash
   const star=node('button',isStar?'★':'☆','pin')
   star.setAttribute('aria-pressed',String(isStar))
   star.title=starHint(isStar)
   star.setAttribute('aria-label',star.title)
   star.onclick=async()=>{
    if(accountPicks){
     star.disabled=true
     try{
      await setPick(x,!isStar)
      if(feed==='stars')reset()
      else display(set)
     }catch(e){tell(e.message);star.disabled=false}
     return
    }
    const state=JSON.parse(studioStorage.getItem(storageKey)||'{"plans":[],"saved":{}}')
    if(isStar)delete state.saved[x.file]
    else state.saved[x.file]={hash:x.hash,note:''}
    studioStorage.setItem(storageKey,JSON.stringify(state))
    pool()
    if(feed==='stars')reset()
    else display(set)
   }
   const branch=node('a','＋','make')
   branch.title='Start a recipe with this image';branch.setAttribute('aria-label',branch.title)
   branch.href=url('studio',{edit:'new',image:x.file})
   frame.append(open,star,branch)
   if(sharedStars&&feed==='stars')creditStars(frame,x.file)
   wall.append(frame)
  }
  if(!set.length){
   const link=node('a','Open Fields and tap ☆ on an image ↗','empty')
   link.href='field.html';wall.append(link)
  }
  el('prevSet').disabled=pos<1
  el('nextSet').disabled=el('rotate').disabled=pool().length<=set.length
 }
 async function next(){
  if(pos+1<history.length)return display(history[++pos])
  const token=++revision
  const list=pool(),saved=starred(),n=perPage()
  const previous=history.slice(-2).flat()
  const seen=new Set(history.flat().map(x=>x.hash))
  let available=list.filter(x=>!seen.has(x.hash))
  if(available.length<n&&pos>=0){
   const last=new Set(history[pos].map(x=>x.hash))
   available.push(...list.filter(x=>seen.has(x.hash)&&!last.has(x.hash)),...list.filter(x=>last.has(x.hash)))
  }
  // Reserve a different set of runs when the library has enough material.
  const priorRuns=new Set(previous.map(x=>x.k))
  const otherRuns=available.filter(x=>!priorRuns.has(x.k))
  if(new Set(otherRuns.map(x=>x.k)).size>=n)available=otherRuns
  // Round-robin runs before sampling more siblings. Bound thumbnail reads.
  const groups=new Map()
  for(const x of available){
   if(!groups.has(x.k))groups.set(x.k,[])
   groups.get(x.k).push(x)
  }
  const candidates=[]
  const buckets=Array.from(groups.values())
  // Sample the whole archive for Mix instead of exhausting adjacent sweeps.
  if(feed==='mix'){
   const start=Math.max(1,buckets.findIndex(rows=>!saved[rows[0].file]))
   for(let i=buckets.length-1;i>start;i--){
    const j=start+Math.floor(Math.random()*(i-start+1))
    ;[buckets[i],buckets[j]]=[buckets[j],buckets[i]]
   }
  }
  for(let i=0;candidates.length<Math.min(32,available.length);i++){
   for(const rows of buckets)if(rows[i]&&candidates.length<32)candidates.push(rows[i])
  }
  const refs=await Promise.all(candidates.map(signature))
  const past=await Promise.all(previous.map(signature))
  const novelty=refs.map(ref=>Math.min(52,...past.map(p=>separation(ref,p))))
  const jitter=candidates.map(()=>feed==='mix'?Math.random()*8:0)
  const subjects=candidates.map(x=>new Set((x.prompt||x.k).toLowerCase().match(/[\p{L}]{4,}/gu)||[]))
  function sameSubject(a,b){
   const shared=[...a].filter(word=>b.has(word)).length
   return shared>0&&shared>=Math.min(a.size,b.size)*.36
  }
  if(token!==revision)return
  const picks=[]
  const priority=x=>feed==='mix'&&saved[x.file]?.hash===x.hash
  while(picks.length<Math.min(n,candidates.length)){
   let best=-Infinity,idx=0
   candidates.forEach((x,i)=>{
    if(picks.includes(i))return
    const distance=Math.min(58,...picks.map(j=>separation(refs[i],refs[j])))
    const repeats=picks.some(j=>candidates[j].k===x.k)
    const similar=picks.some(j=>sameSubject(subjects[i],subjects[j]))
    // Penalize near duplicates across pages as well as within the strip.
    const shared=previous.some(p=>p.k===x.k||p.prompt&&p.prompt===x.prompt)
    const recentCost=shared?42:0
    const score=distance+novelty[i]-recentCost-(repeats?65:0)-(similar?52:0)
      -i*(feed==='recent'?3:.8)+(priority(x)?32:0)+(i===0?18:0)+jitter[i]
    if(score>best){best=score;idx=i}
   })
   picks.push(idx)
  }
  const set=picks.map(i=>candidates[i])
  history.push(set)
  if(history.length>120)history.shift()
  pos=history.length-1
  display(set)
 }
 function reset(){
  history=[];pos=-1
  for(const b of el('feeds').children)b.setAttribute('aria-pressed',String(b.dataset.feed===feed))
  next()
 }
 for(const b of el('feeds').children)b.onclick=()=>{feed=b.dataset.feed;studioStorage.setItem('shadow.feed',feed);reset()}
 el('nextSet').onclick=next
 el('prevSet').onclick=()=>{revision++;if(pos>0)display(history[--pos])}
 el('rotate').onclick=()=>{
  playing=!playing
  const btn=el('rotate')
  btn.textContent=playing?'Ⅱ':'▷'
  btn.setAttribute('aria-label',playing?'Pause slideshow':'Play slideshow')
  btn.title=playing?'Pause slideshow':'Change selection every 15 seconds'
  btn.setAttribute('aria-pressed',String(playing))
 }
 setInterval(()=>{if(playing&&!document.hidden&&!wall.matches(':hover,:focus-within')&&!el('nextSet').disabled)next()},15000)
 window.addEventListener('storage',e=>{
  if(e.key!==storageKey)return
  if(feed==='stars'||pos<0)reset()
  else display(history[pos])
 })
 // Opening a field and returning via Back can restore a cached page.
 window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()})
 let count=perPage()
 window.addEventListener('resize',()=>{
  if(count===perPage())return
  count=perPage()
  if(pos<0)return reset()
  const all=pool()
  for(let i=0;i<history.length;i++){
   const row=history[i]
   history[i]=[...row,...all.filter(x=>!row.includes(x))].slice(0,count)
  }
  display(history[pos])
 })
 const snapshot=JSON.parse(sessionStorage.getItem(storagePrefix+'shadow.table')||'null')
 if(snapshot?.feed===feed&&snapshot.pos>0){
  const byFile=new Map(pool().map(x=>[x.file,x]))
  const sets=snapshot.sets.map(row=>row.map(f=>byFile.get(f)).filter(Boolean))
  if(sets.every(row=>row.length===count)){
   history=sets;pos=snapshot.pos
   for(const b of el('feeds').children)b.setAttribute('aria-pressed',String(b.dataset.feed===feed))
   display(history[pos])
   return
  }
 }
 reset()
}

const activeFields=()=>jobs.filter(j=>['queued','running','stopping'].includes(j.status)).reverse()
async function workerState(){
 try{
  const state=await (await studioFetch('/api/worker')).json()
  const note=state.online?'SDXL worker online':state.configured?'Worker offline · queued fields will wait':'Start the SDXL worker to render'
  el('workerState').textContent=note
  el('queueStatus').textContent=note+' · '+activeFields().length+' active in this studio'
 }catch{el('workerState').textContent='Worker status unavailable'}
}
function showQueue(){
 const list=activeFields()
 el('queueRows').replaceChildren()
 el('queuePanel').hidden=!list.length
 workerState()
 let waiting=0
 for(const j of list){
  const queued=j.status==='queued'
  const line=node('div','','queueRow')
  const label=j.mode==='prompt'?j.prompt.slice(0,70):[j.mode||'Replay',j.rowAxis,j.axis].filter(Boolean).join(' · ').replaceAll('_',' ')
  const link=node('a',label+' ↗');link.href=url('field',{run:j.id})
  const total=j.values.length*(j.rowValues?.length||1)
  line.append(node('small',queued?'Waiting '+(++waiting):j.status),link,node('span',j.images.length+' / '+total))
  if(j.mine!==false&&j.status!=='stopping'){
   const b=node('button',queued?'Cancel queued field':'Stop after current')
   b.onclick=async()=>{
    b.disabled=true
    try{
     await post('stop',{id:j.id,queuedOnly:queued})
     j.status=queued?'cancelled':'stopping'
     recentFields()
    }finally{b.disabled=false}
   }
   line.append(b)
  }
  el('queueRows').append(line)
 }
}
async function reviewIdea(){
 const original=location.href
 const {draft,idea}=await post('resolve',{url:original})
 if(draft?.mode!=='prompt')throw Error('Choose a prompt draft.')
 const dialog=el('ideaReview'),concept=draft.concept
 dialog.querySelector('small').textContent='Personal · Idea '+idea.revision
 if(idea.previous){
  const previous=node('a','Previous draft')
  previous.href=url('studio',{idea:idea.previous})
  dialog.querySelector('small').append(' · ',previous)
 }
 el('ideaTitle').textContent=concept?.title||'First study'
 el('ideaBrief').hidden=!concept
 el('ideaBrief').textContent=concept?.brief||''
 el('ideaDirection').textContent=concept?.direction||''
 el('ideaPrompt').value=draft.prompt
 el('ideaNegative').value=draft.negative
 const count=draft.values.length*(draft.rowValues?.length||1)
 const size=count+' image'+(count===1?'':'s')
 el('ideaSettings').textContent='SDXL · '+size+' · '+(draft.target||'Auto')
 const axes=[[draft.axis,draft.values]]
 if(draft.rowAxis)axes.push([draft.rowAxis,draft.rowValues])
 const fixed=Object.entries(draft.base).filter(([k])=>!axes.some(([axis])=>axis===k))
 el('ideaRecipe').textContent=[...axes.map(([k,v])=>[k,v.join(', ')]),...fixed]
  .map(([k,v])=>k.replaceAll('_',' ')+'  '+v).join('\n')
 const run=el('runIdea'),save=el('reviseIdea')
 run.textContent='Queue '+size
 async function submit(action){
  if(!el('ideaPrompt').reportValidity()||run.disabled)return
  run.disabled=save.disabled=true
  el('ideaError').textContent=''
  try{
   const result=await post(action,{url:original,prompt:el('ideaPrompt').value,negative:el('ideaNegative').value})
   location.assign(action==='start'?url('field',{run:result.id}):result.url)
  }catch(error){
   el('ideaError').textContent=error.message
   run.disabled=save.disabled=false
  }
 }
 save.onclick=()=>submit('draft')
 run.onclick=()=>submit('start')
 el('closeIdea').onclick=()=>dialog.close()
 dialog.onclose=()=>history.replaceState(null,'',location.pathname)
 dialog.showModal()
}
function promptField(){
 const form=el('fromText'),dialog=el('newPrompt')
 for(const s of samplerNames){
  const name=s.replaceAll('_',' ')
  el('sampler_name').add(new Option(name,s))
  const label=node('label'),input=node('input')
  input.type='checkbox';input.value=s
  label.append(input,name);el('samplerList').append(label)
 }
 for(const s of ['normal','karras','exponential','simple'])el('schedule').add(new Option(s,s))
 const varyHints={
  seed:'Explore different interpretations of your prompt by changing the starting seed for each image.',
  steps:'Keep the same starting seed and see how more steps change the shapes and details.',
  cfg:'See how the image changes as you give the words in your prompt more weight.',
  samplerSteps:'Compare samplers down the rows and step counts across the columns, all from the same seed.',
  sampler_name:'Compare sampling methods while keeping the starting seed and step count fixed.',
  scheduler:'See how spending more steps on broad shapes or fine details changes the result.',
  seedSteps:'Each column starts from a different seed. Read down to see what more steps do to each version.'
 }
 const compare=()=>el('sweepAxis').value==='samplerSteps'
 const boxes=()=>[...el('samplerList').querySelectorAll('input')]
 function chooseGrid(){
  if(compare()){
   const grid=samplerGrids[el('amount').value]
   el('stepList').value=grid.steps.join(', ')
   for(const box of boxes())box.checked=grid.samplers.includes(box.value)
  }
  update()
 }
 function choices(){
  const axis=el('sweepAxis').value
  const sizes={seed:[1,4,8,16,32,64,256],seedSteps:[4,8,16,32],steps:[4,8,16,32],cfg:[4,8,16],sampler_name:[4,8],scheduler:[4]}[axis]
  el('amount').replaceChildren()
  if(compare()){
   for(const [i,g] of samplerGrids.entries())el('amount').add(new Option(g.label,i))
   el('amount').add(new Option('Custom','custom'))
   el('amount').lastChild.disabled=true
  }else for(const size of sizes){
   const label=axis==='seedSteps'?size+' × '+size:size+' image'+(size===1?'':'s')
   el('amount').add(new Option(label,size,false,size===(axis==="seed"?space.preferences?.count??8:8)))
  }
  el('comparePrompt').hidden=!compare()
  for(const k of ['steps','cfg','sampler_name']){
   el(k).disabled=axis===k||(k==='steps'&&axis==='seedSteps')||(compare()&&k!=='cfg')
   el(k).parentElement.hidden=el(k).disabled
  }
  el('schedule').parentElement.hidden=axis==='scheduler'
  el('seedTitle').textContent=['seed','seedSteps'].includes(axis)?'First seed':'Shared seed'
  chooseGrid()
 }
 function plan(seed){
  const axis=el('sweepAxis').value,n=+el('amount').value
  const base={seed,steps:+el('steps').value,cfg:+el('cfg').value,sampler_name:el('sampler_name').value,scheduler:el('schedule').value}
  const source={mode:'prompt',prompt:el('idea').value.trim(),negative:el('avoid').value.trim(),base}
  if(compare()){
   const values=el('stepList').value.trim().split(/[,\s]+/).filter(Boolean).map(Number)
   const rowValues=boxes().filter(b=>b.checked).map(b=>b.value)
   return {...source,axis:'steps',values,rowAxis:'sampler_name',rowValues}
  }
  const row=axis==='seedSteps'
  const steps=Array.from({length:n},(_,i)=>Math.round(8+i*40/(n-1||1)))
  const values=Array.from({length:n},(_,i)=>axis==='steps'?steps[i]:axis==='cfg'?+(2+i*10/(n-1)).toFixed(2):axis==='sampler_name'?samplerNames[i]:axis==='scheduler'?el('schedule').options[i].value:seed+i)
  return {...source,axis:row?'seed':axis,values,...(row?{rowAxis:'steps',rowValues:steps}:{})}
 }
 function update(){
  const seed=+el('firstSeed').value,p=plan(seed),n=p.values.length*(p.rowValues?.length??1)
  const span=a=>a.length===1?a[0]:a[0]+' – '+a.at(-1)
  const mean=a=>a.reduce((sum,v)=>sum+v,0)/a.length
  const steps=p.axis==='steps'?p.values:p.rowAxis==='steps'?p.rowValues:[p.base.steps]
  const methods=p.axis==='sampler_name'?p.values:compare()?p.rowValues:[p.base.sampler_name]
  const seconds=n*(.9+.15*mean(steps)*mean(methods.map(s=>['heun','dpm_2','dpmpp_sde'].includes(s)?2:1)))
  const hint=p.axis==='seed'?'Blank or 0 picks a random first seed. Later seeds are consecutive.':'Blank or 0 picks one random seed for the whole field.'
  el('seedHint').textContent=hint+' The actual seed is saved with each image.'
  let error=''
  if(compare()){
   const match=samplerGrids.findIndex(g=>g.steps.join()===steps.join()&&g.samplers.join()===methods.join())
   el('amount').value=match<0?'custom':String(match)
   if(methods.length<2)error='Choose at least two samplers.'
   else if(steps.length<2||steps.length>32||steps.some(v=>!Number.isInteger(v)||v<1||v>300)||new Set(steps).size!==steps.length)
    error='Enter 2–32 distinct step counts, each a whole number from 1 to 300.'
  }
  const classic=compare()&&samplerGrids[el('amount').value]?.steps===comparisonSteps.classic
  const explanation=classic?'Doctor Ghoul tests eight samplers at eight step counts. The 200- and 300-step columns use two-thirds of all sampling steps.':varyHints[el('sweepAxis').value]
  if(el('varyHint').textContent!==explanation)el('varyHint').textContent=explanation
  const label=compare()?methods.length+' samplers × '+steps.length+' step counts':
   p.axis==='sampler_name'?p.values.join(', '):p.axis==='seed'?p.values.length+' image'+(p.values.length===1?'':'s')+(seed?' ('+span(p.values)+')':''):p.axis+' '+span(p.values)
  el('estimate').textContent=error||label+(p.rowAxis==='steps'?' × steps '+span(p.rowValues):'')+' · roughly '+(seconds<60?Math.ceil(seconds)+' seconds':Math.ceil(seconds/60)+' minutes')+' of rendering'
  el('submitPrompt').textContent='Queue '+n+' image'+(n===1?'':'s')
  el('submitPrompt').disabled=!!error||submitting||!!space.readonly
 }
 let submitting=false
 el('amount').onchange=chooseGrid
 let stopPrompt,promptEntry=workEntry?.tool==='prompt'?workEntry:null
 el('newField').onclick=()=>{
  showQueue();dialog.showModal()
  if(!stopPrompt)stopPrompt=watchWork('prompt',el('promptWork'),()=>{
   if(!el('idea').value.trim()&&!el('avoid').value.trim())return null
   const fields=Object.fromEntries(['idea','avoid','sweepAxis','amount','firstSeed','steps','cfg','sampler_name','schedule','stepList'].map(k=>[k,el(k).value]))
   return {title:fields.idea.trim().slice(0,80)||'New prompt',state:{fields,methods:boxes().filter(b=>b.checked).map(b=>b.value),fine:el('fineSettings').open}}
  },promptEntry)
 }
 dialog.addEventListener('close',()=>{
  stopPrompt?.();stopPrompt=null;promptEntry=null
  if(!space.readonly)workShelf()
  form.reset();el('sweepAxis').value='seed';el('fineSettings').open=false;choices()
 })
 el('cancelPrompt').onclick=el('dismissPrompt').onclick=()=>dialog.close()
 el('sweepAxis').onchange=choices
 form.oninput=e=>{if(!['amount','sweepAxis'].includes(e.target.id))update()}
 function defaults(){
  if(!space.preferences||dialog.open)return
  const p=space.preferences
  el('steps').defaultValue=el('steps').value=p.steps
  el('cfg').defaultValue=el('cfg').value=p.guidance
  for(const option of el('sampler_name').options)option.defaultSelected=option.selected=option.value===p.sampler
 }
 window.addEventListener('preferences',()=>{if(!dialog.open){defaults();choices()}})
 defaults()
 choices()
 form.addEventListener('invalid',e=>{
  if(e.target.closest('#fineSettings'))el('fineSettings').open=true
 },true)
 if(query.has('new')){
  const lesson=query.get('lesson')
  const practice={seed:'seed',steps:'steps',sampler:'samplerSteps',schedule:'scheduler',guidance:'cfg'}
  if(Object.hasOwn(practice,lesson)){
   el('idea').value='An ancient stone doorway in a mossy forest, opening into a sunlit grove, soft mist and slanting light'
   el('sweepAxis').value=practice[lesson];choices()
  }
  if(workEntry?.tool==='prompt'){
   const {fields,methods,fine}=workEntry.state
   el('sweepAxis').value=fields.sweepAxis;choices()
   for(const [k,v] of Object.entries(fields))el(k).value=v
   for(const box of boxes())box.checked=methods.includes(box.value)
   el('fineSettings').open=fine;update()
  }
  history.replaceState(null,'',location.pathname)
  el('newField').click()
 }
 form.onsubmit=async e=>{
  e.preventDefault()
  if(el('submitPrompt').disabled)return
  submitting=true
  el('submitPrompt').disabled=true
  el('textError').textContent=''
  try{
   const seed=+el('firstSeed').value||1+crypto.getRandomValues(new Uint32Array(1))[0]
   const result=await post('start',{...plan(seed),...renderTarget()})
   location.href=url('field',{run:result.id})
  }catch(error){
   el('textError').textContent=error.message
   submitting=false;update()
  }
 }
}
init()

async function workShelf(){
 const panel=el('workShelf'),cards=el('workCards'),toggle=el('toggleBin'),error=el('workError')
 panel.hidden=false
 const bin=location.hash==='#bin'||toggle.getAttribute('aria-pressed')==='true'
 toggle.setAttribute('aria-pressed',bin)
 toggle.onclick=()=>{
  toggle.setAttribute('aria-pressed',!bin)
  history.replaceState(null,'',bin?'#workShelf':'#bin')
  workShelf()
 }
 const names={patterns:'Geometry',recipe:'Incantation',idea:'Idea',prompt:'Prompt',variations:'Image variations',print:'Print',drawing:'Drawing',colors:'Color'}
 async function run(fn){
  error.textContent=''
  try{await fn()}catch(e){error.textContent=e.message}
 }
 await run(async()=>{
  const {items}=await workAPI('list')
  if(toggle.getAttribute('aria-pressed')!==String(bin))return
  const count=items.filter(i=>i.binned).length+discarded.length
  toggle.textContent=bin?'In progress':'Recycle bin · '+count
  panel.querySelector('h2').textContent=bin?'Recycle bin':'In progress'
  el('workHint').textContent=bin?'Kept until you delete them. Restore a field to return it to browsing.':'Private to you in this studio. Edited studies save here automatically.'
  cards.replaceChildren()
  const rows=items.filter(i=>!!i.binned===bin)
  if(bin)rows.push(...discarded.map(j=>({id:j.id,tool:'field',title:j.displayName||j.prompt||j.story?.title||j.mode,
   binned:j.binned,file:j.images[0]?.thumb||j.images[0]?.file,count:j.images.length})))
  if(!rows.length)cards.append(node('p',bin?'The bin is empty.':'Try a prompt, paint a mask or start a print.'))
  for(const item of rows.sort((a,b)=>(b.binned||b.updated).localeCompare(a.binned||a.updated))){
   const field=item.tool==='field',card=node('article'),controls=node('div','','workControls')
   const date=new Date(item.binned||item.updated).toLocaleString(undefined,{month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})
   if(item.file){
    const im=new Image()
    im.src=images.find(x=>x.file===item.file)?.thumb||item.file;im.alt='';im.loading='lazy'
    card.append(im)
   }
   const caption=node('div')
   const kind=field?'Field · '+item.count+' images':item.tool==='idea'?'Idea · v'+item.revision:names[item.tool]
   caption.append(node('small',kind+' · '+date),node('h3',item.label||item.title))
   card.append(caption,controls)
   async function change(action){
    if(action==='delete'&&!confirm('Permanently delete '+(field?'this field and all '+item.count+' images':'this draft')+'? This cannot be undone.'))return
    await workAPI(action+(field?'Field':''),{id:item.id,version:item.version,confirm:item.binned})
    sessionStorage.removeItem(workKey+item.id)
    if(field)location.reload()
    else await workShelf()
   }
   function rename(){
    const input=document.createElement('input')
    input.value=item.label||item.title;input.maxLength=100;input.setAttribute('aria-label','Draft name')
    caption.replaceChildren(input)
    const submit=()=>run(async()=>{
     await workAPI('rename',{id:item.id,version:item.version,label:input.value})
     await workShelf()
    })
    controls.replaceChildren(workButton('Save name',submit),workButton('Cancel',workShelf))
    input.onkeydown=e=>{if(e.key==='Enter')submit();else if(e.key==='Escape')workShelf()}
    input.select()
   }
   if(bin)controls.append(workButton('Restore',()=>run(()=>change('restore'))),workButton('Delete forever',()=>run(()=>change('delete'))))
   else controls.append(workButton('Resume',()=>run(()=>openWork(item.id))),iconButton('rename','Rename draft',rename),iconButton('bin','Move draft to recycle bin',()=>run(()=>change('bin'))))
   cards.append(card)
  }
  if(location.hash==='#bin'||location.hash==='#workShelf')panel.scrollIntoView({block:'start'})
 })
}
