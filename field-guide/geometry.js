const $=id=>document.getElementById(id)
const q=new URLSearchParams(location.search)
const ratios=['1:1','2:1','3:2','4:3','5:4','5:3','7:4','8:5','9:8','7:5','9:5','11:6','11:8','13:8','13:9','15:8']
const terms={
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
 $('back').href='field.html?'+new URLSearchParams({run:q.get('run'),image:origin})
}
for(const [key,[title,min,max,value]] of Object.entries(ranges)){
 const label=document.createElement('label'),out=document.createElement('output'),input=document.createElement('input')
 input.type='range';input.min=min;input.max=max;input.value=q.get(key)??value;input.id=key
 out.value=input.value;input.oninput=()=>out.value=input.value;input.onchange=render
 label.append(title,out,input);$('sliders').append(label)
}
const panel=()=>['orbit','crown','vesica','rosette'].includes(family)
const metal=()=>panel()&&$('view').value==='metal'
$('part').innerHTML=$('layer').innerHTML
for(const key of ['axis','bank','rows','layer','view']){
 if([...$(key).options].some(o=>o.value===q.get(key)))$(key).value=q.get(key)
 $(key).onchange=()=>{if(key==='bank')locked='';render()}
}
for(const b of document.querySelectorAll('[data-family]'))b.onclick=()=>{family=b.dataset.family;render()}
const plateURL=(g,thumb=false,preview=false)=>'/api/geometry?'+new URLSearchParams({plate:JSON.stringify(g),material:preview&&metal()?'1':'0',thumb:thumb?'1':'0'})
function address(g){
 const u=new URL(location.href)
 u.search=''
 for(const k of ['axis','bank','rows',...Object.keys(ranges)])u.searchParams.set(k,$(k).value)
 u.searchParams.set('family',family)
 if(panel()){
  u.searchParams.set('view',$('view').value)
  if($('layer').value)u.searchParams.set('layer',$('layer').value)
 }
 if(locked)u.searchParams.set('lock',locked)
 if(origin){u.searchParams.set('image',origin);u.searchParams.set('run',q.get('run'))}
 if(q.has('print'))u.searchParams.set('print',q.get('print'))
 if(g)u.searchParams.set('plate',JSON.stringify(g))
 history.replaceState(null,'',u)
}
function render(){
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
 document.body.classList.toggle('metal',metal())
 if(panel()&&$('layer').value)vals.layer=$('layer').value
 cells=[]
 $('wall').replaceChildren();$('wall').style.setProperty('--n',cols.length)
 $('stats').textContent=cols.length+' × '+rows+' · '+(locked?'Ratio '+locked+' · '+ranges[across][0]:'Ratio')+' across · '+ranges[axis][0]+' down'
 $('legend').textContent=locked?(across==='phase'?'0° to 157.5°':'1 to 22 px'):cols.join('   /   ')
 for(let i=0;i<rows;i++)for(const col of cols){
 const g={...vals,ratio:locked||col,[axis]:axis==='phase'?i*180/rows:axis==='depth'?i+1:1+i*3}
 if(locked)g[across]=across==='phase'?col*22.5:col*3+1
 const n=cells.length;cells.push(g)
 const b=document.createElement('button'),im=new Image()
 im.loading='lazy';im.src=plateURL(g,true,true);im.alt=describe(g)
 b.title=im.alt;b.onclick=()=>openPlate(n);b.append(im);$('wall').append(b)
 }
 address()
}
function describe(g){return 'Ratio '+g.ratio+' · Depth '+g.depth+' · '+g.phase+'° · '+g.weight+' px'+(g.layer?' · '+g.layer:'')}
function openPlate(n,g){
 index=(n+cells.length)%cells.length;current=g||cells[index];address(current)
 $('big').src=plateURL(current,false,true)
 $('parts').hidden=!panel()
 $('part').value=current.layer||''
 $('toggle').textContent=metal()?'Show grayscale input':'Preview copper & turquoise'
 $('label').textContent=(index+1)+' / '+cells.length
 $('name').textContent=terms[current.family][0]
 $('info').textContent=describe(current)+(current.family==='partition'?' · '+2**current.depth+' cells':'')
 $('download').href=plateURL(current);$('download').download=current.family+'-'+current.ratio.replace(':','-')+'-d'+current.depth+'.png'
 $('where').textContent='Mask and noise use grayscale. Print room applies its own palette. '+(origin?'Compose edits the selected image. Starting noise uses its prompt and settings, without its pixels.':'Pick an image next. Compose uses its pixels. Starting noise borrows its prompt and settings for a fresh generation.')
 $('toRecipe').hidden=parent!==window
 $('toRecipe').href='studio.html?'+new URLSearchParams({edit:'new',plate:JSON.stringify(current),...(origin?{image:origin}:{})})
 $('copy').textContent='Copy pattern URL'
 if(!$('detail').open)$('detail').showModal()
}
function revise(){
 const g={...current}
 delete g.layer
 if($('layer').value)g.layer=$('layer').value
 render()
 openPlate(index,g)
}
$('part').onchange=()=>{$('layer').value=$('part').value;revise()}
$('toggle').onclick=()=>{$('view').value=metal()?'gray':'metal';revise()}
$('detail').onclose=()=>address()
$('close').onclick=()=>$('detail').close()
$('prev').onclick=()=>openPlate(index-1);$('next').onclick=()=>openPlate(index+1)
$('detail').onkeydown=e=>{if(e.key==='ArrowLeft')$('prev').click();if(e.key==='ArrowRight')$('next').click()}
$('dive').onclick=()=>{locked=current.ratio;family=current.family;for(const k of Object.keys(ranges)){$(k).value=current[k];$(k).oninput()};$('axis').value='depth';$('detail').close();render()}
$('reset').onclick=()=>{locked='';$('axis').value='depth';$('bank').value='simple';$('rows').value=8;for(const k of Object.keys(ranges)){$(k).value=ranges[k][3];$(k).oninput()}render()}
if(parent!==window)$('back').onclick=e=>{e.preventDefault();parent.postMessage({close:true},location.origin)}
function use(mode){
 if(parent!==window){parent.postMessage({plate:current,mode},location.origin);return}
 const p=new URLSearchParams({plate:JSON.stringify(current),use:mode})
 if(origin){p.set('image',origin);p.set('run',q.get('run'))}
 location.href='field.html?'+p
}
$('mask').onclick=()=>use('compose');$('noise').onclick=()=>use('seed')
for(const id of ['copy','share'])$(id).onclick=async()=>{
 try{await navigator.clipboard.writeText(location.href);$(id).textContent='Copied'}catch{prompt('Copy URL',location.href)}
}
$('printRoom').hidden=parent!==window
$('printRoom').textContent=q.has('print')?'Return to print':'Print room'
$('printRoom').onclick=()=>{
 const args=new URLSearchParams({plate:JSON.stringify(current)})
 if(origin)args.set('image',origin)
 if(q.has('print'))args.set('settings',q.get('print'))
 location.href='print.html?'+args
}
render()
if(q.has('plate')){
 const g=JSON.parse(q.get('plate'))
 if(Object.hasOwn(terms,g.family)){
 family=g.family;$('layer').value=g.layer||'';render()
 openPlate(Math.max(0,cells.findIndex(c=>describe(c)===describe(g))),g)}
}
