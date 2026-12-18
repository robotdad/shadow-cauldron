'use strict'
const $=id=>document.getElementById(id)
const inks={gold:'#ffe39b',chalk:'#fffaf0',jade:'#97ffd1',carbon:'#211e18'}
const fresh=()=>({kind:'polygon',x:.5,y:.5,radius:.37,sides:6,turn:0,weight:2,opacity:.9,ink:'gold'})
const svg=$('drawing'), photo=$('photo'), undo=[], controls={}
let lab,source,layers,index=0,w,h,unit,drag,frame,busy=false
const selected=()=>layers[index]
const clamp=(v,min,max)=>Math.min(max,Math.max(min,v))
const round=v=>Math.round(v*10000)/10000
const radians=v=>v*Math.PI/180

async function post(route,data){
 const response=await studioFetch('/api/'+route,{method:'POST',headers:{'Content-Type':'application/json','X-Field':'1'},body:JSON.stringify(data)})
 const result=await response.json()
 if(!response.ok||result.error)throw Error(result.error||'Unable to open this image')
 return result
}
function checkpoint(){
 undo.push(structuredClone({layers,index}))
 if(undo.length>50)undo.shift()
 $('undo').disabled=false
}
function point(d,x,y){
 const s=Math.sin(radians(d.turn)),c=Math.cos(radians(d.turn))
 return [w*d.x+unit*d.radius*(x*c-y*s),h*d.y+unit*d.radius*(x*s+y*c)]
}
function pathData(d){
 if(d.kind==='path')return 'M'+d.points.map(p=>point(d,...p)).join(' L')
 const star=d.kind==='star', count=d.kind==='circle'?360:d.sides*(star?2:1)
 const points=Array.from({length:count},(_,i)=>{
  const a=2*Math.PI*i/count, r=star && i%2 ? .46 : 1
  return point(d,r*Math.sin(a),-r*Math.cos(a))
 })
 return 'M'+points.join(' L')+' Z'
}
function element(tag,attrs){
 const el=document.createElementNS(svg.namespaceURI,tag)
 for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v)
 svg.append(el)
 return el
}
let paths=[],solo=false,lastTap=null
function draw(handles=true){
 svg.replaceChildren()
 paths=layers.map((d,i)=>{
  const path=element('path',{d:pathData(d),stroke:inks[d.ink]||d.ink,fill:'none',opacity:d.opacity,
   'stroke-width':d.weight*unit/768,'stroke-linejoin':'round'})
  path.style.filter='drop-shadow(0 0 1px #160e04)'
  if(solo&&index!==i)path.style.display='none'
  return path
 })
 const d=selected()
 if(handles&&!drag){
  for(const [cx,cy] of [point(d,0,0),point(d,0,-1)])
   element('circle',{cx,cy,r:unit*.009,fill:'#211e18',stroke:'#fff3cc','stroke-width':unit*.002})
 }
}
function stop(){
 cancelAnimationFrame(frame)
 frame=0
 $('play').textContent='▷ Trace'
}
function edit(){
 stop()
 $('time').value=1000
 draw()
}
function trace(start,play){
 stop()
 draw(false)
 const lengths=paths.map((p,i)=>solo&&i!==index?0:p.getTotalLength()),total=lengths.reduce((a,b)=>a+b,0)
 const dot=element('circle',{r:unit*.005,fill:'#fffbe7'})
 dot.style.filter='drop-shadow(0 0 4px #ffc34e) drop-shadow(0 0 2px #ffc34e)'
 const begin=performance.now()
 function tick(now){
  const t=Math.min(1,start+(now-begin)/(parseInt($('speed').value)*1000))
  $('time').value=t*1000
  let remaining=total*t
  paths.forEach((p,i)=>{
   const n=lengths[i]
   if(!n)return
   p.style.visibility=remaining>0?'visible':'hidden'
   p.style.strokeDasharray=n+' '+(n+1)
   p.style.strokeDashoffset=Math.max(0,n-remaining)
   if(remaining>=0&&remaining<=n){
    const pt=p.getPointAtLength(remaining)
    dot.setAttribute('cx',pt.x);dot.setAttribute('cy',pt.y)
   }
   remaining-=n
  })
  if(t>=1){stop();draw(false)}
  else if(play)frame=requestAnimationFrame(tick)
 }
 tick(begin)
 if(frame)$('play').textContent='Ⅱ Pause'
}
$('play').onclick=()=>frame?stop():trace($('time').valueAsNumber%1000/1000,true)
$('time').oninput=e=>trace(e.target.valueAsNumber/1000,false)
$('speed').onchange=()=>{if(frame)trace($('time').valueAsNumber/1000,true)}

