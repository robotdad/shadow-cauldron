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
// The host login always lands on the personal home, including remembered sessions.
if(space.provider==='host'&&!space.shared&&location.pathname==='/diffusion-experiments/field-guide/studio.html'&&!location.search){
 try{
  const key='sc.loginReturn',pending=sessionStorage.getItem(key)
  if(pending){
   sessionStorage.removeItem(key)
   const {path,expires}=JSON.parse(pending)
   const url=new URL(path,location.origin)
   const studio=/^\/(?:shared\/)?diffusion-experiments\/field-guide\/(?:studio|field|construction|geometry|print|index|workers)\.html$/
   if(expires>Date.now()&&url.origin===location.origin&&!url.username&&!url.password&&
      (studio.test(url.pathname)||url.pathname==='/shared/')&&url.href!==location.href){
    location.replace(url.href)
   }
  }
 }catch{}
}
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
  if(space.provider==='host')location.reload()
  else location.replace('/')
  throw Error('Session ended')
 }
 return response
}
if(space.member)window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()})
async function studioAction(endpoint,body){
 const r=await studioFetch('/api/'+endpoint,{method:'POST',headers:{'Content-Type':'application/json','X-Field':'1'},body:JSON.stringify(body)})
 const data=await r.json()
 if(!r.ok)throw Error(data.error||'Reload the studio and try again.')
 return data
}
function agentAccess(panel,preset=''){
 const section=document.createElement('details')
 section.className='agent-access'
 section.innerHTML='<summary>Agents</summary>'+
  '<p role="status"></p><button data-refresh>Refresh activity</button> <button data-revoke hidden>Disconnect agent</button><ol></ol>'+
  '<p>Approve only a client you started. It can read your personal images, clips, prompts and favorites, plan changes and save drafts for up to one hour. Only you can change your stars. Signing out here ends access granted here.</p>'+
  '<p data-identity></p><label>Client fingerprint<input type="text" maxlength="32" autocomplete="off" spellcheck="false" placeholder="Paste the pairing code"></label>'+
  '<label><input type="checkbox"> Allow personal renders</label>'+
  '<label><input type="checkbox"> Allow reading, importing and collecting in my connected Curiosities library</label>'+
  '<button data-pair disabled>Approve agent</button> <button data-update hidden>Save permissions</button>'+
  '<details><summary>Connect a client or MCP server</summary><p>On the agent’s computer, save this standalone Python client. Run the command below and open the approval link on your phone. Check the fingerprint before approving.</p>'+
  '<a href="https://raw.githubusercontent.com/robotdad/shadow-cauldron/main/scripts/agent_client.py" target="_blank" rel="noreferrer">Open agent_client.py ↗</a><pre data-connect-command></pre>'+
  '<p>For an MCP host, use this stdio command with the full path to the file. Ask the agent to run connect_studio with the same site and account.</p>'+
  '<pre>uv run --no-project --with mcp==1.30.0 python agent_client.py mcp</pre></details>'
 const el=s=>section.querySelector(s)
 const [code,render,library]=section.querySelectorAll('input')
 const fingerprint=document.createElement('pre')
 code.value=preset
 code.readOnly=!!preset
 if(preset){
  fingerprint.textContent=preset.match(/.{16}/g).map(line=>line.match(/.{4}/g).join(' ')).join('\n')
  code.hidden=true
  code.after(fingerprint)
 }
 el('[data-identity]').textContent=space.user+' at '+location.host+(preset?' · Check that this matches your client.':'')
 el('[data-connect-command]').textContent='python agent_client.py connect '+location.origin+' '+space.user
 let busy=false,state
 function check(){
  for(const b of section.querySelectorAll('button'))b.disabled=busy
  el('[data-pair]').disabled=busy||!/^[a-f0-9]{32}$/.test(code.value.trim())
  el('[data-update]').hidden=!state?.active||!!code.value
 }
 async function update(action){
  if(busy)return
  busy=true
  check()
  try{
   const body={action}
   if(action==='pair')body.code=code.hidden?preset:code.value.trim()
   if(action==='permissions')body.ending=state.ending
   if(action==='pair'||action==='permissions')Object.assign(body,{render:render.checked,library:library.checked})
   state=await studioAction('agent',body)
   el('p').textContent=state.active?'Connected · …'+state.ending+' · '+(state.scope==='render'?'drafts and renders':'drafts')+(state.library?' · library':'')+' · '+Math.ceil(state.seconds/60)+' min left':'No agent connected'
   el('[data-pair]').textContent=state.active?'Replace agent':'Approve agent'
   el('[data-revoke]').hidden=el('[data-refresh]').hidden=!state.active
   el('ol').replaceChildren(...(state.activity||[]).reverse().map(event=>{
    const row=document.createElement('li')
    row.textContent=new Date(event.time*1000).toLocaleTimeString()+' · '+event.action
    return row
   }))
   if(action==='pair'){
    fingerprint.remove()
    code.hidden=false;code.value='';code.readOnly=false
   }
   render.checked=!code.value&&state.scope==='render'
   library.checked=!code.value&&!!state.library
  }catch(error){el('p').textContent=error.message}
  finally{busy=false;check()}
 }
 code.oninput=()=>{render.checked=library.checked=false;check()}
 el('[data-pair]').onclick=()=>update('pair')
 el('[data-update]').onclick=()=>update('permissions')
 el('[data-revoke]').onclick=()=>update('revoke')
 el('[data-refresh]').onclick=()=>update('status')
 section.ontoggle=()=>{if(section.open)update('status')}
 panel.addEventListener('close',()=>{section.open=false;code.value='';render.checked=library.checked=false;check()})
 panel.append(section)
 return section
}
function studioMenu(nav){
 const settings=iconButton('settings','Settings',showSettings)
 nav.querySelector('.sc-end a').before(settings)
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
   if(!space.shared)agentAccess(panel)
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
 decorateIcon(panel.querySelector('form button'),'close','Close studios')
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
 for(const worker of data.workers.filter(w=>!w.h3))select.add(new Option(worker.name+' · '+worker.state,worker.name))
 if([...select.options].some(o=>o.value===space.preferences?.target))select.value=space.preferences.target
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
// Hosted favorites are account data. Never include observations or drafts in a shared pick.
const accountPicks=space.provider==='host'&&!space.readonly
const sharedStars=accountPicks&&space.shared
const starMembers=new Map()
let picks=[],pickSerial=Promise.resolve()
function syncPicks(action='favorites',data={}){
 const call=pickSerial.then(async()=>{
  const result=await workAPI(action,data,action==='favorite'&&data.items.length===1)
  const changed=JSON.stringify(result.items)!==JSON.stringify(picks)
  picks=result.items
  starMembers.clear()
  for(const {file,user} of picks){
   if(!starMembers.has(file))starMembers.set(file,[])
   starMembers.get(file).push(user)
  }
  return changed
 })
 pickSerial=call.catch(()=>{})
 return call
}
function setPick(x,on){
 return syncPicks('favorite',{items:[{file:x.file,hash:x.hash}],on})
}
function myStars(){
 return Object.fromEntries(picks.filter(r=>r.user===space.user).map(r=>[r.file,{hash:r.hash}]))
}
function creditStars(tile,file){
 const people=starMembers.get(file)
 if(!people?.length)return
 const label=document.createElement('span')
 label.className='starCredit'
 label.textContent='★ '+people.join(', ')
 tile.append(label)
}
function starHint(on){
 if(on)return 'Remove star'
 return !accountPicks?'Star in this browser':space.shared?'Star in Shared · visible to members':'Star in Personal'
}
function followPicks(update,onError){
 let pending=false
 const check=async()=>{
  if(document.hidden||pending)return
  pending=true
  try{if(await syncPicks())update()}
  catch{onError('Could not refresh favorites. Retrying…')}
  finally{pending=false}
 }
 document.addEventListener('visibilitychange',check)
 window.addEventListener('focus',check)
 setInterval(check,15000)
}

function workButton(text,fn){
 const b=document.createElement('button')
 b.type='button';b.textContent=text;b.onclick=fn
 return b
}
async function openWork(id){
 const entry=await workAPI('open',{id})
 if(entry.binned)throw Error('Restore this study first.')
 if(entry.tool==='idea'){
  location.assign('studio.html?idea='+encodeURIComponent(id))
  return
 }
 sessionStorage.setItem(workKey+id,JSON.stringify(entry))
 const pages={design:'field',motion:'field',drawing:'construction',recipe:'studio',print:'print',patterns:'geometry',colors:'studio',variations:'field',prompt:'studio'}
 const args=new URLSearchParams(entry.state.search||'')
 if(entry.file)args.set('image',entry.file)
 if(['motion','design'].includes(entry.tool))args.set('workspace',entry.tool)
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
 if(!confirm('Move '+(j.displayName?'“'+j.displayName+'”':'this field')+' and all '+size+' '+(size===1?'image':'images')+' to the recycle bin? '+(space.shared?'It will disappear from shared browsing for everyone. ':'')+'Restore it in Studio. Existing branches keep their source.'))return
 try{
  await workAPI('binField',{id:j.id})
  if(location.pathname.endsWith('/studio.html')){
   location.hash='bin'
   location.reload()
  }else location.assign('studio.html#bin')
 }catch(e){alert(e.message)}
}

const iconPaths={
 account:'M16 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0ZM4 21a8 7 0 0 1 16 0',
 close:'M6 6l12 12M18 6L6 18',
 rename:'M4 20l4.5-1L21 6.5 17.5 3 5 15.5 4 20Zm10.5-14 3.5 3.5M13 20h7',
 bin:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7',
 settings:'M10 2h4l.6 2.6 2 .9L19 4.2l2 3.5-2 1.9v4.8l2 1.9-2 3.5-2.4-1.3-2 .9L14 22h-4l-.6-2.6-2-.9L5 19.8l-2-3.5 2-1.9V9.6L3 7.7l2-3.5 2.4 1.3 2-.9L10 2ZM15.5 12a3.5 3.5 0 1 1-7 0 3.5 3.5 0 1 1 7 0'
}
function decorateIcon(button,kind,label){
 button.classList.add('scIcon')
 button.dataset.icon=kind
 button.title=label
 button.setAttribute('aria-label',label)
 button.innerHTML='<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.65" stroke-linecap="round" stroke-linejoin="round"><path d="'+iconPaths[kind]+'"/></svg>'
 return button
}
function iconButton(kind,label,fn){
 return decorateIcon(workButton('',fn),kind,label)
}
function handoffButtons(anchor,render,layerName){
 if(parent!==window||space.readonly||!anchor)return
 const b=workButton('Open in…',()=>{
  const panel=studioDialog('Save a copy and continue')
  const note=document.createElement('p')
  note.textContent=(space.shared?'This copy goes to Shared. ':'')+'Save the visible work as a still image. Your editable original stays here.'
  panel.append(note)
  const select=document.createElement('select')
  select.setAttribute('aria-label','What to render')
  select.add(new Option('Visible composite','all'))
  if(layerName?.()){
   select.add(new Option('Base + '+layerName(),'one'))
   panel.append(select)
  }
  for(const tool of ['design','motion']){
   const go=workButton(tool==='motion'?'Motion':'Design',async()=>{
    for(const button of panel.querySelectorAll('button'))button.disabled=true
    try{
     const result=await render(select.value)
     const url=new URL(result.url,location.href)
     url.searchParams.set('workspace',tool)
     location.assign(url.href)
    }catch(e){
     for(const button of panel.querySelectorAll('button'))button.disabled=false
     note.textContent=e.message
    }
   })
   panel.append(go)
  }
  panel.showModal()
 })
 anchor.after(b)
}
function studioDialog(title){
 const panel=document.createElement('dialog')
 panel.className='space-dialog'
 panel.setAttribute('aria-label',title)
 panel.onclose=()=>panel.remove()
 const heading=document.createElement('h2')
 heading.textContent=title
 panel.append(iconButton('close','Close',()=>panel.close()),heading)
 document.body.append(panel)
 return panel
}
const personalHome='/diffusion-experiments/field-guide/studio.html'
function openPersonalSettings(section){
 const url=personalHome+'#'+section
 if(location.pathname===personalHome&&!location.search){
  location.href=url
  location.reload()
 }else location.href=url
}
if(space.provider==='host')window.addEventListener('DOMContentLoaded',()=>{
 const request=location.hash.slice(1)
 if(!['settings','curiosities','agents'].includes(request)&&!request.startsWith('agent='))return
 history.replaceState(null,'',location.pathname+location.search)
 hostedSettings(request)
})
async function hostedSettings(request){
 const panel=studioDialog('Settings')
 panel.classList.add('personal-settings')
 const make=(parent,tag,text)=>{
  const element=document.createElement(tag)
  element.textContent=text
  parent.append(element)
  return element
 }
 const link=(section,title,url)=>{make(section,'a',title).href=url}
 const section=title=>{
  const group=make(panel,'details','')
  make(group,'summary',title)
  return group
 }
 const run=(box,task)=>async e=>{
  const button=e.currentTarget
  const message=box.querySelector('[role=status]')
  button.disabled=true
  message.textContent='Working…'
  try{message.textContent=await task()||''}
  catch(error){message.textContent=error.message}
  finally{button.disabled=false}
 }
 make(panel,'small',space.user+' · '+(space.shared?'Shared':'Personal'))
 panel.showModal()
 panel.addEventListener('close',()=>window.dispatchEvent(new Event('settingsclosed')))
 if(space.shared||space.readonly){
  make(panel,'p',space.readonly?'Sign in with full access to manage your settings.':'Manage your library, agents and creative preferences in Personal.')
  link(panel,space.readonly?'Sign in':'Personal settings',space.readonly?'/login':personalHome+'#settings')
  return
 }
 const match=/^agent=([a-z0-9._-]+)~([a-f0-9]{32})$/.exec(request)
 if(request.startsWith('agent=')&&match?.[1]!==space.user){
  make(panel,'p','This invitation is invalid or belongs to another account. Check your client and sign in to the matching account.')
  link(panel,'Manage sign-in','/login?manage=1')
  return
 }
 const agents=agentAccess(panel,match?.[2])
 const library=section('Curiosities')
 const creative=section('Creative preferences')
 const account=section('Studio')
 if(match||request==='agents')agents.open=true
 else library.open=true
 const api=(action,data={})=>studioAction('settings',{action,...data})
 const message=make(library,'p','Checking library…')
 message.setAttribute('role','status')
 const controls=make(library,'div','')
 const status=make(creative,'p','Loading…')
 status.setAttribute('role','status')
 const stats=make(account,'p','Checking storage…')
 link(account,'Personal fields',personalHome)
 const bin=make(account,'button','Manage deleted work')
 bin.onclick=()=>openPersonalSettings('bin')
 link(account,'Remembered devices','/login?manage=1')
 link(account,'Switch to Shared','/shared/')
 const logout=make(account,'button','Sign out')
 logout.onclick=async()=>{
  const r=await studioFetch('/api/logout',{method:'POST',headers:{'Content-Type':'application/json','X-Field':'1'},body:'{}'})
  if(r.ok){new BroadcastChannel('cauldron-account').postMessage('logout');location.replace('/')}
  else stats.textContent='Could not sign out. Reload and try again.'
 }
 studioFetch('/api/storage').then(r=>r.json()).then(x=>stats.textContent=x.count+' personal fields · '+x.images+' images on this server').catch(()=>stats.textContent='Storage details unavailable.')
 fetch('/auth/admin',{method:'POST',headers:{'Content-Type':'application/json','X-Field':'1'},body:'{}'}).then(r=>r.ok?r.json():null).then(data=>{
  if(!data?.updates)return
  link(account,'Administration · Updates','/admin/updates')
  link(account,'Administration · Workers','/diffusion-experiments/field-guide/workers.html')
 }).catch(()=>{})
 function draw(cfg){
  controls.replaceChildren()
  make(controls,'p','~/Curiosities in your home on this server. Disconnecting keeps your library and imported copies.')
  const connected=!!cfg.library
  message.textContent=connected?'Home library connected':'Connect to create or open your private library.'
  make(controls,'button',connected?'Disconnect':'Connect home library').onclick=run(library,async()=>{
   draw(await api(connected?'disconnect':'connect'))
   return connected?'Disconnected. Your files are unchanged.':'Home library connected.'
  })
  if(!connected)return
  make(controls,'button','Test connection').onclick=run(library,async()=>{
   const info=await api('test')
   return 'Connected · '+info.retained+(info.retained===1?' retained reference':' retained references')
  })
  const name=make(make(controls,'label','Default collection'),'input','')
  name.value=cfg.collection
  name.maxLength=100
  make(controls,'button','Save collection').onclick=run(library,async()=>{
   name.value=(await api('collection',{collection:name.value})).collection
   return 'Saved. Use Collect on an image to send the original and technique here.'
  })
  make(controls,'p','Use Collect on a personal image to save its original, technique and your observation.')
  const query=make(make(controls,'label','Find references'),'input','')
  query.type='search'
  query.placeholder='All retained stills'
  const filter=make(make(controls,'label','Collection filter'),'input','')
  filter.placeholder='All collections'
  const browse=make(controls,'button','Browse library')
  const list=make(controls,'div','')
  const search=offset=>run(library,async()=>{
   list.replaceChildren()
   const data=await studioAction('library',{action:'browse',offset,query:query.value,collection:filter.value})
   for(const row of data.items){
    const pick=make(list,'details','')
    const title=make(pick,'summary',row.title)
    const image=make(title,'img','')
    image.alt=''
    studioAction('library',{action:'thumbnail',...row}).then(x=>image.src='data:image/jpeg;base64,'+x.jpeg).catch(()=>image.remove())
    make(pick,'p',row.collections.join(' · '))
    const role=make(make(pick,'label','Use as'),'select','')
    for(const key of ['source','palette','guide'])role.add(new Option(key,key))
    const note=make(make(pick,'label','What should we carry forward?'),'textarea','')
    note.maxLength=4000
    make(pick,'p','').setAttribute('role','status')
    make(pick,'button','Import personal copy').onclick=run(pick,async()=>{
     const result=await studioAction('library',{action:'import',...row,role:role.value,observation:note.value})
     location.assign(result.url)
     return 'Opening your copy…'
    })
   }
   if(offset)make(list,'button','Previous').onclick=search(offset-12)
   if(offset+12<data.total)make(list,'button','Next').onclick=search(offset+12)
   return data.total?data.total+(data.total===1?' matching still':' matching stills'):'No matching stills. Try a different search or collect a personal image.'
  })
  browse.onclick=search(0)
  query.onkeydown=e=>{if(e.key==='Enter')browse.click()}
 }
 try{
  const cfg=await api('read')
  draw(cfg)
  const pool=await (await studioFetch('/api/worker')).json()
  status.textContent='New SDXL prompts and guided motion. Saved recipes keep their settings.'
  const inputs={}
  function choice(key,title,values){
   const el=inputs[key]=make(make(creative,'label',title),'select','')
   for(const [value,label] of values)el.add(new Option(label,value))
   el.value=cfg[key]
  }
  const h3Label=!pool.h3?'MiniMax H3 · offline':pool.h3State==='busy'?'MiniMax H3 · busy':'MiniMax H3'
  choice('motion','Motion model',[['ltx','LTX 2.5'],['h3',h3Label]])
  choice('target','SDXL render on',[['auto','First available'],...pool.workers.filter(w=>!w.h3).map(w=>[w.name,w.name+' · '+w.state])])
  choice('count','Variations',[1,4,8,16,32].map(n=>[n,n]))
  choice('sampler','Sampler',samplerNames.map(name=>[name,name]))
  for(const [key,title,min,max,step] of [['steps','Steps',1,300,1],['guidance','Guidance',0,20,0.1]]){
   const input=inputs[key]=make(make(creative,'label',title),'input','')
   Object.assign(input,{type:'number',min,max,step,required:true,value:cfg[key]})
  }
  const saved=make(creative,'p','')
  status.removeAttribute('role')
  saved.setAttribute('role','status')
  make(creative,'button','Save preferences').onclick=run(creative,async()=>{
   const data={}
   for(const [key,input] of Object.entries(inputs)){
    if(!input.reportValidity()||!input.value)return 'Check your selection.'
    data[key]=typeof cfg[key]==='number'?Number(input.value):input.value
   }
   await api('preferences',data)
   Object.assign(space.preferences,data)
   const target=document.getElementById('renderTarget')
   if(target)target.value=data.target
   window.dispatchEvent(new Event('preferences'))
   return 'Saved for new work.'
  })
 }catch(error){
  status.textContent=error.message
  if(!controls.childNodes.length)message.textContent=error.message
 }
}

async function showSettings(){
 if(space.provider==='host')return hostedSettings('settings')
 const panel=studioDialog('Settings')
 panel.insertAdjacentHTML('beforeend','<h3>Storage</h3><dl id="locations" aria-live="polite">Loading…</dl>')
 panel.showModal()
 const list=panel.querySelector('dl')
 try{
  const response=await studioFetch('/api/storage')
  if(!response.ok)throw Error()
  const cfg=await response.json()
  list.replaceChildren()
  for(const [name,path] of [['New fields',cfg.fields],...cfg.archives.map(folder=>['Existing fields',folder]),['Curiosities',cfg.curiosities||'Not configured'],['Default collection',cfg.collection]]){
   const key=document.createElement('dt'),value=document.createElement('dd')
   key.textContent=name;value.textContent=path
   list.append(key,value)
  }
  if(!space.shared&&!space.member&&space.provider!=='host')panel.insertAdjacentHTML('beforeend','<p>Set destinations in shadow.local.json on the studio host. Existing fields keep their links.</p>')
 }catch{list.textContent='Storage details are unavailable.'}
}
function fieldActions(j){
 const group=document.createElement('span')
 group.className='fieldTools'
 group.append(iconButton('rename','Rename field',()=>renameField(j)),iconButton('bin','Move field to recycle bin',()=>binField(j)))
 return group
}
function renameField(j){
 const panel=studioDialog('Rename field')
 panel.insertAdjacentHTML('beforeend','<form class="nameForm"><label>Field name<input autofocus maxlength="100" autocomplete="off"></label><p>Leave blank to use the original title. Links and branches stay the same.</p><p role="alert"></p><button>Save name</button></form>')
 const form=panel.querySelector('form'),input=form.querySelector('input'),save=form.querySelector('button')
 const previous=j.displayName||''
 input.value=previous
 if(space.shared)form.querySelector('p').prepend('Everyone in this studio will see this name. ')
 form.onsubmit=async e=>{
  e.preventDefault()
  const name=input.value.trim().replace(/\s+/g,' ')
  save.disabled=true
  try{
   await workAPI('renameField',{id:j.id,name,previous})
   j.displayName=name||undefined
   panel.close()
   document.dispatchEvent(new CustomEvent('fieldRenamed',{detail:j}))
  }catch(err){form.querySelector('[role=alert]').textContent=err.message;save.disabled=false}
 }
 panel.showModal()
 input.select()
}
