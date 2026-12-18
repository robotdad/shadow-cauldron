function focusStudy(art){
 art.classList.toggle('pond',!!cur.masks)
 if(!cur.masks)return
 const row=cur, figs=Array.from(art.querySelectorAll('figure'))
 const panel=document.createElement('div')
 panel.className='studyPanel'
 panel.innerHTML='<div class="picks"></div><div class="tools21"><button id="maskToggle" aria-pressed="false">Show mask</button><button id="fullPrint">Enlarge print</button></div><p aria-live="polite"></p>'
 art.append(panel)
 const note=panel.querySelector('p'),toggle=panel.querySelector('#maskToggle')
 const readings=['Start with the original. Follow the white fish around the dark water.','The red fish leads down the left edge, toward the fish beneath it.','The red accent settles near the bottom. Follow the long tail back up the current.','The red accent balances the three white fish across the open water.']
 const buttons=[],maps=[]
 let active=0,marked=false
 const veil=document.createElement('div')
 veil.className='selectArea'
 function choose(i){
  active=i
  figs.forEach((f,n)=>f.classList.toggle('chosen',n===i))
  buttons.forEach((b,n)=>b.setAttribute('aria-pressed',String(i===n)))
  note.textContent=readings[i]
  toggle.disabled=!i
  toggle.textContent=marked&&i?'Hide mask':'Show mask'
  toggle.setAttribute('aria-pressed',String(!!i&&marked))
  veil.remove()
  if(marked&&i){
    veil.style.backgroundImage='url('+row.masks[i-1]+')'
    veil.style.backgroundSize='contain';veil.style.mixBlendMode='normal'
    veil.style.maskMode='luminance'
    figs[i].append(veil)
  }
 }
 toggle.onclick=()=>{marked=!marked;choose(active)}
 panel.querySelector('#fullPrint').onclick=()=>blow(active)
 row.masks.forEach((url,n)=>{
  const m=new Image()
  m.onload=()=>{const c=document.createElement('canvas');c.width=c.height=256;const ctx=c.getContext('2d');ctx.drawImage(m,0,0,256,256);maps[n]=ctx.getImageData(0,0,256,256).data}
  m.src=url
 })
 figs.forEach((f,i)=>{
  const img=f.querySelector('img')
  img.onclick=e=>{
   const b=img.getBoundingClientRect(),x=Math.floor(256*(e.clientX-b.left)/b.width),y=Math.floor(256*(e.clientY-b.top)/b.height)
   const hit=maps.findIndex(m=>m&&m[4*(y*256+x)]>15)+1
   choose(hit===active?0:hit)
  }
  const b=document.createElement('button')
  const thumb=new Image();thumb.src=img.src;thumb.alt=''
  b.append(thumb,row.items[i][1])
  panel.querySelector('.picks').append(b)
  b.onclick=()=>choose(i);buttons.push(b)
 })
 choose(1)
}



