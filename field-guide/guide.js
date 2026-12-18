const $=s=>document.querySelector(s), main=$('main'),nav=$('nav'),vid='../../creative-intelligence/ancient-alive/scene-02/'
const topics=[
['Steps','convergence','forest',0,3,'A diffusion model starts with noise and repeatedly estimates a cleaner image. Steps set how many updates the sampler takes. Convergence is the point where extra steps change little.','Compare the arch silhouette first, then the moss. These are separate completed renders. Try 32 against 48 to see whether the composition settles.'],
['Sampler','convergence','forest',3,8,'The sampler is the method used to move from a noisy state toward an image. Euler takes a direct step. Euler ancestral adds fresh noise along the way. Heun makes a second estimate to correct its direction.','Keep steps fixed and switch methods. DPM++ 2M uses earlier estimates. Equal step counts can require different amounts of computation.'],
['Schedule','schedules','elder',0,1,'A noise schedule sets the noise levels visited along the way. Normal, Karras and exponential distribute the same number of steps differently between rough structure and fine detail.','Hold the sampler fixed. Watch the outline of the idol and the reflections as the schedule changes.'],
['Seed','convergence','forest',2,2,'A seed initializes the random number generator. Reusing it helps isolate the effect of a setting within the same workflow. Changing it gives you another starting point.','Try both the ribbon and the forest. Does a sampler choice you liked with the first seed hold up with the second?'],
['Guidance / CFG','cfg','urban',1,5,'Classifier-free guidance (CFG) scales the difference between predictions with and without your prompt. Higher values push harder toward the text and can exaggerate contrast and color.','Compare the laundromat lighting at 2 and 14, then try 6. Check whether stronger color also improves the details you asked for.'],
['Perlin noise','low-mix-noise','forest',0,4,'Ordinary Gaussian noise varies independently at each location. Perlin noise introduces smooth neighboring variations. Mix controls how much of the structured field enters the starting noise.','Switch to Noise to see the inputs. The fine sweep rescales nonzero mixtures to unit variance per channel. Watch where the scene starts to change identity.'],
['Noise fields','structured-noise','ribbon',4,7,'A noise field is a spatial pattern in the starting randomness. Coarse noise enlarges a small random grid with smooth interpolation. Bands repeat a value vertically.','Compare fields at a mix of 0.5. Try 1 for the extreme case. Strong structure can overwhelm the subject even when total variance stays similar.'],
['Threshold','threshold-perlin','elder',1,5,'Doctor Ghoul’s threshold limits extreme values in the guided denoised prediction. Zero disables it. This adaptation gradually adjusts the limit during sampling.','Keep Perlin mix fixed and change the threshold. This historical recipe blends noise without rescaling it, so mix also changes the noise amplitude.'],
['Mask','soft-masks','elder',1,7,'A mask tells the sampler where to regenerate a source image. A soft edge allows a gradual transition. The target prompt describes the requested change.','Inspect the source and mask. White allows more change. The unmasked control skips the mask entirely. Look for changes outside the central shape.'],
['Denoise','soft-ring','crystal',0,1,'Image-to-image generation starts from an existing picture. Denoise controls how far back into the noise schedule it goes. Higher values give the model more freedom to redraw.','A feathered ring concentrates change around a circle. Compare the center, the ring and the background. A value of 0.9 does not mean 90% of pixels change.'],
['Moving mask','animated-mask','forest',0,7,'Choose a pattern in Geometry and use it as a mask. Vary rotation or scale in Compose. Open the resulting field and choose Play field to see each mask beside its edit. Try Reveal with another image link to let white parts of the mask uncover it directly.','Follow the light as the mask crosses the arch. Does anything travel through space, or does the changing region reveal different details?'],
['Layout to render','video','',0,1,'A Blender layout supplies camera movement and rough geometry. An SDXL image supplies the opening look. LTX 2.5 uses both to generate a shot. The IC-LoRA adapter lets the model use the layout as a guide.','Watch the camera pass through the arch. Compare the tree silhouette and the faceted canopy. How much of the proxy geometry survives?'],
['Conditioning','video','',1,2,'Conditioning is information that guides generation. Here the video weight changes how strongly LTX uses the layout. Both runs keep the same prompt, seed, opening image and adapter weight.','At 0.65 the gray proxy returned and much of the opening look disappeared. This pair shows why lower weight cannot be assumed to improve realism.']
]
const labels={forest:'Forest monument',urban:'Laundromat',crystal:'Crystal',elder:'Elder idol',ribbon:'Ribbon',sampler_name:'Sampler',scheduler:'Schedule',noise_kind:'Noise field',cfg:'CFG',stripes:'Vertical bands',euler_ancestral:'Euler ancestral',dpmpp_2m:'DPM++ 2M',mix:'Mix',pattern:'Mask',position:'Position'}
const fmt=k=>typeof k==="number"?String(+k.toFixed(3)):labels[k]||String(k).replaceAll('_',' ').replace(/^./,x=>x.toUpperCase())
const groups=['Sampling','Starting noise','Local edits','Motion & video']
const group=i=>groups[+(i>=5)+ +(i>=8)+ +(i>=10)]
let i,t,subject,pair,mode,items,fields,folder
const button=(name,action,on=false)=>`<button class="${on?'on':''}" onclick="${action}">${name}</button>`
function go(j){location.hash=topics[j][1]+'-'+j}
function load(s){main.querySelectorAll("video").forEach(v=>v.pause());
 subject=s;mode='Result';pair=t.slice(3,5)
 folder=t[1]+'-'+s+(t[1]==='convergence'?'-20261115':'')
 if(t[1]==='video'){videoPage();return}
 items=studies[folder]
 if(i===3){items=items.concat(studies[folder.slice(0,-1)+'6']);pair[1]+=20}
 fields=['seed','sampler_name','scheduler','steps','cfg','noise_kind','mix','threshold','pattern','denoise','position'].filter(k=>values(k).length>1)
 draw()
}
const values=k=>[...new Set(items.map(x=>x.params[k]))]
function pick(side,k,index){
 const next={...items[pair[side]].params,[k]:values(k)[index]}
 pair[side]=items.findIndex(x=>fields.every(f=>x.params[f]===next[f]))
 draw()
}
const heading=()=>`<a class="studyLink" href="#${ids[i]}">← ${t[0]} in the guide</a><br><small>${group(i)} &nbsp; / &nbsp; ${String(i+1).padStart(2,'0')} of 13</small><h1>${t[0]}</h1><p>${t[5]}</p>`
const bottom=()=>`<div class="tip"><b>Look closer</b> &nbsp; ${t[6]}</div><footer>${i?button('← '+topics[i-1][0],'go('+(i-1)+')'):''}${button(i===12?'Back to steps ↗':topics[i+1][0]+' →','go('+((i+1)%13)+')')}</footer>`
const select=(title,arr,v,action)=>`<label>${title}<select aria-label="${title}" onchange="${action}">${arr.map(x=>`<option ${x===v?'selected':''} value="${x}">${fmt(x)}</option>`).join('')}</select></label>`
function draw(){
 const subjects=Object.keys(labels).slice(0,5).filter(s=>studies[t[1]+'-'+s+(t[1]==='convergence'?'-20261115':'')]&&(i!==3||studies['convergence-'+s+'-20261116']))
 const modes=i===5||i===6||i===7?['Result','Noise']:i>=8?['Result','Mask','Source']:['Result']
 main.innerHTML=heading()+`<section><div class="row">${select('Subject',subjects,subject,'load(this.value)')}<a style="margin:18px 8px 0" href="../runs/round-02-main/${folder}/index.html" target="_blank">Study grid ↗</a><a style="margin-top:18px" href="field.html?run=${folder}">Image field ↗</a></div><div class="row">${modes.length>1?modes.map(m=>button(m,"mode='"+m+"';draw()",mode===m)).join(''):''}${button('Reset','load(subject)')}</div></section><div class="grid">`+
 pair.map((n,s)=>{
 const x=items[n],src=mode==='Result'?x.file:mode==='Source'?'../runs/round-02-main/source-'+subject+'/images/000.png':x.aux
 return `<figure><img src="${src}" alt="${mode} · ${subject} ${n}" onclick="enlarge(this)"><figcaption><b>${s?'B':'A'} · ${mode==='Mask'&&x.params.pattern==='unmasked'?'Bypassed':mode}</b>${button('Result note · Curiosities','note('+s+')')}</figcaption><div class="row">${fields.map(k=>select(fmt(k),values(k),x.params[k],"pick("+s+",'"+k+"',this.selectedIndex)")).join('')}</div></figure>`
 }).join('')+'</div>'+bottom()+`<details><summary>Prompt & generation records</summary>${items[0].prompt}<p>${pair.map((n,s)=>`<a target="_blank" href="${items[n].meta}">Record ${s?'B':'A'} ↗</a>`).join(' · ')}</p></details>`+(i===10?`<video controls preload="metadata" src="../runs/round-02-main/${folder}/moving-mask.mp4"></video>`:'')
}
function enlarge(el){$('#zoom img').src=el.src;$('#zoom').showModal()}

