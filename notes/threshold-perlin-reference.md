# Historical threshold and Perlin adaptation

Doctor Ghoul's requirements are UTF-16 and pin InvokeAI v2.1.3p1, source revision
93cdb476d919b779e32a638aae15e56cc46b7adb. Its last commits later change an image
callback signature, so the requirements alone do not establish the runtime used for
every historical image. Reference checkouts are retained, not installed runtimes.

The studied functions have identical parsed ASTs in v2.1.3p1 and v2.2.5
(c3f82d44815eff47169818d8671fa7ff862fe202). Compared cfg_apply_threshold in
ldm/models/diffusion/ksampler.py and rand_perlin_2d in ldm/util.py. The v2.2.5
generator/base.py and generator/txt2img.py show how Perlin fields are created and
linearly mixed with Gaussian starting noise.

Threshold acts on the guided denoised prediction, not the final RGB image or a
spatial mask. At threshold0 it is disabled. Extremes outside the current threshold
are reduced by the historical 0.7 rule and clamped. A sampler-evaluation warmup
changes the threshold toward the requested value. The local node uses Comfy's
post-CFG model-patcher hook, with state scoped to the one sampling execution.

The Perlin field uses random gradient angles, quintic interpolation and an 8x8
gradient lattice independently per latent channel. Historical mixing is
(1-amount)*Gaussian + amount*Perlin, without unit-variance renormalization. Pure
Perlin consequently changes both spatial structure and noise magnitude. The
separate modern structured-noise study normalizes fields and nonzero mixtures
to make that confound more explicit, rather than pretending it is absent.

check_lab_math.py compares the adapted clamp against isolated historical code for
18 cases, compares Perlin fields at two dimensions, and checks seeded mixtures and
normalization. These math checks passed. No Invoke installation, old Torch or old
model runtime is introduced. The full original MIT notice is retained in
THIRD-PARTY-NOTICES.txt.

The modern images use SDXL, Comfy sampling, CPU-seeded noise and current Torch.
Historical GPU/MPS RNG paths and old model/sigma behavior are not reproduced.
These are formula adaptations, not bit-for-bit Doctor Ghoul generations.

Sources

- https://github.com/invoke-ai/InvokeAI/tree/v2.1.3p1
- https://github.com/invoke-ai/InvokeAI/blob/v2.2.5/ldm/models/diffusion/ksampler.py
- https://github.com/invoke-ai/InvokeAI/blob/v2.2.5/ldm/util.py
- https://github.com/invoke-ai/InvokeAI/blob/v2.2.5/ldm/invoke/generator/base.py
- https://github.com/invoke-ai/InvokeAI/blob/v2.2.5/ldm/invoke/generator/txt2img.py
