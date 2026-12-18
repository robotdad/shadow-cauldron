'use strict'
const $=id=>document.getElementById(id)
const q=new URLSearchParams(location.search)
const field=(file,run)=>new URL('field.html?'+new URLSearchParams(file?{image:file}:{run}),location.href).href
let x,config,stack=[],selected=-1,initial,busy=false,lab,proofRevision=0,revision=0,timer,previewUrl
const undo=[]
function fail(e){$('error').textContent=e.message||String(e)}
window.addEventListener('unhandledrejection',e=>fail(e.reason))
async function api(name,body,png=false){
 const res=await studioFetch('/api/'+name,{method:'POST',headers:{'Content-Type':'application/json','X-Field':'1'},body:JSON.stringify(body)})
 if(!res.ok)throw Error((await res.json()).error||'Request failed')
 return png?res.blob():res.json()
}
const resolve=url=>api('resolve',{url})
function catalogGroups(){
 return Object.entries(studies).filter(([,items])=>Array.isArray(items)&&items.length)
}
async function startPrint(){
 $('printStart').hidden=false
 if(q.has('choose'))document.querySelector('#printStart h2').textContent='Choose an image for this pattern'
 const response=await studioFetch('/api/fields')
 if(!response.ok)throw Error('Could not load fields. Reload to try again.')
 const jobs=(await response.json()).filter(j=>!j.binned)
 const groups=jobs.filter(j=>j.images.length).map(j=>[j.id,j.images,j.displayName||j.story?.title||j.prompt?.slice(0,45)||(j.mode==='layers'?'Print · '+(j.variation||'layers'):'')||[j.mode,j.axis].filter(Boolean).join(' · ')])
 for(const [id,items] of catalogGroups())groups.push([id,items,id])
 const entries=[]
 for(const [key,items,title] of groups){
  const name=title.replaceAll('printLayer','layer variations').replaceAll('_',' ')
  $('sourceField').add(new Option(name+' ('+items.length+')',key))
  items.forEach((item,i)=>{
   const label=name+' / '+(i+1)
   const search=[key,label,item.prompt,item.file,item.printSettings?.palette].join(' ').toLowerCase()
   entries.push({key,item,label,search,position:i})
  })
 }
 // Show a cross-section of fields before the next image in each series.
 entries.sort((a,b)=>a.position-b.position)
 let matches=[],shown=0
 function more(){
  for(const {item,label} of matches.slice(shown,shown+48)){
   const a=document.createElement('a'),img=new Image()
   const args=new URLSearchParams({image:item.file})
   if(q.has('choose'))args.set('settings',q.get('settings'))
   a.href='print.html?'+args
   img.loading='lazy';img.src=item.thumb||item.file
   img.alt=a.title=label
   a.append(img);$('printSources').append(a)
   shown++
  }
  $('moreSources').hidden=shown>=matches.length
 }
 function filter(){
  const key=$('sourceField').value,term=$('findSource').value.trim().toLowerCase()
  matches=entries.filter(row=>(!key||row.key===key)&&row.search.includes(term))
  $('found').textContent=matches.length?matches.length+' images':entries.length?'No matching images':'No images yet'
  $('printSources').replaceChildren();shown=0;more()
 }
 $('sourceField').onchange=$('findSource').oninput=filter
 $('moreSources').onclick=more
 filter()
}
const layer=()=>stack[selected]
const title=k=>k[0].toUpperCase()+k.slice(1)
const names={rosette:'Compass rose',mandala:'Lotus mandala',vesica:'Vesica piscis',crown:'Radial inlay',orbit:'Tangent circles',harmonic:'Harmonic curves',partition:'Recursive partitions',polygon:'Nested polygons'}
function make(tag,text){
 const el=document.createElement(tag)
 if(text!=null)el.textContent=text
 return el
}
function button(text,click,tip){
 const b=make('button',text)
 b.onclick=click
 if(tip){b.title=tip;b.setAttribute('aria-label',tip)}
 return b
}
function settings(options={}){
 return {...config.defaults,plate:{family:'rosette',depth:3,phase:15,weight:5,ratio:'1:1'},tone:0,opacity:1,finish:'flat',...options}
}
const pigment=(palette='Verdigris')=>({kind:'pigment',opacity:.6,visible:true,settings:settings({palette,region:'image'})})
const geometry=(plate,palette='Verdigris')=>({kind:'geometry',opacity:.72,visible:true,settings:settings({plate,palette})})
const finish=(name='paper')=>({kind:'finish',visible:true,finish:name,opacity:.8})
const inks=d=>d.palette==='Custom'?d.colors:config.palettes[d.palette]
function print(action,layers=stack,extra={}){
 return api('print',{action,layers,file:x.file,hash:x.hash,...extra},['preview','thumb','download'].includes(action))
}
function snapshot(){
 undo.push(structuredClone({stack,selected}))
 if(undo.length>48)undo.shift()
 $('undo').disabled=false
}
function mutate(fn){
 snapshot();fn();refresh()
}
function append(...items){
 if(stack.length+items.length>10)return fail('A print holds up to ten layers.')
 mutate(()=>{stack.push(...structuredClone(items));selected=stack.length-1})
}
function studyLink(file=x.file){
 const args=new URLSearchParams({image:file})
 if(!stack.length&&(x.printLayers||x.construction))args.set('flat','1')
 if(stack.length){args.set('layers',JSON.stringify(stack));args.set('select',selected)}
 return 'print.html?'+args
}
function wipe(){
 const amount=+$('wipe').value
 $('sourceTag').hidden=$('line').hidden=!amount
 $('printTag').hidden=amount===100
 $('line').style.left=amount+'%'
 $('after').style.clipPath='inset(0 0 0 '+amount+'%)'
 $('compare').textContent=amount?'Full print':'Compare'
}
$('wipe').oninput=wipe
$('compare').onclick=()=>{$('wipe').value=+$('wipe').value?0:50;wipe()}
function update(){
 $('error').textContent=''
 history.replaceState(null,'',studyLink())
 const ticket=++revision
 clearTimeout(timer)
 closeProofs()
 const original=!stack.some(l=>l.visible&&l.opacity>0)
 for(const id of ['save','evolve'])$(id).disabled=original||space.readonly
 $('download').disabled=original
 $('wipe').hidden=$('compare').hidden=$('after').hidden=original
 $('printTag').hidden=original
 if(original){
  $('wipe').value=0;wipe();$('printTag').hidden=true
  $('status').textContent='Original image · no effects'
  return
 }
 wipe()
 $('status').textContent='Updating preview…'
 timer=setTimeout(async()=>{
  try{
   const blob=await print('preview')
   if(ticket!==revision)return
   if(previewUrl)URL.revokeObjectURL(previewUrl)
   $('after').src=previewUrl=URL.createObjectURL(blob)
   $('status').textContent='Preview · '+stack.filter(l=>l.visible).length+' visible'
  }catch(e){if(ticket===revision){fail(e);$('status').textContent='Preview failed'}}
 },120)
}
function layerName(l){
 if(l.kind==='geometry')return names[l.settings.plate.family]||'Geometry'
 if(l.kind==='construction')return 'Construction · '+l.figures.length+(l.figures.length===1?' figure':' figures')
 if(l.kind==='finish')return title(l.finish)+' finish'
 return l.settings.palette+' pigment'
}
function stackList(){
 $('stack').replaceChildren()
 $('intro').hidden=!!stack.length
 $('sheetCount').textContent=stack.length+' / 10'
 for(const b of $('addTools').children)b.disabled=stack.length>=10
 for(let i=stack.length-1;i>=0;i--){
  const l=stack[i],name=layerName(l),row=make('div')
  row.classList.toggle('chosen',i===selected)
  row.classList.toggle('off',!l.visible)
  const pick=button('',()=>{selected=i;refresh()})
  pick.className='selectLayer'
  pick.setAttribute('aria-pressed',i===selected)
  const icon=make('span',l.kind==='construction'?'✧':l.kind==='finish'?'▧':'')
  icon.className='markLayer'
  if(l.settings)icon.style.background='linear-gradient(135deg,'+inks(l.settings).join(',')+')'
  pick.append(icon,make('span',name))
  const toggle=button(l.visible?'◉':'○',()=>mutate(()=>{l.visible=!l.visible;selected=i}),(l.visible?'Hide ':'Show ')+name)
  function move(delta){
   const b=button(delta>0?'↑':'↓',()=>mutate(()=>{
    stack.splice(i,1);stack.splice(i+delta,0,l);selected=i+delta
   }),'Move '+name+(delta>0?' up':' down'))
   b.disabled=!stack[i+delta]
   return b
  }
  row.append(toggle,pick,move(1),move(-1))
  $('stack').append(row)
 }
}
function range(parent,label,obj,key,min,max,step,scale=1){
 const line=make('label',label),out=make('output'),input=make('input')
 Object.assign(input,{type:'range',min,max,step,value:obj[key]*scale})
 const read=()=>out.value=input.value+(scale===100?'%':'')
 input.oninput=()=>{
  if(!input.dirty){snapshot();input.dirty=true}
  obj[key]=input.valueAsNumber/scale;read();update()
 }
 input.onchange=()=>input.dirty=false
 read();line.append(out,input);parent.append(line)
}
function choose(parent,label,obj,key,values){
 const line=make('label',label),select=make('select')
 for(const v of values)select.add(new Option(title(v),v))
 select.value=obj[key]
 select.onchange=()=>mutate(()=>{obj[key]=select.value})
 line.append(select);parent.append(line)
}
function setColors(colors,hash){
 mutate(()=>{
  const d=layer().settings
  d.palette='Custom';d.colors=colors.slice()
  if(hash)d.sample=hash
  else delete d.sample
 })
}
function swatches(){
 const d=layer().settings
 $('palette').value=d.palette
 const colors=inks(d)
 lab.preview(colors)
 $('swatches').replaceChildren()
 colors.forEach((color,i)=>{
  const c=make('input');c.type='color';c.value=color;c.ariaLabel='Pigment '+(i+1)
  c.onchange=()=>{const next=colors.slice();next[i]=c.value;setColors(next)}
  $('swatches').append(c)
 })
}
let figure=0
function controls(){
 const l=layer(),panel=$('adjustments')
 $('controls').hidden=!l
 if(!l)return
 panel.replaceChildren()
 $('layerTitle').textContent=title(l.kind)+' · '+(selected+1)
 $('inkTools').hidden=!l.settings
 if(l.settings)swatches()
 range(panel,'Layer opacity',l,'opacity',0,100,1,100)
 const axes=[]
 if(l.kind==='finish')choose(panel,'Surface',l,'finish',config.axes.finish)
 if(l.kind==='construction'){
  panel.append(button('Edit drawing ↗',()=>picker('construction',true)))
  if(figure>=l.figures.length)figure=0
  const list=make('select')
  list.ariaLabel='Figure to vary'
  l.figures.forEach((f,i)=>list.add(new Option('Figure '+(i+1)+' · '+f.kind,i,false,i===figure)))
  list.onchange=()=>{figure=+list.value;closeProofs();controls()}
  panel.append(list)
  const f=l.figures[figure]
  if(['polygon','star'].includes(f.kind))axes.push('sides')
  axes.push('radius','ink')
  if(f.kind!=='circle')axes.push('turn')
 }
 if(l.kind==='geometry'){
  const d=l.settings,g=d.plate
  panel.append(button('Change geometry ↗',()=>picker('geometry',true)),make('p',layerName(l)+' · '+g.ratio+' · depth '+g.depth+(g.layer?' · '+g.layer:'')))
  choose(panel,'Coverage',d,'region',['shape','edges','outside','whole','plate'])
  if(d.region!=='plate')choose(panel,'Blend',d,'blend',config.axes.blend)
  const more=make('details');more.append(make('summary','Alignment and print settings'))
  range(more,'Scale',d,'scale',25,200,1,100)
  range(more,'Angle',d,'angle',-180,180,1)
  for(const [k,name] of [['dx','Horizontal'],['dy','Vertical']])range(more,name,d,k,-384,384,1)
  if(d.region!=='plate'){
   range(more,'Tint underneath',d,'tone',0,100,1,100)
   range(more,'Pattern strength',d,'opacity',0,100,1,100)
  }
  choose(more,'Plate finish',d,'finish',config.axes.finish)
  panel.append(more)
  axes.push('depth','phase','weight')
  if(d.region!=='plate')axes.push('blend')
 }
 if(l.settings)axes.push('hue','temperature','saturation','balance','palette')
 axes.push('opacity')
 if(l.kind==='finish')axes.push('finish')
 $('axis').replaceChildren()
 for(const key of axes)$('axis').add(new Option(title(key),key))
 $('show').disabled=!l.visible
 $('show').textContent=l.visible?'Preview variations':'Hidden layer'
}
function refresh(){
 figure=0
 stackList();controls();update()
}
$('remove').onclick=()=>mutate(()=>{stack.splice(selected,1);selected=Math.min(selected,stack.length-1)})
$('undo').onclick=()=>{
 const prior=undo.pop()
 stack=prior.stack;selected=prior.selected
 $('undo').disabled=!undo.length;refresh()
}
$('reset').onclick=()=>mutate(()=>{stack=structuredClone(initial);selected=stack.length-1})
$('pigment').onclick=()=>append(pigment())
$('finish').onclick=()=>append(finish())
$('palette').onchange=()=>mutate(()=>{
 const d=layer().settings
 d.colors=inks(d).slice();d.palette=$('palette').value;delete d.sample
})
async function sampleImage(item){
 const active=layer(),im=new Image()
 im.src=item.file;await im.decode()
 if(layer()===active)setColors(Palettes.sample(im).colors,item.hash)
}
$('extract').onclick=()=>sampleImage(x)
$('sample').onclick=async()=>{
 const url=prompt('Paste a local field image URL')
 if(!url)return
 const result=await resolve(url)
 if(!result.image)throw Error('Choose an individual image.')
 await sampleImage(result.image)
}

