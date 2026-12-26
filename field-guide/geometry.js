const $=id=>document.getElementById(id)
const q=new URLSearchParams(location.search)
const ratios=['1:1','2:1','3:2','4:3','5:4','5:3','7:4','8:5','9:8','7:5','9:5','11:6','11:8','13:8','13:9','15:8']
const terms={
 mandala:['Lotus mandala','Each depth adds a ring of lotus petals. Ratio sets the outer petal count and breadth. Phase turns each ring against its neighbors. Try isolating seams or nodes.'],
 vesica:['Vesica piscis','Two equal circles. At 1:1 each center sits on the other circle. Increase the ratio to narrow the lens. Depth traces inner arcs.'],
 rosette:['Compass rose','Walk a compass around the center. At 1:1 six circles form a seed of life. The sum of the ratio terms plus four sets the petal count, up to 24. Depth nests smaller roses.'],
 crown:['Radial inlay','The ratio terms add up to the number of points, with a minimum of three. Their balance sets the cut between points. Each ring turns by another phase step.'],
 orbit:['Tangent circles','Each circle touches the previous one. The ratio governs how fast the circles shrink and how far the chain turns. Phase adds a twist at each step.'],
 harmonic:['Harmonic curves','Two perpendicular sine waves trace a closed path. The ratio sets their frequencies. Each level shrinks the path by 18% and adds another phase offset.'],
 polygon:['Nested polygons','Start with the sum of the ratio terms as the side count (a square for 1:1). Divide every edge in that ratio and connect the division points. Repeat inside the new polygon.'],
 partition:['Recursive partitions','Split each rectangle along its longer side in the chosen ratio. Reverse the split in alternate children. Each depth doubles the number of cells.']
}
const ranges={depth:['Depth',1,10,4],phase:['Phase / rotation °',0,360,15],weight:['Line width px',1,36,5]}
let family=Object.hasOwn(terms,q.get('family'))?q.get('family'):'rosette',locked=q.get('lock')||'',cells=[],current,index
const origin=q.get('image')
if(origin&&origin.startsWith('../runs/')&&origin.endsWith('.png')){
 $('pin').hidden=false;$('pin').src=origin;$('origin').textContent='Selected image'
 $('back').textContent='← Source image'
 $('back').href='field.html?'+new URLSearchParams({...(q.get('run')?{run:q.get('run')}:{}),image:origin})
}
for(const [key,[title,min,max,value]] of Object.entries(ranges)){
 const label=document.createElement('label'),out=document.createElement('output'),input=document.createElement('input')
 input.type='range';input.min=min;input.max=max;if(key!=='depth')input.step='any';input.value=q.get(key)??value;input.id=key
 out.value=input.value;input.oninput=()=>out.value=input.value;input.onchange=render
 label.append(title,out,input);$('sliders').append(label)
}
const panel=()=>['mandala','orbit','crown','vesica','rosette'].includes(family)
const metal=()=>$('view').value==='metal'
const painted=()=>$('view').value==='palette'
const prior=JSON.parse(q.get('print')||'null')
let colors=JSON.parse(q.get('colors')||'null')||prior?.colors||['#100e20','#562443','#b75947','#edb760','#fff1c0']
let sample=q.get('sample')||prior?.sample,lab,source
$('view').value=prior||q.has('colors')||family==='mandala'?'palette':'metal'
const levels=[16,8,4,2,1]
$('size').value=q.get('size')??studioStorage.getItem('geometrySize')??(innerWidth<=800?3:2)
let acrossCount=8
function layout(){
 $('size').min=levels.indexOf(acrossCount)
 const level=+$('size').value
 const count=Math.min(levels[level],acrossCount)
 $('wall').style.setProperty('--n',count)
 $('wall').classList.toggle('large',count<=2)
 $('columns').textContent=count+' across'
 $('smaller').disabled=count===acrossCount
 $('larger').disabled=count===1
 const thumb=$('wall').clientWidth/count*Math.min(2,devicePixelRatio)<=256
 for(const [i,im] of [...$('wall').querySelectorAll('img')].entries()){
  const src=plateURL(cells[i],thumb,true)
  if(im.dataset.src!==src){im.dataset.src=src;loadImages.observe(im)}
 }
}
function resizeField(level){
 const top=$('sizes').getBoundingClientRect().bottom
 const row=[...$('wall').children].find(b=>b.getBoundingClientRect().bottom>top+1)
 const scrolled=$('wall').getBoundingClientRect().top<top
 $('size').value=level
 studioStorage.setItem('geometrySize',$('size').value)
 layout();address()
 if(scrolled&&row)window.scrollBy(0,row.getBoundingClientRect().top-top)
}
$('size').oninput=()=>resizeField(+$('size').value)
$('smaller').onclick=()=>resizeField(+$('size').value-1)
$('larger').onclick=()=>resizeField(Math.max(levels.indexOf(acrossCount),+$('size').value)+1)
$('fit').onclick=()=>resizeField(levels.indexOf(acrossCount))
const loadImages=new IntersectionObserver(entries=>{
 for(const entry of entries){
  if(!entry.isIntersecting)continue
  const im=entry.target
  loadImages.unobserve(im)
  if(im.isConnected&&im.dataset.src)im.src=im.dataset.src
 }
},{rootMargin:'180px'})
new ResizeObserver(layout).observe($('sizes'))
$('part').innerHTML=$('layer').innerHTML
for(const key of ['axis','bank','rows','layer','view']){
 if([...$(key).options].some(o=>o.value===q.get(key)))$(key).value=q.get(key)
 $(key).onchange=()=>{if(key==='bank')locked='';render()}
}
for(const b of document.querySelectorAll('[data-family]'))b.onclick=()=>{family=b.dataset.family;render()}
const plateURL=(g,thumb=false,preview=false)=>studioPath+'/api/geometry?'+new URLSearchParams({
 plate:JSON.stringify(g),material:preview&&metal()?'1':'0',thumb:thumb?'1':'0',
 ...(preview&&painted()?{colors:JSON.stringify(colors)}:{})
})
function paletteSettings(g){
 return {plate:g,palette:'Custom',colors,region:'plate',finish:'flat',...(sample?{sample}:{})}
}
async function setupPalettes(){
 const config=await (await studioFetch('/api/print')).json()
 handoffButtons($('printRoom'),async()=>{
  // A plate-only print ignores the pixels of its required base.
  let base=source||(typeof studies!=='undefined'&&studies.seedplates?.[0])
  if(!base){
   const res=await studioFetch('/api/fields')
   base=(await res.json()).find(j=>!j.binned&&j.images.length)?.images[0]
   if(!base&&typeof studies!=='undefined')base=studies.seedplates?.[0]
  }
  if(!base)throw Error('Open Geometry from an image to save a plate.')
  const settings=painted()?paletteSettings(current):{plate:current,palette:'Custom',colors:['#070707','#444444','#888888','#cccccc','#ffffff'],region:'plate',finish:'flat'}
  const result=await studioFetch('/api/print',{method:'POST',headers:{'Content-Type':'application/json','X-Field':'1'},body:JSON.stringify({action:'save',file:base.file,hash:base.hash,settings})})
  const data=await result.json()
  if(!result.ok)throw Error(data.error)
  return data
 })
 if(origin){
  const url=new URL('field.html?'+new URLSearchParams({image:origin}),location.href)
  const result=await studioFetch('/api/resolve',{method:'POST',headers:{'Content-Type':'application/json','X-Field':'1'},body:JSON.stringify({url:url.href})})
  if(result.ok)source=(await result.json()).image
 }
 if(prior&&!prior.colors&&!q.has('colors')&&config.palettes[prior.palette]){
  colors=config.palettes[prior.palette];render()
  if($('detail').open)openPlate(index,current)
 }
 lab=Palettes.mount({root:$('geometryColors'),presets:config.palettes,image:source?()=>source:null,startFree:!source,
  apply:(values,hash)=>{
   colors=values;sample=hash;$('view').value='palette';lab.preview(colors);render()
   if(innerWidth<=800)$('sizes').scrollIntoView()
  }})
 lab.preview(colors)
 if(q.has('pigments'))$('geometryColors').open=true
}
function address(g){
 const u=new URL(location.href)
 u.search=''
 for(const k of ['axis','bank','rows',...Object.keys(ranges)])u.searchParams.set(k,$(k).value)
 u.searchParams.set('family',family)
 u.searchParams.set('view',$('view').value)
 u.searchParams.set('size',$('size').value)
 u.searchParams.set('colors',JSON.stringify(colors))
 if(sample)u.searchParams.set('sample',sample)
 if(panel()&&$('layer').value)u.searchParams.set('layer',$('layer').value)
 if(locked)u.searchParams.set('lock',locked)
 if(origin){u.searchParams.set('image',origin);if(q.get('run'))u.searchParams.set('run',q.get('run'))}
 if(q.has('print'))u.searchParams.set('print',q.get('print'))
 if(g)u.searchParams.set('plate',JSON.stringify(g))
 history.replaceState(null,'',u)
}
let draftPlate=null
function render(){
 draftPlate=null
 for(const id of ['layer','part']){
  for(const o of $(id).options)if(['lens','crescents'].includes(o.value))o.hidden=family!=='vesica'
  if($(id).selectedOptions[0]?.hidden)$(id).value=''
 }
 const axis=$('axis').value,rows=+$('rows').value
 const across=locked?(axis==='phase'?'weight':'phase'):'ratio'
 const cols=locked?Array.from({length:8},(_,i)=>i):ratios.slice($('bank').value==='high'?8:0,$('bank').value==='simple'?8:16)
 $('definition').textContent=terms[family][1]
 for(const b of document.querySelectorAll('[data-family]'))b.setAttribute('aria-pressed',b.dataset.family===family)
 for(const k of Object.keys(ranges))$(k).parentElement.hidden=k===axis||k===across
 const vals={family,depth:+$('depth').value,phase:+$('phase').value,weight:+$('weight').value}
 $('panels').hidden=!panel()
 document.body.classList.toggle('metal',metal()||painted())
 if(panel()&&$('layer').value)vals.layer=$('layer').value
 cells=[]
 loadImages.disconnect()
 $('wall').replaceChildren();acrossCount=cols.length
 $('stats').textContent=cols.length+' × '+rows+' · '+(locked?'Ratio '+locked+' · '+ranges[across][0]:'Ratio')+' · '+ranges[axis][0]+' down'
 for(let i=0;i<rows;i++)for(const col of cols){
 const g={...vals,ratio:locked||col,[axis]:axis==='phase'?i*180/rows:axis==='depth'?i+1:1+i*3}
 if(locked)g[across]=across==='phase'?col*22.5:col*3+1
 const n=cells.length;cells.push(g)
 const b=document.createElement('button'),im=new Image()
 im.loading='lazy';im.alt=describe(g)
 b.title=im.alt;b.onclick=()=>openPlate(n);const tag=document.createElement('span');tag.textContent=g.ratio+' · '+(axis==='depth'?'Depth '+g.depth:g[axis]+(axis==='phase'?'°':' px'));b.append(im,tag);$('wall').append(b)
 }
 layout();address()
}
function describe(g){return 'Ratio '+g.ratio+' · Depth '+g.depth+' · '+g.phase+'° · '+g.weight+' px'+(g.layer?' · '+g.layer:'')}
function openPlate(n,g){
 index=(n+cells.length)%cells.length;current=g||cells[index];address(current)
 $('big').src=plateURL(current,false,true)
 $('partLabel').hidden=!panel()
 $('part').value=current.layer||''
 $('toggle').textContent=$('view').value==='gray'?'Show colors':'Show grayscale input'
 $('patternColors').replaceChildren()
 if(painted())for(const c of colors){
  const chip=document.createElement('i');chip.style.backgroundColor=c;$('patternColors').append(chip)
 }
 $('varyColors').hidden=parent!==window
 $('varyColors').href='studio.html?'+new URLSearchParams({palettes:'1',settings:JSON.stringify(paletteSettings(current)),...(origin?{image:origin}:{})})
 $('label').textContent=describe(current)===describe(cells[index])?(index+1)+' / '+cells.length:'Draft'
 $('name').textContent=terms[current.family][0]
 $('info').textContent=describe(current)+(current.family==='partition'?' · '+2**current.depth+' cells':'')
 $('download').href=plateURL(current);$('download').download=current.family+'-'+current.ratio.replace(':','-')+'-d'+current.depth+'.png'
 $('colored').hidden=!painted()
 $('colored').href=plateURL(current,false,true)
 $('colored').download='palette-'+$('download').download
 if(!q.has('printPicker'))$('where').textContent='Masks and noise use grayscale. Palette view carries your colors into the Print room. '+(origin?'Compose edits the selected image. Starting noise uses its prompt and settings, without its pixels.':'Pick an image next. Compose uses its pixels. Starting noise borrows its prompt and settings for a fresh generation.')
 $('toRecipe').hidden=parent!==window
 $('toRecipe').href='studio.html?'+new URLSearchParams({edit:'new',plate:JSON.stringify(current),...(origin?{image:origin}:{})})
 if(painted()){
  const recipe={name:terms[current.family][0],variation:'save',settings:paletteSettings(current)}
  $('toRecipe').href='studio.html?'+new URLSearchParams({recipe:JSON.stringify(recipe),...(origin?{image:origin}:{})})
 }
 $('copy').textContent='Copy pattern URL'
 if(!$('detail').open)$('detail').showModal()
 document.dispatchEvent(new Event('plateChanged'))
}
function revise(){
 const g={...current}
 delete g.layer
 if(panel()&&$('layer').value)g.layer=$('layer').value
 render()
 openPlate(index,g)
}
$('part').onchange=()=>{$('layer').value=$('part').value;revise()}
let lastView='palette'
$('toggle').onclick=()=>{
 if($('view').value==='gray')$('view').value=lastView
 else{lastView=$('view').value;$('view').value='gray'}
 revise()
}
function expand(on){
 $('detail').classList.toggle('expanded',on)
 $('enlarge').textContent=on?'Show controls':'Enlarge'
 $('enlarge').setAttribute('aria-pressed',on)
}
$('enlarge').onclick=()=>expand(!$('detail').classList.contains('expanded'))
$('big').onclick=$('enlarge').onclick
$('detail').onclose=()=>{expand(false);address()}
$('close').onclick=()=>$('detail').close()
$('prev').onclick=()=>openPlate(index-1);$('next').onclick=()=>openPlate(index+1)
$('detail').onkeydown=e=>{if(e.target.closest('select,#assistant'))return;if(e.key==='ArrowLeft')$('prev').click();if(e.key==='ArrowRight')$('next').click()}
$('dive').onclick=()=>{locked=current.ratio;family=current.family;for(const k of Object.keys(ranges)){$(k).value=current[k];$(k).oninput()};$('axis').value='depth';$('detail').close();render()}
$('reset').onclick=()=>{locked='';$('axis').value='depth';$('bank').value='simple';$('rows').value=8;for(const k of Object.keys(ranges)){$(k).value=ranges[k][3];$(k).oninput()}render()}
if(parent!==window)$('back').onclick=e=>{e.preventDefault();parent.postMessage({close:true},location.origin)}
function use(mode){
 if(parent!==window){parent.postMessage({plate:current,mode},location.origin);return}
 const p=new URLSearchParams({plate:JSON.stringify(current),use:mode})
 if(origin){p.set('image',origin);if(q.get('run'))p.set('run',q.get('run'))}
 location.href='field.html?'+p
}
$('mask').onclick=()=>use('compose');$('noise').onclick=()=>use('seed')
for(const id of ['copy','share'])$(id).onclick=async()=>{
 try{await navigator.clipboard.writeText(location.href);$(id).textContent='Copied'}catch{prompt('Copy URL',location.href)}
}
const printPicker=parent!==window&&q.has('printPicker')
if(printPicker){
 $('back').textContent='Cancel'
 $('mask').hidden=$('noise').hidden=true
 $('where').textContent='Choose this pattern to return to the print. Cancel leaves the layers unchanged.'
}
$('printRoom').hidden=parent!==window&&!printPicker
$('printRoom').textContent=printPicker?(q.has('selection')?'Use as selection':'Use in print'):q.has('print')?'Return to print':'Print room'
if(!printPicker&&!prior){
 $('printRoom').textContent=origin?'Layer on image':'Layer on an image…'
}
$('printRoom').onclick=()=>{
 if(printPicker){
  parent.postMessage({type:'geometry',plate:current,colors:painted()?colors:null,sample},location.origin)
  return
 }
 const args=new URLSearchParams({plate:JSON.stringify(current)})
 if(origin)args.set('image',origin)
 if(painted()){
  const settings=prior?{...prior,plate:current,palette:'Custom',colors}:paletteSettings(current)
  if(sample)settings.sample=sample
  else delete settings.sample
  args.set('settings',JSON.stringify(settings))
 }else if(prior)args.set('settings',q.get('print'))
 if(!prior){
  const settings=painted()?paletteSettings(current):{plate:current}
  args.set('settings',JSON.stringify({...settings,region:'shape',tone:0,opacity:.75,finish:'flat'}))
  if(!origin)args.set('choose','1')
 }
 location.href='print.html?'+args
}
render()
setupPalettes()
watchWork('patterns',document.querySelector('aside'),()=>{
 const params=new URLSearchParams(location.search)
 if(draftPlate&&!params.has('plate'))params.set('plate',JSON.stringify(draftPlate))
 return {title:terms[family][0],file:origin,state:{search:'?'+params}}
})
if(q.has('plate')){
 const g=JSON.parse(q.get('plate'))
 if(Object.hasOwn(terms,g.family)){
 family=g.family;$('layer').value=g.layer||'';render()
 openPlate(Math.max(0,cells.findIndex(c=>describe(c)===describe(g))),g)
 if(space.assistant)draftPlate=g}
}
