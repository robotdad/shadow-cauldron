const fs=require('fs'),path=require('path')
process.chdir(__dirname)
const root='../runs/round-02-main/',vid='../../creative-intelligence/ancient-alive/scene-02/'
const read=f=>JSON.parse(fs.readFileSync(f,'utf8').replace(/^\uFEFF/,''))
const data={}
for(const name of fs.readdirSync(root)){
 const dir=root+name+'/'
 if(!fs.existsSync(dir+'results.json')) continue
 const results=read(dir+'results.json')
 data[name]=results.map((r,i)=>{
 const id=path.parse(r.image).name,meta='metadata/'+id+'.json'
 const {generation_graph:g,context:c}=read(dir+meta)
 const nodes=Object.values(g).map(n=>n.inputs),sam=nodes.find(n=>n.steps)
 const params=Object.fromEntries(Object.entries(sam).filter(([k,v])=>typeof v!=='object'))
 const aux=r.mask||(fs.existsSync(dir+'noise/'+id+'.png')?'noise/'+id+'.png':null)
 for(const f of [r.image,aux].filter(Boolean))if(!fs.existsSync(dir+f))throw Error(f)
 return {file:dir+r.image,meta:dir+meta,aux:aux&&dir+aux,prompt:c.target_prompt||g[sam.positive[0]].inputs.text,source:c.source_prompt,model:nodes.find(n=>n.ckpt_name).ckpt_name,params:{...params,...r.parameters},hash:r.sha256}
 })
}
for(const name of ['reveal','reveal-layout065']){
 const meta=vid+'receipts/'+name+'-receipt.json',args=read(meta).command
 data[name]={file:vid+name+'.mp4',meta,model:'LTX 2.5 distilled 22B · Layout-to-Render IC-LoRA',prompt:args[args.indexOf('--prompt')+1],params:{seed:args[args.indexOf('--seed')+1],conditioning:args[args.indexOf('--video-conditioning')+2],guide:'layout.mp4',opening:'opening-look-v2.png at frame 0, weight 1',LoRA:'1.0, both stages',output:'768 × 512, 193 frames at 24 fps'}}
}
fs.writeFileSync('catalog.js','const studies='+JSON.stringify(data))
console.log(data.reveal.prompt.slice(0,80),Object.keys(data).length)