let editing,background
function picker(kind,replace=false){
 const old=replace?layer():null
 editing={kind,old}
 const args=new URLSearchParams({printPicker:1,image:x.file,run:x.k})
 if(kind==='geometry'){
  args.set('family',old?.settings.plate.family||'mandala')
  args.set('view','palette')
  args.set('size','2')
  const paint=old?.settings||stack.slice().reverse().find(l=>l.visible&&l.settings)?.settings
  if(paint)args.set('colors',JSON.stringify(inks(paint)))
 }
 $('pickerTitle').textContent=kind==='geometry'?'Choose geometry':'Draw on this print'
 $('pickerFrame').contentWindow.location.replace(kind+'.html?'+args)
 $('picker').showModal()
}
$('geometry').onclick=()=>picker('geometry')
$('construction').onclick=()=>picker('construction')
$('cancelPicker').onclick=()=>$('picker').close()
$('picker').onclose=()=>{
 editing=null
 $('pickerFrame').contentWindow.location.replace('about:blank')
 if(background)URL.revokeObjectURL(background)
 background=null
}
window.addEventListener('message',async e=>{
 const child=$('pickerFrame').contentWindow
 if(e.origin!==location.origin||e.source!==child||!editing||!$('picker').open)return
 const msg=e.data,session=editing
 if(msg?.close){$('picker').close();return}
 const {kind,old}=session
 if(kind==='construction'&&msg?.type==='drawingReady'){
  const below=old?stack.slice(0,selected):stack
  const blob=below.length?await print('preview',below):null
  if(editing!==session)return
  background=blob?URL.createObjectURL(blob):null
  child.postMessage({type:'drawingInput',background:background||x.file,figures:old?.figures},location.origin)
  return
 }
 if(msg?.type!==kind)return
 const item=old?structuredClone(old):kind==='geometry'?geometry(msg.plate):{kind,visible:true,opacity:1}
 if(kind==='geometry'){
  item.settings.plate=msg.plate
  if(msg.colors){
   Object.assign(item.settings,{palette:'Custom',colors:msg.colors})
   if(msg.sample)item.settings.sample=msg.sample
   else delete item.settings.sample
  }
 }else item.figures=msg.figures
 $('picker').close()
 if(old)mutate(()=>{stack[selected]=item})
 else append(item)
})
function variation(){
 return {index:selected,axis:$('axis').value,figure}
}
function closeProofs(){
 proofRevision++
 $('fieldPanel').hidden=true
 $('proofGrid').replaceChildren()
}
$('hideField').onclick=closeProofs
$('axis').onchange=closeProofs
$('show').onclick=async()=>{
 const ticket=++proofRevision,params=variation()
 $('fieldPanel').hidden=false
 $('proofGrid').replaceChildren()
 $('saveGrid').disabled=true
 $('legend').textContent='Rendering previews…'
 $('fieldPanel').scrollIntoView({block:'nearest'})
 let variants
 try{({variants}=await print('variations',stack,params))}
 catch(e){if(ticket===proofRevision)$('legend').textContent=e.message;return}
 if(ticket!==proofRevision)return
 $('legend').textContent='Varying '+params.axis+' on '+layerName(layer())+'. Other layers stay fixed. Tap a tile to use it.'
 for(const [i,item] of variants.entries()){
  const b=button('',()=>mutate(()=>{stack[selected]=item.layer}))
  const im=new Image();im.src='data:image/png;base64,'+item.proof;im.alt=item.value
  b.append(im,make('span',i?item.value:'Base'))
  $('proofGrid').append(b)
 }
 $('saveGrid').disabled=!!space.readonly
 $('saveGrid').textContent='Save field of '+variants.length
 $('fieldPanel').scrollIntoView({block:'nearest'})
}
async function save(action,evolve=false){
 if(busy)return
 busy=true
 $('printEditor').inert=true
 $('status').textContent='Saving print…'
 try{
  const record=await print(action,stack,action==='field'?variation():{})
  location.assign(record.url+(evolve?'&branch=1':''))
 }catch(e){
  busy=false;$('printEditor').inert=false;$('status').textContent='Save failed';fail(e)
 }
}
$('save').onclick=()=>save('save')
$('saveGrid').onclick=()=>save('field')
$('evolve').onclick=()=>save('save',true)
$('copy').onclick=async()=>{
 await navigator.clipboard.writeText(location.href)
 $('copy').textContent='Copied'
 setTimeout(()=>$('copy').textContent='Copy study URL',1800)
}
$('download').onclick=async()=>{
 const blob=await print('download'),link=make('a')
 link.href=URL.createObjectURL(blob);link.download='layered-print.png';link.click()
 setTimeout(()=>URL.revokeObjectURL(link.href),3000)
}
function suggestions(){
 const recipes=[
  ['Cyanotype · paper',[pigment('Cyanotype'),finish()]],
  ['Verdigris · mandala',[geometry({family:'mandala',ratio:'3:2',depth:4,phase:15,weight:6})]],
  ['Garnet · etched rose',[geometry({family:'rosette',ratio:'1:1',depth:3,phase:0,weight:6},'Garnet'),finish('etched')]],
  ['Gold · compass',[{kind:'construction',visible:true,opacity:1,figures:[{kind:'circle',x:.5,y:.5,radius:.41,turn:0,sides:6,ink:'gold',weight:2,opacity:.9},{kind:'polygon',x:.5,y:.5,radius:.41,turn:0,sides:7,ink:'gold',weight:2,opacity:.9}]}]]
 ]
 for(const [name,items] of recipes){
  const b=button('',()=>{append(...items);$('stage').scrollIntoView({block:'start'})})
  const im=new Image();im.alt=name
  b.append(im,make('span',name));$('recipes').append(b)
  print('thumb',items).then(blob=>{im.src=URL.createObjectURL(blob)}).catch(()=>b.remove())
 }
}
async function init(){
 if(!q.get('image')&&(q.has('choose')||!q.has('plate')&&!q.has('settings')))return startPrint()
 $('closePrint').hidden=false
 config=await (await studioFetch('/api/print')).json()
 const input=q.get('image')||catalogGroups()[0]?.[1][0].file
 if(!input)throw Error('Choose a source image first.')
 const ref=await resolve(field(input))
 let study
 x=ref.image
 if(q.has('layers')){
  stack=(await resolve(location.href)).printLayers
 }else if(q.has('settings')||q.has('plate')){
  const d=settings({...config.defaults,...JSON.parse(q.get('settings')||'{}')})
  if(q.has('plate'))d.plate=JSON.parse(q.get('plate'))
  if(!q.has('settings'))d.region='plate'
  stack=[{kind:d.region==='image'?'pigment':'geometry',settings:d,opacity:d.region==='image'?d.tone:1,visible:true}]
 }else if(!q.has('flat')&&(x.printLayers||x.construction)){
  if(x.printLayers)study=ref.lineage.at(-1)
  stack=x.printLayers||[{kind:'construction',visible:true,opacity:1,figures:x.construction}]
  x=(await resolve(field(ref.lineage.at(-1).parent))).image
 }
 initial=structuredClone(stack)
 selected=q.has('select')&&stack[+q.get('select')]?+q.get('select'):(study?.index??stack.length-1)
 $('base').src=$('originalThumb').src=x.file
 await $('base').decode()
 $('stage').style.setProperty('--ratio',$('base').naturalWidth/$('base').naturalHeight)
 $('back').textContent='← Source image'
 $('back').href=field(input)+'&run='+encodeURIComponent(ref.run)
 lab=Palettes.mount({root:$('paletteLab'),image:()=>x,presets:config.palettes,apply:setColors})
 for(const name of [...config.axes.palette,'Custom'])$('palette').add(new Option(name,name))
 $('studyTools').hidden=$('printEditor').hidden=false
 handoffButtons($('save'),async mode=>{
  if(!stack.length)throw Error('Add a layer to save a print first.')
  const layers=mode==='one'?[layer()]:stack
  if(!layers[0])throw Error('Choose a layer first.')
  return print('save',layers)
 },()=>layer()?layerName(layer()):'')
 refresh()
 if(study?.variation){
  figure=study.figure||0
  controls()
  if([...$('axis').options].some(o=>o.value===study.variation))$('axis').value=study.variation
 }
 suggestions()
 watchWork('print',$('studyTools'),()=>stack.length?{file:x.file,title:stack.map(layerName).join(' · '),state:{search:location.search}}:null)
 const peers=(await resolve(field(null,x.k))).images
 $('siblings').hidden=peers.length<2
 for(const item of peers){
  const b=button('',()=>location.assign(studyLink(item.file)))
  const im=new Image()
  im.loading='lazy';im.src=item.thumb||item.file;im.alt=item.file.split('/').pop()
  b.setAttribute('aria-current',item.file===x.file)
  b.append(im);$('variants').append(b)
 }
}
init()
