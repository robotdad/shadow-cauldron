# Stark subject and unmasked controls

The first mask study was too visually busy for easy comparison. The user's review
was that its effects were subtle. Preserve that learning, not a claim of success
based only on execution or our sampled inspection.

This study uses a single grayscale sphere with simple surroundings. The source
prompt asked for black surroundings, but SDXL produced a gray studio background.
The target prompt intentionally asks for a red faceted crystal sphere. That makes
the attempted change obvious. Source and target prompts are distinct and recorded.
The experiment tests which regions change under identical target conditioning.

`runs/stark-sphere-source-01` retains the source. `runs/stark-mask-controls-01`
compares unmasked, stripes and checkerboard at strengths 0.35, 0.65 and 1.0.
All cells use the same source, target prompt, seed, sampler, steps and CFG. Masks
use wider 192-pixel cells. The unmasked control bypasses the mask nodes, rather
than simulating no mask with a white mask. Its white preview denotes full-frame
regeneration. Mask previews occupy the first column of the clean grid. The viewer
places labels outside images and shows the source alongside both actual masks.

These are masked img2img denoise controls, not independent spatial noise amplitude
or noise-distribution controls. Strength 1.0 starts full denoising; in the unmasked
case the source image is not a strong composition constraint. VAE reconstruction
can alter nominally protected pixel regions. There is no final preservation composite.

Individual PNGs retain embedded graphs, settings and recoverable source/mask bytes.
The unmasked control explicitly records no mask applied. Grid PNG retains ordered
settings, source bytes and mask previews. Exact runner/library snapshots and external
receipts remain with the run. Original and earlier study outputs are not overwritten.

Completed nine comparison images and one source image. All nine output hashes,
PNG decodes, embedded settings and recoverable inputs verified. The unmasked
graphs were checked to bypass SetLatentNoiseMask. The 1024x768 grid has mask previews
in its first column and nine ordered result cells in embedded metadata. Grid
visually inspected. At strength1.0 the unmasked sphere becomes a red faceted crystal;
stripes and checkerboard retain visibly different white regions. Lower strengths
produce much smaller changes. This is a result for these settings, not a universal
noise-strength threshold. HTML source links the source and masks; interactive
browser operation has not been separately checked.

Local Comfy is to stay running between experiments at the user's request. Empty
queue does not imply released model memory. No remote host changes are involved.
