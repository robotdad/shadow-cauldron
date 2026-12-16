// Geometry and mask editing. The server rasterizes both preview and final masks.
const geometryLabels={copies:'Radial copies',rotation:'Rotation °',scale:'Scale',feather:'Feather px',centerX:'Center X',centerY:'Center Y'}
const geometryLimits={copies:[1,24],rotation:[-360,360],scale:[.1,3],feather:[0,96],centerX:[0,768],centerY:[0,768]}
const geoDefaults={copies:1,rotation:0,scale:1,feather:8,centerX:384,centerY:384}
const surface=$('surface'),ctx=surface.getContext('2d'),under=new Image()
let pendingPlate=null,plate=null
function patternURL(x,g){
 const q=new URLSearchParams({run:x.k,image:x.file})
 if(g){q.set('plate',JSON.stringify(g));q.set('family',g.family)}
 return 'geometry.html?'+q
}
function patternName(g){return g.family+' · '+g.ratio+' · depth '+g.depth+' · '+g.phase+'° · '+g.weight+' px'+(g.layer?' · '+g.layer:'')}
function patternSource(g){return '/api/geometry?thumb=1&plate='+encodeURIComponent(JSON.stringify(g))}
function showPlate(){
 $('patternBox').hidden=!['seed','compose'].includes(mode)
 $('patternPic').hidden=$('removePattern').hidden=!plate
 $('patternName').textContent=plate?patternName(plate):'Start from a geometric field'
 if(plate)$('patternPic').src=patternSource(plate)
 $('choosePattern').href=patternURL(selected,plate)
}
$('removePattern').onclick=()=>{plate=null;setMode(mode)}
$('choosePattern').onclick=e=>{
 e.preventDefault()
 $('pickerFrame').contentWindow.location.replace($('choosePattern').href)
 $('picker').showModal()
}
$('leavePicker').onclick=()=>$('picker').close()
$('picker').onclose=()=>{$('pickerFrame').contentWindow.location.replace('about:blank')}
window.addEventListener('message',e=>{
 if(e.origin!==location.origin||e.source!==$('pickerFrame').contentWindow||!$('picker').open)return
 const msg=e.data
 if(msg?.close){$('picker').close();return}
 if(!msg?.plate||!['seed','compose'].includes(msg.mode))return
 plate=msg.plate
 $('picker').close()
 setMode(msg.mode)
})
function pickPlate(){
 if(!live||!params.has('plate'))return
 try{pendingPlate=JSON.parse(params.get('plate'))}catch{return}
 const bar=$('chosen');bar.hidden=false
 const img=new Image();img.src=patternSource(pendingPlate)
 bar.append(img,document.createTextNode(patternName(pendingPlate)+' · '+(params.get('use')==='seed'?'Pick an image for its prompt and seed.':'Pick an image to mask.')))
 action(bar,'Clear selection',()=>{bar.hidden=true;pendingPlate=null;resetRoute()})
}
let mode='replay',strokes=[],tool='brush',stroke=null,overlay=null,previewTimer,version=0
function imageURL(x){return liveURL+'?'+new URLSearchParams({run:x.k,image:x.file})}
async function copyURL(url){
 try{await navigator.clipboard.writeText(url);notify('URL copied')}
 catch{window.prompt('Copy local URL',url)}
}
function rememberImage(x){
 if(!live)return
 const u=new URL(imageURL(x))
 if(!$('detail').open&&!new URLSearchParams(location.search).has('image')){
  history.replaceState({gallery:true,page,exact,family:$('family').value,subject:$('subject').value},'')
  history.pushState({inspecting:true},'',u)
 }else history.replaceState(history.state,'',u)
}
function forgetImage(){
 if(!live||$('detail').open)return
 if(history.state?.inspecting){history.back();return}
 if(new URLSearchParams(location.search).has('image'))history.replaceState(null,'',location.pathname+(exact?'?run='+encodeURIComponent(exact):''))
}
function geometrySeries(k,n){
 if(k==='copies')return n===6?[1,2,3,5,8,12]:sequence(Math.min(n,24),i=>i+1)
 if(k==='rotation')return sequence(n,i=>+(i*360/(n*Number($('copies').value))).toFixed(3))
 if(k==='scale')return linear(n,.5,1.5)
 if(k==='feather')return linear(n,0,48)
 return linear(n,192,576)
}
function available(k){
 if(k.startsWith('plate'))return !!plate&&['compose','seed'].includes(mode)
 if(mode==='seed')return ['mix','seed','steps','cfg','sampler_name','scheduler'].includes(k)
 if(mode==='replay')return k in selected.params&&!(k in geometryLabels)
 return ['seed','steps','cfg','denoise','sampler_name','scheduler'].includes(k)||(mode==='compose'&&k in geometryLabels)
}
function beginStudio(initialMode){
 plate=pendingPlate||null;$('mixAmount').value=.15
 version++;strokes=[];overlay=stroke=null
 $('target').value=$('originalPrompt').value=selected.prompt
 $('strength').value=.55;$('strength').oninput()
 $('invert').checked=false
 for(const [k,v] of Object.entries(geoDefaults))setGeo(k,v)
 under.onload=draw;under.src=selected.file
 document.querySelector('[data-mode=replay]').hidden=!!selected.imported
 setTool('brush');setMode(pendingPlate?(params.get('use')==='seed'?'seed':'compose'):selected.imported&&initialMode==='replay'?'evolve':initialMode)
}
function setMode(value){
 mode=value
 $('quickChanges').hidden=$('tuning').hidden=!['evolve','compose'].includes(mode)
 tune($('tuning').hidden)
 showPlate()
 $('mixControl').hidden=mode!=='seed'
 $('denoiseControl').hidden=mode==='seed'
 for(const b of $('modes').children)b.classList.toggle('active',b.dataset.mode===mode)
 $('explain').textContent={
 seed:'Use a pattern to guide a new image from your prompt. At zero influence the pattern disappears. This starts fresh from the words.',
 replay:'Repeat the saved recipe with its original inputs. Vary one or two settings.',
 evolve:'Redraw the image. Keep the words or change them. Full range moves from a close echo to a new interpretation.',
 compose:'Paint where the prompt can change the image. Repeat the shape around a center or protect the painted region. Unmasked pixels stay fixed.'
 }[mode]
 $('sweep').classList.toggle('wide',mode==='compose')
 $('paint').hidden=mode!=='compose';$('rewrite').hidden=mode==='replay'
 $('draft').hidden=mode!=='replay'
 const a=$('axis'),d=$('down')
 a.replaceChildren();d.replaceChildren();option(d,'One setting only','')
 for(const [k,label] of Object.entries(axes))if(available(k)){option(a,label,k);option(d,label,k)}
 const next={steps:'sampler_name',sampler_name:'seed',seed:'cfg'}[jobs.get(selected.k)?.axis]
 a.value=mode==='seed'?'mix':mode==='replay'?(next||'steps'):'denoise'
 $('replaySource').hidden=mode!=='replay'
 changeAxis()
 if(selected.snapshot)$('explain').textContent+=' This shared copy has no private workflow. Enter a prompt to evolve the image.'
 else if(selected.starter)$('explain').textContent+=' This drawing uses suggested SDXL settings.'
 else if(selected.imported)$('explain').textContent+=' The original stays intact.'
 if(mode==='compose')previewMask()
}
$('editPrompt').onclick=()=>{setMode('evolve');$('target').focus()}
for(const b of $('modes').children)b.onclick=()=>setMode(b.dataset.mode)
$('strength').oninput=()=>$('strengthValue').textContent=$('strength').value
function setTool(t){
 tool=t;draw()
 for(const b of $('tools').querySelectorAll('[data-tool]'))b.classList.toggle('active',b.dataset.tool===t)
}
for(const b of $('tools').querySelectorAll('[data-tool]'))b.onclick=()=>setTool(b.dataset.tool)
function setGeo(k,v){$(k).value=v;$(k+'Out').textContent=$(k).value}
for(const [k,[lo,hi]] of Object.entries(geometryLimits)){
 const label=document.createElement('label'),slider=document.createElement('input'),out=document.createElement('output')
 slider.id=k;slider.type='range';slider.min=lo;slider.max=hi;slider.step=k==='scale'?.05:k==='rotation'?.5:1
 out.id=k+'Out';label.append(geometryLabels[k]+' ',out,slider);$('geo').append(label)
 slider.oninput=()=>{setGeo(k,slider.value);previewMask()}
}
function maskSpec(){
 const mask={...(plate?{plate}:{}),strokes,invert:$('invert').checked}
 for(const k of Object.keys(geometryLabels))mask[k]=Number($(k).value)
 return mask
}
function branchOptions(){
 if(mode==='seed')return {mode,plate,prompt:$('target').value,mix:+$('mixAmount').value}
 if(mode==='replay')return {mode}
 return {mode,prompt:$('target').value,denoise:+$('strength').value,...(mode==='compose'?{mask:maskSpec()}:{})}
}
function draw(){
 ctx.clearRect(0,0,768,768)
 if(under.naturalWidth&&under.complete)ctx.drawImage(under,0,0,768,768)
 if(overlay)ctx.drawImage(overlay,0,0)
 if(stroke){
 ctx.beginPath();ctx.lineWidth=stroke.width;ctx.lineCap=ctx.lineJoin='round'
 ctx.strokeStyle=stroke.erase?'#161b1a99':'#d3ff72a0'
 for(const p of stroke.points)ctx.lineTo(...p)
 ctx.stroke()
 }
 if(tool==='pivot'||+$('copies').value>1){
 const x=+$('centerX').value,y=+$('centerY').value
 ctx.beginPath();ctx.moveTo(x-14,y);ctx.lineTo(x+14,y);ctx.moveTo(x,y-14);ctx.lineTo(x,y+14)
 ctx.strokeStyle='black';ctx.lineWidth=6;ctx.stroke();ctx.strokeStyle='white';ctx.lineWidth=2;ctx.stroke()
 }
}
function previewMask(){
 const seq=++version
 clearTimeout(previewTimer);count();draw()
 if(!strokes.length&&!plate){overlay=null;draw();$('paintStatus').textContent='Green shows the editable region. Draw directly on the image.';return}
 $('paintStatus').textContent='Updating mask…'
 previewTimer=setTimeout(async()=>{
 try{
 const r=await request('preview',{mask:maskSpec()})
 const img=new Image();img.src='data:image/png;base64,'+r.png;await img.decode()
 if(seq!==version)return
 overlay=document.createElement('canvas');overlay.width=overlay.height=768
 const c=overlay.getContext('2d');c.drawImage(img,0,0)
 const pixels=c.getImageData(0,0,768,768),a=pixels.data
 for(let i=0;i<a.length;i+=4){a[i+3]=a[i]*.54;a[i]=177;a[i+1]=255;a[i+2]=68}
 c.putImageData(pixels,0,0);draw()
 $('paintStatus').textContent='Green marks the base edit area. Field values override the corresponding sliders.'
 }catch(e){if(seq===version){overlay=null;draw();$('paintStatus').textContent=e.message}}
 },90)
}
function coordinate(e){
 const r=surface.getBoundingClientRect()
 return [(e.clientX-r.left)/r.width,(e.clientY-r.top)/r.height].map(t=>Math.max(0,Math.min(767,Math.round(t*768))))
}
surface.onpointerdown=e=>{
 if(stroke||e.button!==0)return
 const p=coordinate(e)
 if(tool==='pivot'){setGeo('centerX',p[0]);setGeo('centerY',p[1]);setTool('brush');previewMask();return}
 surface.setPointerCapture(e.pointerId)
 stroke={width:+$('diameter').value,points:[p],erase:tool==='erase'};draw()
}
surface.onpointermove=e=>{
 if(!stroke||!surface.hasPointerCapture(e.pointerId))return
 stroke.points.push(coordinate(e));draw()
}
surface.onpointerup=surface.onpointercancel=surface.onlostpointercapture=()=>{
 if(!stroke)return
 strokes.push(stroke);stroke=null;previewMask()
}
$('undo').onclick=()=>{strokes.pop();previewMask()}
$('clear').onclick=()=>{strokes=[];previewMask()}
$('invert').oninput=previewMask
$('motif').onclick=()=>{
 strokes.push({points:[[384,128],[402,202],[384,253],[366,202],[384,128]],width:28})
 setGeo('copies',8);setGeo('feather',3);previewMask()
}

function payload(){
 return {...branchOptions(),file:selected.file,hash:selected.hash,axis:$('axis').value,values:values(),rowAxis:$('down').value||null,rowValues:values(true)}
}
$('share').onclick=async()=>{
 try{
 const d=await request('draft',payload())
 history.replaceState(null,'',d.url)
 await copyURL(d.url)
 $('share').textContent='Draft link ready'
 }catch(err){$('failure').textContent=err.message}
}
function restoreDraft(d){
 history.replaceState(null,'',liveURL+'?'+params.toString())
 plate=d.plate||d.mask?.plate||null
 if(d.mix!=null)$('mixAmount').value=d.mix
 if(d.prompt)$('target').value=d.prompt
 if(d.denoise){$('strength').value=d.denoise;$('strength').oninput()}
 if(d.mask){
 strokes=d.mask.strokes||[]
 for(const [k,v] of Object.entries(geoDefaults))setGeo(k,d.mask[k]??v)
 $('invert').checked=!!d.mask.invert
 }
 setMode(d.mode)
 $('axis').value=d.axis;$('down').value=d.rowAxis||''
 tune(true);changeAxis();fill(d.values,d.rowValues||[])
}