const $=selector=>document.querySelector(selector)
const contents=$('#contents'),search=$('#search'),art=$('#art'),zoom=$('#zoom')
const pad=i=>String(i+1).padStart(2,'0')
let cur,images=[],index=0
for(const [i,l] of lessons.entries())$('#jump').add(new Option(pad(i)+' · '+l.title,l.key))
function list(){
 contents.replaceChildren()
 let group=''
 for(const [i,l] of lessons.entries()){
  if(![l.title,l.section,l.note,l.subject,l.concept,l.question].join(' ').toLowerCase().includes(search.value.trim().toLowerCase()))continue
  if(group!==l.section){
   group=l.section
   const heading=document.createElement('h3')
   heading.textContent=group;contents.append(heading)
  }
  const link=document.createElement('a')
  link.href='#'+l.key
  const number=document.createElement('span')
  number.textContent=pad(i)
  link.append(number,l.title)
  if(l===cur)link.setAttribute('aria-current','page')
  contents.append(link)
 }
 if(!contents.children.length)contents.textContent='No matching lessons.'
}
function blow(n){
 index=(n+images.length)%images.length
 const selected=images[index]
 $('#zoom img').src=selected.src;$('#zoom img').alt=selected.alt
 $('#zoom span').textContent=cur.items[index][1]
 if(!zoom.open)zoom.showModal()
}
function films(){
 const clips=[...art.querySelectorAll('video')],play=$('#play'),seek=$('#controls input')
 $('#controls').hidden=!clips.length
 if(!clips.length)return
 const first=clips[0]
 function pause(){clips.forEach(v=>v.pause());play.textContent='Play together'}
 function scrub(){for(const v of clips)if(v.duration)v.currentTime=v.duration*seek.valueAsNumber/1000}
 pause();seek.value=0;$('output').textContent=''
 play.onclick=async()=>{
  if(clips.some(v=>!v.paused)){pause();return}
  if(first.ended)seek.value=0
  scrub()
  try{await Promise.all(clips.map(v=>v.play()));play.textContent='Pause'}catch{pause()}
 }
 seek.oninput=()=>{pause();scrub()}
 first.ontimeupdate=()=>{
  if(first.duration)seek.value=1000*first.currentTime/first.duration
  $('output').textContent=first.currentTime.toFixed(1)+' s'
 }
 first.onended=pause
}
function render(){
 if(zoom.open)zoom.close()
 for(const v of art.querySelectorAll('video')){v.ontimeupdate=v.onended=null;v.pause()}
 const id=location.hash.slice(1)
 cur=lessons.find(row=>row.key===id)||lessons[0]
 const i=lessons.indexOf(cur),n=cur.items.length
 document.title=cur.title+' · Shadow Cauldron'
 $('#number').textContent=pad(i)+' / '+cur.title
 $('#jump').value=cur.key
 $('h1').textContent=cur.question
 $('#concept').textContent=cur.concept
 $('#note').textContent=cur.note
 const next=lessons[(i+1)%lessons.length]
 $('#previous').href='#'+lessons[(i+lessons.length-1)%lessons.length].key
 $('#nextName').href=$('#next').href='#'+next.key
 $('#nextName').textContent='Next · '+next.title+' →'
 art.replaceChildren();images=[]
 art.className=cur.items.some(([f])=>f.endsWith('.mp4'))?'film':n===3?'trio':''
 art.style.setProperty('--cols',n%3===0?3:n===2||cur.key==='layers'?2:4)
 for(const [file,label] of cur.items){
  const fig=document.createElement('figure'),cap=document.createElement('figcaption')
  const film=file.endsWith('.mp4'),media=document.createElement(film?'video':'img')
  const description=cur.subject+' · '+label
  if(film){
   media.controls=media.muted=media.playsInline=true
   media.setAttribute('aria-label',description)
  }else{
   media.alt=description;media.tabIndex=0
   media.onclick=()=>blow(images.indexOf(media))
   media.onkeydown=e=>{if(e.key==='Enter')blow(images.indexOf(media))}
   images.push(media)
  }
  media.src=file;cap.textContent=label;fig.append(media,cap);art.append(fig)
 }
 if(cur.key==='recovery'){
  art.innerHTML='<div class="exampleDraft"><img src="mark.svg" alt=""><div><small>Interactive example · Design draft</small><h2>Gild the wings</h2>In progress</div><button>Resume</button><textarea hidden aria-label="Example instruction">Trace the wing veins with gold leaf.</textarea></div>'
  const button=art.querySelector('button'),text=art.querySelector('textarea')
  button.onclick=()=>{text.hidden=!text.hidden;button.textContent=text.hidden?'Resume':'Close example';if(!text.hidden)text.focus()}
 }
 focusStudy(art);films();list()
 contents.querySelector('[aria-current]')?.scrollIntoView({block:'nearest'})
 window.scrollTo(0,0)
}
$('#jump').onchange=e=>location.hash=e.target.value
search.oninput=list
$('#close').onclick=()=>zoom.close()
$('#back').onclick=()=>blow(index-1)
$('#forward').onclick=()=>blow(index+1)
window.onkeydown=e=>{
 if(/TEXTAREA|INPUT|SELECT|VIDEO/.test(e.target.tagName)||e.altKey||e.metaKey||e.ctrlKey)return
 if(['ArrowRight','ArrowLeft'].includes(e.key)){
  const d=e.key==='ArrowRight'?1:-1
  if(zoom.open)blow(index+d)
  else $(d===1?'#next':'#previous').click()
 }
}
window.onhashchange=render
render()
