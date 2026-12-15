"""Geometry as pigment, relief and a registered layer on a catalog image."""
import colorsys
import json
import re
from functools import lru_cache
from io import BytesIO
import numpy as np
from PIL import Image, ImageChops, ImageFilter
from PIL.PngImagePlugin import PngInfo
import geometry

PALETTES = {
    "Verdigris": ["#101b23","#125458","#409a88","#c17b41","#ffe5ac"],
    "Garnet": ["#140d20","#542140","#b33154","#ff926a","#fff2cf"],
    "Cyanotype": ["#091931","#123469","#286aa5","#79c7d6","#f8f3d7"],
    "Sumi": ["#110f11","#312d2c","#817464","#c5bba4","#fff6db"],
    "Orchid": ["#191536","#4e3580","#be5893","#f59d94","#ffefa3"],
    "Lichen": ["#101b13","#244633","#839254","#d1c67f","#faf5ce"]
}
BLENDS=["normal","multiply","screen","overlay","difference","soft light"]
FINISHES=["flat","paper","relief","etched"]
AXES={"palette":list(PALETTES),"blend":BLENDS,"finish":FINISHES,"opacity":[.15,.35,.6,.9]}
LIMITS={"opacity":(0,1),"tone":(0,1),"angle":(-180,180),"scale":(.25,2),"dx":(-384,384),"dy":(-384,384)}
DEFAULTS=dict(opacity=.62,tone=.35,angle=0,scale=1,dx=0,dy=0,blend="screen",
              finish="relief",palette="Verdigris",region="shape")


def validate(raw):
    if not isinstance(raw,dict) or raw.keys()-DEFAULTS.keys()-{"colors","plate","sample"}:
        raise ValueError("Unknown print settings")
    d={**DEFAULTS,**raw}
    d["plate"]=geometry.recipe(d["plate"])
    for key,(lo,hi) in LIMITS.items():
        v=d[key]
        if type(v) not in (float,int) or not lo<=v<=hi:
            raise ValueError("Out of range "+key)
    for k in ("finish","blend"):
        if d[k] not in AXES[k]:
            raise ValueError("Unknown "+k)
    if d["region"] not in ["shape","edges","outside","whole","plate","image"]:
        raise ValueError("Unknown coverage")
    if d["palette"]=="Custom":
        colors=d.get("colors")
        if not isinstance(colors,list) or len(colors)!=5 or not all(isinstance(c,str) and re.fullmatch("#[a-fA-F0-9]{6}",c) for c in colors):
            raise ValueError("Supply five hex colors")
        if "sample" in d and not re.fullmatch("[0-9a-f]{64}",d["sample"]):
            raise ValueError("Invalid palette source")
    elif d["palette"] in PALETTES:
        d["colors"]=PALETTES[d["palette"]]
        d.pop("sample",None)
    else:
        raise ValueError("Unknown palette")
    return d


COLOR_STEPS = {
    "hue": [0, 45, 90, 135, 180, 225, 270, 315],
    "temperature": [0, -75, -50, -25, 20, 40, 60, 80],
    "saturation": [0, -100, -70, -35, 20, 40, 65, 90],
    "balance": [0, -75, -50, -25, 20, 40, 60, 80],
}


def color_series(settings, axis):
    """Apply the same operation to all five stops, or redistribute their positions."""
    if axis not in COLOR_STEPS:
        raise ValueError("Unknown color axis")
    base = np.array([list(bytes.fromhex(c[1:])) for c in settings["colors"]], dtype=float)/255
    hls = [colorsys.rgb_to_hls(*c) for c in base]
    result = []
    for value in COLOR_STEPS[axis]:
        t = value/100
        if not value:
            colors = settings["colors"]
        else:
            if axis == "balance":
                # Move the middle stops toward the shadows or highlights.
                positions = 4*np.linspace(0, 1, 5)**(2**(2*t))
                shifted = np.stack([np.interp(positions, range(5), ch) for ch in base.T], axis=1)
            elif axis == "temperature":
                wash = [1, .54, .12] if t > 0 else [.1, .48, 1]
                shifted = base + abs(t)*.62*(wash-base)
            elif axis == "hue":
                shifted = [colorsys.hls_to_rgb((h+value/360)%1, l, s) for h,l,s in hls]
            else:
                shifted = [colorsys.hls_to_rgb(h, l, s+t*(1-s if t>0 else s)) for h,l,s in hls]
            colors = ["#"+bytes(row).hex() for row in np.rint(np.array(shifted)*255).astype(np.uint8)]
        result.append(dict(value=value, settings=dict(settings, palette="Custom", colors=colors)))
    return result


