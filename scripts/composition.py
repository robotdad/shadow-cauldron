"""Field recipes for whole-image evolution and spatially constrained edits."""
import base64
import io
import math
from types import SimpleNamespace

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps
import geometry
from sweep import RUNTIME, graph

BASE = ("steps","seed","cfg","sampler_name","scheduler","denoise")
GEO = {"copies": (1,24), "rotation": (-360,360), "scale": (.1,3),
       "feather": (0,96), "centerX": (0,768), "centerY": (0,768)}
DEFAULT = dict(copies=1, rotation=0, scale=1, feather=8, centerX=384, centerY=384)


def number(v, low, high, name):
    if type(v) not in (int,float) or not low <= v <= high or (name=="copies" and type(v)!=int):
        raise ValueError(f"{name} must be between {low} and {high}")
    return v


def validate_mask(m):
    if not isinstance(m,dict) or set(m)-set(GEO)-{"strokes","invert","plate"}:
        raise ValueError("Expected a painted mask with optional geometry.")
    if "plate" in m:
        geometry.recipe(m["plate"])
    strokes=m.get("strokes",[])
    if not isinstance(strokes,list) or (not strokes and "plate" not in m) or len(strokes)>500 or type(m.get("invert",False))!=bool:
        raise ValueError("Draw a mask first (up to 500 strokes).")
    count=0
    for s in strokes:
        if not isinstance(s,dict) or type(s.get("erase",False))!=bool:
            raise ValueError("Invalid stroke.")
        number(s.get("width"),1,768,"brush diameter")
        pts=s.get("points")
        if not isinstance(pts,list) or not pts:
            raise ValueError("Each stroke needs points.")
        count+=len(pts)
        if count>30000:
            raise ValueError("Mask exceeds 30,000 points.")
        for point in pts:
            if not isinstance(point,list) or len(point)!=2:
                raise ValueError("Expected [x,y] pairs.")
            for v in point:
                number(v,0,768,"coordinate")
    return {k:number(m.get(k,DEFAULT[k]),*bounds,k) for k,bounds in GEO.items()}


def paint(m, params):
    base=geometry.render(m["plate"]) if "plate" in m else Image.new("L",(768,768))
    draw=ImageDraw.Draw(base)
    for s in m.get("strokes",[]):
        pts=[tuple(p) for p in s["points"]]
        w=round(s["width"])
        color=0 if s.get("erase") else 255
        draw.line(pts,fill=color,width=w,joint="curve")
        for x,y in (pts[0],pts[-1]):
            draw.ellipse((x-w/2,y-w/2,x+w/2,y+w/2),fill=color)
    mask=Image.new("L",base.size)
    x,y=params["centerX"],params["centerY"]
    for i in range(params["copies"]):
        theta=math.radians(params["rotation"]+360*i/params["copies"])
        c,s=math.cos(theta)/params["scale"],math.sin(theta)/params["scale"]
        piece=base.transform(base.size,Image.Transform.AFFINE,
            (c,s,x-c*x-s*y,-s,c,y+s*x-c*y),Image.Resampling.BILINEAR)
        mask=ImageChops.lighter(mask,piece)
    if not mask.getbbox():
        raise ValueError("The painted area is empty or outside the frame.")
    if params["feather"]:
        mask=mask.filter(ImageFilter.GaussianBlur(params["feather"]))
    if m.get("invert"):
        mask=ImageOps.invert(mask)
    if not mask.getbbox():
        raise ValueError("The entire image is protected.")
    return mask


def png(img):
    buf=io.BytesIO()
    img.save(buf,format="PNG")
    return buf.getvalue()


def input_dir():
    import os
    from pathlib import Path
    return Path(os.environ.get("SHADOW_COMFY_INPUT", RUNTIME/"input"))


