// Shared five-stop palettes. Sampling stays in this studio's browser.
const Palettes=(()=>{
 const hex=rgb=>'#'+rgb.map(c=>Math.round(c).toString(16).padStart(2,'0')).join('')
 const rgb=color=>color.slice(1).match(/../g).map(x=>parseInt(x,16))
 const lum=([r,g,b])=>.2126*r+.7152*g+.0722*b
 const luma=color=>lum(rgb(color).map(v=>v<=10?v/3294.6:((v/255+.055)/1.055)**2.4))
 function sample(image){
  const canvas=document.createElement('canvas')
  canvas.width=canvas.height=96
  const ctx=canvas.getContext('2d')
  ctx.drawImage(image,0,0,96,96)
  const data=ctx.getImageData(0,0,96,96).data
  const pixels=[]
  for(let i=0;i<data.length;i+=4)pixels.push([data[i],data[i+1],data[i+2]])
  const at=(x,y)=>pixels[Math.floor(y*96)*96+Math.floor(x*96)]
  const sorted=pixels.slice().sort((a,b)=>lum(a)-lum(b))
  let centers=[.03,.25,.5,.75,.97].map(v=>sorted[Math.floor(v*pixels.length)])
  for(let k=0;k<9;k++){
   const sums=centers.map(()=>[0,0,0,0])
   for(const [r,g,b] of pixels){
    let best=Infinity,n=0
    centers.forEach(([u,v,w],i)=>{
     const t=(r-u)**2+(g-v)**2+(b-w)**2
     if(t<best){best=t;n=i}
    })
    const z=sums[n];z[0]+=r;z[1]+=g;z[2]+=b;z[3]++
   }
   centers=sums.map(([r,g,b,n],i)=>n?[r/n,g/n,b/n]:centers[i])
  }
  const colors=centers.sort((a,b)=>lum(a)-lum(b)).map(hex)
  // Anchor harmony to the most chromatic cluster, avoiding neutral highlights.
  const chroma=c=>Math.max(...c)-Math.min(...c)
  const anchor=hex(centers.sort((a,b)=>chroma(b)-chroma(a))[0])
  return {colors,anchor,at}
 }
 function hue(color){
  const [r,g,b]=rgb(color),max=Math.max(r,g,b),range=max-Math.min(r,g,b)
  if(!range)return 0
  return ((max===r?(g-b)/range:max===g?2+(b-r)/range:4+(r-g)/range)*60+360)%360
 }
 function hsl(h,s,l){
  const a=s*Math.min(l,1-l)
  return hex([0,8,4].map(n=>{
   const k=(n+h/30+12)%12
   return 255*(l-a*Math.max(-1,Math.min(k-3,9-k,1)))
  }))
 }
 function harmonies(anchor){
  const h=hue(anchor)
  const channels=rgb(anchor).map(c=>c/255)
  const high=Math.max(...channels),low=Math.min(...channels)
  const saturation=(high-low)/(1-Math.abs(high+low-1)||1)
  const strength=.22+.9*saturation
  const ramp=offsets=>offsets.map((v,i)=>hsl(h+v,Math.min(1,strength*[.45,.56,.68,.76,.86][i]),[.11,.28,.48,.7,.89][i]))
  const mono=ramp([0,0,0,0,0])
  mono[2]=anchor
  return [
   ['One hue',mono],
   ['Neighbors',ramp([-42,-22,0,22,42])],
   ['Opposite',ramp([180,180,180,180,180])],
   ['Split complement',ramp([0,150,210,150,0])],
   ['Triad',ramp([120,0,240,120,0])]
  ]
 }
 const key='shadow.palettes.v1'
 const saved=()=>JSON.parse(studioStorage.getItem(key)||'[]')
 function mount({root,presets,image,ink,apply,startFree=false}){
  root.classList.add('paletteLab')
  root.innerHTML='<summary>Explore palettes <span></span></summary><div class="plModes"></div><div class="plSeed"><label>Starting color <input type="color" value="#2c9584"></label><button type="button">Shuffle</button></div><p></p><div class="plRows"></div>'
  const find=s=>root.querySelector(s)
  const seed=find('input'),rows=find('.plRows'),hint=find('p')
  let mode=startFree?'From color':'From image',analysis,source,version=0
  function button(parent,text,click){
   const b=document.createElement('button')
   b.type='button';b.textContent=text;b.onclick=click;parent.append(b)
   return b
  }
  for(const name of [...(image?['From image']:[]),'From color','Library']){
   button(find('.plModes'),name,()=>{mode=name;render()})
  }
  seed.oninput=render
  find('.plSeed button').onclick=()=>{
   seed.value=hsl(Math.random()*360,.35+Math.random()*.55,.5)
   render()
  }
  function row([name,colors,hash],pinned=false){
   const line=document.createElement('div'),strip=document.createElement('div')
   line.className='plRow';strip.className='plStrip'
   const title=document.createElement('span')
   title.textContent=name
   const pin=button(line,pinned?'★':'☆',()=>{
    const list=saved().filter(p=>p[1].join()!==colors.join())
    if(!pinned)list.unshift([name,colors,hash])
    studioStorage.setItem(key,JSON.stringify(list.slice(0,32)))
    render()
   })
   pin.title=pin.ariaLabel=(pinned?'Forget ':'Save ')+name+(space.provider==='host'?' for this session':' in this browser')
   line.prepend(title)
   for(const color of colors){
    const choice=ink?button(strip,'',()=>apply(color,colors)):document.createElement('i')
    choice.style.backgroundColor=color
    choice.title=choice.ariaLabel=name+' '+color
    if(!ink)strip.append(choice)
   }
   if(ink)line.append(strip)
   else{
    const b=button(line,'',()=>apply(colors,hash))
    b.title=b.ariaLabel='Use '+name
    b.append(strip)
   }
   rows.append(line)
  }
  async function render(){
   const ticket=++version
   if(!root.open)return
   rows.replaceChildren()
   find('.plSeed').hidden=mode!=='From color'
   for(const b of find('.plModes').children)b.setAttribute('aria-pressed',b.textContent===mode)
   const list=saved()
   let options
   if(mode==='From image'){
    const ref=image()
    if(source!==ref.file){
     hint.textContent='Sampling colors…'
     try{
      const im=new Image();im.src=ref.file;await im.decode()
      if(ticket!==version)return
      analysis=sample(im);source=ref.file
     }catch{if(ticket===version)hint.textContent='Image unavailable. Try From color.';return}
    }
    options=[['Sampled',analysis.colors],...harmonies(analysis.anchor)]
    if(ink){
     const levels=ink().map(([x,y])=>analysis.at(x,y)).filter(Boolean).map(c=>luma(hex(c)))
     if(levels.length){
      const score=c=>{
       const v=luma(c)
       return levels.reduce((s,t)=>s+Math.log((Math.max(v,t)+.05)/(Math.min(v,t)+.05)),0)
      }
      const best=[0,72,144,216,288].map(offset=>{
       const choices=[.13,.34,.66,.87].map(l=>hsl(hue(analysis.anchor)+offset,.62,l))
       return choices.sort((a,b)=>score(b)-score(a))[0]
      })
      options.splice(1,0,['Contrast along line',best])
     }
    }
    options=options.map(([name,colors])=>[name,colors,ref.hash])
   }else if(mode==='From color')options=harmonies(seed.value)
   else options=[...list,...Object.entries(presets)]
   hint.textContent=(ink?'Tap an ink to try it on this figure. ':'Tap a strip to apply all five colors. ')+(mode==='From image'?'Hues follow the strongest color in the image.':mode==='From color'?'The starting hue sets the harmony.':'Stars keep palettes '+(space.provider==='host'?'for this session.':'in this browser.'))
   for(const item of options)row(item,list.some(p=>p[1].join()===item[1].join()))
  }
  root.ontoggle=render
  if(root.open)render()
  function preview(colors){
   const bar=find('summary span')
   bar.replaceChildren()
   for(const color of colors){
    const swatch=document.createElement('i')
    swatch.style.backgroundColor=color;bar.append(swatch)
   }
  }
  function keep(name,colors){
   const list=saved().filter(p=>p[1].join()!==colors.join())
   studioStorage.setItem(key,JSON.stringify([[name,colors],...list].slice(0,32)))
   mode='Library';render()
  }
  return {render,preview,keep}
 }
 return {sample,harmonies,mount}
})()