@lru_cache(32)
def raster(key,size):
    return geometry.render(json.loads(key),size)


def colorize(gray, stops):
    colors=np.array([list(bytes.fromhex(c[1:])) for c in stops])
    lut=[round(v) for channel in colors.T for v in np.interp(np.arange(256),[0,70,128,181,255],channel)]
    return gray.convert("RGB").point(lut)


def render(source,d,size=768):
    if d["region"]=="image":
        base=source.convert("RGB")
        base.thumbnail((size,size),Image.Resampling.LANCZOS)
        return Image.blend(base, colorize(base.convert("L"), d["colors"]), d["tone"])
    base=source.convert("RGB").resize((size,size),Image.Resampling.LANCZOS)
    ink=raster(json.dumps(d["plate"],sort_keys=True),size)
    s=size/768
    if any(d[k]!=DEFAULTS[k] for k in ("scale","angle","dx","dy")):
        t=np.deg2rad(d["angle"])
        a,b=np.cos(t)/d["scale"],np.sin(t)/d["scale"]
        r=size/2
        x,y=r+s*d["dx"],r+s*d["dy"]
        ink=ink.transform(ink.size,Image.Transform.AFFINE,(a,b,r-a*x-b*y,-b,a,r+b*x-a*y),Image.Resampling.BICUBIC)
    def tint(gray):
        return colorize(gray, d["colors"])
    if d["tone"]:
        base=Image.blend(base,tint(base.convert("L")),d["tone"])
    edges=ImageChops.subtract(ink.filter(ImageFilter.MaxFilter(3)),ink.filter(ImageFilter.MinFilter(3)))
    pigment=tint(ink)
    region=d["region"]
    if region=="plate":
        out=pigment
    else:
        op=d["blend"]
        layer=pigment if op=="normal" else getattr(ImageChops,op.replace(" ","_"))(base,pigment)
        mask=edges if region=="edges" else ink
        if region=="whole":
            mask=Image.new("L",ink.size,255)
        if region=="outside":
            mask=ImageChops.invert(mask)
        out=Image.composite(layer,base,mask.point(lambda v:v*d["opacity"]))
    finish=d["finish"]
    if finish=="flat":
        return out
    # A fixed grain field keeps the same paper under every color comparison.
    rng=np.random.default_rng(9182)
    grain=rng.normal(0,8,ink.size).astype(np.float32)
    if finish=="paper":
        grain+=rng.normal(0,4,(size,1))
    else:
        height=ink.filter(ImageFilter.GaussianBlur(max(.6,s*2)))
        y,x=np.gradient(np.asarray(height,dtype=np.float32))
        depth=(x+y)*1.65*s
        grain+=depth if finish=="relief" else -depth-np.asarray(edges)*.36
    return Image.fromarray(np.clip(np.asarray(out)+grain[:,:,None],0,255).astype("uint8"))


def encode(im,receipt):
    info=PngInfo()
    info.add_text("printroom",json.dumps(receipt))
    buf=BytesIO()
    im.save(buf,format="PNG",pnginfo=info)
    return buf.getvalue()

# A print recipe is ordered from the source upward. The source is never a layer.
def validate_layers(raw):
    import constructions
    if not isinstance(raw, list) or len(raw) > 10:
        raise ValueError("Use up to ten print layers.")
    layers = []
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("Invalid print layer.")
        layer = dict(kind=item["kind"], visible=item.get("visible", True),
                     opacity=constructions.number(item.get("opacity", 1), 0, 1))
        if type(layer["visible"]) is not bool:
            raise ValueError("Invalid layer visibility.")
        kind = layer["kind"]
        if kind == "construction":
            layer["figures"] = constructions.validate(item["figures"])
        elif kind == "finish":
            if item["finish"] not in FINISHES:
                raise ValueError("Unknown finish.")
            layer["finish"] = item["finish"]
        elif kind in ("pigment", "geometry"):
            layer["settings"] = validate(item["settings"])
        else:
            raise ValueError("Unknown print layer.")
        layers.append(layer)
    return layers


