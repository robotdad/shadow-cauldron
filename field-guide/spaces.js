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
 return {label:(key==='classic'?'Ghoul · ':'')+count+' × '+steps.length,steps,samplers:samplerNames.slice(0,count)}
})
// The server injects identity into the page. Relative media URLs retain /shared/.
const space=window.shadowStudio||{}
const studioPath=space.shared?'/shared':''
const storagePrefix=space.provider==='host'?'sc.'+space.session+'.'+(space.shared?'shared':'personal')+'.':space.member||space.shared?'sc.'+space.user+'.'+(space.shared?'shared':'personal')+'.':''
const studioStorage={
 getItem:key=>(space.provider==='host'?sessionStorage:localStorage).getItem(storagePrefix+key),
 setItem:(key,value)=>(space.provider==='host'?sessionStorage:localStorage).setItem(storagePrefix+key,value)
}
// Keep one return point for this tab and studio. Recipe notes stay out of the URL.
const returnKey=storagePrefix+'returnStudy'
function recentStudy(){
 try{return JSON.parse(sessionStorage.getItem(returnKey))}catch{return null}
}
function keepStudy(tool,href,draft){
 try{
  const url=new URL(href,location.href)
  if(draft)url.searchParams.set('resume',crypto.randomUUID())
  sessionStorage.setItem(returnKey,JSON.stringify({tool,href:url.href,draft}))
 }catch{}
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
   access.textContent='Passkeys and devices'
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