function videoPage(){main.querySelectorAll("video").forEach(v=>v.pause());
 items=[{file:vid+'layout.mp4',model:'Blender 5.3 camera layout',params:{scene:'reveal-layout.blend',output:'960 × 640, 193 frames at 24 fps'},meta:vid+'README.md'},studies.reveal,studies['reveal-layout065']]
 const names=['Blender guide','LTX · 1.0','LTX · 0.65']
 main.innerHTML=heading()+'<div class="grid">'+pair.map((n,s)=>`<figure><video muted playsinline preload="auto" src="${items[n].file}"></video><figcaption>${select(s?'B':'A',names,names[n],"pair["+s+"]=this.selectedIndex;videoPage()")}${button('Curiosities note','note('+s+')')}</figcaption></figure>`).join('')+`</div><section><button id="play" class="primary">Play both</button><input aria-label="Frame" type="range" min="0" max="192" value="0"><output>1 / 193</output></section>`+bottom()+`<details><summary>Opening image & LTX prompt</summary><img style="aspect-ratio:1.5" src="${vid}opening-look-v2.png" onclick="enlarge(this)">${items[1].prompt}</details><a href="${vid}README.md" target="_blank">Scene notes ↗</a>`
 const [a,b]=main.querySelectorAll('video'),play=$('#play'),range=$('input[type=range]')
 function stop(){a.pause();b.pause();play.textContent='Play both'}
 play.onclick=async()=>{if(!a.paused)return stop();if(a.ended||b.ended)a.currentTime=b.currentTime=0
 try{await Promise.all([a.play(),b.play()]);play.textContent='Pause'}catch{stop();play.textContent='Playback unavailable'}}
 a.onended=b.onended=stop
 a.ontimeupdate=()=>{if(!a.isConnected)return;range.value=Math.round(a.currentTime*24);$('output').value=(+range.value+1)+' / 193';if(!a.paused&&Math.abs(a.currentTime-b.currentTime)>.08)b.currentTime=a.currentTime}
 range.oninput=()=>{stop();a.currentTime=b.currentTime=range.value/24}
}
const drafts=new Map()
function note(side){
 const x=items[pair[side]],file=new URL(x.file,location.href).href
 const lines=['Original: '+file,'Study: '+t[0]+' · '+x.model,'Settings: '+Object.entries(x.params).map(([k,v])=>fmt(k)+' = '+v).join(', ')]
 if(x.prompt)lines.push("Technique: "+t[5]);if(x.source)lines.push('Source prompt: '+x.source)
 if(x.prompt)lines.push('Prompt: '+x.prompt)
 if(x.aux&&x.params.pattern!=='unmasked')lines.push('Mask or noise preview: '+new URL(x.aux,location.href))
 lines.push('Generation record: '+new URL(x.meta,location.href))
 if(x.hash)lines.push('SHA-256: '+x.hash)
 const why=$('#why'),recipe=$('#recipe'),copy=$('#copy')
 $('#original').href=file;why.value=drafts.get(file)||'';recipe.value=lines.join('\n');copy.textContent='Copy note'
 why.oninput=()=>{drafts.set(file,why.value);copy.textContent='Copy note'}
 const content=()=>[why.value,recipe.value].filter(Boolean).join('\n\n')
 copy.onclick=async()=>{try{await navigator.clipboard.writeText(content());copy.textContent='Copied'}catch{copy.textContent='Use download instead'}}
 $('#download').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([content()],{type:'text/plain'}));a.download=x.file.split('/').slice(-3).join('-')+'.txt';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),3000)}
 $('#notes').showModal()
}

