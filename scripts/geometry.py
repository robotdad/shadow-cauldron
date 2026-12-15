"""Deterministic scalar geometry for gallery plates, masks and latent noise."""
import math
from io import BytesIO
import json
from PIL import Image, ImageDraw
from PIL.PngImagePlugin import PngInfo

PANELS = ("crown","orbit","vesica","rosette","mandala")
FAMILIES = ("harmonic","polygon","partition")+PANELS
DEFAULTS = dict(family="harmonic", ratio="3:2", depth=4, phase=15, weight=6)
LIMITS = {"depth":(1,10),"phase":(0,360),"weight":(1,36)}


def recipe(raw):
    if not isinstance(raw,dict) or raw.keys()-DEFAULTS.keys()-{"layer"}:
        raise ValueError("Unknown geometry parameters")
    g={**DEFAULTS,**raw}
    if g["family"] not in FAMILIES:
        raise ValueError("Unknown geometry family")
    layers=("inlay","seams","nodes")
    if g["family"]=="vesica":
        layers+=("lens","crescents")
    if "layer" in g and (g["family"] not in PANELS or g["layer"] not in layers):
        raise ValueError("Unknown panel layer")
    for k,(low,high) in LIMITS.items():
        v=g[k]
        if type(v) not in (float,int) or not low<=v<=high or (k=="depth" and type(v)!=int):
            raise ValueError(f"{k} must be between {low} and {high}")
    r=g["ratio"]
    if not isinstance(r,str) or len(r)>5:
        raise ValueError("Use an integer ratio such as 3:2")
    parts=r.split(":")
    if len(parts)!=2 or not all(s.isascii() and s.isdecimal() and 1<=int(s)<=24 for s in parts):
        raise ValueError("Ratio terms must be integers from 1 to 24")
    a,b=map(int,parts)
    if math.gcd(a,b)!=1:
        raise ValueError("Reduce the ratio to lowest terms")
    return g


