// One recipe layout across prompt fields and image branches.
const samplerNames=['euler','euler_ancestral','heun','dpmpp_2m','dpm_2','dpmpp_sde','lms','ddim']
const comparisonSteps={
 2:[12,32],4:[8,16,24,40],8:[4,8,12,16,20,24,32,48],
 16:[4,6,8,10,12,14,16,18,20,22,24,28,32,40,48,64],
 classic:[10,20,30,40,50,100,200,300]
}
const samplerGrids=[
 [4,2],[4,4],[8,4],[8,8],[8,16],[8,'classic']
].map(([count,key])=>{
 const steps=comparisonSteps[key]
 const label=count+' × '+steps.length+' · '+steps[0]+'–'+steps.at(-1)+' steps'+(key==='classic'?' (Ghoul)':'')
 return {label,steps,samplers:samplerNames.slice(0,count)}
})
// The server injects identity into the page. Relative media URLs retain /shared/.
const space=window.shadowStudio||{}
const studioPath=space.shared?'/shared':''
const storagePrefix=space.provider==='host'?'sc.'+space.session+'.'+(space.shared?'shared':'personal')+'.':space.member||space.shared?'sc.'+space.user+'.'+(space.shared?'shared':'personal')+'.':''
const studioStorage={
 getItem:key=>(space.provider==='host'?sessionStorage:localStorage).getItem(storagePrefix+key),
 setItem:(key,value)=>(space.provider==='host'?sessionStorage:localStorage).setItem(storagePrefix+key,value)
}
// Read older, tab-local resume links.
const returnKey=storagePrefix+'returnStudy'
function recentStudy(){
 try{return JSON.parse(sessionStorage.getItem(returnKey))}catch{return null}
}
function resumeDraft(tool){
 const item=recentStudy()
 return item?.tool===tool&&item.href===location.href?item.draft:null
}
async function studioFetch(route,options={}){
 const response=await fetch(studioPath+route,{...options,headers:{...options.headers,'X-Studio':space.session||''}})
 if(response.status===401&&space.member){
  location.replace('/')
  throw Error('Session ended')
 }
 return response
}
if(space.member)window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()})
function studioMenu(nav){
 if(!space.user)return
 if(space.readonly){
  const ids=['launch','submitPrompt','save','saveGrid','evolve','run','sendCopy']
  if(document.getElementById('launch'))ids.push('share')
  for(const id of ids){
   const button=document.getElementById(id)
   if(button)button.style.display='none'
  }
 }
 if(space.shared){
  for(const id of ['launch','submitPrompt','save','run']){
   const button=document.getElementById(id)
   if(!button)continue
   const notice=document.createElement('small')
   notice.className='space-warning'
   notice.textContent='Shared studio · members can see new work and its settings.';
   (id==='run'?button:button.parentElement).before(notice)
  }
 }
 const end=nav.querySelector('.sc-end')
 const toggle=document.createElement('button')
 toggle.className='studio-toggle'
 toggle.textContent=(space.provider==='development'?'Temporary \u00b7 ':space.readonly?'View only · ':'')+(space.shared?'◈ Shared ▾':'◇ Personal ▾')
 toggle.setAttribute('aria-label','Switch studio · '+(space.shared?'Shared':'Personal'))
 end.querySelector('span').replaceWith(toggle)
 const panel=document.createElement('dialog')
 panel.className='space-dialog'
 panel.innerHTML='<form method="dialog"><button aria-label="Close">×</button></form><small></small><h2>Studios</h2><a href="/">◇ Personal<span>Only you can see these fields.</span></a><a href="/shared/">◈ Shared<span>Everyone in this studio can view, download and branch. New fields and prompts here are shared.</span></a>'
 panel.querySelector('small').textContent=space.user+' · '+(space.provider==='development'?'Temporary studio. Fields disappear on exit.':space.readonly?'Read-only preview':space.provider==='host'||space.member?'Studio member':'Local workspace')
 panel.querySelectorAll('a')[space.shared?1:0].setAttribute('aria-current','page')
 if(space.member){
  const sessions=new BroadcastChannel('cauldron-account')
  sessions.onmessage=()=>location.replace('/')

  if(space.provider==='host'&&!space.readonly){
   const access=document.createElement('a')
   access.href='/login?manage=1'
   access.textContent='Remembered devices'
   panel.append(access)
   fetch('/auth/admin',{method:'POST',headers:{'Content-Type':'application/json','X-Field':'1'},body:'{}'})
    .then(r=>r.ok?r.json():null).then(data=>{
     if(!data?.updates)return
     const link=document.createElement('a')
     link.href='/admin/updates'
     link.textContent='Administration · Updates'
     const workers=document.createElement('a')
     workers.href='/diffusion-experiments/field-guide/workers.html'
     workers.textContent='Administration · Workers'
     access.after(link,workers)
    }).catch(()=>{})
  }
  const signout=document.createElement('button')
  signout.textContent='Sign out'
  signout.onclick=async()=>{
   const response=await studioFetch('/api/logout',{method:'POST',headers:{'Content-Type':'application/json','X-Field':'1'},body:'{}'})
   if(response.ok){sessions.postMessage('logout');location.replace('/')}
  }
  panel.append(signout)
 }
 document.body.append(panel)
 toggle.onclick=()=>panel.showModal()
}

