// The same field route owns source selection, editing and resumable drafts.
function workspaceURL(tool,x){
 const url=new URL('field.html',location.href)
 url.searchParams.set('workspace',tool)
 if(x){url.searchParams.set('run',x.k);url.searchParams.set('image',x.file)}
 return url.href
}
function workspaceControls(panel,x,tool){
 const row=document.createElement('div')
 row.className='workspaceBar'
 const back=document.createElement('a')
 back.href=imageURL(x);back.textContent='Source field ↗'
 row.append(back)
 action(row,'Change image',()=>location.assign(workspaceURL(tool)))
 action(row,'Start over',()=>location.assign(workspaceURL(tool,x)))
 action(row,'Share…',()=>shareSheet(x))
 panel.querySelector('h2').after(row)
}
function openWorkspace(tool){
 const motion=tool==='motion'
 const main=document.createElement('main')
 main.className='sourceDesk'
 $('fieldBar').before(main)
 document.body.classList.add('inWorkspace')
 main.innerHTML='<div class="workspaceBar"><h2></h2><button>Recent</button><button>Starred</button><select aria-label="Choose a field"><option value="">All fields</option></select><a></a></div><p role="status"></p><div class="sourceGrid"></div>'
 const [recent,stars]=main.querySelectorAll('button')
 const select=main.querySelector('select'),status=main.querySelector('p'),grid=main.querySelector('.sourceGrid')
 const link=main.querySelector('a')
 const path=new URL(workspaceURL(tool))
 path.pathname=space.shared?path.pathname.slice(7):'/shared'+path.pathname
 link.href=path.href;link.textContent=space.shared?'My studio ↗':'Shared ↗'
 link.hidden=!space.user
 const name=motion?'Motion':'Design'
 main.querySelector('h2').textContent=name
 document.title=name+' · Shadow Cauldron'
 const groups=[...jobs.values()].filter(j=>!j.binned&&j.images.length).sort((a,b)=>b.created.localeCompare(a.created))
 for(const j of groups)select.add(new Option(fieldTitle(j),j.id))
 const starters=all.filter(x=>x.starter&&!jobs.has(x.k))
 if(starters.length)select.add(new Option('Starting patterns','seedplates'))
 const items=groups.flatMap(j=>j.images).concat(starters)
 const resolve=f=>items.find(x=>x.file===f)
 const draft=workEntry?.tool===tool?workEntry:null
 function open(x,resume){
  if(space.readonly){status.textContent='This studio is read only.';return}
  if(motion&&space.provider!=='host'){status.textContent='Connect a hosted LTX worker to render a movie.';return}
  if(motion){
   const frames=resume?resume.state.frames.map(resolve):[x]
   if(!frames.length||frames.some(f=>!f)){status.textContent='Restore the missing guide in Studio before resuming.';return}
   directMotion(x,frames,resume)
  }else exchangeDesign(x,resume)
 }
 function list(starred=false){
  recent.setAttribute('aria-pressed',String(!starred&&!select.value))
  stars.setAttribute('aria-pressed',String(starred))
  grid.replaceChildren()
  const filtered=items.filter(x=>(!select.value||x.k===select.value)&&(!starred||saved[x.file]))
  status.textContent=filtered.length?(motion?'Pick the opening still. Add more guides in playback order.':'Choose a starting image. Your original stays in its field.'):(starred?'Star an image in Fields to find it here.':'Start a field in Studio to make your first image.')
  if(motion&&space.provider!=='host')status.textContent='Motion rendering requires a hosted studio with an LTX worker.'
  let offset=0
  function more(){
   grid.querySelector('.moreSources')?.remove()
   for(const x of filtered.slice(offset,offset+60)){
    const card=document.createElement('div'),img=new Image()
    const b=action(card,'',()=>open(x))
    img.src=x.thumb||x.file;img.loading='lazy';img.alt=name+' · '+(jobs.has(x.k)?fieldTitle(jobs.get(x.k)):'Starting pattern')
    b.append(img)
    if(x.clip||x.comparison)action(card,'▷ Play',()=>playMotion(x)).className='sourcePlay'
    grid.append(card)
   }
   offset+=60
   if(filtered.length>offset)action(grid,'More images',more).className='moreSources'
  }
  more()
 }
 recent.onclick=()=>{select.value='';list()}
 stars.onclick=()=>{select.value='';list(true)}
 select.onchange=()=>list()
 list()
 const file=draft?.file||params.get('image')
 const incoming=resolve(file)
 if(incoming)open(incoming,draft)
 else if(file)status.textContent='This source is unavailable. Choose another image or restore it in Studio.'
}
function imageActions(n){
 const x=view[n]
 stopDrift()
 const panel=studioDialog('Image actions')
 const choose=(label,fn)=>action(panel,label,()=>{panel.close();fn()})
 if(!space.readonly&&live){
  choose('Edit in Design',()=>exchangeDesign(x))
  if(space.provider==='host')choose('Animate in Motion',()=>directMotion(x))
 }
 if(x.clip||x.comparison)choose('▷ Play',()=>playMotion(x))
 choose('Share…',()=>shareSheet(x))
 panel.showModal()
}
function frameCanvas(media){
 const canvas=document.createElement('canvas')
 canvas.width=media.videoWidth||media.naturalWidth
 canvas.height=media.videoHeight||media.naturalHeight
 if(!canvas.width||!canvas.height)throw Error('Wait for the image to load.')
 canvas.getContext('2d').drawImage(media,0,0)
 return canvas
}
function imageBlob(canvas){
 return new Promise((resolve,reject)=>canvas.toBlob(blob=>blob?resolve(blob):reject(Error('Cannot prepare image.')),'image/png'))
}
function shareSheet(x,video=null,comparison=false){
 const panel=studioDialog('Share')
 panel.classList.add('sendSheet')
 const title=document.createElement('p'),status=document.createElement('p')
 status.setAttribute('role','status')
 title.textContent=(space.shared?'Shared':'My studio')+' · '+(comparison?'Comparison':video?'Clip':'Image')
 panel.append(title)
 const media=new Image()
 media.src=x.file
 const format=video?'MP4':'PNG'
 const external=async()=>{
  if(!video){await media.decode();return imageBlob(frameCanvas(media))}
  const response=await fetch(comparison?x.comparison:x.clip)
  if(!response.ok)throw Error('Clip unavailable.')
  return response.blob()
 }
 const label='shadow-cauldron.'+format.toLowerCase()
 function option(text,fn){
  return action(panel,text,async()=>{
   status.textContent=''
   try{await fn()}catch(e){if(e.name!=='AbortError')status.textContent=e.message+' Try saving the file instead.'}
  })
 }
 if(navigator.share&&navigator.canShare){
  const send=option('Share via device…',()=>navigator.share({files:[send.prepared]}))
  send.disabled=true
  external().then(blob=>{
   send.prepared=new File([blob],label,{type:video?'video/mp4':'image/png'})
   send.disabled=!navigator.canShare({files:[send.prepared]})
   send.hidden=send.disabled
  }).catch(()=>send.hidden=true)
 }
 option('Save '+format,async()=>{
  const a=document.createElement('a')
  a.href=URL.createObjectURL(await external());a.download=label;a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),60000)
 })
 if(window.ClipboardItem&&navigator.clipboard?.write)option(video?'Copy frame':'Copy image',async()=>{
  const blob=video?imageBlob(frameCanvas(video)):external()
  await navigator.clipboard.write([new ClipboardItem({'image/png':blob})])
  status.textContent='Copied to the clipboard.'
 })
 option('Copy link',async()=>{
  await navigator.clipboard.writeText(imageURL(x)+(video?'&watch=1':''))
  status.textContent=space.shared?'Copied. Studio access required.':'Copied. Only your account can open this private link.'
 })
 if(!space.shared&&!space.readonly&&space.user){
  if(video&&jobs.get(x.k)?.mine)option('Add to Shared…',async()=>{
   if(!confirm('Everyone in Shared can view and save the '+(comparison?'comparison':'clip')+' and its poster. Your private prompt stays here. Continue?'))return
   const job=await request('share',{file:x.file,hash:x.hash,[comparison?'comparison':'clip']:true})
   location.assign('/shared/'+location.pathname.slice(1)+'?run='+job.id+'&watch=1')
  })
  if(!video)option('Add image or field to Shared…',()=>{panel.close();offerCopy(x.k,x)})
 }
 if(video)option('Share poster instead…',()=>{panel.close();shareSheet(x)})
 panel.append(status)
 panel.showModal()
}
async function saveFrame(x,v,tool){
 v.pause()
 const png=frameCanvas(v).toDataURL().split(',')[1]
 let token,offset=0
 while(offset*4/3<png.length){
  const chunk=png.slice(offset*4/3,offset*4/3+524288)
  const result=await request('design',{action:'return',file:x.file,hash:x.hash,note:'Film still at '+v.currentTime.toFixed(2)+' s',offset,upload:token,chunk,last:offset*4/3+chunk.length===png.length})
  if(result.url){
   const url=new URL(result.url,location.origin)
   url.searchParams.delete('design');url.searchParams.set('workspace',tool)
   location.assign(url.href);return
  }
  token=result.upload;offset=result.offset
 }
}
function playerTools(panel,x,v,comparison=false){
 const row=document.createElement('div')
 row.className='workspaceBar'
 panel.querySelector('h2').after(row)
 const star=action(row,'',async()=>{
  const index=view.indexOf(x)
  if(accountPicks)await changePick(x,!saved[x.file])
  else if(index>=0)toggle(index)
  mark()
 })
 function mark(){star.textContent=saved[x.file]?'★ Starred':'☆ Star';star.setAttribute('aria-pressed',String(!!saved[x.file]))}
 mark()
 star.hidden=!accountPicks&&!view.includes(x)
 action(row,'Share…',()=>{v.pause();shareSheet(x,v,comparison)})
 if(space.readonly||comparison)return
 const j=jobs.get(x.k)
 const guides=j?.motion?.sources?.map(f=>lookup.get(f))
 action(row,'Make another take',()=>{v.pause();directMotion(x)})
 if(guides?.length&&guides.every(Boolean)&&!j.motion.sourceShared)action(row,'Edit guides',()=>{
  v.pause();directMotion(guides[0],guides,{state:{prompt:j.motion.prompt,frames:j.motion.sources}})
 })
 for(const tool of ['design','motion']){
  const b=action(row,tool==='design'?'Edit frame':'Use frame as guide',async()=>{
   b.disabled=true
   try{await saveFrame(x,v,tool)}catch(e){alert(e.message);b.disabled=false}
  })
 }
}