def panel(g,size):
    # Paint each visible surface with a distinct height. Later cuts occlude earlier ones.
    a,b=map(int,g["ratio"].split(":"))
    frac=a/(a+b)
    phi=math.radians(g["phase"])
    unit=size*2/768
    im=Image.new("L",(size*2,size*2))
    draw=ImageDraw.Draw(im)
    def xy(z):
        return round((384+z.real)*unit),round((384+z.imag)*unit)
    def ray(t):
        return complex(math.sin(t),-math.cos(t))
    def width(f=1):
        return max(1,round(unit*g["weight"]*f))
    def disc(c,r,v,edge=195,w=1):
        x,y=xy(c)
        d=max(1,round(r*unit))
        draw.ellipse((x-d,y-d,x+d,y+d),fill=v,outline=edge,width=width(w))
    def seam(p,q,w=1):
        draw.line([xy(p),xy(q)],195,width(w))
    def node(c,r):
        disc(c,r,25,195,.55)
        disc(c,r*.62,255,255)
    n=g["depth"]
    if g["family"]=="vesica":
        # Each lens is the intersection of two equal discs. At 1:1 the
        # distance between centers is one radius. Keep both centers visible.
        from PIL import ImageChops
        r=332/(1+frac)
        offset=r*frac*ray(phi)
        for c in (-offset,offset):
            disc(c,r,90)
        left=Image.new("L",im.size)
        right=Image.new("L",im.size)
        for c,mask in ((-offset,left),(offset,right)):
            x,y=xy(c)
            d=round(r*unit)
            ImageDraw.Draw(mask).ellipse((x-d,y-d,x+d,y+d),255)
        if g.get("layer") in ("lens","crescents"):
            op=ImageChops.darker if g["layer"]=="lens" else ImageChops.difference
            return op(left,right).resize((size,size),Image.Resampling.LANCZOS)
        im.paste(145,mask=ImageChops.darker(left,right))
        for i in range(n):
            for c in (-offset,offset):
                disc(c,r-i*(r-abs(offset))/n,None,195,1 if i==0 else .5)
        for c in (-offset,offset):
            node(c,10)
        h=1j*ray(phi)*math.sqrt(r*r-abs(offset)**2)
        for c in (-h,h):
            node(c,8)
    elif g["family"]=="mandala":
        # Build each pointed petal from two mirrored arcs in a radial frame.
        count=min(24,4+a+b)
        disc(0,361,25,195,.44)
        disc(0,349,90,195,.35)
        disc(0,329,25,195,.45)
        for j in range(2*count):
            axis=ray(phi+math.pi*j/count)
            node(339*axis,6 if j%2 else 9)
        for i in range(n):
            outer=321-282*i/n
            step=282/n
            inner=max(23,outer-step*1.52)
            petals=max(5,round(count*(.6+.4*outer/321)))
            rotation=phi*(i+1)+i*math.pi/petals
            breadth=min(.97*outer*math.sin(math.pi/petals),step*(.58+.48*frac))
            arc=[]
            for k in range(19):
                t=k/18
                side=math.sin(math.pi*t)**(.55+frac)*(.75+.4*t)
                arc.append(complex(inner+(outer-inner)*t,breadth*side))
            outline=arc+[p.conjugate() for p in arc[-2:0:-1]]
            mid=(outer+inner)/2
            for j in range(petals):
                axis=ray(rotation+math.tau*j/petals)
                for scale,value in ((1,145 if i%2==0 else 90),(.69,25),(.48,90 if i%2==0 else 145)):
                    pts=[xy(axis*(mid+(p-mid)*scale)) for p in outline]
                    draw.polygon(pts,value,195,width(.39 if scale==1 else .18))
                seam(axis*(mid-step*.25),axis*(mid+step*.25),.22)
                node(axis*mid,min(breadth*.22,step*.11,10))
                node(ray(rotation+math.tau*(j+.5)/petals)*(outer-.32*step),min(8,step*.12))
            disc(0,outer-step,25,195,.42)
        disc(0,32,145,195,.35)
        for j in range(8):
            node(23*ray(phi+math.pi*j/4),4)
        node(0,15)
    elif g["family"]=="rosette":
        # Walk a compass around a circle and repeat the construction inward.
        count=min(24,4+a+b)
        disc(0,345,25)
        for i in range(n):
            r=164*(.52+.39*frac)**i
            centers=[r*ray(phi+math.tau*(j+i/2)/count) for j in range(count)]
            disc(0,r,90 if i%2 else 145)
            for c in centers:
                disc(c,r,None,195,.67)
            for c in centers:
                node(c,min(8,r*.09))
        node(0,10)
    elif g["family"]=="crown":
        count=max(3,a+b)
        disc(0,346,25)
        disc(0,333,90,195,.5)
        for j in range(count):
            seam(0,333*ray(phi+math.tau*j/count),.65)
        r=320
        for i in range(n):
            angle=phi*(i+1)+math.pi*i/count
            valley=r-(r-40)/(n-i)*(.98-.48*frac)
            pts=[xy(ray(angle+math.pi*j/count)*(r if j%2==0 else valley)) for j in range(2*count)]
            draw.polygon(pts,145 if i%2==0 else 90,195,width(.85))
            for j in range(count):
                tip=ray(angle+math.tau*j/count)
                seam(valley*.96*tip,r*tip,.36)
                if i==0:
                    node(338*tip,13)
            r=valley-(valley-40)/(n-i)*.42
            disc(0,r,25,195,.65)
            r-=min(4,r*.04)
        node(0,max(7,r*.67))
    else:
        # A chain of tangent circles. The next radius and the turn share one ratio.
        c=0j
        r=1
        chain=[]
        for i in range(n+1):
            chain.append((c,r))
            nr=r*(.23+.64*frac)
            c+=(r+nr)*ray(phi*(i+1)+math.tau*i*frac)
            r=nr
        left,right=min(c.real-r for c,r in chain),max(c.real+r for c,r in chain)
        top,bottom=min(c.imag-r for c,r in chain),max(c.imag+r for c,r in chain)
        mid=complex(left+right,top+bottom)/2
        scale=668/max(right-left,bottom-top)
        for i,(c,r) in enumerate(chain):
            c=(c-mid)*scale
            r*=scale
            disc(c,r,90 if i%2==0 else 145)
            for j in range(a+b):
                d=ray(phi*(i+1)+math.tau*j/(a+b))
                seam(c,c+r*d,.55)
                if r>36:
                    node(c+r*d,min(13,r*.08))
            disc(c,r*frac,25)
            disc(c,r*frac*.78,145 if i%2==0 else 90,195,.55)
            node(c,max(2,r*.17))
    if "layer" in g:
        values={"inlay":(90,145),"seams":(195,),"nodes":(255,)}[g["layer"]]
        im=im.point([255 if i in values else 0 for i in range(256)])
    return im.resize((size,size),Image.Resampling.LANCZOS)