function renderTarget(){
 const select=document.getElementById('renderTarget')
 return select?{target:select.value}:{}
}
if(space.provider==='host'&&!space.readonly)window.addEventListener('DOMContentLoaded',async()=>{
 const anchor=document.querySelector('#sweepForm footer')||document.getElementById('textError')
 if(!anchor)return
 const data=await (await studioFetch('/api/worker')).json()
 if(!data.workers?.length)return
 const label=document.createElement('label'), select=document.createElement('select')
 label.textContent='Render on '
 select.id='renderTarget'
 select.add(new Option('Auto · first available','auto'))
 for(const worker of data.workers)select.add(new Option(worker.name+' · '+worker.state,worker.name))
 label.append(select)
 anchor.before(label)
})

// One server record per study. The handoff in this tab lets existing editors
// initialize synchronously, including unfinished (not yet renderable) settings.
const workKey=storagePrefix+'work.'
const workId=new URLSearchParams(location.search).get('work')
const workEntry=workId?JSON.parse(sessionStorage.getItem(workKey+workId)||'null'):null
async function workAPI(action,params={},leaving=false){
 const body=JSON.stringify({action,...params})
 const response=await studioFetch('/api/work',{method:'POST',headers:{'Content-Type':'application/json','X-Field':'1'},body,
  keepalive:leaving&&new Blob([body]).size<60000})
 const data=await response.json()
 if(!response.ok)throw Error(data.error||'Unable to reach Studio.')
 return data
}
function workButton(text,fn){
 const b=document.createElement('button')
 b.type='button';b.textContent=text;b.onclick=fn
 return b
}
async function openWork(id){
 const entry=await workAPI('open',{id})
 if(entry.binned)throw Error('Restore this study first.')
 sessionStorage.setItem(workKey+id,JSON.stringify(entry))
 const pages={drawing:'construction',recipe:'studio',print:'print',patterns:'geometry',colors:'studio',variations:'field',prompt:'studio'}
 const args=new URLSearchParams(entry.state.search||'')
 if(entry.file)args.set('image',entry.file)
 if(entry.tool==='recipe')args.set('editWork','1')
 if(entry.tool==='prompt')args.set('new','1')
 args.set('work',id)
 location.assign(pages[entry.tool]+'.html?'+args)
}
function watchWork(tool,host,read,restored=workEntry){
 if(parent!==window||space.readonly||!host)return ()=>{}
 const panel=document.createElement('div')
 panel.className='workActions'
 const note=document.createElement('span')
 note.setAttribute('role','status')
 const save=workButton('Save draft',()=>sync(true))
 const copy=workButton('Save a copy',()=>sync(true,true))
 copy.hidden=true
 const shelf=document.createElement('a')
 shelf.href='studio.html#workShelf';shelf.textContent='In progress ↗'
 panel.append(save,copy,note,shelf);host.append(panel)
 const initial=restored?.tool===tool?restored:null
 let id=initial?.id,version=initial?.version||0,last=JSON.stringify(read()),pending=false,closed=false,again=false
 if(id){note.textContent='Saved';copy.hidden=false}
 else note.textContent='Edits save automatically'
 const controller=new AbortController()
 const listen=(el,name,fn)=>el.addEventListener(name,fn,{signal:controller.signal})
 let timer
 async function sync(force=false,fork=false,leaving=false,snapshot=null){
  if(pending){again=structuredClone(read());return}
  const row=structuredClone(snapshot||read()),encoded=JSON.stringify(row)
  if(!row){if(force)note.textContent='Add something to save first.';return}
  if(!force&&last===encoded)return
  if(!id||fork){id=Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('');version=0}
  pending=true;save.disabled=copy.disabled=true;note.textContent='Saving…'
  try{
   const entry={id,version,tool,...row}
   const result=await workAPI('save',entry,leaving)
   version=result.version;last=encoded
   document.dispatchEvent(new Event('workSaved'))
   try{sessionStorage.setItem(workKey+id,JSON.stringify({...entry,version}))}catch{}
   note.textContent='Saved to Studio';copy.hidden=false
  }catch(e){note.textContent=e.message;copy.hidden=false}
  finally{
   pending=false;save.disabled=copy.disabled=false
   if(again){const next=again;again=false;sync(false,false,closed,next)}
  }
 }
 function changed(){
  clearTimeout(timer)
  timer=setTimeout(()=>sync(),400)
 }
 for(const event of ['input','change','click','pointerup'])listen(document,event,changed)
 listen(window,'pagehide',()=>sync(false,false,true))
 listen(document,'visibilitychange',()=>{if(document.hidden)sync(false,false,true)})
 listen(panel,'click',e=>e.stopPropagation())
 return ()=>{
  closed=true;clearTimeout(timer);controller.abort();panel.remove()
  sync(false,false,true)
 }
}
async function binField(j){
 const size=j.images.length
 if(!confirm('Move this field of '+size+' images to the bin? '+(space.shared?'It will disappear from shared browsing for everyone. ':'')+'Restore it in Studio. Existing branches keep their source.'))return
 try{
  await workAPI('binField',{id:j.id})
  location.assign('studio.html#bin')
 }catch(e){alert(e.message)}
}
