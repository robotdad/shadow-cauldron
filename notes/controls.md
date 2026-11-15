# Controls available in the local Comfy revision

Checked against the installed source and saved object-info response on November 15,
2026. Runtime revision is in each run manifest.

| Doctor Ghoul control | Current local route | Scope |
| --- | --- | --- |
| Sampler | KSampler sampler_name | Euler, Heun and DPM++ 2M exercised in the initial sweep |
| Steps | KSampler steps | Separate complete generations at each step count |
| CFG | KSampler cfg | Initial SDXL guidance study; not a universal scale across model families |
| Seed | KSampler seed | Fixed within each sampler/steps comparison |
| Noise schedule | KSampler scheduler | Held at normal initially; another independent sweep axis |
| Spatial regeneration mask | SetLatentNoiseMask | Native node present; not exercised yet |
| Explicit noise source | RandomNoise, SamplerCustomAdvanced, AddNoise | Native nodes present; not exercised yet |
| Invoke threshold | No established direct equivalent | ThresholdMask thresholds a mask, not Invoke's historical sampling control |
| Invoke Perlin amount | No matching Perlin node found in core nodes/comfy_extras | Could add an isolated custom noise source later; no equivalent claimed |

The first still grids use 768 square for quick exploratory rendering, below SDXL's
usual 1024-square baseline. Interpret their differences at that actual resolution.
Identical numeric seeds are useful controls within a recipe, not proof of identical
noise tensors across hosts, backends or model families. Ancestral samplers may add
noise during sampling. No reproducibility-across-hosts qualification is claimed.

Cuts and fades are presentation of generated stills, not temporally conditioned
video generation. Spatial masks, animated noise and HyperFrames integration remain
future experiments.