def finish(im):
    from PIL import ImageChops, ImageFilter
    colors=[(13,17,18),(36,32,36),(36,121,122),(182,86,43),(219,173,95),(255,238,177)]
    heights=(0,25,90,145,195,255)
    lut=[]
    for channel in range(3):
        for i in range(256):
            k=next(j for j in range(1,6) if heights[j]>=i)
            f=(i-heights[k-1])/(heights[k]-heights[k-1])
            lut.append(round(colors[k-1][channel]*(1-f)+colors[k][channel]*f))
    relief=im.filter(ImageFilter.GaussianBlur(im.width/450)).filter(ImageFilter.EMBOSS)
    return ImageChops.add(im.convert("RGB").point(lut),relief.convert("RGB"),offset=-128)


def render(raw,size=768):
    g=recipe(raw)
    if g["family"] in PANELS:
        return panel(g,size)
    a,b=map(int,g["ratio"].split(":"))
    n=g["depth"]
    phi=math.radians(g["phase"])
    S=size*2
    unit=S/768
    im=Image.new("L",(S,S))
    draw=ImageDraw.Draw(im)
    def line(points,weight=1):
        draw.line([(round(x*unit),round(y*unit)) for x,y in points],255,
                  max(1,round(unit*g["weight"]*weight)),joint="curve")
    if g["family"]=="harmonic":
        # Intersect two perpendicular periodic motions, then repeat at smaller radii.
        steps=160*max(a,b)
        for i in range(n):
            radius=337*(.82**i)
            points=[]
            for j in range(steps+1):
                t=math.tau*j/steps
                points.append((384+radius*math.sin(a*t+phi*(i+1)),
                               384+radius*math.sin(b*t)))
            line(points,.94**i)
    elif g["family"]=="polygon":
        # Recursively join points a/(a+b) along the edges of a regular polygon.
        sides=a+b
        if sides==2:
            sides=4
        verts=[(384+343*math.sin(phi+math.tau*i/sides),384-343*math.cos(phi+math.tau*i/sides)) for i in range(sides)]
        for i in range(n):
            line(verts+[verts[0]])
            nxt=[]
            for p,q in zip(verts,verts[1:]+verts[:1]):
                r=tuple((b*u+a*v)/(a+b) for u,v in zip(p,q))
                nxt.append(r)
                line([(384,384),r],.32)
            verts=nxt
    else:
        # Split the longer side, alternating which child gets the larger portion.
        def divide(x,y,w,h,d,flip):
            if d==0:return
            s=(b if flip else a)/(a+b)
            if w>=h:
                cut=w*s
                line([(x+cut,y),(x+cut,y+h)],.9**(n-d))
                divide(x,y,cut,h,d-1,False)
                divide(x+cut,y,w-cut,h,d-1,True)
            else:
                cut=h*s
                line([(x,y+cut),(x+w,y+cut)],.9**(n-d))
                divide(x,y,w,cut,d-1,True)
                divide(x,y+cut,w,h-cut,d-1,False)
        line([(48,48),(720,48),(720,720),(48,720),(48,48)])
        divide(48,48,672,672,n,False)
        if g["phase"]:
            # Fit all four corners without clipping.
            im=im.rotate(-g["phase"],resample=Image.Resampling.BILINEAR,expand=True)
            im=im.resize((S,S),Image.Resampling.LANCZOS)
    return im.resize((size,size),Image.Resampling.LANCZOS)


def plate(raw,size,material=False,colors=None):
    g=recipe(raw)
    buf=BytesIO()
    info=PngInfo()
    info.add_text("geometry",json.dumps(g,sort_keys=True))
    im=render(g,size)
    if colors is not None:
        from printroom import colorize
        im=colorize(im,colors)
        info.add_text("palette",json.dumps(colors))
    elif material:
        im=finish(im)
        info.add_text("preview","material")
    im.save(buf,format="PNG",pnginfo=info)
    return buf.getvalue()

