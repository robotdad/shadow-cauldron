# First session, November 15, 2026

Local Comfy and SDXL inference work on the 4080. Nineteen images generated.
Existing SDXL weights were read in place. No additional model download was needed.
Additional downloads remain authorized when useful.

| Run under runs/ | Images | Study |
| --- | --- | --- |
| sdxl-smoke-03 | 1 | 512 square, Euler, 8 steps, CFG6, seed20261115 |
| sdxl-samplers-steps-01 | 9 | 768 square; Euler/Heun/DPM++2M rows; 8/16/28-step columns; CFG6, seed20261115 |
| sdxl-guidance-seeds-01 | 9 | 768 square; three seed rows; CFG2/6/12 columns; Euler, 20 steps |

All use the same botanical-observatory prompt and normal noise schedule. Each run
has a manifest, checkpoint hash, object-info, source revision, runner hash,
submission intents/receipts, completed histories and output hashes.

Both grids visually inspected. Every original PNG decoded and matched its recorded
hash. Each nine-image study has a 9-frame cut GIF and 54-frame fade GIF, all frames
decoded. Four MP4 derivatives passed full FFmpeg decode. Those MP4s were made from
the GIF previews and inherit palette quantization; original full-color PNGs remain
the source for better exports. HTML browsers link originals and GIF previews;
browser interaction was not tested.

For this prompt, the sampler grid shows less resolved structure at eight steps and
changed architecture between samplers. Guidance affects composition and saturation
differently across seeds. These are bounded observations, not a sampler ranking or
creative acceptance. Heun uses more model evaluations than Euler at equal step
counts; equal steps are not equal compute. Client wall times are in results.json.

Queue empty after the studies. Session server stopped; no CUDA compute process
listed afterward. Dyad/Monad services unchanged. No startup task, public listener,
custom node, model movement or publication. Two early client attempts submitted no
jobs; their empty run directories remain as setup history.

Next useful studies are noise schedules and ancestral samplers, then fixed-image
spatial masks. Modern-model comparisons can follow using the same run records.
