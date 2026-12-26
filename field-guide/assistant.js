// Geometry is the first editor. All authority stays with the existing studio.
(() => {
 const dialog=$('detail')
 const pane=document.createElement('section')
 pane.id='assistant';pane.hidden=true;pane.setAttribute('aria-label','Geometry assistant')
 pane.innerHTML=`
  <div class="assistHead"><h2>Assistant</h2>
   <button id="assistSize" aria-expanded="false">Expand</button><button id="assistClear">Clear</button>
   <button id="assistClose" aria-label="Close assistant">×</button></div>
  <div id="assistContext"></div>
  <div id="assistStory" aria-label="Conversation"></div>
  <section id="assistChoice" hidden>
   <div id="assistPlates"></div><div id="assistChange"></div>
   <div class="assistRow"><button id="assistCompare">See original</button>
    <button id="assistApply" class="primary">Apply to draft</button></div>
  </section>
  <button id="assistUndo" hidden>Undo change</button>
  <div role="status" id="assistStatus"></div>
  <form id="assistForm">
   <label for="assistBrief">Ask about this plate</label>
   <textarea id="assistBrief" rows="2" maxlength="2400" placeholder="Describe a change or paste a brief…" required></textarea>
   <div class="assistRow"><span id="assistNotice"></span><button id="assistSend" class="primary">Send</button></div>
  </form>`
 dialog.querySelector('.split').append(pane)
 const brief=$('assistBrief'), story=$('assistStory'), status=$('assistStatus')
 const model=space.assistant.endsWith('terra')?'Terra':'Sol'
 $('assistNotice').textContent='Copilot · '+model+' · Chat and plate settings only'
 const storageKey='sc.assistant.'+space.provider+'.'+space.user+'.'+space.shared
 const newId=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,'0')).join('')
 let chat=sessionStorage.getItem(storageKey)||newId()
 sessionStorage.setItem(storageKey,chat)
 let turns=[],active=null,choice=0,comparing=false,undo=null,requestId=0
 let busy=false,loaded=false,returnTo,changing=false,revision=0,requestRevision
 const same=(a,b)=>['family','ratio','depth','weight','phase','layer'].every(k=>a?.[k]===b?.[k])
 const signature=()=>JSON.stringify([index,current,colors,$('view').value,origin])
 const plateName=g=>terms[g.family][0]+' · '+describe(g)
 function entry(host,id,label){
  if(!host)return
  const button=document.createElement('button')
  button.id=id;button.className='lessonLink';button.textContent=label
  button.setAttribute('aria-controls','assistant')
  button.onclick=()=>{
   returnTo=button
   if(!dialog.open){
    const selected=cells.findIndex(c=>locked?c.ratio===locked:c.ratio==='3:2'&&c.depth===+$('depth').value)
    openPlate(Math.max(0,selected))
   }
   show()
  }
  host.append(button)
 }
 entry(document.querySelector('.deskIntro'),'askStudio','Assistant')
 entry(dialog.querySelector('.folio'),'askPlate','Ask about this plate')
 $('info').parentElement.querySelector('.lessonLink')?.after($('askPlate'))
 function fitKeyboard(){
  if(window.visualViewport)dialog.style.setProperty('--visible',window.visualViewport.height+'px')
 }
 window.visualViewport?.addEventListener('resize',fitKeyboard)
 function context(){
  $('assistContext').textContent=plateName(current)
  $('assistUndo').hidden=!undo||undo.after!==signature()
 }
 function resetPreview(){
  active=null;$('assistChoice').hidden=true
  if(current&&$('big').getAttribute('src')!==plateURL(current,false,true))$('big').src=plateURL(current,false,true)
 }
 function hide(){
  resetPreview();pane.hidden=true;dialog.classList.remove('assisting','assistFull')
  $('assistSize').textContent='Expand';$('assistSize').setAttribute('aria-expanded','false')
  if(dialog.open)(returnTo?.closest('dialog')?returnTo:$('askPlate')).focus()
 }
 function show(){
  fitKeyboard();expand(false);dialog.classList.add('assisting');pane.hidden=false
  dialog.scrollTop=0;context();$('assistClose').focus({preventScroll:true})
  if(!loaded&&!busy)send('history')
  else if(!busy)draw()
 }
 dialog.addEventListener('close',()=>{hide();if(returnTo=== $('askStudio'))returnTo.focus()})
 dialog.addEventListener('cancel',e=>{if(!pane.hidden){e.preventDefault();hide()}})
 document.addEventListener('plateChanged',()=>{
  revision++
  if(!changing)undo=null
  if(!pane.hidden){
   resetPreview();context()
   if(!changing)status.textContent='Plate changed. Ask again to use this selection.'
  }
 })
 $('assistClose').onclick=hide
 $('assistSize').onclick=()=>{
  const full=dialog.classList.toggle('assistFull')
  $('assistSize').textContent=full?'Plate':'Expand'
  $('assistSize').setAttribute('aria-expanded',String(full))
 }
 function line(kind,text){
  const p=document.createElement('p');p.className=kind;p.textContent=text;story.append(p)
 }
 function draw(){
  story.replaceChildren()
  if(!turns.length){
   line('answer','I can explain this drawing or show up to four variations. You choose what to apply.')
   const example=document.createElement('button')
   example.textContent='Try four phases'
   example.onclick=()=>{brief.value='Keep the ratio, depth and line width. Show me four phases.';brief.focus()}
   story.append(example)
  }
  for(const turn of turns){
   line('artist',turn.prompt)
   line('answer',turn.reply||'Preview ready.')
   if(turn.interrupted)line('record','Copilot stopped after sending these options. The studio checked the settings.')
   if(turn.plates.length&&turn!==turns.at(-1)){
    line('record',turn.plates.map((g,i)=>(i+1)+'. '+describe(g)).join('\n'))
   }
  }
  const last=turns.at(-1)
  resetPreview()
  if(last?.plates.length&&same(last.plate,current)&&requestRevision===revision){
   active={turn:last,signature:signature(),revision}
   const buttons=last.plates.map((g,i)=>{
    const b=document.createElement('button'),im=new Image()
    im.src=plateURL(g,true,true);im.alt=''
    b.setAttribute('aria-label','Preview '+(i+1)+' · '+plateName(g))
    const prop=['family','ratio','phase','depth','weight'].find(k=>last.plates.some(v=>v[k]!==g[k]))||'phase'
    const label=prop==='phase'?g.phase+'°':prop==='depth'?'D '+g.depth:prop==='weight'?g.weight+' px':g[prop]
    b.append(im,document.createTextNode(label))
    b.onclick=()=>preview(i,false)
    return b
   })
   $('assistPlates').replaceChildren(...buttons)
   $('assistChoice').hidden=false
   preview(0,false)
  }
  story.scrollTop=story.scrollHeight
 }
 function fresh(){
  if(active&&active.signature===signature()&&active.revision===revision)return true
  resetPreview();status.textContent='Plate changed. Ask again to update the preview.';return false
 }
 function preview(i,original){
  if(!fresh())return
  choice=i;comparing=original
  const proposed=active.turn.plates[i],g=original?current:proposed
  $('big').src=plateURL(g,false,true)
  $('assistCompare').textContent=original?'See preview':'See original'
  $('assistApply').disabled=original||same(proposed,current)
  const changes=['family','ratio','phase','depth','weight','layer'].filter(k=>g[k]!==current[k])
  const label={family:terms[g.family][0],ratio:g.ratio,phase:g.phase+'°',depth:'Depth '+g.depth,weight:g.weight+' px',layer:g.layer||'All layers'}
  $('assistChange').textContent=original?'Original plate':'Preview '+(i+1)+' · '+(changes.map(k=>label[k]).join(' · ')||'Same as original')
  Array.from($('assistPlates').children).forEach((b,j)=>b.setAttribute('aria-pressed',String(!original&&i===j)))
 }
 $('assistCompare').onclick=()=>preview(choice,!comparing)
 function apply(g){
  changing=true
  try{
   if(family!==g.family||$('layer').value!==(g.layer||'')){
    family=g.family;$('layer').value=g.layer||'';render()
   }
   openPlate(index,g)
   draftPlate=current
   document.dispatchEvent(new Event('change'))
  }finally{changing=false}
 }
 $('assistApply').onclick=()=>{
  if(!fresh()||comparing)return
  const before=current,plate=active.turn.plates[choice]
  apply(plate);undo={before,after:signature()};context()
  status.textContent='Applied to the draft. No render started.'
 }
 $('assistUndo').onclick=()=>{
  if(undo?.after!==signature())return
  const plate=undo.before;undo=null;apply(plate);context();status.textContent='Restored the previous plate.'
 }
 function pending(value){
  busy=value;$('assistSend').disabled=value;brief.readOnly=value
  $('assistSend').textContent=value?'Waiting…':'Send'
 }
 async function send(action){
  const asked=brief.value.trim()
  if(action==='ask'&&(!asked||busy))return
  const id=++requestId
  const body={action,chat}
  if(action==='ask'){
   Object.assign(body,{prompt:asked,plate:current,version:turns.length})
   resetPreview();line('artist',asked);story.scrollTop=story.scrollHeight
  }
  requestRevision=revision
  if(action==='clear'){
   chat=newId();sessionStorage.setItem(storageKey,chat)
   turns=[];brief.value='';loaded=true;draw()
  }
  pending(true);status.textContent=action==='ask'?'Preparing a reply…':''
  try{
   const response=await studioFetch('/api/assistant',{method:'POST',headers:{'Content-Type':'application/json','X-Field':'1'},body:JSON.stringify(body)})
   const result=await response.json()
   if(id!==requestId)return
   if(!response.ok){
    if(response.status===409)loaded=false
    throw Error(result.error||'Assistant unavailable.')
   }
   loaded=true;turns=result.turns
   if(action==='ask')brief.value=''
   status.textContent=requestRevision!==revision?'Plate changed. Ask again for this selection.':''
   if(!pane.hidden)draw()
  }catch(e){
   if(id!==requestId)return
   if(!pane.hidden)draw()
   status.textContent=e.message||'No reply. The editor is still available.'
  }finally{if(id===requestId)pending(false)}
 }
 $('assistClear').onclick=()=>send('clear')
 $('assistForm').onsubmit=e=>{e.preventDefault();if(!busy&&brief.value.trim())send('ask')}
 brief.onkeydown=e=>{if((e.ctrlKey||e.metaKey)&&e.key==='Enter')$('assistForm').requestSubmit()}
 pane.addEventListener('keydown',e=>e.stopPropagation())
})()
