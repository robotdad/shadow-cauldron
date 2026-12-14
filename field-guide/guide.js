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
['Moving mask','animated-mask','forest',0,7,'Moving a regeneration mask across a still creates a series of local edits. Each position here is sampled separately. Playing the edits in order creates a sequence.','Follow the light as the mask crosses the arch. Does anything travel through space, or does the changing region reveal different details?'],
['Layout to render','video','',0,1,'A Blender layout supplies camera movement and rough geometry. An SDXL image supplies the opening look. LTX 2.5 uses both to generate a shot. The IC-LoRA adapter lets the model use the layout as a guide.','Watch the camera pass through the arch. Compare the tree silhouette and the faceted canopy. How much of the proxy geometry survives?'],
['Conditioning','video','',1,2,'Conditioning is information that guides generation. Here the video weight changes how strongly LTX uses the layout. Both runs keep the same prompt, seed, opening image and adapter weight.','At 0.65 the gray proxy returned and much of the opening look disappeared. This pair shows why lower weight cannot be assumed to improve realism.']
]
const labels={forest:'Forest monument',urban:'Laundromat',crystal:'Crystal',elder:'Elder idol',ribbon:'Ribbon',sampler_name:'Sampler',scheduler:'Schedule',noise_kind:'Noise field',cfg:'CFG',stripes:'Vertical bands',euler_ancestral:'Euler ancestral',dpmpp_2m:'DPM++ 2M',mix:'Mix',pattern:'Mask',position:'Position'}
const fmt=k=>typeof k==="number"?String(+k.toFixed(3)):labels[k]||String(k).replaceAll('_',' ').replace(/^./,x=>x.toUpperCase())
const groups=['Sampling','Starting noise','Local edits','Motion & video']
const group=i=>groups[+(i>=5)+ +(i>=8)+ +(i>=10)]
let i,t,subject,pair,mode,items,fields,folder
const button=(name,action,on=false)=>`<button class="${on?'on':''}" onclick="${action}">${name}</button>`
function menu(){
 const q=$('#search').value.toLowerCase().trim()
 nav.innerHTML=topics.map((a,j)=>a.slice(0,2).join(' ').toLowerCase().includes(q)||a[5].toLowerCase().includes(q)?((!q&&group(j)!==group(j-1)||!j)?'<small>'+group(j)+'</small>':'')+button('<span>'+String(j+1).padStart(2,'0')+'</span>'+a[0],'go('+j+')',i===j):'').join('')||'No matching terms'
}
$('#search').oninput=menu
function go(j){location.hash=topics[j][1]+'-'+j}
function start(){
 i=topics.findIndex((a,j)=>location.hash==='#'+a[1]+'-'+j);if(i<0)i=0
 t=topics[i];$('#search').value='';menu();load(t[2]);window.scrollTo(0,0)
 nav.querySelector('.on')?.scrollIntoView({block:'nearest',inline:'nearest'})
}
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
const heading=()=>`<small>${group(i)} &nbsp; / &nbsp; ${String(i+1).padStart(2,'0')} of 13</small><h1>${t[0]}</h1><p>${t[5]}</p>`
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
if((studies.starter||studies.seedplates)){
 $('#search').hidden=true
 document.querySelector('a[href*="round-02-main"]').hidden=true
 main.innerHTML='<h1>Start with geometry</h1><p>The historical field guide needs the original research library. You can explore the included geometry studies, choose a plate and make prints locally.</p><a class="link" href="field.html">Open the starter field</a>'
}else{window.onhashchange=start;start()}