function button(parent,text,click){
 const b=document.createElement('button')
 b.textContent=text;b.onclick=click;$(parent).append(b)
 return b
}
function pressed(b,on){b.setAttribute('aria-pressed',on)}
for(const [ink,color] of Object.entries(inks)){
 const b=button('inks','',()=>{checkpoint();selected().ink=ink;delete selected().palette;refresh()})
 b.style.background=color;b.title=ink;b.setAttribute('aria-label',ink)
}
for(const [key,name,min,max,step,scale,suffix] of [
 ['sides','Order',3,24,1,1,''],['radius','Radius',4,100,.1,100,'%'],['turn','Rotate',-180,180,.1,1,'°'],
 ['weight','Stroke',.5,6,.25,1,''],['opacity','Opacity',10,100,1,100,'%']
]){
 const label=document.createElement('label'),input=document.createElement('input')
 const title=document.createElement('span'),out=document.createElement('output')
 title.textContent=name
 Object.assign(input,{type:'range',min,max,step,id:key})
 input.oninput=()=>{
  if(!input.dirty){checkpoint();input.dirty=true}
  selected()[key]=input.valueAsNumber/scale
  controls[key]();edit()
 }
 input.onchange=()=>input.dirty=false
 label.append(title,input,out);$('sliders').append(label)
 controls[key]=()=>{
  const d=selected()
  label.hidden=(key==='sides'&&['circle','path'].includes(d.kind))||(key==='turn'&&d.kind==='circle')
  input.value=d[key]*scale
  out.value=round(d[key]*scale)+suffix
 }
}
function pathSamples(){
 const p=paths[index],length=p.getTotalLength(),samples=[]
 for(let i=0;i<160;i++){
  const {x,y}=p.getPointAtLength(i*length/160)
  if(x>=0&&x<w&&y>=0&&y<h)samples.push([x/w,y/h])
 }
 return samples
}
function inkField(){
 const current=selected().ink,base=inks[current]||current
 const palette=selected().palette||sampled.colors
 const schemes=Palettes.harmonies(selected().palette?base:sampled.anchor)
 const options=[...palette,schemes[2][1][2],schemes[3][1][1],schemes[4][1][3],...schemes.flatMap(([,colors])=>colors)]
 const colors=new Set([base.toLowerCase(),...options.map(c=>c.toLowerCase())])
 return [current,...Array.from(colors).slice(1,8)]
}
let sampled
function showInks(){
 const colors=inkField()
 lab.preview(colors.map(c=>inks[c]||c))
 const settings={palette:'Custom',colors:selected().palette||sampled.colors,region:'image',tone:.86,finish:'flat',plate:{family:'rosette'}}
 $('varyPalette').href='studio.html?'+new URLSearchParams({palettes:1,image:source.file,settings:JSON.stringify(settings)})
 $('scope').textContent=$('axis').value==='ink'?'Current ink + seven colors from the palette and its harmonies. Only figure '+(index+1)+' changes.':'Your drawing + seven variations of figure '+(index+1)+'.'+(layers.length>1?' Other figures stay fixed.':'')
}
$('axis').onchange=showInks
$('ink').oninput=e=>{
 if(!e.target.dirty){checkpoint();e.target.dirty=true}
 selected().ink=e.target.value
 delete selected().palette
 refresh()
}
$('ink').onchange=e=>e.target.dirty=false
function refresh(){
 const d=selected()
 $('create').disabled=!!space.readonly||layers.some(l=>l.kind==='path'&&l.placeholder)
 $('layers').replaceChildren()
 layers.forEach((l,i)=>{
  const b=button('layers',(i+1)+' · '+l.kind,()=>selectFigure(i))
  b.style.setProperty('--ink',inks[l.ink]||l.ink)
  pressed(b,i===index)
 })
 if(layers.length===1)solo=false
 $('selection').hidden=layers.length===1
 $('activeFigure').textContent=(solo?'Isolated ':'Selected ')+(index+1)+' · '+d.kind
 pressed($('solo'),solo)
 $('solo').textContent=solo?'Show all':'Isolate'
 $('add').disabled=layers.length>=6
 $('remove').disabled=layers.length===1
 for(const b of $('tools').children)pressed(b,b.dataset.kind===d.kind)
 $('ink').value=inks[d.ink]||d.ink
 for(const b of $('inks').querySelectorAll('button'))pressed(b,b.title===d.ink)
 $('hint').textContent=solo?'Only this figure is visible. Saved variations still include all figures.':(layers.length>1?'Tap a line to select it. Tap again at crossings to switch. ':'')+(d.kind==='path'?'Drag in open space to draw a stroke.':'Drag a line to move it, or draw from a new center in open space.')
 for(const update of Object.values(controls))update()
 for(const option of $('axis').options)option.disabled=controls[option.value]&&$(option.value).parentNode.hidden
 if($('axis').selectedOptions[0].disabled)$('axis').value='radius'
 showInks()
 edit()
 lab.render()
}
$('tools').onclick=e=>{
 const kind=e.target.closest('button')?.dataset.kind
 if(!kind||kind===selected().kind)return
 checkpoint()
 const d=selected()
 d.kind=kind
 if(kind==='path'){d.points=[[-.8,0],[0,-.5],[.8,0]];d.placeholder=true}
 else delete d.points
 $('axis').value=kind==='circle'?'radius':kind==='path'?'turn':'sides'
 refresh()
}
$('add').onclick=()=>{
 checkpoint()
 const d=selected()
 layers.push({...fresh(),x:d.x,y:d.y,radius:round(Math.max(.04,d.radius*.8))})
 index=layers.length-1
 $('axis').value='sides';refresh()
}
$('remove').onclick=()=>{checkpoint();layers.splice(index,1);index=Math.max(0,index-1);refresh()}
$('undo').onclick=()=>{
 const last=undo.pop()
 layers=last.layers;index=last.index
 $('undo').disabled=!undo.length;refresh()
}
function coords(e){
 const rect=svg.getBoundingClientRect()
 return [w*clamp((e.clientX-rect.left)/rect.width,0,1),h*clamp((e.clientY-rect.top)/rect.height,0,1)]
}
function selectFigure(i){
 index=i
 refresh()
 paths[i].animate([{stroke:'#fff','strokeWidth':unit*.009},{stroke:inks[selected().ink]||selected().ink,strokeWidth:selected().weight*unit/768}],{duration:420})
}
$('solo').onclick=()=>{solo=!solo;refresh()}
function candidates(x,y,pixel,tolerance){
 // Test the complete paths even while the visible trace is only partly drawn.
 const probe=document.createElementNS(svg.namespaceURI,'path')
 probe.setAttribute('stroke','black')
 probe.setAttribute('stroke-linejoin','round')
 probe.style.opacity=0
 svg.append(probe)
 const hits=[]
 for(let i=layers.length-1;i>=0;i--){
  if(solo&&index!==i)continue
  probe.setAttribute('d',paths[i].getAttribute('d'))
  for(let r=1;r<=tolerance;r++){
   probe.setAttribute('stroke-width',2*r*pixel+layers[i].weight*unit/768)
   if(probe.isPointInStroke(new DOMPoint(x,y))){hits.push({i,r});break}
  }
 }
 probe.remove()
 return hits.sort((a,b)=>a.r-b.r).map(h=>h.i)
}
svg.onpointerdown=e=>{
 if(drag||e.button!==0)return
 const [x,y]=coords(e),d=selected()
 const pixel=w/svg.clientWidth
 const hits=candidates(x,y,pixel,e.pointerType==='touch'?18:10)
 const hit=([a,b])=>Math.hypot(a-x,b-y)<12*pixel
 const mode=hit(point(d,0,-1))?'resize':d.kind==='path'&&d.placeholder?'path':hit(point(d,0,0))?'move':d.kind==='path'?'path':'new'
 svg.setPointerCapture(e.pointerId)
 drag={id:e.pointerId,mode,x,y,pixel,hits,points:[[x,y]]}
 stop()
}
svg.onpointermove=e=>{
 if(!drag||drag.id!==e.pointerId)return
 const [x,y]=coords(e)
 if(!drag.started){
  if(Math.hypot(x-drag.x,y-drag.y)<4*drag.pixel)return
  drag.started=true
  lastTap=null
  if(drag.hits.length&&!['move','resize'].includes(drag.mode)&&!selected().placeholder){
   index=drag.hits[0]
   drag.mode='line'
   drag.cx=selected().x;drag.cy=selected().y
  }
  checkpoint()
  $('time').value=1000
 }
 const d=selected()
 if(drag.mode==='line'){
  d.x=round(clamp(drag.cx+(x-drag.x)/w,0,1))
  d.y=round(clamp(drag.cy+(y-drag.y)/h,0,1))
 }else if(drag.mode==='move'){
  d.x=round(x/w);d.y=round(y/h)
 }else if(drag.mode==='path'){
  const pts=drag.points,[a,b]=pts.at(-1)
  if(pts.length>=256||Math.hypot(a-x,b-y)<unit*.004)return
  delete d.placeholder
  pts.push([x,y])
  const mid=vs=>(Math.min(...vs)+Math.max(...vs))/2
  const cx=mid(pts.map(p=>p[0])),cy=mid(pts.map(p=>p[1]))
  const r=clamp(Math.max(...pts.map(([a,b])=>Math.hypot(a-cx,b-cy))),unit*.04,unit)
  Object.assign(d,{x:round(cx/w),y:round(cy/h),turn:0,radius:round(r/unit),
   points:pts.map(([a,b])=>[round(clamp((a-cx)/r,-1,1)),round(clamp((b-cy)/r,-1,1))])})
 }else{
  if(drag.mode==='new'){d.x=round(drag.x/w);d.y=round(drag.y/h)}
  const dx=x-w*d.x,dy=y-h*d.y
  d.radius=round(clamp(Math.hypot(dx,dy)/unit,.04,1))
  d.turn=round(Math.atan2(dx,-dy)*180/Math.PI)
 }
 draw();controls.radius();controls.turn()
}
svg.onpointerup=e=>{
 if(drag?.id!==e.pointerId||drag.started)return
 const {x,y,pixel,hits}=drag
 drag=null
 if(!hits.length){lastTap=null;edit();return}
 const again=lastTap&&Math.hypot(x-lastTap.x,y-lastTap.y)<12*pixel&&hits.includes(index)
 lastTap={x,y}
 selectFigure(again?hits[(hits.indexOf(index)+1)%hits.length]:hits[0])
}
svg.onpointercancel=e=>{
 if(drag?.id!==e.pointerId)return
 if(drag.started){
  const before=undo.pop()
  layers=before.layers;index=before.index
  $('undo').disabled=!undo.length
 }
 drag=null;refresh()
}
svg.onlostpointercapture=e=>{if(drag?.id===e.pointerId){drag=null;refresh()}}
$('create').onclick=async()=>{
 if(busy)return
 busy=true
 $('create').disabled=true
 $('message').textContent='Rendering eight drawings…'
 try{
  const result=await post('construction',{file:source.file,hash:source.hash,layers,index,axis:$('axis').value,inks:inkField()})
  location.assign(result.url)
 }catch(e){
  $('message').textContent=e.message
  busy=false;$('create').disabled=false
 }
}
const printPicker=parent!==window&&new URLSearchParams(location.search).has('printPicker')
async function openDrawing(){
 const resolve=file=>post('resolve',{url:new URL('field.html?'+new URLSearchParams({image:file}),location.href).href})
 const draft=workEntry?.state||resumeDraft('drawing')
 const link=new URL(location.href)
 if(draft)link.searchParams.set('layers',JSON.stringify(draft.layers))
 const ref=await post('resolve',{url:link.href})
 $('back').href='field.html?'+new URLSearchParams({run:ref.run,image:ref.image.file})
 source=ref.image
 layers=ref.construction||source.construction||[fresh()]
 if(source.construction&&!printPicker){
  const job=ref.lineage.at(-1)
  source=(await resolve(job.parent)).image
  if(!ref.construction){index=job.index;$('axis').value=job.axis}
 }
 if(!printPicker){
  handoffButtons($('create'),()=>post('print',{action:'save',file:source.file,hash:source.hash,layers:[{kind:'construction',figures:layers}]}))
  if(draft){index=draft.index;$('axis').value=draft.axis}
  else if(link.searchParams.has('resume'))throw Error('This drawing is no longer in this tab. Return to the source image to start again.')
 }
 if(printPicker){
  const input=await new Promise(resolve=>{
   function receive(e){
    if(e.source!==parent||e.origin!==location.origin||e.data?.type!=='drawingInput')return
    window.removeEventListener('message',receive)
    resolve(e.data)
   }
   window.addEventListener('message',receive)
   parent.postMessage({type:'drawingReady'},location.origin)
  })
  layers=input.figures||[fresh()]
  photo.src=input.background
 }else photo.src=source.file
 await photo.decode()
 w=photo.naturalWidth;h=photo.naturalHeight;unit=Math.min(w,h)
 svg.setAttribute('viewBox',[0,0,w,h].join(' '))
 sampled=Palettes.sample(photo)
 const config=await (await studioFetch('/api/print')).json()
 lab=Palettes.mount({root:$('paletteLab'),presets:config.palettes,image:()=>source,ink:pathSamples,
  apply:(color,colors)=>{checkpoint();selected().ink=color;selected().palette=colors;refresh()}})
 $('stage').style.width='calc('+w/h+' * max(300px, 100dvh - 175px))'
 $('message').textContent=''
 $('create').disabled=!!space.readonly
 if(space.readonly)$('create').textContent='Read-only studio'
 $('back').textContent='← Source image'
 document.querySelector('main').hidden=false
 refresh()
 watchWork('drawing',document.querySelector('aside'),()=>layers.some(l=>l.placeholder)?null:({file:ref.image.file,title:'Drawing · '+layers.map(l=>l.kind).join(', '),state:{layers,index,axis:$('axis').value}}))
 if(new URLSearchParams(location.search).has('palettes')){
  $('paletteLab').open=true
  $('paletteLab').scrollIntoView({block:'center'})
 }
 if(printPicker){
  $('studioHome').hidden=true
  $('varyPalette').hidden=true
  $('back').textContent='Cancel'
  $('back').onclick=e=>{e.preventDefault();parent.postMessage({close:true},location.origin)}
  for(const child of document.querySelector('footer').children)child.hidden=child.id!=='create'
  $('create').textContent='Use in print'
  $('create').onclick=()=>parent.postMessage({type:'construction',figures:layers},location.origin)
 }else if(ref.image.construction&&!matchMedia('(prefers-reduced-motion: reduce)').matches)trace(0,true)
}
openDrawing().catch(e=>{$('message').textContent=e.message})
