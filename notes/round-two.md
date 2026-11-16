# Round two results

Completed November 15, 2026. Start at `runs/round-02-main/index.html`. This is a
static, filterable result index, not the planned viewer with saved review flags.

335 generation PNGs across36 study pages, plus109 noise-preview PNGs,36 clean grid
PNGs,12 GIF previews and12 MP4 exports. Counts exclude earlier baseline-debug
attempts. All work used the existing SDXL base on Ducasse's RTX4080 at768 square.
No new model, dependency change or remote-host change.

## Coverage

| Study | Images | Subjects |
| --- | --- | --- |
| Sampler and schedule | 27 | Ribbon, elder-god idol, urban laundromat |
| Convergence | 120 | Ribbon, idol, forest monument, urban; second seeds for ribbon and forest |
| CFG | 18 | Crystal, forest, urban |
| Historical threshold-Perlin adaptation | 36 | Crystal, idol, forest |
| Structured starting noise, broad and fine mixtures | 72 | Ribbon, forest, urban |
| Soft masks and feathered rings | 30 | Crystal, idol, urban |
| Moving-mask frames | 24 | Ribbon, forest, urban |
| Sampler control and source images | 8 | Five themes and baseline control |

Convergence compares Euler, Euler ancestral, Heun and DPM++2M across6,12,20,32,48
steps. Each cell is a complete generation, not a moment in one trajectory. Equal
steps are not equal compute. Schedule grids compare normal/Karras/exponential at24
steps. CFG spans1,2,4,6,9,14.

Threshold rows are off,2,5 and Perlin columns0,.35,.7,1. This adapts the historical
clamp/warmup and raw linear mixture, not the exact old runtime. See
threshold-perlin-reference.md for source versions and mathematical checks.

Normalized noise compares Perlin, coarse bicubic fields and vertical random bands.
Broad mixtures are0,.5,1. Strong fields overwhelmed recognizable subjects, so a
follow-up uses0,.05,.1,.2,.35. Nonzero mixtures have unit variance per channel;
their spatial statistics still differ from Gaussian noise. One original broad-study
description incorrectly calls the bands horizontal. They vary along x and form
vertical bands. Viewer text is corrected; original metadata/receipts are retained
with this erratum.

Soft-mask studies show full-frame controls, gradients, soft stripes and circles at
denoise .55/.9, plus feathered rings with the same sources. Source/target prompts
differ deliberately. Unmasked controls bypass mask nodes. Mask values are not an
independent per-pixel sigma schedule. VAE/context effects preclude a protected-pixel
equality claim.

## Sequences

Moving-mask loops use eight independent fixed-source/seed frames, played forward
and back. The14-frame MP4s are512 square at6fps. Paired mask/result GIFs expose the
actual control. This is not temporally conditioned video or proof of coherent motion.

Ribbon/forest/urban also have convergence-grid cuts/fades and low-Perlin-mixture
loops. These parameter MP4s are made directly from full-color PNGs or blends, with
comment metadata carrying prompts, recipes, hashes/order and frame rate. Exact
inputs and generation provenance remain in original PNGs and receipts.

## Sampled observations, not creative approval

- Ordinary rows often settle sooner while ancestral rows keep changing silhouette.
  Very low-step Heun can look quite different. This is not a general sampler ranking.
- Pure raw Perlin can turn a crystal or idol into repeated abstract forms. Strong
  normalized fields can overwhelm the prompt even with fixed noise variance.
- Smaller mixtures produce altered but recognizable forms in these examples. The
  forest fine sweep includes a circular portal before stronger mixtures become
  predominantly abstract. Both regimes are retained.
- The moving forest mask reveals a warm light and local transformations. This is
  an interesting effect, not coherent object-motion control.
- Prompt adherence varies. The faceless idol can acquire faces, urban lettering
  appears despite the prompt, and the green-crystal target often stays red.

These observations are from sampled grids, not creative review of every frame.
User selection remains open. Good starting pages under the round directory are
convergence-forest-20261115, threshold-perlin-elder, low-mix-noise-forest,
low-mix-noise-ribbon, soft-ring-elder and animated-mask-forest.

## Evidence and retained state

verify_round.py passed335 original PNG hashes/decodes, embedded graph/settings and
source/mask recovery,109 noise-preview decodes,36 grid metadata checks, all12 GIFs
and full decode of all12 MP4s. Zero-mixture outputs match pixel-for-pixel across
noise families for all three subjects. First/last animation masks differ.
validation.json records the results. html-check.json records1405 valid local links
and assets. Browser interaction and actual phone/iPad/TV support were not tested.

The custom baseline matches a warm native generation exactly. Earlier strict
comparisons are retained in round-02, round-02b and round-02c. The first native
result also differed slightly from subsequent native repeats. The control uses a
CFG value that rounds identically to float32 to invalidate a cached sampler result.
No cross-host bitwise reproducibility is claimed.

Original PNGs carry graphs, prompt/options, runtime/model hashes and appropriate
recoverable source/mask bytes. External manifests, intents, receipts, completed
histories, source snapshots, hashes and readable metadata summaries remain alongside.
Metadata-stripping software can remove embedded data. Preserve originals and external
records. Earlier generations were not rewritten.

Comfy remains running at127.0.0.1:8190 with an empty queue confirmed after completion.
The final sample reported9157MiB allocated and0percent compute. No automatic stop
or startup task. The node allowlist and recovery are in setup.md.
