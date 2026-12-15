'use strict'
const $=id=>document.getElementById(id)
const q=new URLSearchParams(location.search)
const field=(file,run)=>new URL('field.html?'+new URLSearchParams(file?{image:file}:{run}),location.href).href
const geo=g=>'/api/geometry?'+new URLSearchParams({plate:JSON.stringify(g)})
let lab,sourceRows=[],x,ref,config,d,initial,custom,sample,timer,seq=0,version=0,urls=[],previewURL
function fail(e){$('error').textContent=e.message||String(e)}
window.addEventListener('unhandledrejection',e=>fail(e.reason))
async function api(name,body,png=false){
 const res=await studioFetch('/api/'+name,{method:'POST',headers:{'Content-Type':'application/json','X-Field':'1'},body:JSON.stringify(body)})
 if(!res.ok)throw Error((await res.json()).error||'Request failed')
 return png?res.blob():res.json()
}
const resolve=url=>api('resolve',{url})
const printRequest=(action,settings=d,item=x)=>api('print',{action,settings,file:item.file,hash:item.hash,row:$('row').value},['preview','thumb','download'].includes(action))
function wipe(){
 const alone=d.region==='plate',v=alone?0:$('wipe').value
 $('compare').hidden=$('wipe').hidden=$('base').hidden=alone
 $('stage').querySelector('small').hidden=alone||+v===0
 $('after').style.clipPath='inset(0 0 0 '+v+'%)'
 $('line').style.left=v+'%';$('line').hidden=+v===0
 $('compare').textContent=+v?'Full print':'Compare'
}
$('wipe').oninput=wipe
$('compare').onclick=()=>{$('wipe').value=+$('wipe').value?0:50;wipe()}
function range(id,label,place,min,max,step){
 const l=document.createElement('label'),v=document.createElement('output'),i=document.createElement('input')
 Object.assign(i,{id,type:'range',min,max,step})
 i.oninput=()=>{d[id]=Number(i.value);update()}
 l.append(v,label,i);$(place).append(l)
}
function setPalette(name){
 d.palette=name
 delete d.colors;delete d.sample
 if(name==='Custom'){d.colors=custom.slice();if(sample)d.sample=sample}
}
function swatches(){
 for(const b of $('pigments').children)b.setAttribute('aria-pressed',String(b.title===d.palette))
 const colors=d.colors||config.palettes[d.palette]
 lab.preview(colors)
 for(const [i,c] of colors.entries())$('swatches').children[i].value=c
}
function update(){
 $('error').textContent=''
 for(const k of ['palette','region','blend','finish'])$(k).value=d[k]
 for(const k of ['opacity','tone','dx','dy','scale','angle']){
  $(k).value=d[k]
  $(k).previousElementSibling.value=['opacity','tone','scale'].includes(k)?Math.round(100*d[k])+'%':d[k]+(k==='angle'?'°':' px')
 }
 const alone=d.region==='plate',g=d.plate
 wipe()
 $('blend').parentNode.hidden=$('tint').hidden=$('fade').hidden=alone
 if(alone)$('row').value='finish'
 $('row').disabled=alone
 $('help').textContent=(alone?'Only the colored pattern is printed. The source supplies suggested settings. ':'')+'Evolve saves a print and opens SDXL settings. Generation waits for you to launch it.'
 $('partLabel').hidden=!['orbit','crown','vesica','rosette','mandala'].includes(g.family)
 for(const o of $('part').options)if(['lens','crescents'].includes(o.value))o.hidden=g.family!=='vesica'
 $('part').value=g.layer||''
 $('desc').textContent=g.family+' · '+g.ratio+' · depth '+g.depth+' · '+g.phase+'° · '+g.weight+' px'
 $('geo').href='geometry.html?'+new URLSearchParams({run:x.k,image:x.file,family:g.family,plate:JSON.stringify(g),print:JSON.stringify(d)})
 if($('platePic').getAttribute('src')!==geo(g))$('platePic').src=geo(g)
 swatches()
 $('colorField').href='studio.html?'+new URLSearchParams({palettes:'1',image:x.file,settings:JSON.stringify(d)})
 history.replaceState(null,'','?'+new URLSearchParams({image:x.file,settings:JSON.stringify(d),row:$('row').value}))
 clearGrid()
 const n=++seq
 $('status').textContent='Printing…'
 clearTimeout(timer)
 timer=setTimeout(async()=>{
  const b=await printRequest('preview')
  if(n!==seq)return
  if(previewURL)URL.revokeObjectURL(previewURL)
  $('after').src=previewURL=URL.createObjectURL(b)
  $('status').textContent=alone?'768 × 768 · Geometry only':'768 × 768 · Drag to compare'
 },110)
}
function clearGrid(){
 version++
 urls.forEach(u=>URL.revokeObjectURL(u));urls=[]
 $('grid').replaceChildren()
 const n=config.axes.palette.length+(d.palette==='Custom'?1:0)
 const rows=config.axes[$('row').value]
 $('legend').textContent=n+' palettes across · '+rows.join(' / ')+' down'
 $('saveGrid').hidden=$('row').value==='source'
 if($('saveGrid').hidden)$('legend').textContent+=' · Select a cell to edit or save it with its own parent.'
 $('saveGrid').textContent='Save '+(n*rows.length)+' prints'
 $('show').textContent='Preview field'
}
$('show').onclick=async()=>{
 clearGrid()
 const id=version
 const names=config.axes.palette.concat(d.palette==='Custom'?['Custom']:[])
 const key=$('row').value,queue=[]
 $('grid').style.setProperty('--n',names.length)
 for(const val of config.axes[key])for(const name of names){
  const source=key==='source'?sourceRows[config.axes.source.indexOf(val)]:x
  const opt={...d,palette:name}
  if(key!=='source')opt[key]=val
  const b=document.createElement('button'),im=new Image(),s=document.createElement('span')
  s.textContent=im.alt=b.title=name+' · '+val
  b.onclick=()=>{
   setPalette(name)
   if(key==='source'&&source!==x){
    location.href='print.html?'+new URLSearchParams({image:source.file,settings:JSON.stringify(d)})
    return
   }
   if(key!=='source')d[key]=val
   update();window.scrollTo(0,0)
  }
  b.append(im,s);$('grid').append(b)
  queue.push({opt,im,source})
 }
 async function next(){
  while(queue.length&&id===version){
   const {opt,im,source}=queue.shift(),blob=await printRequest('thumb',opt,source)
   if(id!==version)return
   im.src=URL.createObjectURL(blob);urls.push(im.src)
  }
 }
 $('show').textContent='Printing…'
 await Promise.all([next(),next(),next()])
 if(id===version)$('show').textContent='Refresh previews'
}
function extract(source,hash){
 custom=Palettes.sample(source).colors
 sample=hash;setPalette('Custom');update()
}
async function sampleImage(item){
 const im=new Image();im.src=item.file;await im.decode();extract(im,item.hash)
}
$('extract').onclick=()=>sampleImage(x)
$('sample').onclick=async()=>{
 const u=prompt('Paste a local field image URL')
 if(!u)return
 const result=await resolve(u)
 if(!result.image)throw Error('Open one image and copy its URL first.')
 await sampleImage(result.image)
}
$('copy').onclick=async()=>{await navigator.clipboard.writeText(location.href);$('copy').textContent='Copied';setTimeout(()=>$('copy').textContent='Copy study URL',1800)}
$('download').onclick=async()=>{
 const a=document.createElement('a');a.href=URL.createObjectURL(await printRequest('download'))
 a.download='print-'+d.palette+'-'+d.finish+'.png';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)
}
let saving=false
async function save(action,evolve=false){
 if(saving)return
 saving=true
 $('status').textContent='Saving to the image field…'
 try{
  const record=await printRequest(action)
  location.href=record.url+(evolve?'&branch=1':'')
 }finally{saving=false}
}
$('save').onclick=()=>save('save')
$('saveGrid').onclick=()=>save('field')
$('evolve').onclick=()=>save('save',true)
$('reset').onclick=()=>{d=structuredClone(initial);if(d.colors){custom=d.colors.slice();sample=d.sample}update()}
function figure(label,src,id){
 const f=document.createElement('figure'),im=new Image(),caption=document.createElement('figcaption')
 if(id)im.id=id
 if(src)im.src=src
 im.alt=caption.textContent=label
 f.append(im,caption);$('process').append(f)
}
function catalogGroups(){
 return Object.entries(studies).filter(([,items])=>Array.isArray(items)&&items.length)
}
async function startPrint(){
 $('printStart').hidden=false
 const response=await studioFetch('/api/fields')
 if(!response.ok)throw Error('Could not load fields. Reload to try again.')
 const jobs=await response.json()
 const groups=jobs.filter(j=>j.images.length).map(j=>[j.id,j.images,j.story?.title||[j.mode,j.axis].filter(Boolean).join(' · ')])
 for(const [id,items] of catalogGroups())groups.push([id,items,id])
 const entries=[]
 for(const [key,items,title] of groups){
  const name=title===key?title:title+' · '+key.slice(-5)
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
   a.href='print.html?'+new URLSearchParams({image:item.file})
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
async function init(){
 if(!q.get('image')&&!q.has('plate')&&!q.has('settings'))return startPrint()
 $('closePrint').hidden=false
 config=await (await studioFetch('/api/print')).json()
 // A geometry-only print needs a studio record for its branch defaults.
 const input=q.get('image')||catalogGroups()[0]?.[1][0].file
 if(!input)throw Error('Choose a source image from the Print room to begin.')
 ref=await resolve(field(input))
 x=ref.image
 const j=ref.lineage.at(-1)
 let inherited=x.plate
 if(!inherited&&j?.parent)inherited=(await resolve(field(j.parent))).image.plate
 const g=q.has('plate')?JSON.parse(q.get('plate')):inherited||{family:'crown',depth:3,phase:15,ratio:'5:4',weight:5}
 d={...config.defaults,plate:g,...JSON.parse(q.get('settings')||'{}')}
 if(q.has('plate'))d.plate=g
 if(!q.has('settings')&&q.has('plate'))d.region='plate'
 lab=Palettes.mount({root:$('paletteLab'),image:()=>x,presets:config.palettes,startFree:d.region==='plate',
  apply:(colors,hash)=>{custom=colors.slice();sample=hash;setPalette('Custom');update()}})
 initial=structuredClone(d)
 custom=(d.colors||config.palettes[d.palette]).slice();sample=d.sample
 $('base').src=x.file;$('back').href=field(x.file,x.k)+'&run='+encodeURIComponent(x.k)
 if(j?.parent)figure(x.params.noise_kind==='geometry'?'Recipe parent':'Parent',j.parent)
 figure('Geometry',null,'platePic')
 if(x.aux)figure(x.params.noise_kind==='geometry'?'Noise preview':'Auxiliary',x.aux)
 figure(x.params.mix!=null?'Mix '+Math.round(x.params.mix*100)+'%':'Source',x.file)
 for(const k of ['palette','blend','finish']){
  for(const v of config.axes[k])$(k).add(new Option(v,v))
 }
 $('palette').add(new Option('Custom','Custom'))
 for(const [name,colors] of Object.entries(config.palettes)){
  const b=document.createElement('button')
  b.title=name;b.setAttribute('aria-label',name)
  for(const color of colors){
   const swatch=document.createElement('i')
   swatch.style.backgroundColor=color;b.append(swatch)
  }
  b.onclick=()=>{setPalette(name);update()}
  $('pigments').append(b)
 }
 for(let n=0;n<5;n++){
  const input=document.createElement('input');input.type='color';input.title='Pigment '+(n+1)
  input.setAttribute('aria-label',input.title)
  input.oninput=()=>{custom=(d.colors||config.palettes[d.palette]).slice();custom[n]=input.value;sample=null;setPalette('Custom');update()}
  $('swatches').append(input)
 }
 for(const k of ['blend','finish','region'])$(k).onchange=()=>{d[k]=$(k).value;update()}
 $('palette').onchange=()=>{setPalette($('palette').value);update()}
 $('part').onchange=()=>{if($('part').value)d.plate.layer=$('part').value;else delete d.plate.layer;update()}
 const siblings=(await resolve(field(null,x.k))).images
 if(j&&['mix','denoise'].includes(j.axis)&&siblings.length>1){
  const idx=siblings.findIndex(v=>v.file===x.file)
  const first=Math.floor(idx/j.values.length)*j.values.length
  sourceRows=siblings.slice(first,first+j.values.length)
  if(sourceRows.length>12)sourceRows=Array.from({length:12},(_,i)=>sourceRows[Math.round(i*(sourceRows.length-1)/11)])
  const axis=j.axis==='mix'?'Noise mix':'Denoise'
  config.axes.source=sourceRows.map((v,i)=>(i+1)+' · '+Math.round(v.params[j.axis]*1000)/10+'%')
  $('row').add(new Option(axis+' down','source'))
 }
 if(['blend','finish','opacity','source'].includes(q.get('row'))&&config.axes[q.get('row')])$('row').value=q.get('row')
 $('row').onchange=update
 range('tone','Recolor source','tint',0,1,.01)
 range('opacity','Layer opacity','fade',0,1,.01)
 range('scale','Scale','move',.25,2,.01)
 range('angle','Rotation','move',-180,180,1)
 range('dx','Horizontal','move',-384,384,1)
 range('dy','Vertical','move',-384,384,1)
 $('studyTools').hidden=$('printEditor').hidden=false
 update()
 if($('row').value==='source'){
  $('show').click()
  if(q.has('matrix'))$('palettes').scrollIntoView()
 }
 $('siblings').hidden=siblings.length<2
 for(const item of siblings){
  const b=document.createElement('button'),im=new Image()
  im.loading='lazy';im.src=item.thumb||item.file
  b.setAttribute('aria-current',item.file===x.file)
  const label=j?[j.rowAxis,j.axis].filter(Boolean).map(k=>k+' '+item.params[k]).join(' · '):item.file.split('/').pop()
  b.append(im,document.createTextNode(label))
  b.onclick=()=>{const u=new URL(location.href);u.searchParams.set('image',item.file);location.href=u}
  $('variants').append(b)
 }
}
init()