// The same lessons power the full guide and the compact help inside an editor.
// Only the historical comparisons depend on the research catalog.
const lessons=new Map()
function lesson(id,section,title,body,look,related,axes=[]){
 lessons.set(id,{id,section,title,body,look,related:related.split(' '),axes})
}
lesson('fields','In the studio','Fields & branches',
 'A field puts variations side by side. Open one image and make another field from it. Each branch remembers its source, so you can follow a promising detail without losing the other possibilities.',
 'Mixed fields draws from different experiments. Play field steps through a generated field in creation order. Drift fades in one image at a time within your filters. Remix changes the selection without pausing. Use Back to recover a passing image. In full screen, move the pointer or tap to reveal speed and playback controls.',
 'seed transform layers recipes recovery motion design')
lesson('design','In the studio','Design with local edits',
 'Open a still and choose Design. Describe what to change and choose Apply edit. Leave the image unmarked to edit everything. For a precise edit, paint with Brush, drag a Box, draw a closed Lasso or tap a connected color with Wand. Erase trims the selection.',
 'Name the object in your request. Ideogram sees the full picture. Only the highlighted part of its proposal is kept. Soft edge blends inward. Lower Wand tolerance to select fewer colors. Revisions save to your personal studio, even from Shared. Compare with previous, reuse the selection or continue from an earlier version.',
 'fields transform motion mask')