def texture(image, finish):
    if finish == "flat":
        return image
    gray = image.convert("L")
    w, h = gray.size
    rng = np.random.default_rng(9182)
    grain = rng.normal(0, 6, (h, w)).astype(np.float32)
    if finish == "paper":
        grain += rng.normal(0, 5, (h, 1))
    else:
        smooth = gray.filter(ImageFilter.GaussianBlur(max(.7, min(w, h)/510)))
        if finish == "relief":
            grain += (np.asarray(smooth.filter(ImageFilter.EMBOSS), dtype=float)-128)*1.4
        else:
            lines = ImageChops.subtract(smooth.filter(ImageFilter.MaxFilter(5)), smooth.filter(ImageFilter.MinFilter(5)))
            grain -= np.asarray(lines)*.85
    return Image.fromarray(np.clip(np.asarray(image)+grain[:,:,None], 0, 255).astype("uint8"))


def render_layers(source, layers, size=1200):
    import constructions
    image = source.convert("RGB")
    image.thumbnail((size, size), Image.Resampling.LANCZOS)
    for layer in layers:
        if not layer["visible"] or not layer["opacity"]:
            continue
        kind = layer["kind"]
        if kind == "construction":
            result = constructions.render(image, layer["figures"])
        elif kind == "finish":
            result = texture(image, layer["finish"])
        elif kind == "pigment":
            result = colorize(image.convert("L"), layer["settings"]["colors"])
        else:
            # Apply geometry in a centered square without stretching a portrait.
            side = max(image.size)
            left, top = (side-image.width)//2, (side-image.height)//2
            sheet = Image.new("RGB", (side, side))
            sheet.paste(image, (left, top))
            result = render(sheet, layer["settings"], side)
            result = result.crop((left, top, left+image.width, top+image.height))
        image = Image.blend(image, result, layer["opacity"])
    return image


def layer_series(layers, index, axis, figure=0):
    import constructions
    if type(index) != int or not 0 <= index < len(layers):
        raise ValueError("Choose a layer.")
    base = layers[index]
    if not base["visible"]:
        raise ValueError("Show this layer before varying it.")
    kind = base["kind"]
    d = base.get("settings")
    if axis == "opacity":
        start = base["opacity"]
        choices = [start] + sorted([v/10 for v in range(11) if abs(v/10-start) > .04],
                                   key=lambda v: -abs(v-start))[:7]
        variants = [(str(round(v*100, 2))+"%", dict(base, opacity=v)) for v in choices]
    elif axis == "finish" and kind == "finish":
        variants = [(v, dict(base, finish=v)) for v in dict.fromkeys([base["finish"], *FINISHES])]
    elif kind == "construction":
        figures = base["figures"]
        inks = None
        if axis == "ink":
            if type(figure) != int or not 0 <= figure < len(figures):
                raise ValueError("Choose a figure.")
            current = figures[figure]
            ink = current["ink"]
            options = current.get("palette", []) + [v for palette in PALETTES.values() for v in palette]
            inks = [ink]+[v for v in dict.fromkeys(v.lower() for v in options) if v.lower()!=constructions.INKS.get(ink, ink).lower()][:7]
        variants = [(str(v), dict(base, figures=items))
                    for v,items in constructions.series(figures, figure, axis, inks)]
    elif d and axis in COLOR_STEPS:
        variants = [(str(v["value"]), dict(base, settings=v["settings"])) for v in color_series(d, axis)]
    elif d and axis == "palette":
        variants = [(v, dict(base, settings=validate(dict(d, palette=v))))
                    for v in dict.fromkeys([d["palette"], *PALETTES])]
    elif kind == "geometry" and axis in ("phase","depth","weight"):
        g = d["plate"]
        values = {"phase":[(g["phase"]+22.5*i)%360 for i in range(1,8)],
                  "depth":list(range(1,11)), "weight":[1,3,5,8,12,16,22,30]}[axis]
        variants = [(str(v), dict(base, settings=dict(d, plate=dict(g, **{axis:v}))))
                    for v in list(dict.fromkeys([g[axis], *values]))[:8]]
    elif kind == "geometry" and axis == "blend":
        variants = [(v, dict(base, settings=dict(d, blend=v)))
                    for v in dict.fromkeys([d["blend"], *BLENDS])]
    else:
        raise ValueError("Choose a variation supported by this layer.")
    # Preserve even the palette name and sampling receipt of the base cell.
    variants[0] = (variants[0][0], base)
    return [(label, layers[:index]+[item]+layers[index+1:]) for label,item in variants]
