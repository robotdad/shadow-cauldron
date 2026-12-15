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
let paths=[]
function draw(handles=true){
 svg.replaceChildren()
 paths=layers.map(d=>{
  const path=element('path',{d:pathData(d),stroke:inks[d.ink]||d.ink,fill:'none',opacity:d.opacity,
   'stroke-width':d.weight*unit/768,'stroke-linejoin':'round'})
  path.style.filter='drop-shadow(0 0 1px #160e04)'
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
 const lengths=paths.map(p=>p.getTotalLength()),total=lengths.reduce((a,b)=>a+b,0)
 const dot=element('circle',{r:unit*.005,fill:'#fffbe7'})
 dot.style.filter='drop-shadow(0 0 4px #ffc34e) drop-shadow(0 0 2px #ffc34e)'
 const begin=performance.now()
 function tick(now){
  const t=Math.min(1,start+(now-begin)/(parseInt($('speed').value)*1000))
  $('time').value=t*1000
  let remaining=total*t
  paths.forEach((p,i)=>{
   const n=lengths[i]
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
 layers.forEach((l,i)=>pressed(button('layers',(i+1)+' · '+l.kind,()=>{index=i;refresh()}),i===index))
 $('add').disabled=layers.length>=6
 $('remove').disabled=layers.length===1
 for(const b of $('tools').children)pressed(b,b.dataset.kind===d.kind)
 $('ink').value=inks[d.ink]||d.ink
 for(const b of $('inks').querySelectorAll('button'))pressed(b,b.title===d.ink)
 $('hint').textContent=d.kind==='path'?'Drag to draw a stroke. Drag its center to move it.':'Drag from the center outward to draw. Move either handle to adjust the figure.'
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
svg.onpointerdown=e=>{
 if(drag||e.button!==0)return
 const [x,y]=coords(e),d=selected()
 const hit=([a,b])=>Math.hypot(a-x,b-y)<15*w/svg.clientWidth
 const mode=hit(point(d,0,-1))?'resize':d.kind==='path'&&d.placeholder?'path':hit(point(d,0,0))?'move':d.kind==='path'?'path':'new'
 checkpoint();svg.setPointerCapture(e.pointerId)
 drag={id:e.pointerId,mode,x,y,points:[[x,y]]}
 edit()
}
svg.onpointermove=e=>{
 if(!drag||drag.id!==e.pointerId)return
 const d=selected(),[x,y]=coords(e)
 if(drag.mode==='move'){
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
async function openDrawing(){
 const resolve=file=>post('resolve',{url:new URL('field.html?'+new URLSearchParams({image:file}),location.href).href})
 const ref=await post('resolve',{url:location.href})
 $('back').href='field.html?'+new URLSearchParams({run:ref.run,image:ref.image.file})
 source=ref.image
 layers=ref.construction||source.construction||[fresh()]
 if(source.construction){
  const job=ref.lineage.at(-1)
  source=(await resolve(job.parent)).image
  if(!ref.construction){index=job.index;$('axis').value=job.axis}
 }
 photo.src=source.file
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
 $('back').textContent='← Field'
 document.querySelector('main').hidden=false
 refresh()
 if(new URLSearchParams(location.search).has('palettes')){
  $('paletteLab').open=true
  $('paletteLab').scrollIntoView({block:'center'})
 }
 if(ref.image.construction&&!matchMedia('(prefers-reduced-motion: reduce)').matches)trace(0,true)
}
openDrawing().catch(e=>{$('message').textContent=e.message})