lesson('motion','In the studio','Direct motion with LTX',
 'Open a still on a hosted field and choose Motion. Describe an action and what stays still. Add up to four more guiding images in playback order. Try one image for freedom, or two for a specific ending. For a moving mask, open a personal Compose field with 2–16 images on a single axis. With a connected LTX worker, choose Make motion. Pick a reveal image, press Play to check the moving mask, then describe the motion and generate a comparison.',
 'In a mask comparison, the first panel uses the original and reveal image. The middle shows the existing SDXL edits. The last is a silent LTX interpretation guided by the first panel. Step through a frame at a time. Watch a stationary edge for drift. The controls run forward and back, but the model may change the ending.',
 'moving mask mandala transform',['motion'])
lesson('transform','In the studio','Transform with Ideogram',
 'In Fields, open an image and choose Transform. Describe one change and name what should stay. Try “Fill the doorway with a night sky. Keep the stone and the shadows.” The original stays in its field.',
 'One line can make a single edit or eight variations with different seeds. For a fair comparison, put a different instruction on each line and choose Independent. Each starts from the same image with the same seed. Transform appears in your personal studio when an edit worker is connected. Busy workers take queued fields in turn.',
 'sequence reference mask seed',['edit'])
lesson('sequence','In the studio','Independent or Sequence?',
 'Try three lines. Carve a sun into the wall. Fill the carving with gold. Let the gold melt down the stairs. Sequence passes each result to the next line. Independent tries each line on the original instead.',
 'Compare the edges of the doorway across the sequence. Small changes can accumulate. Open the last image you like and start another Transform there to take a different path.',
 'transform reference moving',['edit'])
lesson('reference','In the studio','Borrow from a reference',
 'Image 1 is the picture you opened. Under Reference image & field name, pick a second image or paste its studio link. Try “Inlay the pattern from image 2 into the floor of image 1. Keep the viewpoint.” A reference can lend a material, a shape or a palette.',
 'Image 2 stays fixed through a sequence. For precise line placement, use a geometry layer in Print Room. Transform lets the model reinterpret the pattern. The worker receives both images and your instructions.',
 'transform mandala layers color',['edit'])
lesson('recovery','In the studio','Keeping your work',
 'In progress holds editable drafts, including brush strokes. Signed-in hosted studios save stars to your account. In Shared, Starred shows everyone’s favorites and who starred each image. Local stars stay in this browser. Collect saves an image and technique notes to a configured Curiosities library.',
 'Wait for Saved to Studio before closing a draft. Save a copy to try a different direction. Restore a discarded field from the recycle bin in Studio.',
 'fields layers')
lesson('recipes','In the studio','Incantations',
 'An incantation is a recipe you can apply to different images. It combines a geometric pattern, a way of printing it, and an optional prompt for a new interpretation.',
 'Change the source while keeping the pattern. Notice how a line that vanishes against a bright sky reappears in shadow. Save incantation keeps the recipe in this browser.',
 'geometry layers color')
lesson('layers','Image & ink','Printing in layers',
 'The original sits at the bottom. Pigment maps its light and dark areas to a palette. Geometry adds a pattern, Construction adds your own lines, and Finish changes the surface.',
 'Move a paper finish above a drawing to give the ink a grain. Move it below for a cleaner line. Vary this layer keeps every other layer fixed.',
 'drawing color finish geometry')
lesson('finish','Image & ink','Surface & finish',
 'A finish acts on everything below it. Paper adds grain, relief suggests height and etched emphasizes edges. Layer opacity mixes that surface with the image underneath.',
 'Compare the quiet areas first. Then look at the edges where light meets shadow.',
 'layers color',['finish'])
lesson('drawing','Image & ink','Constructions',
 'Build a drawing from circles, polygons, stars and freehand strokes. Select a figure by its name or tap a line. At a crossing, tap again to cycle through the figures.',
 'Trace reveals the order of the strokes. Vary the number of points in one star and watch where its lines meet the fixed figures.',
 'layers phase geometry')
lesson('color','Image & ink','Palette & color',
 'A five-color palette maps shadows to the first stop and highlights to the last. Hue rotates the colors together. Temperature warms or cools them. Saturation changes their intensity. Balance shifts which tones get the most space.',
 'Compare the same dark and bright areas in each version. To borrow a color, sample the source or try its opposite on the color wheel.',
 'layers finish drawing',['hue','temperature','saturation','balance','palette','ink'])
lesson('geometry','Drawing with ratios','Geometric fields',
 'Read across a row to compare proportions and down a column to compare depth, rotation or line width. A pattern can become visible ink, a mask that limits an edit, or a starting structure for a new image.',
 'Choose a pattern, then use Explore this ratio to keep its proportions fixed. Try the same pattern in the Print room and in Compose.',
 'ratio depth phase mandala mask')
