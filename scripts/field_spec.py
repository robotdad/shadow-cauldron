"""Common SDXL recipe definitions used by the studio and renderer."""
import composition as comp
import geometry

MODEL = "sd_xl_base_1.0_0.9vae.safetensors"
SAMPLERS = ["euler", "euler_ancestral", "heun", "dpmpp_2m", "dpm_2", "dpmpp_sde", "lms", "ddim"]
CHOICES = {"sampler_name": SAMPLERS, "scheduler": ["normal", "karras", "exponential", "simple"]}
RANGES = {"steps": (1, 300), "seed": (0, 2**53-1), "cfg": (0, 20),
          "mix": (0, 1), "threshold": (0, 100), "denoise": (0.01, 1)}
RANGES.update(comp.GEO)
PLATE_AXES={"plateDepth":"depth","platePhase":"phase","plateWeight":"weight","plateRatio":"ratio"}
RANGES.update({k:geometry.LIMITS[v] for k,v in PLATE_AXES.items() if v!="ratio"})
CHOICES["plateRatio"]=["1:1","2:1","3:2","4:3","5:4","5:3","7:4","8:5","9:8","7:5","9:5","11:6","11:8","13:8","13:9","15:8"]

def prompt_source(d):
    if "file" in d or "hash" in d or "denoise" in d:
        raise ValueError("A prompt field starts without a parent or denoise setting.")
    base=dict(seed=0,steps=24,cfg=6,sampler_name="euler",scheduler="normal")
    overrides=d.get("base",{})
    if not isinstance(overrides,dict) or overrides.keys()-base.keys():
        raise ValueError("Unknown prompt settings.")
    base.update(overrides)
    for name,value in base.items():
        if name in CHOICES:
            if value not in CHOICES[name]:
                raise ValueError("Unknown "+name)
        else:
            lo,hi=RANGES[name]
            if type(value) not in (int,float) or not lo<=value<=hi or (name!="cfg" and type(value)!=int):
                raise ValueError("Invalid "+name)
    negative=d.get("negative","")
    if not isinstance(negative,str) or len(negative)>4000:
        raise ValueError("Use a negative prompt of at most 4000 characters.")
    return dict(file=None,k=None,hash=None,params=base,model=MODEL,prompt=d.get("prompt",""),negative=negative)


def cells(j):
    for row in j.get("rowValues") or [None]:
        for v in j["values"]:
            changes = {j["axis"]:v}
            if row is not None:
                changes[j["rowAxis"]] = row
            yield changes
