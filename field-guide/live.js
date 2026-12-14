const live=location.origin==='http://127.0.0.1:8191'
const liveURL='http://127.0.0.1:8191/diffusion-experiments/field-guide/field.html'
const jobs=new Map()
const axes={palette:'Palette',finish:'Finish',opacity:'Opacity',blend:'Blend',...geometryLabels,plateDepth:"Pattern depth",plateRatio:"Pattern ratio",platePhase:"Pattern phase",plateWeight:"Line width",steps:'Steps',sampler_name:'Sampler',seed:'Seed',cfg:'Guidance',scheduler:'Schedule',mix:'Noise mix',threshold:'Threshold',denoise:'Denoise'}
const choices={plateRatio:["1:1","2:1","3:2","4:3","5:4","5:3","7:4","8:5","9:8","7:5","9:5","11:6","11:8","13:8","13:9","15:8"],sampler_name:['euler','euler_ancestral','heun','dpmpp_2m','dpm_2','dpmpp_sde','lms','ddim'],scheduler:['normal','karras','exponential','simple']}
const active=j=>j&&['queued','running','stopping'].includes(j.status)
const total=j=>j.values.length*(j.rowValues?.length||1)
const axisTitle=j=>j.mode==='import'?j.story.title+' · Imagegen':(j.mode&&j.mode!=='replay'?j.mode+' · ':'')+(j.rowAxis?axes[j.rowAxis]+' × '+axes[j.axis]:axes[j.axis])
const cellLabel=(j,n)=>[j.rowAxis?j.rowValues[Math.floor(n/j.values.length)]:null,j.values[n%j.values.length]].filter(v=>v!=null).join(' / ')
const pathLabel=(j,x)=>j.mode==='print'?[x.params.palette,x.params.finish,...(x.printSettings?.region==='plate'?['Geometry alone']:[x.params.blend,Math.round(100*x.params.opacity)+'% opacity'])].join(' · '):j.mode==='import'?j.story.title:[j.rowAxis,j.axis].filter(Boolean).map(k=>axes[k]+' '+x.params[k]).join(' × ')
const liveTitle=k=>jobs.get(k)?.mode==='import'?'Imagegen reference edit':jobs.has(k)?axisTitle(jobs.get(k))+' · '+k.slice(-5):''
let manualSize=false
$('size').addEventListener('input',()=>manualSize=true)
if(live)option($('family'),'Generated fields','generated')
function childrenOf(x){return [...jobs.values()].filter(j=>j.parent===x.file)}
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
function showAncestry(x){
 const box=$('ancestry'),chain=ancestors(x.k),edits=chain.filter(j=>j.story)
 box.replaceChildren();box.hidden=!edits.length&&!chain.some(j=>j.mode==='print')
 if(box.hidden)return
 function add(tag,text,container=box){
 const el=document.createElement(tag);el.textContent=text;container.append(el);return el
 }
 add('small','Creative history')
 const film=add('div','');film.className='film'
 for(const item of [...chain.map(j=>lookup.get(j.parent)),x]){
 const j=jobs.get(item.k)
 const a=add('a','',film);a.href=imageURL(item)
 if(item===x)a.setAttribute('aria-current','true')
 const img=new Image();img.src=item.thumb||item.file;img.alt=''
 a.append(img,j?.mode==='import'?j.story.title:j?.mode==='seed'?'Geometry · SDXL':j?axisTitle(j):title(item.k))
 a.title=item.model+' · '+item.file
 }
 for(const j of edits){
 const s=j.story,src=lookup.get(j.parent)
 if(src.plate&&src.params.mix!=null)add('p',patternName(src.plate)+' · mix '+src.params.mix+' · seed '+src.params.seed)
 add('blockquote',s.request)
 const more=add('details','')
 add('summary','Conversation & edit prompt',more)
 add('p',s.decision,more)
 for(const quote of [s.followUp,s.returnRequest])if(quote)add('blockquote',quote,more)
 add('small',s.provider+' · '+s.date,more)
 add('p',s.editPrompt,more)
 if(s.thread&&/^[0-9a-f-]{36}$/.test(s.thread))add('a','Open conversation ↗',more).href='codex://threads/'+s.thread
 }
 if(x.imported)add('p','Original '+x.params.width+' × '+x.params.height+' · SDXL branches use a 768 × 768 copy.')
}
function lineage(x){
 return ancestors(x.k).map((j,i,a)=>(j.story?storyText(j)+'\n':'')+pathLabel(j,lookup.get(a[i+1]?.parent||x.file))+' from '+j.parent).join('\n')
}
async function request(route,body){
 const r=await fetch('/api/'+route,body?{method:'POST',headers:{'Content-Type':'application/json','X-Field':'1'},body:JSON.stringify(body)}:{cache:'no-store'})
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
window.onpopstate=()=>enter(new URLSearchParams(location.search).get('run')||'',false)
function trail(){
 const el=$('trail');el.replaceChildren()
 if(!live){
 const a=document.createElement('a');a.href=liveURL+location.search;a.textContent='Open live field to generate ↗';el.append(a);return
 }
 const j=jobs.get(exact)
 if(exact)action(el,'Copy field URL',()=>copyURL(liveURL+'?run='+encodeURIComponent(exact)))
 if(!j){
 const recent=[...jobs.values()][0]
 if(recent&&page==='browse'){
 el.append(active(recent)?'Rendering':'Latest field')
 action(el,title(recent.id)+' · '+progress(recent),()=>enter(recent.id))
 action(el,'All branches',()=>show('plans'))
 }
 return
 }
 const chain=ancestors(exact)
 action(el,'All images',()=>enter(''))
 const root=chain[0].parentRun
 action(el,title(root),()=>enter(root))
 for(const [n,a] of chain.entries()){
 el.append('›')
 const next=chain[n+1]
 const label=next?pathLabel(a,lookup.get(next.parent)):axisTitle(a)
 if(next)action(el,label,()=>enter(a.id))
 else{const b=document.createElement('b');b.textContent=label;el.append(b)}
 }
 const img=new Image();img.src=j.parent;img.alt='Parent image';el.append(img)
 action(el,'Inspect parent',()=>{enter(j.parentRun);inspect(view.findIndex(x=>x.file===j.parent))})
 el.append(progress(j))
 if(active(j)&&j.status!=='stopping')action(el,'Stop after current',async()=>{
 try{await request('stop',{id:j.id});await refresh()}catch(e){notify(e.message)}
 })
 if(j.error)el.append(j.error)
}
function progress(j){return j.images.length+' / '+total(j)+' · '+j.status}
function liveDesk(){
 const box=$('liveList');box.replaceChildren()
 if(!jobs.size)return
 const h=document.createElement('h2');h.textContent='Generated fields';box.append(h)
 for(const j of jobs.values()){
 const path=ancestors(j.id).map(axisTitle).join(' › ')
 row('liveList',j.mode==='import'?j.images[0].thumb:j.parent,path+' · '+j.id.slice(-5),progress(j)+' · '+(j.rowAxis?j.rowValues.length+' rows × '+j.values.length+' columns':j.values.slice(0,12).join(', ')+(j.values.length>12?' …':'')),'Dive in',()=>enter(j.id))
 }
}
function detailLinks(x){
 showAncestry(x)
 const box=$('children');box.replaceChildren()
 if(live){const b=action(box,'Copy image URL',async()=>{await copyURL(imageURL(x));b.textContent='Image link ready'})}
 $('grid').hidden=jobs.has(x.k)||!!x.starter
 $('branch').textContent=live?'＋ Generate field':'＋ Follow-up'
 if(!live){
 action(box,'Draft offline',()=>editPlan(cur))
 const a=document.createElement('a');a.href=liveURL+'?run='+x.k+'&image='+encodeURIComponent(x.file);a.textContent='Generate from this image ↗';box.append(a)
 }
 if(live){
 const link=document.createElement('a');link.href=patternURL(x,x.plate);link.textContent=x.plate?'Inspect geometry':'Geometry';box.append(link)
 const print=document.createElement('a');print.textContent=x.printSettings?'Add another layer':'Print room'
 print.href='print.html?'+new URLSearchParams({image:x.file});box.append(print)
 if(x.printSettings){
 const edit=document.createElement('a');edit.textContent='Edit print'
 edit.href='print.html?'+new URLSearchParams({image:jobs.get(x.k).parent,settings:JSON.stringify(x.printSettings)});box.append(edit)
 }
 if(pendingPlate)action(box,params.get('use')==='seed'?'Use starting noise':'Use geometry mask',()=>branchFrom(cur)).className='primary'
 }
 if(jobs.has(x.k))action(box,'Open this field',()=>enter(x.k))
 for(const j of jobs.values())if(j.parent===x.file)action(box,axisTitle(j)+' › '+progress(j),()=>enter(j.id))
}
function branchFrom(n){
 if(!live){location.href=liveURL+'?run='+view[n].k+'&image='+encodeURIComponent(view[n].file)+'&branch=1';return}
 selected=view[n].imported?{...view[n],params:view[n].branchDefaults}:view[n]
 $('sample').src=selected.file
 $('base').textContent=title(selected.k)+' / '+selected.file.split('/').pop()
 beginStudio()
 $('draft').onclick=()=>{$('sweep').close();editPlan(n)}
 $('sweep').showModal();$('sweep').scrollTop=0
}
const sequence=(n,f)=>Array.from({length:n},(_,i)=>f(i))
const linear=(n,from,to)=>sequence(n,i=>+(from+(to-from)*i/(n-1)).toFixed(3))
function series(k,n){
 const p=selected.params
 if(k==='plateDepth')return sequence(Math.min(n,10),i=>i+1)
 if(k==='platePhase')return linear(n,0,90)
 if(k==='plateWeight')return linear(n,2,30)
 if(geometryLabels[k])return geometrySeries(k,n)
 if(k==='denoise'&&mode!=='replay'&&n===6)return [.2,.35,.5,.65,.8,.95]
 if(choices[k])return choices[k].slice(0,n)
 if(k==='mix'&&mode==='seed'&&n===6)return [0,.05,.1,.15,.25,.4]
 if(k==='steps')return n===16?[4,6,8,10,12,14,16,18,20,22,24,28,32,40,48,64]:n===8?[4,8,12,16,20,24,32,48]:sequence(n,i=>2*(i+1))
 if(k==='seed')return sequence(n,i=>Math.min(p.seed,Number.MAX_SAFE_INTEGER-n)+i+1)
 if(k==='cfg')return n===16?linear(n,1,16):linear(n,1,18)
 if(k==='threshold')return linear(n,0,10)
 return linear(n,k==='denoise'?.05:0,1)
}
function changeAxis(){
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
 const classic=[10,20,30,40,50,100,200,300]
 preset('Ghoul · 10–300',a,classic)
 preset('Ghoul · 8 × 8',a,classic,'sampler_name',choices.sampler_name)
 }
 if(a==='cfg')preset('Ghoul · 2–19',a,linear(18,2,19))
 preset('8 samplers × 16 steps','steps',series('steps',16),'sampler_name',choices.sampler_name)
 preset('16 seeds × 16 steps','steps',series('steps',16),'seed',[selected.params.seed,...series('seed',16).filter(v=>v!==selected.params.seed)].slice(0,16))
 preset('16 CFG levels × 16 steps','steps',series('steps',16),'cfg',series('cfg',16))
 preset('32 seeds × 32 steps','steps',series('steps',32),'seed',series('seed',32))
 if(selected.params.noise_kind==='perlin')preset('Ghoul · 9 thresholds × 11 mixes','mix',linear(11,0,1),'threshold',[0,1,2,3,4,5,10,20,100])
 }
 const n=!row&&a==='seed'?64:mode!=='replay'&&!row?6:16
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
 const p=selected.params
 $('share').textContent='Copy draft URL'
 $('method').textContent=(selected.imported?'SDXL defaults · ':'Parent · ')+p.steps+' steps · '+p.sampler_name+' · seed '+p.seed+' · CFG '+p.cfg
 count()
}
function values(row=false){
 const k=$(row?'down':'axis').value
 if(!k)return []
 if(choices[k])return [...$(row?'rowChoices':'choices').querySelectorAll(':checked')].map(c=>c.value)
 return $(row?'rowValues':'values').value.trim().split(/[,\s]+/).filter(Boolean).map(Number)
}
const limits={...geometryLimits,plateDepth:[1,10],platePhase:[0,360],plateWeight:[1,36],steps:[1,300],seed:[0,Number.MAX_SAFE_INTEGER],cfg:[0,20],mix:[0,1],threshold:[0,100],denoise:[.01,1]}
function count(){
 $('share').textContent='Copy draft URL'
 const a=$('axis').value,r=$('down').value,v=values(),w=values(true),n=v.length*(r?w.length:1)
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
 const preview=$('preview');preview.replaceChildren()
 const text=document.createElement('b')
 text.textContent=error?'Check values':(r?w.length+' rows × '+v.length+' columns · ':'')+n+' images · roughly '+(seconds<60?Math.ceil(seconds)+' sec':Math.ceil(seconds/60)+' min')
 preview.append(text)
 for(const [k,l] of [[a,v],[r,w]])if(k){const line=document.createElement('p');line.textContent=summary(k,l);preview.append(line)}
 if(mode==='seed'&&!plate)error='Choose a geometric pattern.'
 if(mode==='compose'&&!strokes.length&&!plate)error='Paint a region or try a motif.'
 $('launch').textContent='Generate '+n+' image'+(n===1?'':'s')
 $('share').disabled=$('launch').disabled=busy||!!error
 $('failure').textContent=error
}
$('axis').onchange=$('down').onchange=changeAxis
$('tune').oninput=()=>{for(const b of $('presets').children)b.classList.remove('active');count()}
$('sweepForm').onsubmit=async e=>{
 e.preventDefault();if(busy)return
 busy=true;count()
 try{
 const result=await request('start',payload())
 $('sweep').close()
 await refresh();enter(result.id)
 }catch(err){$('failure').textContent=err.message}
 finally{busy=false;$('share').disabled=$('launch').disabled=false}
}
let seq=0
async function refresh(first=false){
 const id=++seq
 const since=Object.fromEntries([...jobs].map(([k,j])=>[k,j.images.length]))
 const data=await request('fields'+(first?'':'?since='+encodeURIComponent(JSON.stringify(since))))
 if(id!==seq)return
 $('offline').hidden=true
 if(!first)for(const j of data)if(jobs.has(j.id))j.images=jobs.get(j.id).images.concat(j.images)
 const rev=data.map(j=>[j.id,j.status,j.images.length].join('/')).join(',')
 if(!first&&rev===revision)return
 revision=rev;jobs.clear()
 for(const j of data){
 jobs.set(j.id,j)
 for(const x of j.images)if(!lookup.has(x.file)){lookup.set(x.file,x);all.push(x)}
 }
 if(first)return
 if(page==='plans')liveDesk()
 else if(!$('detail').open&&!$('sweep').open)render()
 else{trail();if($('detail').open)detailLinks(view[cur])}
}
function offline(){ $('offline').hidden=false;$('offline').textContent='Field service unavailable. Reconnecting…' }
async function boot(){
 if(live){
 try{await refresh(true)}catch{offline()}
 setInterval(()=>refresh().catch(offline),2200)
 }
 readLocal();pickPlate()
 const k=params.get('run')
 if(jobs.has(k)){exact=k;filters(k)}
 show('browse')
 const n=view.findIndex(x=>x.file===params.get('image'));if(n>=0){inspect(n);if(params.has('draft')){
 try{
 const ref=await request('resolve',{url:liveURL+'?'+params.toString()})
 branchFrom(n);restoreDraft(ref.draft)
 }catch(e){notify(e.message)}
 }else if(pendingPlate||params.get('branch')==='1')branchFrom(n)}
}
boot()