lesson('ratio','Drawing with ratios','Harmonic ratios',
 'A ratio such as 3:2 sets two counts in relation to one another. In harmonic curves those counts set horizontal and vertical rhythms. Other families use the numbers to place petals or divide space.',
 'Compare 1:1 and 3:2. Count where the curve changes direction and where it crosses itself.',
 'harmonic depth phase',['plateRatio'])
lesson('depth','Drawing with ratios','Depth & subdivision',
 'Depth counts how many times a rule repeats. A partition divides each cell in two at every level, so depth four produces sixteen cells. A lotus adds a ring at each level instead.',
 'Keep the ratio unchanged and watch the largest shapes persist as smaller ones appear.',
 'partition mandala ratio',['plateDepth'])
lesson('phase','Drawing with ratios','Phase & rotation',
 'Phase offsets a repeating pattern. Depending on the family, this turns successive rings against each other or shifts one rhythm against another. Rotating a whole print turns every mark together.',
 'Watch the gap between two neighboring rings. A small offset can make a straight line of petals look like a spiral.',
 'mandala harmonic drawing',['phase','platePhase','rotation','turn'])
const families={
 rosette:['Compass rose','Circles step around a common center. At 1:1 the six surrounding circles form a seed of life. Increasing depth nests smaller roses.'],
 mandala:['Lotus mandala','A ring of petals repeats around a center. Ratio changes the count and breadth of the petals. Each level adds another ring, and phase offsets one ring from the next.'],
 vesica:['Vesica piscis','Two equal circles form a lens. At 1:1 each center sits on the other circle. A larger ratio narrows their overlap. Try the lens alone as a mask.'],
 crown:['Radial inlay','The two ratio terms add up to the number of points, with a minimum of three. Their balance shapes the cuts between the points.'],
 orbit:['Tangent circles','Each circle touches the previous one. Ratio controls how the chain shrinks and turns. Phase adds a twist at each step.'],
 harmonic:['Harmonic curves','Imagine a point swinging left and right while it swings up and down. The ratio sets how many trips it makes in each direction before its path repeats.'],
 polygon:['Nested polygons','Each new outline joins points along the previous outline. The ratio sets the number of sides and how far to move along each edge.'],
 partition:['Recursive partitions','Each rectangle splits into two smaller ones. The cut alternates between horizontal and vertical. The ratio decides how much space each side receives.']
}
for(const [key,[title,body]] of Object.entries(families)){
 lesson(key,'Pattern families',title,body,'Follow a single edge or petal as the rule changes. Try a different ratio, then compare the same shape at two depths.','ratio depth phase layers')
}
const ids=['steps','sampler','schedule','seed','guidance','perlin','noise','threshold','mask','denoise','moving','layout','conditioning']
const dimensions=['steps','sampler_name','scheduler','seed','cfg','mix','noise_kind','threshold','mask','denoise','position','','']
const hints=[
 'Check the silhouette first, then the texture. At what point do more steps stop changing the image noticeably?',
 'Keep the number of steps fixed. Compare edges, lighting and the way small details break up.',
 'Keep the sampler fixed and look for differences in soft transitions and reflections.',
 'Compare the overall composition. Leave the seed blank or use zero to choose a random starting seed for a new prompt field.',
 'Watch how stronger guidance changes contrast and whether extra detail still serves the prompt.',
 'Look for places where an underlying flow starts to steer the subject.',
 'Try the same geometry as a starting influence and as a visible print. Look for the shape in the composition.',
 'Compare sharp edges and bright highlights at different limits.',
 'In Compose, green marks the editable region. Paint a small opening and feather its edges. Invert to protect the opening instead.',
 'Watch when the original silhouette starts to disappear. A strength of 0.9 does not mean 90% of pixels change.',
 'Compare the first and last positions of an edit. Follow what remains stationary.',
 'Compare the rough silhouette with the rendered scene. This is a recorded video technique.',
 'Follow one feature as the camera moves. LTX clips here are recorded studies. To animate a still choose Motion in Fields, or open Constructions and play Trace, or explore a field in Drift.'
]
const related=['sampler schedule seed','steps schedule seed','sampler steps noise','steps guidance fields','seed denoise steps','noise threshold','geometry seed perlin','perlin guidance','denoise geometry layers','mask guidance seed','motion mask layout','conditioning moving drawing','layout guidance sequence']
topics.forEach((topic,n)=>{
 lesson(ids[n],group(n),topic[0],topic[5],hints[n],related[n],[dimensions[n]].filter(Boolean))
 lessons.get(ids[n]).archive=n
})
const ui=(tag,text,cls)=>{
 const e=document.createElement(tag)
 if(text!=null)e.textContent=text
 if(cls)e.className=cls
 return e
}
const archiveAvailable=()=>typeof studies!=='undefined'&&!!studies['convergence-forest-20261115']
const axisLabel=k=>({plateRatio:'Ratio',plateDepth:'Depth',platePhase:'Phase',plateWeight:'Line width',centerX:'Center X',centerY:'Center Y',sampler_name:'Sampler',cfg:'Guidance',scheduler:'Schedule',printLayer:'Layer',sides:'Points',turn:'Rotation',ink:'Ink'})[k]||fmt(k)
function matchField(j,d){
 if(j.binned||j.status!=='complete'||!j.images.length)return false
 const v=j.variation||j.axis
 const first=j.images[0]
 const pattern=first.plate||first.print?.plate||first.printLayers?.find(l=>l.kind==='geometry')?.settings?.plate
 if(Object.hasOwn(families,d.id))return pattern?.family===d.id
 switch(d.id){
  case 'motion':return !!j.motion
  case 'transform':return j.renderer==='ideogram'
  case 'sequence':return j.renderer==='ideogram'&&j.sequence
  case 'reference':return j.renderer==='ideogram'&&!!j.reference
  case 'recipes':return !!studioStorage.getItem('shadow.run.'+j.id)
  case 'fields':return j.images.length>1&&j.mode!=='snapshot'
  case 'layers':return ['print','layers'].includes(j.mode)
  case 'drawing':return j.mode==='construction'||j.images[0]?.printLayers?.[j.index]?.kind==='construction'
  case 'mask':return j.mode==='compose'
  case 'noise':return j.mode==='seed'||j.axis==='noise_kind'
  case 'perlin':return j.images[0].params?.noise_kind==='perlin'&&[v,j.rowAxis].includes('mix')
  case 'moving':return j.mode==='compose'&&[v,j.rowAxis].some(k=>['rotation','centerX','centerY','position','scale','platePhase','plateDepth','plateRatio','plateWeight'].includes(k))
  case 'geometry':return !!pattern
  default:return [v,j.rowAxis].some(k=>d.axes.includes(k))
 }
}
function link(label,href,popup){
 const a=ui('a',label+(popup?' ↗':''),'studyLink')
 a.href=href
 if(popup){a.target='_blank';a.rel='noopener'}
 return a
}
function topicButton(id,choose){
 const b=ui('button',lessons.get(id).title)
 b.type='button';b.onclick=()=>choose(id)
 return b
}
const studyFamily=id=>Object.hasOwn(families,id)?id:({ratio:'harmonic',depth:'partition'})[id]||'mandala'
function sampleStrip(d,box,query,popup){
 const family=studyFamily(d.id)
 const group=ui('div',null,'lessonSamples')
 const picker=ui('select')
 picker.setAttribute('aria-label','Compare pattern settings')
 for(const [key,name] of [['ratio','Ratio'],['depth','Depth'],['phase','Phase']])picker.add(new Option(name,key))
 picker.value=['ratio','depth','phase'].includes(d.id)?d.id:family==='partition'?'depth':'ratio'
 const heading=ui('div',null,'lessonLine')
 heading.append(ui('strong','Live pattern study'),picker)
 function show(){
  group.replaceChildren()
  const key=picker.value
  for(const value of {ratio:['1:1','3:2','5:3'],depth:[1,3,5],phase:[0,15,40]}[key]){
   const plate={family,ratio:'3:2',phase:15,depth:4,weight:6,[key]:value}
   const args=new URLSearchParams({family,plate:JSON.stringify(plate)})
   if(query.get('image'))args.set('image',query.get('image'))
   if(query.get('run'))args.set('run',query.get('run'))
   const a=link('', 'geometry.html?'+args,popup),img=new Image()
   img.alt=families[family][0]+' · '+key+' '+value
   img.src=studioPath+'/api/geometry?'+new URLSearchParams({plate:JSON.stringify(plate),thumb:1,material:1})
   a.replaceChildren(img,ui('span',axisLabel(key)+' '+value+(key==='phase'?'°':'')))
   group.append(a)
  }
 }
 picker.onchange=show;show()
 box.append(heading,group)
}

