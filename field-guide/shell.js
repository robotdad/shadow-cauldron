// Shared navigation. Keep the embedded geometry chooser inside the field dialog.
(() => {
 const page=location.pathname.split('/').pop().split('.')[0]
 document.body.classList.add('sc','sc-'+page)
 // Draw each tool from the construction it represents.
 const forms={
  mandala:'<circle r="11"/><circle r="2"/>'+Array.from({length:8},(_,i)=>'<path transform="rotate('+45*i+')" d="M0 -2Q-5 -5 0 -10Q5 -5 0 -2Z"/>').join(''),
  rosette:Array.from({length:6},(_,i)=>'<circle cy="-5" r="5" transform="rotate('+60*i+')"/>').join(''),
  vesica:'<circle cx="-3.5" r="7"/><circle cx="3.5" r="7"/>',
  crown:'<circle r="10"/><path d="M0 -10 3 -3 10 0 3 3 0 10 -3 3 -10 0 -3 -3Z"/>',
  orbit:'<circle cx="-3" cy="3" r="7"/><circle cx="5" cy="-5" r="4.3"/><circle cx="-3" cy="3" r="4"/>',
  harmonic:'<ellipse rx="11" ry="5" transform="rotate(40)"/><ellipse rx="11" ry="5" transform="rotate(-40)"/>',
  polygon:'<path d="M0 -10 10 -3 6 9 -6 9 -10 -3Z M-6 -5 6 -5 8 4 0 9 -8 4Z"/>',
  partition:'<path d="M-9 -9H9V9H-9Z M2 -9V9M2 1H-9M-2 1V9M-9 5H-2"/>'
 }
 for(const tool of document.querySelectorAll('[data-family]')){
  tool.insertAdjacentHTML('afterbegin','<svg aria-hidden="true" viewBox="-12 -12 24 24" fill="none" stroke="currentColor" stroke-width="1">'+forms[tool.dataset.family]+'</svg>')
 }
 // Each instrument has an engraved mark. Backgrounds survive text updates.
 const rotate=(n,part)=>Array.from({length:n},(_,i)=>'<g transform="rotate('+i*360/n+')">'+part+'</g>').join('')
 const circle=r=>'<circle r="'+r+'"/>'
 const glyphs={
  construction:circle(18)+'<path d="M0 -18L17 5.6L-10.6 14.6L10.6 14.6L-17 5.6Z"/>'+circle(4),
  field:rotate(4,'<path d="M1 1H15V15H1Z"/><circle cx="8" cy="8" r="5"/><path d="M8 1V15M1 8H15"/>')+circle(19),
  recipe:rotate(3,'<path d="M0 -19L16.5 9.5H-16.5Z"/><ellipse rx="8" ry="16"/>')+circle(16)+circle(4),
  compass:rotate(6,'<circle cy="-9" r="9"/>')+circle(9)+circle(18),
  print:rotate(1,'<path d="M-19 0L0 -12 19 0 0 12Z M-19 -6L0 -18 19 -6 0 6Z M-19 6L0 -6 19 6 0 18Z"/>')+circle(5),
  replay:circle(15)+circle(9)+rotate(3,'<path d="M0 -15L-6 -19M0 -15L-6 -10"/>')+circle(2),
  evolve:rotate(10,'<ellipse cy="-7" rx="6" ry="11"/>')+circle(5),
  compose:'<circle cx="-6" r="12"/><circle cx="6" r="12"/><path d="M0 -10.4Q-12 0 0 10.4Q12 0 0 -10.4" fill="currentColor" fill-opacity=".35"/><path d="M-21 0H21M0 -17V17"/>',
  seed:rotate(12,'<path d="M0 -6V-15"/><circle cy="-18" r="1"/>')+circle(12)+circle(5)
 }
 const register=(selector,type,color)=>{
  const art='<svg xmlns="http://www.w3.org/2000/svg" viewBox="-23 -23 46 46" stroke="'+color+'" stroke-width="1.05" fill="none">'+glyphs[type]+'</svg>'
  for(const item of document.querySelectorAll(selector))item.style.setProperty('--engraving','url("data:image/svg+xml,'+encodeURIComponent(art)+'")')
 }
 register('#branch','field','#f2c77f')
 register('#recipeLink,#toRecipe','recipe','#e7a797')
 register('#constructLink','construction','#efc087')
 register('#geometryLink','compass','#8cccb4')
 register('#printLink,#printRoom','print','#aebee6')
 for(const [i,type] of ['replay','evolve','compose','seed'].entries())
  register('[data-mode="'+type+'"]'+(i===2?',#mask':i===3?',#noise':''),type,['#f2c77f','#e7a797','#8cccb4','#cfbaf2'][i])
 register('#colorLink','evolve','#e7a797')
 if(page==='geometry'){
  const button=document.getElementById('patternSettings')
  button.onclick=()=>button.setAttribute('aria-expanded',button.getAttribute('aria-expanded')!=='true')
  if(parent!==window)document.getElementById('patternHint').textContent='Choose a pattern, then apply it or cancel to go back.'
 }
 // Keep the existing handlers and dialog form semantics.
 for(const button of document.querySelectorAll('dialog button[aria-label="Close"],#close,#closePicker,#hideField,#cancelPicker,#closePrint,#notes>button,dialog#zoom>button,#keys>button,#leavePicker')){
  const label=({closePrint:'Close print',hideField:'Close variations',leavePicker:'Back to editor',cancelPicker:'Cancel selection'})[button.id]
  decorateIcon(button,'close',label||'Close')
 }
 for(const panel of document.querySelectorAll('dialog#edit,dialog#sweep')){
  panel.prepend(iconButton('close','Close',()=>panel.close()))
 }
 if(parent!==window)return
 const logo='<svg viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-width="1.4"><path d="M4 19h40M6 20a18 18 0 0036 0M10 19l14 24 14-24M10 37L24 9l14 28zM24 3v42M18 9h12"/><circle cx="24" cy="22" r="14"/><circle cx="24" cy="22" r="4"/></svg>'
 const nav=document.createElement('div')
 nav.className='sc-nav'
 const workspace=page==='field'&&new URLSearchParams(location.search).get('workspace')
 const links=[['studio','Studio'],['field','Fields'],['field.html?workspace=design','Design'],['field.html?workspace=motion','Motion'],['geometry','Geometry'],['print','Print room']]
 const library=page==='studio'&&['library','edit','recipe','resume','editWork'].some(k=>new URLSearchParams(location.search).has(k))
 nav.innerHTML='<a href="studio.html" class="sc-brand" aria-label="Shadow Cauldron home">'+logo+'Shadow Cauldron</a><div class="sc-links">'+links.map(([url,name])=>'<a href="'+(url.includes('?')?url:url+'.html')+'" '+((workspace?url.endsWith('='+workspace):page===url)?'aria-current="page"':'')+'>'+name+'</a>').join('')+'</div><div class="sc-end"><span>Local studio</span><a href="index.html" title="Field guide" aria-label="Field guide"><svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5"><path d="M12 6Q7 3 2 5v15q5-2 10 1 5-3 10-1V5q-5-2-10 1v15"/></svg></a></div>'
 const book=nav.querySelector('.sc-end a')
 book.title='Browse the full field guide'
 if(page==='index')book.setAttribute('aria-current','page')
 studioMenu(nav)
 const marks=[
  '<circle cx="12" cy="12" r="9"/><path d="m12 3 3 6 6 3-6 3-3 6-3-6-6-3 6-3z"/>',
  '<path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z"/>',
  '<path d="M3 21l2-7L17 2l5 5-12 12zM5 14l5 5M14 5l5 5"/>',
  '<circle cx="12" cy="12" r="9"/><path d="M9 7l8 5-8 5z"/>',
  '<circle cx="8.5" cy="12" r="7"/><circle cx="15.5" cy="12" r="7"/>',
  '<path d="m2 8 10-5 10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5"/>'
 ]
 nav.querySelectorAll('.sc-links a').forEach((a,i)=>a.insertAdjacentHTML('afterbegin','<svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.35">'+marks[i]+'</svg>'))
 const switcher=document.createElement('select')
 switcher.className='instrumentSwitch'
 switcher.setAttribute('aria-label','Workspace')
 switcher.add(new Option('Workspaces',''))
 for(const a of nav.querySelectorAll('.sc-links a'))switcher.add(new Option(a.textContent,a.href,false,a.hasAttribute('aria-current')))
 switcher.onchange=()=>{if(switcher.value)location.assign(switcher.value)}
 nav.querySelector('.sc-links').after(switcher)
 document.body.prepend(nav)
 const query=new URLSearchParams(location.search)
 const image=query.get('image')
 const view=page==='studio'?(query.has('palettes')?'colors':library?'recipes':'studio'):page
 const desks={
  studio:['fields','Start with a prompt or open an image to explore variations.'],
  field:workspace==='motion'?['motion','Choose an opening image, arrange guides and direct the movement.']:workspace==='design'?['design','Choose an image and describe a change to all or part of it.']:['fields','Open an image to draw, recolor or branch into a new field.'],
  recipes:['recipes','An incantation is a reusable recipe for combining a pattern, color and an optional AI interpretation.'],
  colors:['color','Try one palette eight ways, then pick a result to use as your new base.'],
  geometry:['geometry','Choose a pattern to see it up close, layer it on an image or use it as a mask.'],
  print:['layers','Build a print in layers. Vary one while the others stay fixed.'],
  construction:['drawing','Draw over the image, play the trace and vary one figure at a time.'],
  index:['fields','Explore a technique through your own fields or start a new study.']
 }
 function helpButton(label,getTopic,host){
  if(!host)return
  const b=document.createElement('button')
  b.type='button';b.className='lessonLink';b.textContent=label
  b.setAttribute('aria-haspopup','dialog')
  b.onclick=async()=>{
   b.disabled=true
   try{
    await import('./guide.js')
    b.disabled=false
    window.openFieldLesson(getTopic(),new URLSearchParams(location.search))
   }catch(e){
    b.disabled=false
    console.error(e)
    window.open('index.html','_blank','noopener')
   }
  }
  host.append(b)
 }
 const axisTopic=k=>({samplerSteps:'sampler',sampler_name:'sampler',seedSteps:'seed',cfg:'guidance',scheduler:'schedule',mix:'noise',threshold:'threshold',steps:'steps',seed:'seed',denoise:'denoise',hue:'color',balance:'color',temperature:'color',saturation:'color',plateRatio:'ratio',plateDepth:'depth',platePhase:'phase'})[k]
 if(desks[view]){
  const [topic,summary]=desks[view]
  const strip=document.createElement('div'),text=document.createElement('span')
  strip.className='deskIntro';text.textContent=summary;strip.append(text)
  nav.after(strip)
  if(space.user&&(view==='studio'||view==='field')){
   const switcher=document.createElement('nav')
   switcher.className='studioChoices'
   switcher.setAttribute('aria-label','Studios')
   for(const shared of [false,true]){
    const link=document.createElement('a')
    link.textContent=shared?'Shared':'Personal'
    link.href=(shared?'/shared':'')+'/diffusion-experiments/field-guide/'+page+'.html'
    link.title=shared?'Everyone in the studio can see and branch these fields':'Your private fields'
    if(shared===!!space.shared)link.setAttribute('aria-current','page')
    switcher.append(link)
   }
   strip.prepend(switcher)
   if(space.member&&!space.readonly){
    const account=nav.querySelector('.studio-toggle')
    decorateIcon(account,'account','Account and studios')
    account.setAttribute('aria-haspopup','dialog')
   }
   if(space.shared)text.textContent='Everyone in Shared can see and branch new fields, including their prompts.'
  }
  if(view!=='index')helpButton('Quick guide',()=>view==='geometry'?document.querySelector('[data-family][aria-pressed=true]')?.dataset.family||topic:
    view==='field'?document.getElementById('fieldPlace').dataset.lesson||topic:topic,strip)
  else if(typeof studies!=='undefined'&&studies.reveal){
   const archive=document.createElement('a')
   archive.href='../runs/round-02-main/index.html';archive.textContent='Research gallery ↗';archive.target='_blank'
   strip.append(archive)
  }
 }
 const byId=id=>document.getElementById(id)
 if(page==='studio'){
  helpButton('What changes?',()=>axisTopic(byId('sweepAxis').value)||'seed',byId('promptWork'))
  helpButton('About this pattern',()=>byId('family').value||'ratio',byId('editor')?.querySelector('.step'))
 }
 if(page==='geometry')helpButton('How is this drawn?',()=>document.querySelector('[data-family][aria-pressed=true]')?.dataset.family||'geometry',byId('info')?.parentElement)
 if(page==='geometry')byId('info').after(byId('info').parentElement.querySelector('.lessonLink'))
 if(page==='geometry'&&space.assistant&&parent===window){
  const style=document.createElement('link')
  style.rel='stylesheet';style.href='assistant.css'
  const script=document.createElement('script')
  script.src='assistant.js'
  document.head.append(style,script)
 }
 if(page==='print')helpButton('About this layer',()=>({pigment:'color',construction:'drawing',finish:'finish',geometry:'geometry'})[byId('layerTitle').textContent.split(' ')[0].toLowerCase()]||'layers',byId('controls')?.querySelector('.bar'))
 if(page==='field'){
  helpButton('How to Transform',()=>'transform',byId('transformDialog')?.querySelector('.transformHead div'))
  helpButton('How does this work?',()=>{
   const mode=document.querySelector('#modes .active')?.dataset.mode
   return mode==='compose'?'mask':mode==='seed'?'noise':axisTopic(byId('axis').value)||'fields'
  },byId('branchWork'))
  helpButton('About this field',()=>byId('fieldPlace').dataset.lesson||'fields',byId('parameters'))
 }
 if(page==='studio'&&image){
  const back=document.createElement('a')
  back.className='backToArt'
  back.href='field.html?'+new URLSearchParams({image})
  back.textContent='← Source image'
  document.querySelector('.deskIntro').prepend(back)
 }
 if(page!=='field')return
 const zoom=document.getElementById('zoom')
 zoom.onclick=()=>{
  const active=document.getElementById('viewport').classList.toggle('zoom')
  zoom.textContent=active?'Fit':'Zoom'
 }
 const tools=document.getElementById('fieldTools')
 tools.onclick=()=>{
  const open=tools.getAttribute('aria-expanded')!=='true'
  tools.setAttribute('aria-expanded',open)
  document.body.classList.toggle('sc-expanded',open)
  if(open)window.scrollTo(0,0)
 }
 const tiles=document.getElementById('tiles'), key=document.getElementById('axisKey'), info=document.getElementById('readout')
 function read(e){
  const tile=e.target.closest('.tile')
  if(!tile||!key.checked)return
  const i=Array.prototype.indexOf.call(tiles.children,tile),x=view[i]
  if(!x)return
  const j=jobs.get(x.k)
  const cols=j?.values.length||Number(document.getElementById('size').value)
  const p=x.printSettings
  info.textContent=[exact&&j?.rowAxis?'Row '+(1+Math.floor(i/cols))+' · Column '+(1+i%cols):'#'+(i+1),
   p?[p.palette,p.finish,p.region==='plate'?'Geometry only':p.blend+' at '+Math.round(p.opacity*100)+'% opacity'].join(' · '):
   j?[j.rowAxis,j.axis].filter(Boolean).map(k=>k+' '+x.params[k]).join(' · '):title(x.k)].join('   /   ')
 }
 key.onchange=()=>{info.hidden=!key.checked;info.textContent='Point to an image or focus it to read its settings'}
 for(const event of ['pointerover','focusin','pointerdown'])tiles.addEventListener(event,read)
})()