def stage(folder, data):
    import hashlib
    key=hashlib.sha256(data).hexdigest()+".png"
    dest=input_dir()/"fields"/folder
    dest.mkdir(parents=True,exist_ok=True)
    f=dest/key
    if not f.exists():
        f.write_bytes(data)
    if f.read_bytes()!=data:
        raise ValueError("Input file changed.")
    return f.relative_to(input_dir()).as_posix()


def create(j,x,parent,path,mask):
    p={k:x["params"][k] for k in BASE if k!="denoise"}
    p.update(denoise=j["denoise"])
    args=SimpleNamespace(model=x["model"],prompt=j["prompt"],size=768,scheduler=p["scheduler"])
    g=graph(args,p["sampler_name"],p["steps"],p["cfg"],p["seed"],"field")
    with Image.open(parent) as im:
        frame=im.convert("RGB")
        if frame.size!=(768,768):
            frame=frame.resize((768,768),Image.Resampling.LANCZOS)
        source=png(frame)
    (path/"inputs/source.png").write_bytes(source)
    g["8"]=dict(class_type="LoadImage",inputs=dict(image=stage(j["id"],source)))
    g["4"]=dict(class_type="VAEEncode",inputs=dict(pixels=["8",0],vae=["1",2]))
    g["5"]["inputs"]["denoise"]=p["denoise"]
    ctx=dict(source_prompt=x["prompt"],target_prompt=j["prompt"],mask_applied=bool(mask),
             source_png_base64=base64.b64encode(source).decode())
    if mask:
        p.update(validate_mask(mask),pattern="painted",invert=mask.get("invert",False))
        g["9"]=dict(class_type="LoadImage",inputs={})
        g["10"]=dict(class_type="ImageToMask",inputs=dict(image=["9",0],channel="red"))
        g["11"]=dict(class_type="SetLatentNoiseMask",inputs=dict(samples=["4",0],mask=["10",0]))
        g["5"]["inputs"]["latent_image"]=["11",0]
        g["12"]=dict(class_type="ImageCompositeMasked",inputs=dict(destination=["8",0],
            source=["6",0],mask=["10",0],x=0,y=0,resize_source=False))
        g["7"]["inputs"]["images"]=["12",0]
    return g,ctx,dict(x,params=p,source=x["prompt"],prompt=j["prompt"],aux=None)


def apply_mask(j,path,index,mask,params,workflow,ctx):
    data=png(paint(mask,params))
    name=f"inputs/mask-{index:03d}.png"
    (path/name).write_bytes(data)
    workflow["9"]["inputs"]["image"]=stage(j["id"],data)
    ctx["mask_png_base64"]=base64.b64encode(data).decode()
    return "../runs/fields/"+j["id"]+"/"+name


def seed_graph(j,x,path,index=None):
    p={k:x["params"][k] for k in BASE if k!="denoise"}
    p.update(noise_kind="geometry",mix=j["mix"],normalize=True,threshold=0)
    args=SimpleNamespace(model=x["model"],prompt=j["prompt"],size=768,scheduler=p["scheduler"])
    g=graph(args,p["sampler_name"],p["steps"],p["cfg"],p["seed"],"field")
    plate=geometry.plate(j["plate"],768)
    (path/("inputs/geometry.png" if index is None else f"inputs/geometry-{index:03d}.png")).write_bytes(plate)
    g["13"]=dict(class_type="LoadImage",inputs=dict(image=stage(j["id"],plate)))
    g["5"]["class_type"]="LabStudySampler"
    inputs=g["5"]["inputs"]
    inputs.pop("denoise")
    inputs.update(noise_kind="geometry",mix=p["mix"],normalize=True,threshold=0,plate=["13",0])
    g["25"]=dict(class_type="SaveImage",inputs=dict(images=["5",1],filename_prefix="noise"))
    ctx=dict(prompt=j["prompt"],plate=j["plate"],plate_png_base64=base64.b64encode(plate).decode())
    return g,ctx,dict(x,params=p,source=None,prompt=j["prompt"],aux=None,plate=j["plate"])