function compareField(d,box,rows,query,popup,onSample){
 const header=ui('div',null,'lessonLine'),select=ui('select')
 header.append(ui('strong','From this studio'),select)
 select.setAttribute('aria-label','Choose an example field')
 const body=ui('div')
 box.append(header,body)
 for(const [n,j] of rows.entries()){
  const label=j.displayName||j.prompt?.trim().slice(0,38)||axisLabel(j.variation||j.axis)
  select.add(new Option(label+' · '+j.images.length+' images · '+j.id.slice(-4),n))
 }
 select.value=String(Math.max(0,rows.findIndex(j=>j.id===query.get('run'))))
 function drawGroup(){
  const j=rows[+select.value],row=d.axes.includes(j.rowAxis)
  const axis=row?j.rowAxis:j.variation||j.axis
  const other=row?j.axis:j.rowAxis
  const field='field.html?run='+encodeURIComponent(j.id)
  const samples=ui('div',null,'lessonSamples')
  const bar=ui('div',null,'lessonLine')
  body.replaceChildren()
  const fixed=ui('select')
  if(other){
   for(const v of row?j.values:j.rowValues)fixed.add(new Option(fmt(v),String(v)))
   const active=j.images.find(x=>x.file===query.get('image'))
   if(active&&active.params[other]!=null)fixed.value=String(active.params[other])
   const label=ui('label','Hold '+axisLabel(other).toLowerCase()+' at ')
   label.append(fixed);bar.append(label)
  }
  const open=link('Open field',field,popup)
  bar.append(open)
  function update(){
   const list=j.images.filter((x,n)=>!other||String(x.params[other]??(row?j.values[n%j.values.length]:j.rowValues[Math.floor(n/j.values.length)]))===fixed.value)
   samples.replaceChildren()
   onSample(list[0])
   if(j.renderer==='ideogram'){
    samples.classList.add('editExamples')
    for(const [file,label] of [[j.parent,'Original'],[j.reference?.file,'Reference']]){
     if(!file)continue
     const a=link('','field.html?image='+encodeURIComponent(file),popup)
     const im=new Image()
     im.alt=label;im.src=file
     a.replaceChildren(im,ui('span',label));samples.append(a)
    }
   }
   for(const n of new Set([0,Math.floor(list.length/2),list.length-1])){
    const x=list[n]
    if(!x)continue
    const a=link('',field+'&image='+encodeURIComponent(x.file),popup)
    const im=new Image()
    const v=x.params[j.axis==='printLayer'?'printLayer':axis]??(row?j.rowValues:j.values)[n]
    const label=x.comparison?'Open comparison still':x.editStep?.instruction||(j.axis==='printLayer'&&!j.variation?'Print':axisLabel(axis)+' '+fmt(v))
    im.alt=label;im.src=x.thumb||x.file
    a.replaceChildren(im,ui('span',label));samples.append(a)
   }
  }
  fixed.onchange=update;update();body.append(samples,bar)
 }
 select.onchange=drawGroup;drawGroup()
}
function practice(d,query,sample,popup){
 const source=query.get('image')||sample?.file
 const image=source?'&image='+encodeURIComponent(source):''
 const prompts={seed:'Compare seeds',steps:'Compare step counts',sampler:'Set up samplers × steps',schedule:'Compare noise schedules',guidance:'Compare prompt influence',fields:'Set up a prompt field'}
 if(d.id==='motion')return link('Explore mask fields','field.html',popup)
 if(d.axes.includes('edit'))return link(source?'Open image in Fields':'Choose a source image','field.html'+(source?'?image='+encodeURIComponent(source):''),popup)
 if(prompts[d.id])
  return link(prompts[d.id],'studio.html?new&lesson='+d.id,popup)
 if(d.id==='recipes')return link('Preview a recipe','studio.html?library',popup)
 if(d.id==='recovery')return link('Open In progress','studio.html#workShelf',popup)
 if(d.id==='color')return link('Preview eight colors','studio.html?palettes'+image,popup)
 if(d.id==='layers'||d.id==='finish')return link('Start a layered print','print.html'+(source?'?image='+encodeURIComponent(source):''),popup)
 if(!source&&['drawing','mask','noise','denoise','moving'].includes(d.id))return link('Choose a source image','field.html',popup)
 if(d.id==='drawing'&&source)return link('Start a drawing','construction.html?image='+encodeURIComponent(source),popup)
 if(['denoise','mask','moving','noise'].includes(d.id)&&source){
  const mode=d.id==='noise'?'seed':d.id==='denoise'?'evolve':'compose'
  return link(mode==='compose'?'Try painting a mask':mode==='seed'?'Choose a starting pattern':'Set up variations','field.html?branch=1&lesson='+mode+image,popup)
 }
 if(['layout','conditioning','threshold','perlin'].includes(d.id))return null
 return link('Explore patterns','geometry.html?'+new URLSearchParams({family:studyFamily(d.id),...(query.get('image')?{image:query.get('image')}:{})}),popup)
}
async function renderLesson(host,id,query,choose,popup){
 const d=lessons.get(id)||lessons.get('fields')
 const article=ui('div',null,'lesson'),area=ui('div',null,'lessonArea')
 host.replaceChildren(article)
 article.append(ui('small',d.section),ui(popup?'h2':'h1',d.title),ui('p',d.body))
 const geometric=['Drawing with ratios','Pattern families'].includes(d.section)
 if(geometric)sampleStrip(d,article,query,popup)
 article.append(ui('p',d.look,'lookFor'),area)
 const related=ui('div',null,'lessonRelated')
 related.append(ui('span','Explore next'))
 for(const key of d.related)related.append(topicButton(key,choose))
 article.append(related)
 area.textContent='Looking for examples…'
 let rows=[],offline=false
 try{
  const response=await studioFetch('/api/fields')
  if(!response.ok)throw Error()
  rows=await response.json()
 }catch{offline=true}
 if(!article.isConnected)return
 area.replaceChildren()
 const matches=rows.filter(j=>matchField(j,d)).sort((a,b)=>(a.images.length===1)-(b.images.length===1))
 const archive=d.archive!=null&&archiveAvailable()
 const actions=ui('div',null,'lessonLine')
 function offerStudy(sample){
  actions.replaceChildren()
  const run=!space.readonly&&practice(d,query,sample,popup)
  if(run){
   if(!query.has('image')&&sample&&new URL(run.href).searchParams.has('image')){
    const preview=new Image()
    preview.alt='Starting image';preview.src=sample.thumb||sample.file
    run.prepend(preview)
   }
   actions.append(run)
  }
  if(archive)actions.append(link('Recorded comparison','index.html#'+topics[d.archive][1]+'-'+d.archive,popup))
  if(popup)actions.append(link('Full guide','index.html#'+d.id,true))
 }
 if(matches.length)compareField(d,area,matches,query,popup,offerStudy)
 else if(!geometric&&!['recipes','recovery'].includes(d.id)){
  const historical=['layout','conditioning','threshold','perlin'].includes(d.id)
  area.append(ui('p',offline?'Studio examples could not load. Reopen the lesson to retry.':historical?'This study uses the original research library.':'No matching field here yet. Completed studies appear here automatically.','lessonEmpty'))
 }
 if(!matches.length)offerStudy(rows.find(j=>!j.binned&&j.status==='complete'&&j.images.length)?.images[0]||
   (typeof studies!=='undefined'&&(studies.starter||studies.seedplates)?.[0]))
 area.append(actions)
}
window.openFieldLesson=(id,query)=>{
 const panel=ui('dialog',null,'guidePanel'),content=ui('div')
 panel.setAttribute('aria-label','Field guide')
 const close=iconButton('close','Close field guide')
 close.type='button';close.onclick=()=>panel.close()
 const bar=ui('div',null,'lessonLine lessonBar')
 bar.append(ui('strong','Field guide'),close)
 panel.append(bar,content);document.body.append(panel)
 panel.onclose=()=>panel.remove()
 function show(key){renderLesson(content,key,query,show,true);panel.scrollTop=0}
 panel.showModal();show(id)
}
if(document.querySelector('.wrap #search')&&main&&nav){
 const search=$('#search'),picker=$('#guideTopics')
 picker.onchange=()=>choose(picker.value)
 function choose(id){if(location.hash==='#'+id)start();else location.hash=id}
 function menu(active){
  const q=search.value.toLowerCase().trim()
  nav.replaceChildren();picker.replaceChildren(new Option('Browse all topics…',''))
  let last,section
  for(const d of lessons.values()){
   if(q&&![d.title,d.body,d.section,...d.axes].join(' ').toLowerCase().includes(q))continue
   if(last!==d.section){
    nav.append(ui('small',d.section));last=d.section
    section=ui('optgroup');section.label=last;picker.append(section)
   }
   section.append(new Option((active===d.id?'✓ ':'')+d.title,d.id))
   const b=topicButton(d.id,choose)
   if(active===d.id){b.className='on';b.setAttribute('aria-current','page')}
   nav.append(b)
  }
  picker.disabled=!nav.children.length
  if(picker.disabled){nav.append('No matching terms');picker.options[0].text='No matching terms'}
 }
 function start(){
  main.querySelectorAll('video').forEach(v=>v.pause())
  const key=location.hash.slice(1)
  i=topics.findIndex((a,n)=>key===a[1]+'-'+n)
  const id=i>=0?ids[i]:lessons.has(key)?key:'fields'
  document.title=lessons.get(id).title+' · Field guide · Shadow Cauldron'
  search.value='';search.oninput=()=>menu(id);menu(id)
  if(i>=0&&archiveAvailable()){
   t=topics[i];load(t[2])
  }else renderLesson(main,id,new URLSearchParams(location.search),choose,false)
  window.scrollTo(0,0)
  const selected=nav.querySelector('.on')
  if(selected)requestAnimationFrame(()=>{
   const bounds=nav.getBoundingClientRect(),item=selected.getBoundingClientRect()
   if(item.top<bounds.top||item.bottom>bounds.bottom)nav.scrollTop+=item.top-bounds.top-48
  })
 }
 window.addEventListener('hashchange',start)
 start()
}
